"""Acabamento das janelas: barra de título escura, borda colorida e cantos arredondados
(Windows 11, via DWM), barra de rolagem escura e botões com destaque ao passar o mouse."""
import ctypes
import sys
import tkinter as tk

from tema import BG, CARD, CARD_HOVER, LINHA, MUDO, TEXTO, F_META, F_TXT, fs

_DARK = 20          # DWMWA_USE_IMMERSIVE_DARK_MODE
_CANTOS = 33        # DWMWA_WINDOW_CORNER_PREFERENCE (2 = arredondado, 3 = arredondado pequeno)
_BORDA = 34         # DWMWA_BORDER_COLOR
_TITULO = 35        # DWMWA_CAPTION_COLOR
_TEXTO_TIT = 36     # DWMWA_TEXT_COLOR


def mistura(a, b, t):
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def _colorref(cor):
    r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
    return r | (g << 8) | (b << 16)


def _dwm(h, attr, valor):
    v = ctypes.c_int(valor)
    return ctypes.windll.dwmapi.DwmSetWindowAttribute(h, attr, ctypes.byref(v), ctypes.sizeof(v)) == 0


def estilizar(janela, borda=LINHA, titulo=BG, cantos=2):
    """Pinta a moldura do Windows com as cores do app. Sem suporte (Windows 10),
    desenha a borda por dentro da janela. Retorna True se o Windows aceitou a borda."""
    ok = False
    try:
        if sys.platform != "win32":
            raise OSError("moldura do Windows indisponível")
        janela.update_idletasks()
        h = ctypes.windll.user32.GetAncestor(janela.winfo_id(), 2)  # GA_ROOT
        _dwm(h, _DARK, 1)
        _dwm(h, _CANTOS, cantos)
        _dwm(h, _TITULO, _colorref(titulo))
        _dwm(h, _TEXTO_TIT, _colorref(TEXTO))
        ok = _dwm(h, _BORDA, _colorref(borda))
    except Exception:
        pass
    if not ok and borda:
        try:
            janela.configure(highlightthickness=1, highlightbackground=borda, highlightcolor=borda)
        except tk.TclError:
            pass
    return ok


# ---------------------------------------------------------------- botões

def botao(pai, texto, comando, tipo="neutro", cor=None, pequeno=False):
    """Botão plano feito de Label (o tk.Button do Windows não muda de cor no hover).
    tipo: primario (cheio, na cor), neutro (cartão), fantasma (só texto), perigo."""
    fundo_pai = pai.cget("bg")
    cor = cor or "#3fc8a0"
    fonte = fs(9 if pequeno else 10) if tipo == "primario" else (F_META if pequeno else F_TXT)
    b = tk.Label(pai, text=texto, font=fonte, cursor="hand2",
                 padx=8 if pequeno else 12, pady=2 if pequeno else 5)
    if tipo == "primario":
        base, quente = (cor, "#111"), (mistura(cor, "#ffffff", 0.18), "#111")
    elif tipo == "fantasma":
        base, quente = (fundo_pai, MUDO), (fundo_pai, TEXTO)
    elif tipo == "perigo":
        base, quente = (fundo_pai, mistura("#ff5f57", fundo_pai, 0.2)), (mistura("#ff5f57", fundo_pai, 0.85), "#ff5f57")
    else:
        base, quente = (CARD, TEXTO), (CARD_HOVER, TEXTO)
    b._base, b._quente = base, quente
    b.configure(bg=base[0], fg=base[1])
    b.bind("<Enter>", lambda e: b.configure(bg=b._quente[0], fg=b._quente[1]))
    b.bind("<Leave>", lambda e: b.configure(bg=b._base[0], fg=b._base[1]))
    b.bind("<Button-1>", lambda e: comando())
    return b


def recolorir(b, fundo, texto, fonte=None):
    """Troca as cores de um botão() mantendo o hover coerente."""
    b._base = (fundo, texto)
    b._quente = (mistura(fundo, "#ffffff", 0.12), texto)
    b.configure(bg=fundo, fg=texto, **({"font": fonte} if fonte else {}))


# ---------------------------------------------------------------- rolagem

class BarraRolagem(tk.Canvas):
    """Barra de rolagem fina e escura; some quando tudo cabe na tela."""

    def __init__(self, pai, comando, fundo, largura=8):
        super().__init__(pai, width=largura, bg=fundo, highlightthickness=0, borderwidth=0)
        self.comando = comando
        self.a, self.b = 0.0, 1.0
        self._quente = False
        self._arrasto = None
        self.bind("<Configure>", self.desenhar)
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<Button-1>", self._clique)
        self.bind("<B1-Motion>", self._arrastar)
        self.bind("<ButtonRelease-1>", lambda e: setattr(self, "_arrasto", None))

    def set(self, a, b):
        self.a, self.b = float(a), float(b)
        self.desenhar()

    def _hover(self, sim):
        self._quente = sim
        self.desenhar()

    def _limites(self):
        h = max(1, self.winfo_height())
        y0 = self.a * h
        y1 = max(y0 + 28, self.b * h)
        if y1 > h:
            y0, y1 = h - (y1 - y0), h
        return y0, y1, h

    def desenhar(self, _e=None):
        self.delete("all")
        w = self.winfo_width()
        if self.b - self.a >= 0.999 or w < 4 or self.winfo_height() < 30:
            return
        y0, y1, _ = self._limites()
        r = w / 2
        self.create_line(r, y0 + r, r, y1 - r, width=w - 2, capstyle="round",
                         fill=MUDO if (self._quente or self._arrasto) else LINHA)

    def _clique(self, e):
        y0, y1, h = self._limites()
        if not y0 <= e.y <= y1:  # fora do polegar: pula para lá
            self.comando("moveto", e.y / h - (self.b - self.a) / 2)
        self._arrasto = (e.y, self.a)

    def _arrastar(self, e):
        if self._arrasto:
            y, a = self._arrasto
            self.comando("moveto", a + (e.y - y) / max(1, self.winfo_height()))
