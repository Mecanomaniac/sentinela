"""Indicador flutuante do uso do Claude (estilo widget do tempo, acima da barra de tarefas).

Bateria pequena = quanto resta da cota da semana.
Medidor maior   = quanto já foi usado hoje em relação à meta diária (padrão 15%).
"""
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox

import uso_claude as U
from janelas import botao, estilizar
from plataforma import area_trabalho  # noqa: F401 (usado abaixo)
from tema import AMARELO, BG, CARD, CLAUDE, COL_BG, COR, ENTRADA, F, F_META, LINHA, MUDO, TEXTO, VERMELHO, fs

VERDE = COR["rotinas"]
AZUL = COR["planos"]


def fmt_tok(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".replace(".", ",") + " mi"
    if n >= 1000:
        return f"{round(n / 1000)} mil"
    return str(n)


def fmt_pct(v):
    return f"{v:.0f}%" if v >= 10 or v == 0 else f"{v:.1f}%".replace(".", ",")


def cor_bateria(restante):
    return VERDE if restante > 50 else (AMARELO if restante > 20 else VERMELHO)


def estado_dia(usado, meta):
    """(cor, frase) do medidor do dia."""
    if meta <= 0:
        return AZUL, ""
    r = usado / meta
    if r < 0.5:
        return AZUL, f"faltam {fmt_pct(meta - usado)} para a meta"
    if r < 1:
        return AMARELO, f"quase lá: faltam {fmt_pct(meta - usado)}"
    if r <= 1.3:
        return VERDE, "meta do dia batida ✔"
    return VERMELHO, f"{fmt_pct(usado - meta)} acima da meta"


def desenhar_bateria(cv, pct, cor):
    cv.delete("all")
    cv.create_rectangle(1, 1, 29, 15, outline=TEXTO, width=1.5)
    cv.create_rectangle(30, 5, 33, 11, fill=TEXTO, outline="")
    if pct > 0:
        cv.create_rectangle(3, 3, 3 + 24 * min(pct, 100) / 100, 13, fill=cor, outline="")


def desenhar_barra(cv, frac, cor, largura, altura, marca=None):
    cv.delete("all")
    cv.create_rectangle(0, 0, largura, altura, fill=LINHA, outline="")
    if frac > 0:
        cv.create_rectangle(0, 0, largura * min(frac, 1), altura, fill=cor, outline="")
    if marca is not None:
        x = largura * marca
        cv.create_line(x, -2, x, altura + 2, fill=TEXTO, width=2)


class MonitorUso:
    """Lê os registros em segundo plano e mantém a pílula atualizada."""

    def __init__(self, app):
        self.app = app
        self.leitor = U.LeitorUso()
        self.pronto = False
        self.pilula = None
        self.detalhe = None
        threading.Thread(target=self._laco, daemon=True).start()
        app.root.after(800, self._tick)

    def cfg(self):
        c = self.app.dados["config"].setdefault("claude", {})
        c.setdefault("meta_dia", 15)
        return c

    def visivel(self):
        return self.app.dados["config"].get("pilula", True)

    def definir_visivel(self, v):
        self.app.dados["config"]["pilula"] = v
        self.app.salvar()
        if not v and self.pilula:
            self.pilula.destroy()
            self.pilula = None
        self._tick(reagendar=False)

    def _laco(self):
        while True:
            try:
                self.leitor.atualizar()
            except Exception:
                pass
            self.pronto = True
            time.sleep(60)

    def situacao(self):
        return U.calcular(self.leitor, self.cfg()) if self.pronto else None

    def _tick(self, reagendar=True):
        try:
            if self.visivel():
                if not self.pilula or not self.pilula.winfo_exists():
                    self.pilula = Pilula(self)
                self.pilula.render(self.situacao())
        finally:
            if reagendar:
                self.app.root.after(20000 if self.pronto else 1000, self._tick)

    def atualizar_ja(self):
        if self.pilula and self.pilula.winfo_exists():
            self.pilula.render(self.situacao())

    def abrir_detalhe(self):
        if self.detalhe and self.detalhe.winfo_exists():
            self.detalhe.destroy()
            self.detalhe = None
            return
        self.detalhe = Detalhe(self)

    def abrir_calibrar(self):
        if self.detalhe and self.detalhe.winfo_exists():
            self.detalhe.destroy()
        Calibrar(self)


class Pilula(tk.Toplevel):
    def __init__(self, mon):
        super().__init__(mon.app.root)
        self.mon = mon
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=LINHA)
        self.corpo = tk.Frame(self, bg=BG, cursor="hand2")
        self.corpo.pack(padx=1, pady=1)
        if estilizar(self, LINHA, cantos=2):  # moldura do Windows: dispensa o contorno de 1 px
            self.corpo.pack_configure(padx=0, pady=0)
        self._arrasto = None
        self._posicionado = False

    def _posicionar(self):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        pos = self.mon.app.dados["config"].get("pilula_pos")
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        if pos:
            x, y = min(max(0, pos[0]), sw - w), min(max(0, pos[1]), sh - h)
        else:
            area = area_trabalho() or (0, 0, sw, sh - 48)
            x, y = area[0] + 12, area[3] - h - 10
        self.geometry(f"+{x}+{y}")
        self._posicionado = True

    def _ligar(self, w):
        w.bind("<ButtonPress-1>", self._apertou)
        w.bind("<B1-Motion>", self._moveu)
        w.bind("<ButtonRelease-1>", self._soltou)
        w.bind("<Button-3>", self._menu)
        for c in w.winfo_children():
            self._ligar(c)

    def _apertou(self, e):
        self._arrasto = (e.x_root, e.y_root, self.winfo_x(), self.winfo_y(), False)

    def _moveu(self, e):
        if not self._arrasto:
            return
        x0, y0, wx, wy, _ = self._arrasto
        dx, dy = e.x_root - x0, e.y_root - y0
        if abs(dx) + abs(dy) > 4:
            self._arrasto = (x0, y0, wx, wy, True)
            self.geometry(f"+{wx + dx}+{wy + dy}")

    def _soltou(self, _e):
        if not self._arrasto:
            return
        arrastou = self._arrasto[4]
        self._arrasto = None
        if arrastou:
            self.mon.app.dados["config"]["pilula_pos"] = [self.winfo_x(), self.winfo_y()]
            self.mon.app.salvar()
        elif self.mon.cfg().get("limite_tokens"):
            self.mon.abrir_detalhe()
        else:
            self.mon.abrir_calibrar()

    def _menu(self, e):
        m = tk.Menu(self, tearoff=0, bg=CARD, fg=TEXTO, activebackground=LINHA,
                    activeforeground=TEXTO, font=(F, 10))
        m.add_command(label="Detalhes", command=self.mon.abrir_detalhe)
        m.add_command(label="Calibrar / meta diária…", command=self.mon.abrir_calibrar)
        m.add_command(label="Voltar para o canto", command=self._resetar_pos)
        m.add_separator()
        m.add_command(label="Esconder indicador", command=lambda: self.mon.definir_visivel(False))
        m.tk_popup(e.x_root, e.y_root)

    def _resetar_pos(self):
        self.mon.app.dados["config"].pop("pilula_pos", None)
        self.mon.app.salvar()
        self._posicionar()

    def render(self, s):
        for w in self.corpo.winfo_children():
            w.destroy()
        f = tk.Frame(self.corpo, bg=BG)
        f.pack(padx=10, pady=6)
        tk.Label(f, text="✳", font=(F, 13, "bold"), fg=CLAUDE, bg=BG).pack(side="left", padx=(0, 8))
        if s is None:
            tk.Label(f, text="Claude · lendo uso…", font=(F, 10), fg=MUDO, bg=BG).pack(side="left")
        elif not s["calibrado"]:
            tk.Label(f, text=f"Claude · hoje {fmt_tok(s['tokens_dia'])} tokens", font=(F, 10),
                     fg=TEXTO, bg=BG).pack(side="left")
            tk.Label(f, text="  calibrar ›", font=(F, 9, "bold"), fg=AZUL, bg=BG).pack(side="left")
        else:
            rest = s["semana_restante"]
            cb = tk.Canvas(f, width=34, height=16, bg=BG, highlightthickness=0)
            cb.pack(side="left")
            desenhar_bateria(cb, rest, cor_bateria(rest))
            tk.Label(f, text=fmt_pct(rest), font=(F, 10, "bold"), fg=TEXTO, bg=BG
                     ).pack(side="left", padx=(5, 0))
            tk.Frame(f, bg=LINHA, width=1, height=22).pack(side="left", padx=10)
            meta, usado = s["meta_dia"], s["dia_usado"]
            cor, _ = estado_dia(usado, meta)
            tk.Label(f, text="HOJE", font=(F, 8, "bold"), fg=MUDO, bg=BG).pack(side="left", padx=(0, 6))
            cv = tk.Canvas(f, width=150, height=10, bg=BG, highlightthickness=0)
            cv.pack(side="left")
            desenhar_barra(cv, usado / meta if meta else 0, cor, 150, 10)
            tk.Label(f, text=f"{fmt_pct(usado)}", font=(F, 12, "bold"), fg=cor, bg=BG
                     ).pack(side="left", padx=(8, 0))
            tk.Label(f, text=f"/ {meta}%", font=(F, 9), fg=MUDO, bg=BG).pack(side="left", padx=(3, 0))
        self._ligar(self.corpo)
        self.attributes("-topmost", True)
        if not self._posicionado:
            self._posicionar()


class Detalhe(tk.Toplevel):
    """Cartão que abre ao clicar na pílula."""

    def __init__(self, mon):
        super().__init__(mon.app.root)
        self.mon = mon
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=LINHA)
        s = mon.situacao()
        c = tk.Frame(self, bg=COL_BG)
        c.pack(padx=1, pady=1)
        if estilizar(self, CLAUDE):
            c.pack_configure(padx=0, pady=0)
        f = tk.Frame(c, bg=COL_BG)
        f.pack(padx=18, pady=14)
        topo = tk.Frame(f, bg=COL_BG)
        topo.pack(fill="x")
        tk.Label(topo, text="✳  CLAUDE · USO", font=(F, 9, "bold"), fg=CLAUDE, bg=COL_BG).pack(side="left")
        x = tk.Label(topo, text="×", font=(F, 12), fg=MUDO, bg=COL_BG, cursor="hand2")
        x.pack(side="right")
        x.bind("<Button-1>", lambda e: self.destroy())

        if not s or not s["calibrado"]:
            tk.Label(f, text="Ainda não calibrado.", font=(F, 10), fg=TEXTO, bg=COL_BG).pack(anchor="w")
        else:
            agora = datetime.now()
            pr = s["proximo_reset"]
            falta = pr - agora
            d, h = falta.days, falta.seconds // 3600
            self._bloco(f, "SEMANA", f"{fmt_pct(s['semana_usado'])} usado · {fmt_pct(s['semana_restante'])} restante",
                        s["semana_usado"] / 100, cor_bateria(s["semana_restante"]),
                        f"renova {U.DIAS[pr.weekday()]} {pr.strftime('%H:%M')} "
                        f"(em {d} d {h} h)" if d else f"renova hoje {pr.strftime('%H:%M')} (em {h} h)")
            meta, usado = s["meta_dia"], s["dia_usado"]
            cor, frase = estado_dia(usado, meta)
            self._bloco(f, "HOJE", f"{fmt_pct(usado)} de {meta}% (meta)", usado / meta if meta else 0,
                        cor, frase, marca=None)
            tk.Frame(f, bg=LINHA, height=1).pack(fill="x", pady=(12, 8))
            ritmo = s["ritmo_ideal"]
            dica = (f"Para não sobrar nada até renovar: ~{fmt_pct(ritmo)} por dia"
                    if s["semana_restante"] > 0 else "Cota da semana esgotada (estimativa).")
            tk.Label(f, text=dica, font=(F, 10), fg=TEXTO, bg=COL_BG).pack(anchor="w")
            tk.Label(f, text=f"Tokens: hoje {fmt_tok(s['tokens_dia'])} · semana {fmt_tok(s['tokens_semana'])}",
                     font=F_META, fg=MUDO, bg=COL_BG).pack(anchor="w", pady=(4, 0))
        tk.Label(f, text="Estimativa pelos registros do Claude Code neste PC.\n"
                         "Não conta o uso no site/app do Claude — recalibre se divergir.",
                 font=(F, 8), fg=MUDO, bg=COL_BG, justify="left").pack(anchor="w", pady=(8, 0))
        b = tk.Frame(f, bg=COL_BG)
        b.pack(fill="x", pady=(10, 0))
        botao(b, "Calibrar / meta diária…", mon.abrir_calibrar, pequeno=True).pack(side="left")

        self.update_idletasks()
        p = mon.pilula
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        if p and p.winfo_exists():
            x, y = p.winfo_x(), p.winfo_y() - h - 8
            if y < 0:
                y = p.winfo_y() + p.winfo_height() + 8
        else:
            x, y = 20, 20
        x = min(max(0, x), self.winfo_screenwidth() - w)
        self.geometry(f"+{x}+{y}")
        self.focus_force()
        self.bind("<FocusOut>", lambda e: self.after(150, self._talvez_fechar))
        self.bind("<Escape>", lambda e: self.destroy())

    def _talvez_fechar(self):
        try:
            foco = self.focus_get()
        except (KeyError, tk.TclError):
            foco = None
        if not self.winfo_exists():
            return
        if foco is None or not str(foco).startswith(str(self)):
            self.destroy()

    def _bloco(self, pai, rotulo, valor, frac, cor, sub, marca=None):
        tk.Label(pai, text=rotulo, font=(F, 8, "bold"), fg=MUDO, bg=COL_BG).pack(anchor="w", pady=(10, 0))
        tk.Label(pai, text=valor, font=fs(13), fg=TEXTO, bg=COL_BG).pack(anchor="w")
        cv = tk.Canvas(pai, width=300, height=8, bg=COL_BG, highlightthickness=0)
        cv.pack(anchor="w", pady=(4, 2))
        desenhar_barra(cv, frac, cor, 300, 8, marca)
        if sub:
            tk.Label(pai, text=sub, font=F_META, fg=cor if "meta" in sub else MUDO,
                     bg=COL_BG).pack(anchor="w")


class Calibrar(tk.Toplevel):
    def __init__(self, mon):
        super().__init__(mon.app.root)
        self.mon = mon
        cfg = mon.cfg()
        self.title("Indicador do Claude")
        self.configure(bg=COL_BG)
        self.resizable(False, False)
        self.attributes("-topmost", True)
        f = tk.Frame(self, bg=COL_BG)
        f.pack(padx=20, pady=16)
        tk.Label(f, text="✳  Calibrar o indicador", font=fs(13), fg=TEXTO,
                 bg=COL_BG).pack(anchor="w")
        tk.Label(f, text="1. No Claude Code, digite  /usage\n"
                         "2. Na parte da semana (todos os modelos), veja a % usada e quando renova.\n"
                         "3. Preencha abaixo. Faça de novo quando quiser acertar a estimativa.",
                 font=(F, 9), fg=MUDO, bg=COL_BG, justify="left").pack(anchor="w", pady=(6, 10))

        g = tk.Frame(f, bg=COL_BG)
        g.pack(anchor="w")

        def rot(t, r):
            tk.Label(g, text=t, font=(F, 10), fg=TEXTO, bg=COL_BG).grid(row=r, column=0, sticky="w", pady=4)

        def ent(r, val, w=6):
            e = tk.Entry(g, width=w, font=(F, 11), bg=ENTRADA, fg=TEXTO, insertbackground=TEXTO,
                         relief="flat", highlightthickness=1, highlightbackground=LINHA,
                         highlightcolor=AZUL)
            e.insert(0, val)
            e.grid(row=r, column=1, sticky="w", padx=(10, 0), ipady=3)
            return e

        rot("% usada da semana agora", 0)
        self.e_pct = ent(0, "")
        rot("Renova no dia", 1)
        self.v_dia = tk.StringVar(value=U.DIAS[cfg.get("reset_dia", 0)])
        om = tk.OptionMenu(g, self.v_dia, *U.DIAS)
        om.configure(font=(F, 10), bg=ENTRADA, fg=TEXTO, activebackground=CARD, activeforeground=TEXTO,
                     relief="flat", highlightthickness=0, width=5)
        om["menu"].configure(bg=CARD, fg=TEXTO, font=(F, 10))
        om.grid(row=1, column=1, sticky="w", padx=(10, 0))
        rot("às (hora, 0–23)", 2)
        self.e_hora = ent(2, str(cfg.get("reset_hora", 0)))
        rot("Meta de uso por dia (%)", 3)
        self.e_meta = ent(3, str(cfg.get("meta_dia", 15)))
        if cfg.get("limite_tokens"):
            tk.Label(f, text="Já calibrado — deixe a % vazia para só mudar a meta ou a renovação.",
                     font=(F, 8), fg=MUDO, bg=COL_BG).pack(anchor="w", pady=(6, 0))

        b = tk.Frame(f, bg=COL_BG)
        b.pack(fill="x", pady=(14, 0))
        botao(b, "Salvar", self.ok, "primario", VERDE).pack(side="right")
        botao(b, "Cancelar", self.destroy, "fantasma").pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self.ok())
        estilizar(self, CLAUDE)
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        self.geometry(f"+{(self.winfo_screenwidth() - self.winfo_reqwidth()) // 2}+"
                      f"{(self.winfo_screenheight() - self.winfo_reqheight()) // 3}")
        self.e_pct.focus_force()

    def erro(self, m):
        messagebox.showwarning("Indicador do Claude", m, parent=self)

    def ok(self):
        cfg = self.mon.cfg()
        try:
            hora = int(self.e_hora.get())
            meta = float(self.e_meta.get().replace(",", "."))
            assert 0 <= hora <= 23 and 0 < meta <= 100
        except (ValueError, AssertionError):
            return self.erro("Hora deve ser de 0 a 23 e a meta de 1 a 100.")
        dia = U.DIAS.index(self.v_dia.get())
        pct_txt = self.e_pct.get().strip().replace("%", "").replace(",", ".")
        novo = dict(cfg, reset_dia=dia, reset_hora=hora, meta_dia=int(meta) if meta.is_integer() else meta)
        if pct_txt:
            try:
                pct = float(pct_txt)
                assert 0 < pct <= 100
            except (ValueError, AssertionError):
                return self.erro("A % da semana deve ser um número de 1 a 100.")
            reset = U.ultimo_reset(datetime.now(), dia, hora)
            tok = self.mon.leitor.tokens_entre(reset.timestamp())
            lim = U.calibrar(tok, pct)
            if not lim:
                return self.erro("Não encontrei uso do Claude Code desde a última renovação "
                                 "neste PC. Use um pouco e tente de novo.")
            novo.update(limite_tokens=lim, calibrado_em=datetime.now().isoformat(timespec="minutes"),
                        calibrado_pct=pct)
        elif not cfg.get("limite_tokens"):
            return self.erro("Informe a % usada da semana (aparece no /usage).")
        self.mon.app.dados["config"]["claude"] = novo
        self.mon.app.salvar()
        self.destroy()
        self.mon.atualizar_ja()
