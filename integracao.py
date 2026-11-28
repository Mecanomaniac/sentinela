"""Integração com o sistema: ícone na bandeja, atalho global e aviso entre instâncias.

Tudo roda em threads separadas e só se comunica com a interface pela `fila`
(o tkinter não pode ser chamado de outra thread). Comandos: "mostrar", "nova", "sair".
"""
import queue
import threading

import plataforma
from plataforma import WINDOWS

ATALHO_TXT = "Ctrl+Alt+T"
_MOD_ALT, _MOD_CONTROL, _MOD_NOREPEAT = 0x1, 0x2, 0x4000
_VK_T = 0x54
_WM_HOTKEY = 0x0312


class Integracao:
    def __init__(self, caminho_icone, nome):
        self.fila = queue.Queue()
        self.caminho_icone = caminho_icone
        self.nome = nome
        self.icone = None
        self.atalho_ok = False
        self._atalho_pronto = threading.Event()

    def iniciar(self):
        threading.Thread(target=self._esperar_evento, daemon=True).start()
        threading.Thread(target=self._atalho, daemon=True).start()
        self._bandeja()
        self._atalho_pronto.wait(2)

    @property
    def tem_bandeja(self):
        return self.icone is not None

    def notificar(self, titulo, msg):
        if self.icone:
            try:
                self.icone.notify(msg, titulo)
            except Exception:
                pass

    def parar(self):
        if self.icone:
            try:
                self.icone.stop()
            except Exception:
                pass

    # -- threads
    def _esperar_evento(self):
        plataforma.esperar_pedidos(lambda: self.fila.put("mostrar"))

    def _atalho(self):
        if not WINDOWS:
            return self._atalho_linux()
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        self.atalho_ok = bool(u.RegisterHotKey(None, 1, _MOD_CONTROL | _MOD_ALT | _MOD_NOREPEAT, _VK_T))
        self._atalho_pronto.set()
        if not self.atalho_ok:
            return
        msg = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == _WM_HOTKEY:
                self.fila.put("nova")

    def _atalho_linux(self):
        """Ctrl+Alt+T global no Linux (X11) com pynput; sem ele, o app funciona sem o atalho."""
        try:
            from pynput import keyboard
            ouvinte = keyboard.GlobalHotKeys({"<ctrl>+<alt>+t": lambda: self.fila.put("nova")})
            ouvinte.start()
            self.atalho_ok = True
        except Exception:
            self.atalho_ok = False
        self._atalho_pronto.set()

    def _bandeja(self):
        try:
            import pystray
            from PIL import Image
            img = Image.open(self.caminho_icone)
        except Exception:
            return
        menu = pystray.Menu(
            pystray.MenuItem("Abrir", lambda icon, item: self.fila.put("mostrar"), default=True),
            pystray.MenuItem(f"Nova tarefa ({ATALHO_TXT})", lambda icon, item: self.fila.put("nova")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Sair", lambda icon, item: self.fila.put("sair")),
        )
        try:
            self.icone = pystray.Icon("Sentinela", img, self.nome, menu)
            self.icone.run_detached()
        except Exception:
            self.icone = None
            return
        if WINDOWS:
            threading.Thread(target=self._fixar_na_barra, daemon=True).start()

    def _fixar_na_barra(self):
        """Windows 11 esconde ícones novos na setinha ^. Fixa o nosso ao lado do relógio,
        só se o usuário nunca tiver escolhido escondê-lo (IsPromoted ausente)."""
        import os
        import sys
        import time as _t
        try:
            import winreg
        except ImportError:
            return
        exe = os.path.normcase(os.path.abspath(sys.executable))
        base = r"Control Panel\NotifyIconSettings"
        for _ in range(10):  # o Windows cria a entrada logo depois do ícone aparecer
            _t.sleep(1)
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base) as raiz:
                    i = 0
                    while True:
                        try:
                            nome = winreg.EnumKey(raiz, i)
                        except OSError:
                            break
                        i += 1
                        with winreg.OpenKey(raiz, nome, 0,
                                            winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
                            try:
                                caminho = winreg.QueryValueEx(k, "ExecutablePath")[0]
                            except OSError:
                                continue
                            if os.path.normcase(os.path.expandvars(caminho)) != exe:
                                continue
                            try:
                                winreg.QueryValueEx(k, "IsPromoted")
                            except OSError:
                                winreg.SetValueEx(k, "IsPromoted", 0, winreg.REG_DWORD, 1)
                            return
            except OSError:
                return
