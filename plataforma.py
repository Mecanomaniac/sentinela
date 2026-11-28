"""Diferenças entre Windows e Linux num lugar só.

Windows: registro (iniciar com o sistema), mutex/evento (uma instância só), winsound.
Linux:   ~/.config/autostart, socket local, xdg-open, campainha do Tk.
"""
import os
import socket
import subprocess
import sys
import tkinter as tk

WINDOWS = sys.platform == "win32"
NOME_APP = "Sentinela"


def recurso(nome):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, nome)


# ---------------------------------------------------------------- pastas e arquivos

def pasta_base_dados():
    """Onde fica a pasta de dados. APPDATA vale também no Linux (os testes usam)."""
    if os.environ.get("APPDATA"):
        return os.environ["APPDATA"]
    if WINDOWS:
        return os.path.expanduser("~")
    return os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


def abrir_pasta(caminho):
    if WINDOWS:
        os.startfile(caminho)
    else:
        subprocess.Popen(["xdg-open", caminho], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- janela

_icones = {}


def definir_icone(janela):
    """Ícone da barra de título/tarefas (.ico no Windows, .png no Linux)."""
    try:
        if WINDOWS:
            janela.iconbitmap(recurso("icone.ico"))
        else:
            raiz = janela._root()
            if raiz not in _icones:  # a imagem precisa continuar viva
                _icones[raiz] = tk.PhotoImage(master=raiz, file=recurso("icone.png"))
            janela.iconphoto(False, _icones[raiz])
    except (tk.TclError, OSError):
        pass


def bipe(janela):
    try:
        if WINDOWS:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        else:
            janela.bell()
    except Exception:
        pass


def preparar_processo():
    """Nitidez em telas com zoom e agrupamento correto na barra de tarefas (Windows)."""
    if not WINDOWS:
        return
    import ctypes
    for f in (lambda: ctypes.windll.shcore.SetProcessDpiAwareness(1),
              lambda: ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(NOME_APP)):
        try:
            f()
        except Exception:
            pass


# ---------------------------------------------------------------- iniciar com o sistema

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
CHAVE_INICIO, CHAVE_ANTIGA = "Sentinela", "TarefasRapidas"


def comando_inicio(arquivo_app):
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    if WINDOWS:
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        return f'"{pyw}" "{os.path.abspath(arquivo_app)}"'
    return f'"{sys.executable}" "{os.path.abspath(arquivo_app)}"'


def _autostart_linux():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "autostart", "sentinela.desktop")


def _valor_registro(nome):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return winreg.QueryValueEx(k, nome)[0]
    except OSError:
        return None


def inicio_ativo():
    if WINDOWS:
        return _valor_registro(CHAVE_INICIO) is not None
    return os.path.exists(_autostart_linux())


def definir_inicio(ativo, arquivo_app):
    if not WINDOWS:
        arq = _autostart_linux()
        if ativo:
            os.makedirs(os.path.dirname(arq), exist_ok=True)
            with open(arq, "w", encoding="utf-8") as f:
                f.write("[Desktop Entry]\nType=Application\nName=Sentinela\n"
                        "Comment=Assistente pessoal de tarefas\n"
                        f"Exec={comando_inicio(arquivo_app)}\nX-GNOME-Autostart-enabled=true\n")
        elif os.path.exists(arq):
            os.remove(arq)
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if ativo:
            winreg.SetValueEx(k, CHAVE_INICIO, 0, winreg.REG_SZ, comando_inicio(arquivo_app))
        for nome in ((CHAVE_ANTIGA,) if ativo else (CHAVE_INICIO, CHAVE_ANTIGA)):
            try:
                winreg.DeleteValue(k, nome)
            except OSError:
                pass


def migrar_inicio(arquivo_app):
    """Quem tinha "Iniciar com o Windows" no app antigo (Tarefas Rápidas) passa a abrir o Sentinela."""
    if WINDOWS and getattr(sys, "frozen", False) and _valor_registro(CHAVE_ANTIGA) is not None:
        try:
            definir_inicio(True, arquivo_app)
        except OSError:
            pass


# ---------------------------------------------------------------- uma instância só

def _endereco_socket():
    pasta = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    return os.path.join(pasta, f"sentinela-{os.getuid()}.sock")


def instancia_unica(titulo_janela):
    """True se esta é a única instância. Se já houver uma aberta, pede para ela
    aparecer e retorna False."""
    if WINDOWS:
        import ctypes
        try:
            k = ctypes.windll.kernel32
            k.CreateMutexW(None, False, "Sentinela_Mutex")
            if k.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
                if not avisar_instancia_aberta():
                    u = ctypes.windll.user32
                    h = u.FindWindowW(None, titulo_janela)
                    if h:
                        u.ShowWindow(h, 9)  # SW_RESTORE
                        u.SetForegroundWindow(h)
                return False
        except Exception:
            pass
        return True
    return not avisar_instancia_aberta()


def avisar_instancia_aberta():
    """Pede para a instância já aberta aparecer. Retorna True se conseguiu."""
    if WINDOWS:
        import ctypes
        from ctypes import wintypes
        try:
            k = ctypes.windll.kernel32
            k.OpenEventW.restype = wintypes.HANDLE
            h = k.OpenEventW(0x0002, False, "Sentinela_Mostrar")  # EVENT_MODIFY_STATE
            if not h:
                return False
            ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
            k.SetEvent(wintypes.HANDLE(h))
            k.CloseHandle(wintypes.HANDLE(h))
            return True
        except Exception:
            return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            s.connect(_endereco_socket())
            s.sendall(b"mostrar\n")
        return True
    except OSError:
        return False


def esperar_pedidos(ao_pedido):
    """Bloqueia (rode numa thread): chama ao_pedido() quando outra instância pedir para mostrar."""
    if WINDOWS:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.CreateEventW.restype = wintypes.HANDLE
        h = k.CreateEventW(None, False, False, "Sentinela_Mostrar")  # reset automático
        if not h:
            return
        while True:
            if k.WaitForSingleObject(wintypes.HANDLE(h), 0xFFFFFFFF) == 0:
                ao_pedido()
    end = _endereco_socket()
    try:
        os.unlink(end)  # sobra de uma execução que caiu
    except OSError:
        pass
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        srv.bind(end)
        os.chmod(end, 0o600)
        srv.listen(2)
    except OSError:
        return
    while True:
        try:
            con, _ = srv.accept()
            with con:
                if con.recv(64).strip() == b"mostrar":
                    ao_pedido()
        except OSError:
            return


# ---------------------------------------------------------------- área útil da tela

def area_trabalho():
    """(esquerda, topo, direita, baixo) sem a barra de tarefas; None se não souber."""
    if not WINDOWS:
        return None
    import ctypes
    from ctypes import wintypes
    r = wintypes.RECT()
    try:
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)  # SPI_GETWORKAREA
        return r.left, r.top, r.right, r.bottom
    except Exception:
        return None
