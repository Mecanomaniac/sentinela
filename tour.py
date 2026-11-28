"""Tour guiado: destaca uma área da janela com um contorno colorido e explica num balão."""
import sys
import tkinter as tk

from janelas import botao, estilizar
from tema import BORDA, COL_BG, F, F_META, F_TXT, LINHA, MUDO, TEXTO, fs

CHAVE = "#010203"  # cor que o Windows deixa transparente nas molduras de destaque


class Etapa:
    def __init__(self, titulo, texto, cor, *grupos):
        """grupos: funções que devolvem a lista de widgets de cada área destacada."""
        self.titulo, self.texto, self.cor, self.grupos = titulo, texto, cor, grupos


def _caixa(widgets):
    """Retângulo (na tela) que cobre todos os widgets do grupo."""
    xs0, ys0, xs1, ys1 = [], [], [], []
    for w in widgets:
        w.update_idletasks()
        x, y = w.winfo_rootx(), w.winfo_rooty()
        xs0.append(x), ys0.append(y), xs1.append(x + w.winfo_width()), ys1.append(y + w.winfo_height())
    return min(xs0), min(ys0), max(xs1), max(ys1)


class Moldura:
    """Contorno colorido em volta de uma área, sem cobrir o que está dentro.
    Windows: uma janela vazada (cor transparente) com cantos arredondados.
    Linux: quatro faixas finas, uma por lado (o X11 não tem cor transparente)."""
    M = 7      # folga em volta da área
    LARG = 4   # espessura do contorno

    def __init__(self, raiz, caixa, cor):
        x0, y0, x1, y1 = caixa
        m = self.M
        self.x, self.y = x0 - m, y0 - m
        w, h = x1 - x0 + 2 * m, y1 - y0 + 2 * m
        self.janelas = []
        if sys.platform == "win32":
            j = self._nova(raiz, CHAVE, w, h, self.x, self.y)
            j.attributes("-transparentcolor", CHAVE)
            c = tk.Canvas(j, width=w, height=h, bg=CHAVE, highlightthickness=0)
            c.pack()
            self._retangulo(c, 2, 2, w - 2, h - 2, 14, cor, self.LARG)  # o miolo vazado deixa passar cliques
        else:
            L = self.LARG
            for gx, gy, gw, gh in ((self.x, self.y, w, L), (self.x, self.y + h - L, w, L),
                                   (self.x, self.y, L, h), (self.x + w - L, self.y, L, h)):
                self._nova(raiz, cor, gw, gh, gx, gy)

    def _nova(self, raiz, cor, w, h, x, y):
        j = tk.Toplevel(raiz)
        j.overrideredirect(True)
        j.attributes("-topmost", True)
        j.configure(bg=cor)
        j.geometry(f"{w}x{h}+{x}+{y}")
        self.janelas.append(j)
        return j

    def winfo_rooty(self):
        return self.y

    def winfo_rootx(self):
        return self.x

    def destroy(self):
        for j in self.janelas:
            j.destroy()
        self.janelas = []

    @staticmethod
    def _retangulo(c, x0, y0, x1, y1, r, cor, larg):
        c.create_arc(x0, y0, x0 + 2 * r, y0 + 2 * r, start=90, extent=90, style="arc", outline=cor, width=larg)
        c.create_arc(x1 - 2 * r, y0, x1, y0 + 2 * r, start=0, extent=90, style="arc", outline=cor, width=larg)
        c.create_arc(x0, y1 - 2 * r, x0 + 2 * r, y1, start=180, extent=90, style="arc", outline=cor, width=larg)
        c.create_arc(x1 - 2 * r, y1 - 2 * r, x1, y1, start=270, extent=90, style="arc", outline=cor, width=larg)
        for a, b in (((x0 + r, y0), (x1 - r, y0)), ((x0 + r, y1), (x1 - r, y1)),
                     ((x0, y0 + r), (x0, y1 - r)), ((x1, y0 + r), (x1, y1 - r))):
            c.create_line(*a, *b, fill=cor, width=larg)


class Tour:
    aberto = None

    def __init__(self, raiz, etapas, ao_fechar=None):
        if Tour.aberto:
            Tour.aberto.fechar()
        Tour.aberto = self
        self.raiz, self.etapas, self.ao_fechar = raiz, etapas, ao_fechar
        self.i = 0
        self.molduras = []
        self.balao = None
        self._id_conf = raiz.bind("<Configure>", self._reposicionar, add="+")
        self._pendente = None
        self._geo = raiz.geometry()
        self.mostrar()

    # -- navegação
    def proxima(self):
        if self.i >= len(self.etapas) - 1:
            return self.fechar()
        self.i += 1
        self.mostrar()

    def anterior(self):
        if self.i > 0:
            self.i -= 1
            self.mostrar()

    def fechar(self):
        for m in self.molduras:
            m.destroy()
        self.molduras = []
        if self.balao is not None:
            self.balao.destroy()
            self.balao = None
        try:
            self.raiz.unbind("<Configure>", self._id_conf)
        except tk.TclError:
            pass
        Tour.aberto = None
        if self.ao_fechar:
            self.ao_fechar()

    def _reposicionar(self, e=None):
        # <Configure> chega de todos os widgets da janela; só interessa a própria janela
        # mudando de lugar ou de tamanho
        if e is not None and (e.widget is not self.raiz or self.raiz.geometry() == self._geo):
            return
        self._geo = self.raiz.geometry()
        if self._pendente:
            self.raiz.after_cancel(self._pendente)
        self._pendente = self.raiz.after(150, self.mostrar)

    # -- desenho
    def mostrar(self):
        self._pendente = None
        if Tour.aberto is not self:
            return
        et = self.etapas[self.i]
        for m in self.molduras:
            m.destroy()
        caixas = [_caixa(g()) for g in et.grupos]
        self.molduras = [Moldura(self.raiz, c, et.cor) for c in caixas]
        self._montar_balao(et, caixas[0])

    def _montar_balao(self, et, alvo):
        if self.balao is not None:
            self.balao.destroy()
        b = self.balao = tk.Toplevel(self.raiz)
        b.overrideredirect(True)
        b.attributes("-topmost", True)
        b.configure(bg=COL_BG)
        f = tk.Frame(b, bg=COL_BG)
        f.pack(padx=20, pady=16)
        n = len(self.etapas)
        tk.Label(f, text=f"TOUR · ETAPA {self.i + 1} DE {n}", font=(F, 8, "bold"), fg=et.cor,
                 bg=COL_BG).pack(anchor="w")
        tk.Label(f, text=et.titulo, font=fs(13), fg=TEXTO, bg=COL_BG,
                 anchor="w").pack(anchor="w", pady=(4, 6))
        tk.Label(f, text=et.texto, font=F_TXT, fg=TEXTO, bg=COL_BG, justify="left",
                 wraplength=380).pack(anchor="w")
        tk.Frame(f, bg=BORDA, height=1).pack(fill="x", pady=(14, 10))

        rod = tk.Frame(f, bg=COL_BG)
        rod.pack(fill="x")
        pontos = tk.Frame(rod, bg=COL_BG)
        pontos.pack(side="left")
        for k in range(n):
            tk.Label(pontos, text="●", font=(F, 8), bg=COL_BG,
                     fg=et.cor if k == self.i else LINHA).pack(side="left", padx=1)
        ultimo = self.i == n - 1
        botao(rod, "Concluir ✔" if ultimo else "Próximo →", self.proxima, "primario",
              et.cor).pack(side="right")
        if self.i > 0:
            botao(rod, "← Voltar", self.anterior).pack(side="right", padx=(0, 6))
        if not ultimo:
            botao(rod, "Pular tour", self.fechar, "fantasma", pequeno=True).pack(side="right", padx=(0, 8))
        tk.Label(f, text="Setas ← → para navegar · Esc fecha", font=F_META, fg=MUDO,
                 bg=COL_BG).pack(anchor="w", pady=(8, 0))

        b.bind("<Escape>", lambda e: self.fechar())
        b.bind("<Right>", lambda e: self.proxima())
        b.bind("<Return>", lambda e: self.proxima())
        b.bind("<Left>", lambda e: self.anterior())
        b.update_idletasks()
        self._posicionar(b, alvo)
        estilizar(b, et.cor)
        self._posicionar(b, alvo)  # de novo: o Windows pode ter recolocado a janela ao criá-la
        b.update_idletasks()
        b.lift()
        b.focus_force()

    def _posicionar(self, b, alvo):
        """Abaixo da área; sem espaço, acima; senão, ao lado. Sempre dentro da tela."""
        bw, bh = b.winfo_reqwidth(), b.winfo_reqheight()
        sw, sh = b.winfo_screenwidth(), b.winfo_screenheight()
        x0, y0, x1, y1 = alvo
        gap = Moldura.M + 12
        x = min(max(8, x0), sw - bw - 8)
        if y1 + gap + bh < sh - 50:
            y = y1 + gap
        elif y0 - gap - bh > 8:
            y = y0 - gap - bh
        else:  # área alta (colunas): ao lado, à direita ou à esquerda
            y = min(max(8, y0 + 40), sh - bh - 50)
            x = x1 + gap if x1 + gap + bw < sw - 8 else max(8, x0 - gap - bw)
            if x0 - gap - bw < 8 and x1 + gap + bw >= sw - 8:  # não cabe dos lados: por cima, no meio
                x = (x0 + x1 - bw) // 2
        b.geometry(f"+{int(x)}+{int(y)}")
