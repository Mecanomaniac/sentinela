"""Sentinela — assistente pessoal de tarefas para Windows e Linux."""
import json
import os
import re
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import filedialog, messagebox

import core
import integracao
import plataforma
from plataforma import bipe, definir_icone, recurso
from versao import __version__

NOME = "Sentinela"
SUBTITULO = "assistente pessoal de tarefas"
TITULO = f"{NOME} — {SUBTITULO}"

from tema import (AMARELO, BG, BORDA, CARD, CARD_HOVER, COL_BG, COR, ENTRADA, F, F_CHECK,  # noqa: E402
                  F_META, F_MONO, F_RISCO, F_SUB, F_TIT, F_TXT, LINHA, MUDO, TEXTO, VERMELHO, fs)
from janelas import BarraRolagem, botao, estilizar, mistura, recolorir  # noqa: E402
import pilula  # noqa: E402
from tour import Etapa, Tour  # noqa: E402


def pintar(w, cor, pular=()):
    """Troca o fundo de um widget e de todos os filhos."""
    if w in pular:
        return
    try:
        w.configure(bg=cor)
    except tk.TclError:
        pass
    for c in w.winfo_children():
        pintar(c, cor, pular)


def ligar(w, evento, func):
    w.bind(evento, func, add="+")
    for c in w.winfo_children():
        ligar(c, evento, func)


# ---------------------------------------------------------------- iniciar com o sistema

def inicio_ativo():
    return plataforma.inicio_ativo()


def definir_inicio(ativo):
    plataforma.definir_inicio(ativo, __file__)


# ---------------------------------------------------------------- coluna

class Coluna:
    def __init__(self, app, pai, chave, titulo, sub, dica):
        self.app, self.chave = app, chave
        cor = COR[chave]
        self.frame = tk.Frame(pai, bg=COL_BG, highlightthickness=1, highlightbackground=BORDA)
        tk.Frame(self.frame, bg=cor, height=3).pack(fill="x")

        topo = tk.Frame(self.frame, bg=COL_BG)
        topo.pack(fill="x", padx=14, pady=(12, 0))
        # ☐ ✎ registrar: liga a caixinha que classifica cada clique desta coluna
        # (empacotado primeiro para nunca ser cortado pela contagem)
        self.chk_reg = tk.Label(topo, text="", font=(F, 10), bg=COL_BG, cursor="hand2")
        self.chk_reg.pack(side="right", pady=(4, 0))
        self.chk_reg.bind("<Button-1>", lambda e: app.alternar_registro(chave))
        self.pintar_registro(app.registro_ligado(chave))
        tk.Label(topo, text=titulo, font=F_TIT, fg=TEXTO, bg=COL_BG).pack(side="left")
        self.contagem = tk.Label(topo, text="", font=F_SUB, fg=cor, bg=COL_BG)
        self.contagem.pack(side="left", padx=(8, 0), pady=(4, 0))
        linha_sub = tk.Frame(self.frame, bg=COL_BG)
        linha_sub.pack(fill="x", padx=14)
        tk.Label(linha_sub, text=sub, font=F_SUB, fg=MUDO, bg=COL_BG, anchor="w").pack(side="left")
        self.limpar = tk.Label(linha_sub, text="limpar ✓", font=F_META, fg=MUDO,
                               bg=COL_BG, cursor="hand2")
        self.limpar.bind("<Button-1>", lambda e: app.limpar_concluidas(chave))

        # entrada rápida
        caixa = self.caixa = tk.Frame(self.frame, bg=ENTRADA, highlightthickness=1,
                         highlightbackground=LINHA, highlightcolor=cor)
        caixa.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(caixa, text="+", font=(F, 13), fg=cor, bg=ENTRADA).pack(side="left", padx=(8, 0))
        self.entrada = tk.Entry(caixa, font=(F, 11), bg=ENTRADA, fg=TEXTO, relief="flat",
                                insertbackground=TEXTO, borderwidth=0, highlightthickness=0)
        self.entrada.pack(side="left", fill="x", expand=True, padx=(6, 8), ipady=7)
        self.dica = dica
        self._placeholder = False
        self._mostrar_dica()
        self.entrada.bind("<FocusIn>", self._focar)
        self.entrada.bind("<FocusOut>", lambda e: self._mostrar_dica())
        self.entrada.bind("<Return>", self._enviar)
        self.entrada.bind("<Escape>", lambda e: (self.entrada.delete(0, "end"), app.root.focus_set()))

        # lista rolável
        corpo = tk.Frame(self.frame, bg=COL_BG)
        corpo.pack(fill="both", expand=True, padx=(8, 2), pady=(6, 8))
        self.canvas = tk.Canvas(corpo, bg=COL_BG, highlightthickness=0, borderwidth=0)
        self.barra = BarraRolagem(corpo, self.canvas.yview, COL_BG)
        self.canvas.configure(yscrollcommand=self.barra.set)
        self.barra.pack(side="right", fill="y", padx=(2, 0))  # antes do canvas, para não ser espremida
        self.canvas.pack(side="left", fill="both", expand=True)
        self.lista = tk.Frame(self.canvas, bg=COL_BG)
        self._janela = self.canvas.create_window((0, 0), window=self.lista, anchor="nw")
        self.lista.bind("<Configure>", lambda e: self._ajustar_rolagem())
        self.canvas.bind("<Configure>", self._redimensionar)
        self.largura = 300

    # -- placeholder
    def _mostrar_dica(self):
        if not self.entrada.get():
            self._placeholder = True
            self.entrada.configure(fg=MUDO)
            self.entrada.insert(0, self.dica)

    def _focar(self, _e=None):
        if self._placeholder:
            self.entrada.delete(0, "end")
            self.entrada.configure(fg=TEXTO)
            self._placeholder = False

    def focar(self):
        self.entrada.focus_set()
        self._focar()

    def _enviar(self, _e=None):
        if self._placeholder:
            return
        txt = self.entrada.get().strip()
        if txt and self.app.adicionar(self.chave, txt):
            self.entrada.delete(0, "end")

    # -- rolagem
    def _ajustar_rolagem(self):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _redimensionar(self, e):
        self.canvas.itemconfigure(self._janela, width=e.width)
        if abs(e.width - self.largura) > 8:
            self.largura = e.width
            self.app.agendar_render()

    def rolar(self, delta):
        if self.lista.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-delta / 120) * 3, "units")

    # -- conteúdo
    def limpar_lista(self):
        """Começa uma lista nova fora da tela; a antiga continua visível até trocar()."""
        self._velha = self.lista
        self.lista = tk.Frame(self.canvas, bg=COL_BG)

    def trocar(self):
        """Mostra a lista nova já pronta e só então apaga a antiga (evita piscar)."""
        velha = getattr(self, "_velha", None)
        if velha is None:
            return
        self._velha = None
        self.canvas.itemconfigure(self._janela, window=self.lista)
        self.lista.bind("<Configure>", lambda e: self._ajustar_rolagem())
        velha.destroy()

    def vazio(self, texto):
        tk.Label(self.lista, text=texto, font=F_META, fg=MUDO, bg=COL_BG,
                 justify="center", wraplength=max(120, self.largura - 40)).pack(pady=24)

    def secao(self, texto):
        tk.Label(self.lista, text=texto.upper(), font=(F, 8, "bold"), fg=MUDO, bg=COL_BG,
                 anchor="w").pack(fill="x", padx=6, pady=(10, 2))

    def cartao(self, titulo, meta="", meta_cor=MUDO, feito=False, marcador=None,
               ao_marcar=None, ao_editar=None, ao_menu=None, progresso=None,
               ao_progresso=None, apagado=False, andamento=False):
        cor = COR[self.chave]
        c = tk.Frame(self.lista, bg=CARD, highlightthickness=1, highlightbackground=BORDA)
        c.pack(fill="x", padx=4, pady=3)
        if marcador:  # faixa lateral (urgente etc.)
            tk.Frame(c, bg=marcador, width=3).pack(side="left", fill="y")
        chk = tk.Label(c, text="✔" if feito else ("▶" if andamento else "○"), font=F_CHECK,
                       fg=cor if (feito or andamento) else MUDO, bg=CARD, cursor="hand2", width=2)
        chk.pack(side="left", anchor="n", padx=(6, 0), pady=(6, 0))
        meio = tk.Frame(c, bg=CARD)
        meio.pack(side="left", fill="x", expand=True, padx=(2, 10), pady=7)
        wrap = max(100, self.largura - 70)
        tk.Label(meio, text=titulo, font=F_RISCO if feito else F_TXT,
                 fg=MUDO if (feito or apagado) else TEXTO, bg=CARD, anchor="w",
                 justify="left", wraplength=wrap).pack(fill="x")
        if meta:
            tk.Label(meio, text=meta, font=F_META, fg=meta_cor, bg=CARD, anchor="w",
                     justify="left", wraplength=wrap).pack(fill="x")
        pular = ()
        if progresso is not None:
            barra = tk.Canvas(meio, height=6, bg=LINHA, highlightthickness=0, cursor="hand2")
            barra.pack(fill="x", pady=(5, 1))

            def desenhar(_e=None, b=barra, p=progresso):
                b.delete("all")
                w = b.winfo_width()
                if p > 0:
                    b.create_rectangle(0, 0, w * p / 100, 6, fill=cor, width=0)
            barra.bind("<Configure>", desenhar)
            if ao_progresso:
                barra.bind("<Button-1>", lambda e, b=barra: ao_progresso(
                    max(0, min(100, round(e.x / max(1, b.winfo_width()) * 20) * 5))))
            pular = (barra,)

        if marcador:
            pular += (c.winfo_children()[0],)
        self.realce(c, pular)
        if ao_editar:
            ligar(c, "<Double-Button-1>", lambda e: ao_editar())
        if ao_menu:
            ligar(c, "<Button-3>", lambda e: ao_menu(e))
        if ao_marcar:
            chk.bind("<Button-1>", lambda e: ao_marcar())
        return c

    def realce(self, c, pular=()):
        """Hover do cartão: fundo um pouco mais claro e contorno na cor da coluna."""
        quente = mistura(COR[self.chave], CARD, 0.45)
        ligar(c, "<Enter>", lambda e: (pintar(c, CARD_HOVER, pular), c.configure(highlightbackground=quente)))
        ligar(c, "<Leave>", lambda e: (pintar(c, CARD, pular), c.configure(highlightbackground=BORDA)))

    def pintar_registro(self, ligado):
        self.chk_reg.configure(text=("☑ ✎" if ligado else "☐ ✎"),
                               fg=COR[self.chave] if ligado else MUDO)
        self._dica_reg = ("Registro LIGADO: cada clique abre a caixinha para classificar"
                          if ligado else "Registrar: classificar cada clique desta coluna")
        if not getattr(self, "_dica_ligada", False):
            self._dica_ligada = True
            self.chk_reg.bind("<Enter>", self._mostrar_dica_reg)
            self.chk_reg.bind("<Leave>", self._esconder_dica_reg)

    def _mostrar_dica_reg(self, e):
        self._esconder_dica_reg()
        t = self._tip = tk.Toplevel(self.frame)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        tk.Label(t, text=self._dica_reg, font=F_META, fg=TEXTO, bg=CARD, padx=8, pady=3,
                 highlightthickness=1, highlightbackground=LINHA).pack()
        t.update_idletasks()
        x = min(e.x_root - t.winfo_width() // 2, t.winfo_screenwidth() - t.winfo_width() - 8)
        t.geometry(f"+{max(0, x)}+{e.y_root + 18}")

    def _esconder_dica_reg(self, _e=None):
        if getattr(self, "_tip", None) is not None:
            self._tip.destroy()
            self._tip = None

    def mostrar_limpar(self, sim):
        if sim:
            self.limpar.pack(side="right")
        else:
            self.limpar.pack_forget()


# ---------------------------------------------------------------- diálogo de edição

class Dialogo(tk.Toplevel):
    def __init__(self, app, titulo):
        super().__init__(app.root)
        self.app = app
        self.title(titulo)
        self.configure(bg=COL_BG)
        self.resizable(False, False)
        self.transient(app.root)
        definir_icone(self)
        self.corpo = tk.Frame(self, bg=COL_BG)
        self.corpo.pack(fill="both", expand=True, padx=22, pady=(14, 18))
        tk.Label(self.corpo, text=titulo, font=fs(13), fg=TEXTO, bg=COL_BG,
                 anchor="w").grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Frame(self.corpo, bg=BORDA, height=1).grid(row=1, column=0, columnspan=2, sticky="we",
                                                      pady=(8, 2))
        self.linha = 2
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Control-Return>", lambda e: self.ok())

    def rotulo(self, texto, dica=""):
        tk.Label(self.corpo, text=texto, font=(F, 9, "bold"), fg=MUDO, bg=COL_BG,
                 anchor="w").grid(row=self.linha, column=0, sticky="w", pady=(8, 2))
        if dica:
            tk.Label(self.corpo, text=dica, font=F_META, fg=MUDO, bg=COL_BG,
                     anchor="e").grid(row=self.linha, column=1, sticky="e", pady=(8, 2))
        self.linha += 1

    def campo(self, texto, valor="", dica="", largura=44):
        self.rotulo(texto, dica)
        e = tk.Entry(self.corpo, font=(F, 11), bg=ENTRADA, fg=TEXTO, relief="flat",
                     insertbackground=TEXTO, width=largura, highlightthickness=1,
                     highlightbackground=LINHA, highlightcolor=COR["planos"])
        e.insert(0, valor)
        e.grid(row=self.linha, column=0, columnspan=2, sticky="we", ipady=5)
        self.linha += 1
        return e

    def texto(self, rotulo, valor=""):
        self.rotulo(rotulo)
        t = tk.Text(self.corpo, font=(F, 10), bg=ENTRADA, fg=TEXTO, relief="flat", height=4,
                    width=44, insertbackground=TEXTO, highlightthickness=1,
                    highlightbackground=LINHA, highlightcolor=COR["planos"], wrap="word")
        t.insert("1.0", valor)
        t.grid(row=self.linha, column=0, columnspan=2, sticky="we")
        self.linha += 1
        return t

    def check(self, texto, valor):
        v = tk.BooleanVar(value=valor)
        tk.Checkbutton(self.corpo, text=texto, variable=v, font=F_TXT, fg=TEXTO, bg=COL_BG,
                       selectcolor=ENTRADA, activebackground=COL_BG, activeforeground=TEXTO
                       ).grid(row=self.linha, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.linha += 1
        return v

    def botoes(self, excluir=None):
        b = tk.Frame(self.corpo, bg=COL_BG)
        b.grid(row=self.linha, column=0, columnspan=2, sticky="we", pady=(16, 0))
        if excluir:
            botao(b, "Excluir", excluir, "perigo").pack(side="left")
        botao(b, "Salvar  (Ctrl+Enter)", self.ok, "primario", COR["rotinas"]).pack(side="right")
        botao(b, "Cancelar", self.destroy, "fantasma").pack(side="right", padx=8)

    def abrir(self, foco):
        estilizar(self)
        self.update_idletasks()
        r = self.app.root
        x = r.winfo_rootx() + (r.winfo_width() - self.winfo_width()) // 2
        y = r.winfo_rooty() + 80
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.grab_set()
        foco.focus_set()
        foco.select_range(0, "end") if isinstance(foco, tk.Entry) else None

    def erro(self, msg):
        messagebox.showwarning(NOME, msg, parent=self)

    def ok(self):
        raise NotImplementedError


class EditarTarefa(Dialogo):
    def __init__(self, app, t):
        super().__init__(app, "Editar tarefa")
        self.t = t
        self.e_tit = self.campo("O QUE FAZER", t["titulo"])
        lem = datetime.fromisoformat(t["lembrete"]).strftime("%d/%m/%Y %H:%M") if t.get("lembrete") else ""
        self.e_lem = self.campo("LEMBRETE", lem, "ex.: 14:30 · amanha 9h · sex 10h · +2h")
        self.v_urg = self.check("Urgente", t.get("urgente", False))
        self.t_not = self.texto("NOTAS", t.get("notas", ""))
        self.botoes(excluir=lambda: (self.destroy(), app.excluir("tarefas", t["id"])))
        self.abrir(self.e_tit)

    def ok(self):
        tit = self.e_tit.get().strip()
        if not tit:
            return self.erro("O título não pode ficar vazio.")
        lem = core.parse_data_hora_livre(self.e_lem.get())
        if lem is False:
            return self.erro("Não entendi o lembrete. Use algo como 25/12 14:30, amanha 9h ou +2h.")
        novo = lem.isoformat(timespec="minutes") if lem else ""
        if novo != self.t.get("lembrete"):
            self.t["avisado"] = False
        self.t.update(titulo=tit, lembrete=novo, urgente=self.v_urg.get(),
                      notas=self.t_not.get("1.0", "end").strip())
        self.destroy()
        self.app.mudou()


class EditarRotina(Dialogo):
    def __init__(self, app, r):
        super().__init__(app, "Editar rotina")
        self.r = r
        rep = r["rep"]
        self.e_tit = self.campo("ROTINA", r["titulo"])
        self.rotulo("REPETE")
        self.v_tipo = tk.StringVar(value="mensal" if rep["tipo"] == "mensal" else
                                   ("diario" if rep["tipo"] == "diario" else "semana"))
        f = tk.Frame(self.corpo, bg=COL_BG)
        f.grid(row=self.linha, column=0, columnspan=2, sticky="w")
        self.linha += 1
        for val, txt in (("diario", "Todo dia"), ("semana", "Dias da semana"), ("mensal", "Uma vez por mês")):
            tk.Radiobutton(f, text=txt, value=val, variable=self.v_tipo, font=F_TXT, fg=TEXTO,
                           bg=COL_BG, selectcolor=ENTRADA, activebackground=COL_BG,
                           activeforeground=TEXTO, command=self._tipo).pack(side="left", padx=(0, 10))
        self.f_dias = tk.Frame(self.corpo, bg=COL_BG)
        self.f_dias.grid(row=self.linha, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.linha += 1
        dias = rep.get("dias", [0, 1, 2, 3, 4]) if rep["tipo"] == "semana" else [0, 1, 2, 3, 4]
        self.v_dias = []
        for i, nome in enumerate(core.DIAS_CURTOS):
            v = tk.BooleanVar(value=i in dias)
            tk.Checkbutton(self.f_dias, text=nome, variable=v, font=F_TXT, fg=TEXTO, bg=COL_BG,
                           selectcolor=ENTRADA, activebackground=COL_BG,
                           activeforeground=TEXTO).pack(side="left")
            self.v_dias.append(v)
        self.f_mes = tk.Frame(self.corpo, bg=COL_BG)
        self.f_mes.grid(row=self.linha, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.linha += 1
        tk.Label(self.f_mes, text="No dia", font=F_TXT, fg=TEXTO, bg=COL_BG).pack(side="left")
        self.v_dia = tk.StringVar(value=str(rep.get("dia", date.today().day)))
        tk.Spinbox(self.f_mes, from_=1, to=31, width=4, textvariable=self.v_dia, font=F_TXT,
                   bg=ENTRADA, fg=TEXTO, buttonbackground=CARD, relief="flat",
                   insertbackground=TEXTO, highlightthickness=1, highlightbackground=LINHA,
                   highlightcolor=COR["rotinas"]).pack(side="left", padx=6)
        tk.Label(self.f_mes, text="de cada mês", font=F_TXT, fg=TEXTO, bg=COL_BG).pack(side="left")
        self.e_hora = self.campo("HORÁRIO DO LEMBRETE", r.get("hora", ""),
                                 "ex.: 07:00 — vazio = sem lembrete", largura=10)
        self.botoes(excluir=lambda: (self.destroy(), app.excluir("rotinas", r["id"])))
        self._tipo()
        self.abrir(self.e_tit)

    def _tipo(self):
        t = self.v_tipo.get()
        self.f_dias.grid() if t == "semana" else self.f_dias.grid_remove()
        self.f_mes.grid() if t == "mensal" else self.f_mes.grid_remove()

    def ok(self):
        tit = self.e_tit.get().strip()
        if not tit:
            return self.erro("O título não pode ficar vazio.")
        t = self.v_tipo.get()
        if t == "diario":
            rep = {"tipo": "diario"}
        elif t == "semana":
            dias = [i for i, v in enumerate(self.v_dias) if v.get()]
            if not dias:
                return self.erro("Escolha pelo menos um dia da semana.")
            rep = {"tipo": "semana", "dias": dias}
        else:
            try:
                d = int(self.v_dia.get())
                assert 1 <= d <= 31
            except (ValueError, AssertionError):
                return self.erro("O dia do mês deve ser de 1 a 31.")
            rep = {"tipo": "mensal", "dia": d}
        hora_txt = self.e_hora.get().strip()
        hora = ""
        if hora_txt:
            h = core.parse_hora(hora_txt)
            if not h:
                return self.erro("Horário inválido. Use algo como 07:00 ou 7h.")
            hora = h.strftime("%H:%M")
        if hora != self.r.get("hora"):
            self.r["avisado_em"] = ""
        self.r.update(titulo=tit, rep=rep, hora=hora)
        self.destroy()
        self.app.mudou()


class EditarPlano(Dialogo):
    def __init__(self, app, p):
        super().__init__(app, "Editar plano")
        self.p = p
        self.e_tit = self.campo("PLANO", p["titulo"])
        prazo = date.fromisoformat(p["prazo"]).strftime("%d/%m/%Y") if p.get("prazo") else ""
        self.e_prazo = self.campo("PRAZO", prazo, "ex.: 15/03 · 15/03/2027 · +30d", largura=16)
        self.rotulo("PROGRESSO")
        self.v_prog = tk.IntVar(value=p.get("progresso", 0))
        tk.Scale(self.corpo, from_=0, to=100, resolution=5, orient="horizontal",
                 variable=self.v_prog, bg=COL_BG, fg=TEXTO, troughcolor=ENTRADA,
                 highlightthickness=0, activebackground=COR["planos"], font=F_META,
                 length=380).grid(row=self.linha, column=0, columnspan=2, sticky="we")
        self.linha += 1
        self.t_not = self.texto("PASSOS / NOTAS", p.get("notas", ""))
        self.botoes(excluir=lambda: (self.destroy(), app.excluir("planos", p["id"])))
        self.abrir(self.e_tit)

    def ok(self):
        tit = self.e_tit.get().strip()
        if not tit:
            return self.erro("O título não pode ficar vazio.")
        prazo = core.parse_data_livre(self.e_prazo.get())
        if prazo is False:
            return self.erro("Não entendi o prazo. Use algo como 15/03/2027 ou +30d.")
        prog = self.v_prog.get()
        self.p.update(titulo=tit, prazo=prazo.isoformat() if prazo else "", progresso=prog,
                      notas=self.t_not.get("1.0", "end").strip(), feito=prog >= 100)
        self.destroy()
        self.app.mudou()


class EditarLazer(Dialogo):
    def __init__(self, app, it, chave="lazer"):
        prob = chave == "problemas"
        super().__init__(app, "Renomear problema" if prob else "Renomear lazer")
        self.it = it
        self.e_tit = self.campo("MAU HÁBITO" if prob else "ATIVIDADE", it["titulo"])
        self.botoes(excluir=lambda: (self.destroy(), app.excluir(chave, it["id"])))
        self.abrir(self.e_tit)

    def ok(self):
        tit = self.e_tit.get().strip()
        if not tit:
            return self.erro("O nome não pode ficar vazio.")
        self.it["titulo"] = tit
        self.destroy()
        self.app.mudou()


class EditarMusicas(Dialogo):
    """Vídeo de músicas boas + lista de músicas tirada da descrição (minutagem)."""

    def __init__(self, app):
        super().__init__(app, "Músicas para animar")
        c = app.cfg_animo()
        self.e_url = self.campo("VÍDEO DO YOUTUBE", c["url"], largura=56)
        self.t_desc = self.texto("COLE AQUI A DESCRIÇÃO DO VÍDEO (com os minutos de cada música)")
        self.t_desc.configure(height=12, width=56)
        self.l_info = tk.Label(self.corpo, text="", font=F_META, fg=COR["rotinas"], bg=COL_BG,
                               anchor="w", justify="left")
        self.l_info.grid(row=self.linha, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.linha += 1
        self.t_desc.bind("<<Modified>>", self._mudou_texto)
        self.botoes()
        self._info()
        self.abrir(self.e_url)

    def _info(self, novas=None):
        c = self.app.cfg_animo()
        if novas is not None:
            txt = (f"{len(novas)} músicas encontradas no texto colado. Clique em Salvar."
                   if novas else "Nenhum minuto (ex.: 3:25) encontrado no texto colado.")
        elif c["musicas"]:
            ex = ", ".join(m["titulo"] for m in c["musicas"][:3])
            txt = f"{len(c['musicas'])} músicas salvas (ex.: {ex}…). Cole de novo para substituir."
        else:
            txt = "Nenhuma música salva ainda: por enquanto abre o vídeo do começo."
        self.l_info.configure(text=txt)

    def _mudou_texto(self, _e=None):
        if self.t_desc.edit_modified():
            self.t_desc.edit_modified(False)
            txt = self.t_desc.get("1.0", "end").strip()
            self._info(core.parse_tracklist(txt) if txt else None)

    def ok(self):
        c = self.app.cfg_animo()
        url = self.e_url.get().strip()
        if url and not url.startswith("http"):
            return self.erro("O endereço do vídeo deve começar com https://")
        txt = self.t_desc.get("1.0", "end").strip()
        if txt:
            musicas = core.parse_tracklist(txt)
            if not musicas:
                return self.erro("Não achei minutos (ex.: 3:25) no texto colado.")
            c["musicas"] = musicas
            c.pop("ultima", None)
        if url != c["url"]:
            c["url"] = url
        self.app.salvar()
        self.destroy()


# ---------------------------------------------------------------- aviso de lembrete

class Aviso(tk.Toplevel):
    abertos = {}

    def __init__(self, app, tipo, item, quando_txt):
        super().__init__(app.root)
        self.app, self.tipo, self.item = app, tipo, item
        Aviso.abertos[item["id"]] = self
        self.title("Lembrete")
        self.configure(bg=COL_BG)
        self.attributes("-topmost", True)
        self.resizable(False, False)
        definir_icone(self)
        self.protocol("WM_DELETE_WINDOW", self.fechar)
        f = tk.Frame(self, bg=COL_BG)
        f.pack(padx=20, pady=16)
        rot = "ROTINA" if tipo == "rotinas" else ("URGENTE" if item.get("urgente") else "LEMBRETE")
        tk.Label(f, text=f"⏰  {rot} · {quando_txt}", font=(F, 9, "bold"),
                 fg=COR[tipo] if rot != "URGENTE" else VERMELHO, bg=COL_BG).pack(anchor="w")
        tk.Label(f, text=item["titulo"], font=fs(14), fg=TEXTO, bg=COL_BG,
                 wraplength=380, justify="left").pack(anchor="w", pady=(6, 14))
        b = tk.Frame(f, bg=COL_BG)
        b.pack(fill="x")

        def bt(txt, cmd, destaque=False, pai=b, pequeno=False):
            botao(pai, txt, cmd, "primario" if destaque else "neutro", COR["rotinas"],
                  pequeno).pack(side="left", padx=(0, 4 if pequeno else 6))

        bt("✔ Feito", self.feito, True)
        if tipo == "tarefas":
            bt("Amanhã 9h", self.amanha)
        bt("Fechar", self.fechar)
        # lembrar de novo daqui a pouco (tarefas e rotinas)
        r = tk.Frame(f, bg=COL_BG)
        r.pack(fill="x", pady=(10, 0))
        tk.Label(r, text="LEMBRAR DE NOVO EM", font=(F, 8, "bold"), fg=MUDO,
                 bg=COL_BG).pack(side="left", padx=(0, 8))
        for m in OPCOES_VOLTA:
            bt(f"{m} min", lambda m=m: self.adiar(timedelta(minutes=m)), pai=r, pequeno=True)

        estilizar(self, VERMELHO if rot == "URGENTE" else COR[tipo])
        self.update_idletasks()
        n = len(Aviso.abertos) - 1
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = sw - self.winfo_width() - 24
        y = sh - (self.winfo_height() + 70) * (n + 1)
        self.geometry(f"+{x}+{max(10, y)}")
        self.lift()
        self.focus_force()
        bipe(self)

    def fechar(self):
        Aviso.abertos.pop(self.item["id"], None)
        self.destroy()

    def feito(self):
        if self.tipo == "tarefas":
            self.app.marcar_tarefa(self.item, True)
        else:
            self.app.marcar_rotina(self.item, True)
        self.fechar()

    def adiar(self, delta):
        novo = datetime.now().replace(second=0, microsecond=0) + delta
        if self.tipo == "tarefas":
            self.item.update(lembrete=novo.isoformat(timespec="minutes"), avisado=False)
        else:  # rotina: aviso extra só hoje, sem mudar o horário fixo
            self.item["adiado_ate"] = novo.isoformat(timespec="minutes")
        self.app.mudou()
        self.fechar()

    def amanha(self):
        novo = datetime.combine(date.today() + timedelta(days=1), datetime.min.time()).replace(hour=9)
        self.item.update(lembrete=novo.isoformat(timespec="minutes"), avisado=False)
        self.app.mudou()
        self.fechar()


# ---------------------------------------------------------------- mini registro

ACAO_REG = {"tarefas": "Concluiu", "rotinas": "Fez a rotina", "planos": "Avançou no plano",
            "lazer": "+30 min de lazer", "problemas": "+1 vez"}


class Registro(tk.Toplevel):
    """Caixinha rápida que classifica um clique: categoria (1 clique) + nota opcional."""
    aberto = None

    def __init__(self, app, chave, item, t_iso):
        if Registro.aberto and Registro.aberto.winfo_exists():
            Registro.aberto.destroy()  # um por vez: clique novo substitui o anterior
        super().__init__(app.root)
        Registro.aberto = self
        self.app, self.chave, self.item, self.t = app, chave, item, t_iso
        cor = COR[chave]
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=COL_BG)
        f = tk.Frame(self, bg=COL_BG)
        f.pack(padx=16, pady=12)
        tk.Label(f, text=f"✎ REGISTRO · {ACAO_REG[chave]} · {t_iso[11:16]}", font=(F, 8, "bold"),
                 fg=cor, bg=COL_BG).pack(anchor="w")
        tk.Label(f, text=encurtar(item["titulo"], 42), font=fs(11), fg=TEXTO,
                 bg=COL_BG).pack(anchor="w", pady=(2, 6))

        cats = core.categorias(app.dados, chave)
        if cats:
            tk.Label(f, text="Classificar como:", font=F_META, fg=MUDO, bg=COL_BG).pack(anchor="w")
            linhas = tk.Frame(f, bg=COL_BG)
            linhas.pack(anchor="w", pady=(2, 6))
            linha, larg = None, 0
            for c in cats[:12]:
                if linha is None or larg > 300:
                    linha, larg = tk.Frame(linhas, bg=COL_BG), 0
                    linha.pack(anchor="w", pady=1)
                botao(linha, c, lambda c=c: self.salvar(c), pequeno=True).pack(side="left", padx=(0, 4))
                larg += 14 + 7 * len(c)
        g = tk.Frame(f, bg=COL_BG)
        g.pack(fill="x")
        self.e_cat = self._campo(g, "nova categoria" if cats else "categoria (ex.: tédio, trabalho)")
        self.e_nota = self._campo(g, "nota (opcional)")
        b = tk.Frame(f, bg=COL_BG)
        b.pack(fill="x", pady=(8, 0))
        botao(b, "Salvar", lambda: self.salvar(self.e_cat.get()), "primario", cor,
              pequeno=True).pack(side="left")
        pular = tk.Label(b, text="pular (Esc)", font=F_META, fg=MUDO, bg=COL_BG, cursor="hand2")
        pular.pack(side="left", padx=10)
        pular.bind("<Button-1>", lambda e: self.destroy())
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Return>", lambda e: self.salvar(self.e_cat.get()))

        estilizar(self, cor)
        self.update_idletasks()
        x = min(self.winfo_pointerx() + 12, self.winfo_screenwidth() - self.winfo_width() - 10)
        y = min(self.winfo_pointery() + 12, self.winfo_screenheight() - self.winfo_height() - 60)
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.lift()
        self.focus_force()
        self.e_cat.focus_set()

    def _campo(self, pai, dica):
        e = tk.Entry(pai, font=F_TXT, bg=ENTRADA, fg=TEXTO, insertbackground=TEXTO,
                     relief="flat", width=34, highlightthickness=1, highlightbackground=LINHA,
                     highlightcolor=COR[self.chave])
        tk.Label(pai, text=dica, font=F_META, fg=MUDO, bg=COL_BG).pack(anchor="w", pady=(4, 0))
        e.pack(fill="x", ipady=4)
        return e

    def salvar(self, cat):
        cat, nota = cat.strip(), self.e_nota.get().strip()
        if not cat and not nota:
            return self.destroy()  # nada digitado = pular
        self.app.dados.setdefault("eventos", []).append(
            core.novo_evento(self.chave, self.item, self.t, cat or "sem categoria", nota))
        self.app.salvar()
        self.destroy()


class VerRegistros(tk.Toplevel):
    """Lista os registros (ocultos) de um item; dá para apagar."""

    def __init__(self, app, chave, item):
        super().__init__(app.root)
        self.app, self.item = app, item
        self.title(f"Registros · {item['titulo']}")
        self.configure(bg=COL_BG)
        self.attributes("-topmost", True)
        self.resizable(False, False)
        definir_icone(self)
        self.bind("<Escape>", lambda e: self.destroy())
        self.f = tk.Frame(self, bg=COL_BG)
        self.f.pack(padx=18, pady=14)
        self.cor = COR[chave]
        self.montar()
        estilizar(self, self.cor)
        self.update_idletasks()
        self.geometry(f"+{app.root.winfo_rootx() + 120}+{app.root.winfo_rooty() + 120}")
        self.focus_force()

    def montar(self):
        for w in self.f.winfo_children():
            w.destroy()
        evs = sorted(core.eventos_do_item(self.app.dados, self.item["id"]),
                     key=lambda e: e["t"], reverse=True)
        tk.Label(self.f, text=encurtar(self.item["titulo"], 50), font=fs(12),
                 fg=TEXTO, bg=COL_BG).pack(anchor="w")
        cont = {}
        for e in evs:
            cont[e["cat"]] = cont.get(e["cat"], 0) + 1
        resumo = "  ·  ".join(f"{c} {n}×" for c, n in sorted(cont.items(), key=lambda x: -x[1]))
        tk.Label(self.f, text=resumo or "Nenhum registro ainda.", font=F_META, fg=self.cor,
                 bg=COL_BG, wraplength=460, justify="left").pack(anchor="w", pady=(2, 8))
        for e in evs[:40]:
            l = tk.Frame(self.f, bg=COL_BG)
            l.pack(fill="x", pady=1)
            dt = datetime.fromisoformat(e["t"])
            tk.Label(l, text=dt.strftime("%d/%m %H:%M"), font=F_META, fg=MUDO, bg=COL_BG,
                     width=11, anchor="w").pack(side="left")
            tk.Label(l, text=e["cat"], font=fs(9), fg=self.cor,
                     bg=COL_BG).pack(side="left")
            if e.get("nota"):
                tk.Label(l, text="— " + encurtar(e["nota"], 48), font=F_META, fg=TEXTO,
                         bg=COL_BG).pack(side="left", padx=(6, 0))
            x = tk.Label(l, text="×", font=F_META, fg=MUDO, bg=COL_BG, cursor="hand2")
            x.pack(side="right", padx=(10, 0))
            x.bind("<Button-1>", lambda ev, e=e: self.apagar(e))

    def apagar(self, e):
        core.remover_evento(self.app.dados, e["id"], e["t"])
        self.app.salvar()
        self.montar()


# ---------------------------------------------------------------- humor

INTERVALO_CHECKIN = 15  # minutos
OPCOES_VOLTA = (5, 10, 15, 30, 40)  # "fale comigo de novo em" / "lembrar de novo em"


def _mistura(a, b, t):
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def cor_humor(v):
    return _mistura(VERMELHO, AMARELO, v / 5) if v <= 5 else _mistura(AMARELO, COR["rotinas"], (v - 5) / 5)


def encurtar(txt, n):
    return txt if len(txt) <= n else txt[:n - 1].rstrip() + "…"


def escala_humor(pai, atual, ao_escolher, tamanho=9, fundo=BG):
    """Fileira 0..10 clicável. Retorna o frame."""
    f = tk.Frame(pai, bg=fundo)
    for v in range(11):
        sel = v == atual
        cor = cor_humor(v)
        b = tk.Label(f, text=str(v), width=2, font=(F, tamanho, "bold" if sel else "normal"),
                     bg=cor if sel else CARD, fg="#111" if sel else MUDO, cursor="hand2", pady=3)
        b.pack(side="left", padx=1)
        b.bind("<Button-1>", lambda e, v=v: ao_escolher(v))
        if not sel:
            b.bind("<Enter>", lambda e, w=b, c=cor: w.configure(fg=c))
            b.bind("<Leave>", lambda e, w=b: w.configure(fg=MUDO))
    return f


class BarraHoje:
    """Faixa do topo: progresso do dia, o que está em foco e os itens do dia em ordem."""
    ESTILO = {  # nivel: (fundo, ponto, texto, negrito)
        "alta": ("#4a2523", VERMELHO, TEXTO, True),
        "media": ("#3b2c25", COR["tarefas"], TEXTO, False),
        "baixa": (CARD, COR["rotinas"], MUDO, False),
        "nenhuma": (COL_BG, COR["planos"], MUDO, False),
    }
    GRUPO = {"tarefas": "FAZER", "rotinas": "ROTINA · baixa", "planos": "PLANOS · sem prioridade"}

    def __init__(self, app, pai):
        self.app = app
        self.frame = tk.Frame(pai, bg=COL_BG)
        self.frame.pack(fill="x", padx=18, pady=(0, 8))
        l1 = tk.Frame(self.frame, bg=COL_BG)
        l1.pack(fill="x", padx=12, pady=(8, 0))
        tk.Label(l1, text="HOJE", font=(F, 9, "bold"), fg=TEXTO, bg=COL_BG).pack(side="left")
        self.l_prog = tk.Label(l1, text="", font=F_META, fg=MUDO, bg=COL_BG)
        self.l_prog.pack(side="left", padx=(10, 0))
        self.barra_prog = tk.Canvas(l1, width=120, height=6, bg=LINHA, highlightthickness=0)
        self.barra_prog.pack(side="left", padx=(10, 0))
        self.f_foco = tk.Frame(l1, bg=COL_BG)
        self.f_foco.pack(side="right")
        self.canvas = tk.Canvas(self.frame, height=34, bg=COL_BG, highlightthickness=0,
                                xscrollincrement=20)
        self.canvas.pack(fill="x", padx=12, pady=(6, 8))
        self.inner = tk.Frame(self.canvas, bg=COL_BG)
        self._janela = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))

    def rolar(self, delta):
        if self.inner.winfo_width() > self.canvas.winfo_width():
            self.canvas.xview_scroll(int(-delta / 120) * 3, "units")

    def render(self, agora):
        app = self.app
        dia = core.itens_do_dia(app.dados, agora)
        feitos = core.feitos_hoje(app.dados, agora.date())
        pend = sum(1 for x in dia if x["tipo"] != "planos")
        total = feitos + pend
        self.l_prog.configure(text=f"{feitos} feito{'s' if feitos != 1 else ''} · "
                                   f"{pend} falta{'m' if pend != 1 else ''}")
        self.barra_prog.delete("all")
        if total:
            self.barra_prog.create_rectangle(0, 0, 120 * feitos / total, 6,
                                             fill=COR["rotinas"], width=0)

        # foco
        for w in self.f_foco.winfo_children():
            w.destroy()
        foco = app.foco_item()
        if foco:
            tipo, it, desde = foco
            mins = int((agora - desde).total_seconds() // 60)
            tk.Label(self.f_foco, text="▶ AGORA", font=(F, 9, "bold"), fg=COR[tipo],
                     bg=COL_BG).pack(side="left")
            tk.Label(self.f_foco, text=encurtar(it["titulo"], 40), font=fs(10),
                     fg=TEXTO, bg=COL_BG).pack(side="left", padx=(6, 4))
            tk.Label(self.f_foco, text=f"há {mins} min" if mins else "agora", font=F_META,
                     fg=MUDO, bg=COL_BG).pack(side="left", padx=(0, 8))
            for txt, cmd, cor in (("✔ Concluí", lambda: app.concluir(tipo, it), COR["rotinas"]),
                                  ("×", app.limpar_foco, MUDO)):
                b = tk.Label(self.f_foco, text=txt, font=F_META, fg=cor, bg=CARD,
                             cursor="hand2", padx=8, pady=1)
                b.pack(side="left", padx=2)
                b.bind("<Button-1>", lambda e, c=cmd: c())

        # itens: monta a faixa nova fora da tela e troca de uma vez (evita piscar)
        velha = self.inner
        self.inner = tk.Frame(self.canvas, bg=COL_BG)
        if not dia:
            tk.Label(self.inner, text="Nada pendente para hoje. ✔", font=F_META,
                     fg=COR["rotinas"], bg=COL_BG).pack(side="left", pady=6)
        grupo = None
        for x in dia:
            if x["tipo"] != grupo:
                grupo = x["tipo"]
                tk.Label(self.inner, text=self.GRUPO[grupo], font=(F, 8, "bold"),
                         fg=COR[grupo], bg=COL_BG).pack(side="left", padx=(10 if grupo != "tarefas" else 0, 4))
            self._chip(x["tipo"], x["item"], x["nivel"])
        self.canvas.itemconfigure(self._janela, window=self.inner)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        velha.destroy()

    def _chip(self, tipo, it, nivel):
        fundo, ponto, cor_txt, negrito = self.ESTILO[nivel]
        f = tk.Frame(self.inner, bg=fundo, cursor="hand2")
        f.pack(side="left", padx=3)
        tk.Label(f, text="●", font=(F, 8), fg=ponto, bg=fundo).pack(side="left", padx=(8, 3))
        tk.Label(f, text=encurtar(it["titulo"], 30),
                 font=(F, 9, "bold") if negrito else (F, 9),
                 fg=cor_txt, bg=fundo).pack(side="left", pady=5)
        # tarefa não iniciada: o botão do chip inicia (▶); iniciada: conclui (✓)
        iniciar = tipo == "tarefas" and core.etapa_tarefa(it) == "aberta"
        if tipo == "tarefas" and not iniciar:
            f.winfo_children()[0].configure(text="▶", fg=COR["tarefas"])
        ok = tk.Label(f, text="▶" if iniciar else "✓", font=(F, 10), fg=MUDO, bg=fundo, cursor="hand2")
        ok.pack(side="left", padx=(8, 8))
        ok.bind("<Button-1>", lambda e: self.app.marcar_tarefa(it) if iniciar
                else self.app.concluir(tipo, it))
        ok.bind("<Enter>", lambda e: ok.configure(fg=COR["rotinas"]))
        ok.bind("<Leave>", lambda e: ok.configure(fg=MUDO))
        for w in (f, *f.winfo_children()[:2]):
            w.bind("<Button-1>", lambda e: self.app.definir_foco(tipo, it))


class BarraHumor:
    """Rodapé: humor de 0 a 10 e situação do check-in."""

    def __init__(self, app, pai):
        self.app = app
        self.frame = tk.Frame(pai, bg=BG)
        self.frame.pack(side="bottom", fill="x", padx=18, pady=(0, 12))
        tk.Label(self.frame, text="COMO VOCÊ ESTÁ?", font=(F, 9, "bold"), fg=TEXTO,
                 bg=BG).pack(side="left")
        tk.Label(self.frame, text="desmotivado", font=F_META, fg=MUDO, bg=BG).pack(side="left", padx=(12, 4))
        self.f_escala = tk.Frame(self.frame, bg=BG)
        self.f_escala.pack(side="left")
        tk.Label(self.frame, text="motivado", font=F_META, fg=MUDO, bg=BG).pack(side="left", padx=(4, 10))
        self.l_desc = tk.Label(self.frame, text="", font=fs(10), bg=BG)
        self.l_desc.pack(side="left")
        self.f_status = tk.Frame(self.frame, bg=BG)
        self.f_status.pack(side="right")

    def render(self, agora):
        for w in self.f_escala.winfo_children():
            w.destroy()
        h = self.app.humor()
        escala_humor(self.f_escala, h, self.app.definir_humor).pack()
        self.l_desc.configure(text=core.humor_desc(h), fg=cor_humor(h))
        self.render_status(agora)

    def render_status(self, agora):
        for w in self.f_status.winfo_children():
            w.destroy()
        app = self.app
        txt, links = app.status_checkin(agora)
        tk.Label(self.f_status, text="⏱ " + txt, font=F_META, fg=MUDO, bg=BG).pack(side="left")
        for rot, cmd in links:
            b = tk.Label(self.f_status, text=rot, font=F_META, fg=COR["planos"], bg=BG,
                         cursor="hand2")
            b.pack(side="left", padx=(10, 0))
            b.bind("<Button-1>", lambda e, c=cmd: c())


class CheckIn(tk.Toplevel):
    """Janela que aparece a cada 15 min: pergunta como está e sugere o que fazer."""

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.evitar = set()
        self.desanimado = False
        self.respondeu = False
        self.sug = None
        self.title("Check-in")
        self.configure(bg=COL_BG)
        self.attributes("-topmost", True)
        self.resizable(False, False)
        definir_icone(self)
        self.protocol("WM_DELETE_WINDOW", self.fechar)
        self.bind("<Escape>", lambda e: self.fechar())

        f = tk.Frame(self, bg=COL_BG)
        f.pack(padx=20, pady=16)
        tk.Label(f, text=f"⏱  CHECK-IN · {datetime.now().strftime('%H:%M')}", font=(F, 9, "bold"),
                 fg=COR["rotinas"], bg=COL_BG).pack(anchor="w")
        self.l_tit = tk.Label(f, font=fs(13), fg=TEXTO, bg=COL_BG,
                              wraplength=420, justify="left")
        self.l_tit.pack(anchor="w", pady=(6, 2))
        self.l_msg = tk.Label(f, font=F_TXT, fg=MUDO, bg=COL_BG, wraplength=420, justify="left")
        self.l_msg.pack(anchor="w")

        self.f_resp = tk.Frame(f, bg=COL_BG)
        self.f_resp.pack(fill="x", pady=(12, 0))
        self._botao(self.f_resp, "✔ Fiz algo", self.fiz, True)
        self._botao(self.f_resp, "Ainda não", self.nao)
        self._botao(self.f_resp, "Estou fazendo uma das tarefas…", self.fazendo)
        self._botao(self.f_resp, "Estou desanimado", self.sem_animo)
        self._botao(self.f_resp, "✕ Fechar", self.fechar)
        self.f_lista = tk.Frame(f, bg=COL_BG)  # checklist do "Fiz algo" / lista do "fazendo"

        # quando voltar a falar
        self.f_volta = tk.Frame(f, bg=COL_BG)
        self.f_volta.pack(fill="x", pady=(10, 0))
        # só escolhe o tempo (não fecha): vale quando esta janela fechar e fica lembrado
        tk.Label(self.f_volta, text="FALE COMIGO DE NOVO EM", font=(F, 8, "bold"), fg=MUDO,
                 bg=COL_BG).pack(side="left", padx=(0, 8))
        self.intervalo = app.intervalo_padrao()
        self.b_volta = {}
        for m in OPCOES_VOLTA:
            b = botao(self.f_volta, f"{m} min", lambda m=m: self.voltar_em(m), pequeno=True)
            b.pack(side="left", padx=(0, 4))
            self.b_volta[m] = b
        self._pintar_volta()

        tk.Frame(f, bg=LINHA, height=1).pack(fill="x", pady=(14, 10))
        self.f_sug = tk.Frame(f, bg=COL_BG)
        self.f_sug.pack(fill="x")
        tk.Label(self.f_sug, text="SUGESTÃO", font=(F, 8, "bold"), fg=MUDO, bg=COL_BG).pack(anchor="w")
        self.l_sug = tk.Label(self.f_sug, font=fs(12), fg=TEXTO, bg=COL_BG,
                              wraplength=420, justify="left")
        self.l_sug.pack(anchor="w", pady=(2, 0))
        self.l_mot = tk.Label(self.f_sug, font=F_META, fg=MUDO, bg=COL_BG, wraplength=420,
                              justify="left")
        self.l_mot.pack(anchor="w")
        self.f_sug_bt = tk.Frame(self.f_sug, bg=COL_BG)
        self.f_sug_bt.pack(fill="x", pady=(8, 0))
        self._botao(self.f_sug_bt, "▶ Vou fazer agora", self.vou_fazer, True)
        self._botao(self.f_sug_bt, "↻ Outra", self.outra)
        self._botao(self.f_sug_bt, "✔ Já fiz", self.ja_fiz)

        tk.Frame(f, bg=LINHA, height=1).pack(fill="x", pady=(14, 10))
        tk.Label(f, text="COMO VOCÊ ESTÁ AGORA?  (0 desmotivado · 10 motivado)", font=(F, 8, "bold"),
                 fg=MUDO, bg=COL_BG).pack(anchor="w")
        self.f_humor = tk.Frame(f, bg=COL_BG)
        self.f_humor.pack(anchor="w", pady=(4, 0))

        rod = tk.Frame(f, bg=COL_BG)
        rod.pack(fill="x", pady=(12, 0))
        for txt, cmd in (("pausar 1 h", self.pausar), ("desligar check-ins", self.desligar)):
            botao(rod, txt, cmd, "fantasma", pequeno=True).pack(side="left", padx=(0, 6))

        self.atualizar()
        estilizar(self, COR["rotinas"])
        self._posicionar()
        self.lift()
        self.focus_force()
        bipe(self)

    def _botao(self, pai, txt, cmd, destaque=False):
        botao(pai, txt, cmd, "primario" if destaque else "neutro",
              COR["rotinas"]).pack(side="left", padx=(0, 6))

    def _posicionar(self):
        self.update_idletasks()
        x = self.winfo_screenwidth() - self.winfo_width() - 24
        y = self.winfo_screenheight() - self.winfo_height() - 70
        self.geometry(f"+{x}+{max(10, y)}")

    # -- conteúdo
    def atualizar(self, msg=None):
        app = self.app
        h = app.humor()
        foco = app.foco_item()
        tit, tom = core.tom_checkin(h, app.nao_seguidos, foco[1]["titulo"] if foco else None)
        self.l_tit.configure(text=tit)
        self.l_msg.configure(text=msg or tom)
        agora = datetime.now()
        if foco and foco[1]["id"] not in self.evitar and not self.desanimado:
            self.sug = {"tipo": foco[0], "item": foco[1], "motivo": "Foi o que você escolheu focar."}
        else:
            self.sug = core.sugerir(app.dados, h, agora, self.evitar, self.desanimado)
        if self.sug:
            rot = {"tarefas": "Fazer", "rotinas": "Rotina", "planos": "Plano"}[self.sug["tipo"]]
            self.l_sug.configure(text=self.sug["item"]["titulo"], fg=TEXTO)
            self.l_mot.configure(text=f"{rot} · {self.sug['motivo']}", fg=COR[self.sug["tipo"]])
            self.f_sug_bt.pack(fill="x", pady=(8, 0))
        else:
            self.l_sug.configure(text="Nada pendente. Aproveite ou anote algo novo!", fg=COR["rotinas"])
            self.l_mot.configure(text="")
            self.f_sug_bt.pack_forget()
        for w in self.f_humor.winfo_children():
            w.destroy()
        escala_humor(self.f_humor, h, self.mudar_humor, tamanho=9, fundo=COL_BG).pack()

    def _resposta(self):
        if not self.respondeu:
            self.respondeu = True
            return True
        return False

    def fiz(self):
        if self._resposta():
            self.app.nao_seguidos = 0
        self.f_resp.pack_forget()
        for w in self.f_lista.winfo_children():
            w.destroy()
        self.f_lista.pack(fill="x", pady=(10, 0), after=self.l_msg)
        tk.Label(self.f_lista, text="Boa! Marque o que você fez:", font=F_TXT, fg=COR["rotinas"],
                 bg=COL_BG).pack(anchor="w")
        dia = [x for x in core.itens_do_dia(self.app.dados, datetime.now()) if x["tipo"] != "planos"][:7]
        if not dia:
            tk.Label(self.f_lista, text="(sua lista de hoje já está vazia)", font=F_META,
                     fg=MUDO, bg=COL_BG).pack(anchor="w")
        for x in dia:
            l = tk.Label(self.f_lista, text="○  " + encurtar(x["item"]["titulo"], 50), font=F_TXT,
                         fg=TEXTO, bg=COL_BG, cursor="hand2", anchor="w")
            l.pack(anchor="w", pady=1)

            def marcar(e, x=x, l=l):
                if l.cget("text").startswith("○"):
                    self.app.concluir(x["tipo"], x["item"])
                    l.configure(text="✔" + l.cget("text")[1:], fg=COR["rotinas"])
                    self.atualizar(msg="Boa! Marque o que você fez:")
            l.bind("<Button-1>", marcar)
        self.atualizar(msg=" ")
        self._posicionar()

    def fazendo(self):
        """Mostra as tarefas/rotinas do dia; clicar em uma marca como 'fazendo' e fecha."""
        self.f_resp.pack_forget()
        for w in self.f_lista.winfo_children():
            w.destroy()
        self.f_lista.pack(fill="x", pady=(10, 0), after=self.l_msg)
        tk.Label(self.f_lista, text="Qual você está fazendo?", font=F_TXT, fg=COR["rotinas"],
                 bg=COL_BG).pack(anchor="w")
        dia = [x for x in core.itens_do_dia(self.app.dados, datetime.now())
               if x["tipo"] != "planos"][:8]
        dia += [{"tipo": "planos", "item": p} for p in core.ordenar_planos(self.app.dados["planos"])
                if not p.get("feito")][:3]
        if not dia:
            tk.Label(self.f_lista, text="(nada na lista de hoje)", font=F_META, fg=MUDO,
                     bg=COL_BG).pack(anchor="w")
        for x in dia:
            l = tk.Label(self.f_lista, text="▶  " + encurtar(x["item"]["titulo"], 50), font=F_TXT,
                         fg=TEXTO, bg=COL_BG, cursor="hand2", anchor="w")
            l.pack(anchor="w", pady=1)
            l.bind("<Enter>", lambda e, l=l, c=COR[x["tipo"]]: l.configure(fg=c))
            l.bind("<Leave>", lambda e, l=l: l.configure(fg=TEXTO))
            l.bind("<Button-1>", lambda e, x=x: self.fazendo_item(x["tipo"], x["item"]))
        outra = tk.Label(self.f_lista, text="outra coisa (só fechar)", font=F_META, fg=MUDO,
                         bg=COL_BG, cursor="hand2")
        outra.pack(anchor="w", pady=(4, 0))
        outra.bind("<Button-1>", lambda e: self.fazendo_item(None, None))
        self._posicionar()

    def fazendo_item(self, tipo, it):
        self._resposta()
        self.app.nao_seguidos = 0
        if tipo == "tarefas" and core.etapa_tarefa(it) == "aberta":
            self.app.marcar_tarefa(it)  # inicia e vira o foco
        elif tipo:
            self.app.definir_foco(tipo, it)
        self.fechar()

    def voltar_em(self, minutos):
        """Só escolhe o tempo até o próximo check-in; a janela continua aberta."""
        self.intervalo = minutos
        self.app.dados["config"]["checkin_min"] = minutos
        self.app.salvar()
        self._pintar_volta()

    def _pintar_volta(self):
        for m, b in self.b_volta.items():
            sel = m == self.intervalo
            recolorir(b, COR["rotinas"] if sel else CARD, "#111" if sel else TEXTO,
                      fs(9) if sel else F_META)

    def nao(self):
        if self._resposta():
            self.app.nao_seguidos += 1
        self.atualizar()

    def sem_animo(self):
        self._resposta()
        self.desanimado = True
        if self.app.humor() > 3:
            self.app.definir_humor(3)
        musica = self.app.tocar_musica_animo()
        som = f"\n♪ Abri uma música boa pra você: {musica}" if musica else ""
        self.atualizar(msg="Tudo bem, acontece. Começa por algo leve da rotina — "
                           "fazer qualquer coisa pequena já muda o ânimo." + som)

    def mudar_humor(self, v):
        self.app.definir_humor(v)
        if v > 3:
            self.desanimado = False
        self.atualizar()

    def vou_fazer(self):
        if self.sug:
            tipo, it = self.sug["tipo"], self.sug["item"]
            if tipo == "tarefas" and core.etapa_tarefa(it) == "aberta":
                self.app.marcar_tarefa(it)  # inicia e já vira o foco
            else:
                self.app.definir_foco(tipo, it)
        self.fechar()

    def outra(self):
        if self.sug:
            self.evitar.add(self.sug["item"]["id"])
        self.atualizar()

    def ja_fiz(self):
        if self.sug:
            self._resposta()
            self.app.nao_seguidos = 0
            self.app.concluir(self.sug["tipo"], self.sug["item"])
            self.evitar.add(self.sug["item"]["id"])
        self.atualizar(msg="Mandou bem! Próxima:")

    def pausar(self):
        self.app.dados["config"]["pausa_ate"] = (datetime.now() + timedelta(hours=1)).isoformat(
            timespec="minutes")
        self.app.salvar()
        self.fechar()

    def desligar(self):
        self.app.dados["config"]["checkin"] = False
        self.app.salvar()
        self.fechar()

    def fechar(self):
        self.app.checkin_ultimo = datetime.now()
        self.app.checkin_intervalo = self.intervalo
        self.app.checkin_janela = None
        self.destroy()
        self.app.barra_humor.render_status(datetime.now())


# ---------------------------------------------------------------- aplicativo

AJUDA ="""ENTRADA RÁPIDA — digite e aperte Enter

  !                 urgente           Ex.: Pagar boleto ! @18h
  @14:30  @14h      horário
  @hoje  @amanha    data              Ex.: Ligar pro dentista @amanha 9h
  @sex  @25/12      data              Ex.: Reunião @25/12 14:30
  +30m  +2h  +3d    daqui a pouco     Ex.: Tirar o bolo +40m

ROTINAS (qualquer coluna, com #)
  #diario  #util  #fds  #semanal  #mensal  #mensal15
  #seg,qua,sex                        Ex.: Academia #seg,qua,sex @7h

PLANOS: @data vira o prazo          Ex.: Tirar a CNH @30/03

LAZER: cadastre a atividade uma vez; cada clique = +30 min.
  Clicou sem querer? Ctrl+Z ou botão direito → Desfazer.

ATALHOS
  Ctrl+1 a Ctrl+5            ir para a coluna
  F1                         tour pelo aplicativo
  Ctrl+Z                     desfazer exclusão
  Clique no ○                concluir
  Duplo clique               editar
  Botão direito              mais opções
  Clique na barra (planos)   ajustar progresso

  Ctrl+Alt+T                 abre o app de qualquer lugar
                             (pronto para digitar uma tarefa)

BARRA HOJE (topo): Fazer primeiro, depois Rotina (baixa),
  depois Planos (sem prioridade). Clique num item para
  focar nele (▶ AGORA); clique no ✓ para concluir.

HUMOR (rodapé): 0 = desmotivado, 10 = motivado.
CHECK-IN a cada 15 min: pergunta como você está e sugere
  o que fazer. Motivado = cobra mais firme. Desanimado =
  sugere algo leve da rotina. Silencioso das 23h às 7h.

Fechar a janela deixa o app no ícone perto do relógio, e os
lembretes continuam. Para sair de vez: botão direito no ícone
→ Sair. Ative "Iniciar com o Windows" no ⚙."""


class App:
    def __init__(self, root, integ=None):
        self.root = root
        self.integ = integ
        self.dados = core.carregar()
        self.lixeira = []
        self._render_pendente = None
        self._assinaturas = {}
        self._ultimo_minuto = None
        self.checkin_ultimo = datetime.now()
        self.checkin_intervalo = self.intervalo_padrao()
        self.checkin_janela = None
        self.nao_seguidos = 0

        root.title(TITULO)
        root.configure(bg=BG)
        root.minsize(1200, 600)
        definir_icone(root)
        geo = self.dados["config"].get("geometria")
        # 5 colunas: alarga uma vez a janela que foi salva quando eram 4
        if geo and not self.dados["config"].get("geo_5col"):
            self.dados["config"]["geo_5col"] = True
            m = re.match(r"(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$", geo)
            if m and int(m.group(1)) < 1440:
                larg = min(1480, root.winfo_screenwidth() - 40)
                x = max(0, min(int(m.group(3)), root.winfo_screenwidth() - larg))
                geo = f"{larg}x{m.group(2)}+{x}{m.group(4)}"
        root.geometry(geo if geo else "1480x820")
        if self.dados["config"].get("topo"):
            root.attributes("-topmost", True)
        root.protocol("WM_DELETE_WINDOW", self.fechar_janela)
        estilizar(root, BORDA)

        topo = tk.Frame(root, bg=BG)
        topo.pack(fill="x", padx=18, pady=(12, 8))
        tk.Label(topo, text="◆", font=(F, 12), fg=COR["planos"], bg=BG).pack(side="left", padx=(0, 8))
        tk.Label(topo, text=NOME, font=fs(16), fg=TEXTO, bg=BG).pack(side="left")
        tk.Label(topo, text=SUBTITULO, font=F_META, fg=COR["planos"], bg=BG).pack(side="left", padx=(10, 0),
                                                                              pady=(6, 0))
        self.l_data = tk.Label(topo, text="", font=(F, 10), fg=MUDO, bg=BG)
        self.l_data.pack(side="left", padx=14, pady=(5, 0))
        b = self.b_engrenagem = tk.Label(topo, text="⚙", font=(F, 15), fg=MUDO, bg=BG,
                                         cursor="hand2", padx=6)
        b.pack(side="right")
        b.bind("<Button-1>", self.menu_config)
        b.bind("<Enter>", lambda e: b.configure(fg=TEXTO))
        b.bind("<Leave>", lambda e: b.configure(fg=MUDO))

        self.barra_hoje = BarraHoje(self, root)
        self.barra_humor = BarraHumor(self, root)  # empacotada embaixo antes da grade

        grade = tk.Frame(root, bg=BG)
        grade.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self.colunas = {
            "tarefas": Coluna(self, grade, "tarefas", "Fazer", "Urgências e lembretes",
                              "Nova tarefa   ! @14h +30m"),
            "rotinas": Coluna(self, grade, "rotinas", "Rotina", "O que se repete sempre",
                              "Nova rotina   #util @7h"),
            "planos": Coluna(self, grade, "planos", "Planos", "Médio prazo",
                             "Novo plano   @30/03"),
            "lazer": Coluna(self, grade, "lazer", "Lazer", "Cada clique = +30 min",
                            "Nova atividade de lazer"),
            "problemas": Coluna(self, grade, "problemas", "Problemas", "Cada clique = +1 vez hoje",
                                "Novo mau hábito"),
        }
        for i, col in enumerate(self.colunas.values()):
            grade.columnconfigure(i, weight=1, uniform="c")
            col.frame.grid(row=0, column=i, sticky="nsew", padx=6)
        grade.rowconfigure(0, weight=1)

        root.bind_all("<MouseWheel>", self._roda)
        for i, k in enumerate(self.colunas, start=1):
            root.bind_all(f"<Control-Key-{i}>", lambda e, k=k: self.colunas[k].focar())
        root.bind_all("<F1>", lambda e: self.tour())
        root.bind_all("<Control-z>", lambda e: self.desfazer())
        root.bind_all("<Control-Z>", lambda e: self.desfazer())

        self.fechar_dias()
        self.render()
        self.root.after(1500, self.tick)
        self.monitor = pilula.MonitorUso(self)
        if self.integ:
            self.root.after(200, self.ler_fila)

    # -- infraestrutura
    def _roda(self, e):
        w = self.root.winfo_containing(e.x_root, e.y_root)
        while w is not None:
            if w is self.barra_hoje.canvas:
                self.barra_hoje.rolar(e.delta)
                return
            for col in self.colunas.values():
                if w is col.canvas:
                    col.rolar(e.delta)
                    return
            w = w.master

    def salvar(self):
        try:
            core.salvar(self.dados)
        except OSError as ex:
            messagebox.showerror(NOME, f"Não consegui salvar os dados:\n{ex}")

    def mudou(self):
        self.salvar()
        self.render()

    def agendar_render(self):
        if self._render_pendente:
            self.root.after_cancel(self._render_pendente)
        self._render_pendente = self.root.after(120, self.render)

    def _guardar_geometria(self):
        if self.root.state() == "normal":
            self.dados["config"]["geometria"] = self.root.geometry()

    def sair(self):
        self._guardar_geometria()
        self.salvar()
        if self.integ:
            self.integ.parar()
        self.root.destroy()

    def fechar_janela(self):
        """O X esconde na bandeja (lembretes seguem ativos); sem bandeja, sai."""
        if not (self.integ and self.integ.tem_bandeja):
            return self.sair()
        self._guardar_geometria()
        self.salvar()
        self.root.withdraw()
        if not self.dados["config"].get("dica_bandeja"):
            self.dados["config"]["dica_bandeja"] = True
            self.salvar()
            self.integ.notificar(NOME, "Continuo aqui perto do relógio, cuidando dos lembretes. "
                                       f"{integracao.ATALHO_TXT} abre de novo.")

    def mostrar(self):
        self.root.deiconify()
        if self.root.state() == "iconic":
            self.root.state("normal")
        self.root.lift()
        self.root.attributes("-topmost", True)
        if not self.dados["config"].get("topo"):
            self.root.after(150, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()

    def ler_fila(self):
        try:
            while True:
                cmd = self.integ.fila.get_nowait()
                if cmd == "mostrar":
                    self.mostrar()
                elif cmd == "nova":
                    self.mostrar()
                    self.root.after(50, self.colunas["tarefas"].focar)
                elif cmd == "sair":
                    return self.sair()
        except integracao.queue.Empty:
            pass
        self.root.after(200, self.ler_fila)

    def lista(self, chave):
        return self.dados[chave]

    def achar(self, chave, id_):
        return next((x for x in self.dados[chave] if x["id"] == id_), None)

    # -- ações
    def adicionar(self, coluna, texto):
        r = core.criar_item(coluna, texto)
        if not r:
            return False
        destino, item = r
        self.dados[destino].append(item)
        self.mudou()
        if destino != coluna:
            self.piscar(destino)
        return True

    def piscar(self, chave):
        cab = self.colunas[chave].contagem
        cab.configure(fg=TEXTO)
        self.root.after(700, lambda: cab.configure(fg=COR[chave]))

    def excluir(self, chave, id_):
        item = self.achar(chave, id_)
        if item:
            self.dados[chave].remove(item)
            self.lixeira.append((chave, item))
            self.lixeira = self.lixeira[-30:]
            self.mudou()

    def desfazer(self):
        if self.lixeira:
            chave, item = self.lixeira.pop()
            if chave == "lazer_uso":  # clique de lazer sem querer
                return self.desfazer_uso_lazer(item)
            if chave == "problema_vez":
                return self.desfazer_problema(item)
            self.dados[chave].append(item)
            self.mudou()

    def limpar_concluidas(self, chave):
        feitos = [x for x in self.dados[chave] if x.get("feito")]
        for x in feitos:
            self.lixeira.append((chave, x))
        self.dados[chave] = [x for x in self.dados[chave] if not x.get("feito")]
        self.mudou()

    def marcar_tarefa(self, t, valor=None):
        """valor=None: avança uma etapa (○ iniciar → ▶ concluir → ✔ volta).
        True conclui direto; False volta para não iniciada."""
        agora = datetime.now()
        antes, quando_feita = t.get("feito"), t.get("feito_em", "")
        if valor is None:
            if core.avancar_tarefa(t, agora) == "andamento":
                # iniciou: vira o foco do "▶ AGORA"
                self.dados["config"]["foco"] = {"tipo": "tarefas", "id": t["id"],
                                                "desde": agora.isoformat(timespec="seconds")}
        elif valor:
            t.update(feito=True, feito_em=agora.isoformat(timespec="seconds"))
            t.setdefault("iniciado", t["feito_em"])
        else:
            t.update(feito=False, feito_em="", iniciado="")
        if antes and not t.get("feito") and quando_feita:
            core.remover_evento(self.dados, t["id"], quando_feita)  # reabriu: tira o registro
        self.mudou()
        if t.get("feito") and not antes:
            self.evento("tarefas", t, t["feito_em"])

    def marcar_rotina(self, r, valor=None):
        hoje = date.today().isoformat()
        hist = r.setdefault("historico", [])
        feita = hoje in hist
        valor = (not feita) if valor is None else valor
        if valor and not feita:
            hist.append(hoje)
        elif not valor and feita:
            hist.remove(hoje)
            self.dados["eventos"] = [e for e in self.dados.get("eventos", [])
                                     if not (e["id"] == r["id"] and e["t"].startswith(hoje))]
        r["historico"] = sorted(hist)[-400:]
        self.mudou()
        if valor and not feita:
            self.evento("rotinas", r, datetime.now().isoformat(timespec="seconds"))

    # -- mini registro
    def registro_ligado(self, chave):
        return bool(self.dados["config"].get("registro", {}).get(chave))

    def alternar_registro(self, chave):
        reg = self.dados["config"].setdefault("registro", {})
        reg[chave] = not reg.get(chave)
        self.colunas[chave].pintar_registro(reg[chave])
        self.salvar()

    def evento(self, chave, item, t_iso):
        """Um clique que conta: se o ☑ registrar da coluna estiver ligado, abre a caixinha."""
        if self.registro_ligado(chave):
            Registro(self, chave, item, t_iso)

    def ver_registros(self, chave, item):
        VerRegistros(self, chave, item)

    def _item_reg(self, chave, item):
        n = len(core.eventos_do_item(self.dados, item["id"]))
        return (f"Ver registros ({n})…", lambda: self.ver_registros(chave, item))

    def mover(self, de, item, para):
        self.dados[de].remove(item)
        agora = datetime.now().isoformat(timespec="seconds")
        base = {"id": item["id"], "titulo": item["titulo"], "criado": agora}
        if para == "tarefas":
            novo = dict(base, urgente=False, lembrete="", avisado=False,
                        notas=item.get("notas", ""), feito=False, feito_em="")
        elif para == "planos":
            novo = dict(base, prazo="", progresso=0, notas=item.get("notas", ""), feito=False)
        else:
            novo = dict(base, rep={"tipo": "diario"}, hora="", historico=[], avisado_em="")
        self.dados[para].append(novo)
        self.mudou()
        self.piscar(para)

    def copiar_para_tarefa(self, p):
        self.dados["tarefas"].append({
            "id": core.novo_id(), "titulo": p["titulo"], "urgente": False, "lembrete": "",
            "avisado": False, "notas": f"Do plano: {p['titulo']}", "feito": False,
            "feito_em": "", "criado": datetime.now().isoformat(timespec="seconds")})
        self.mudou()
        self.piscar("tarefas")

    # -- humor, foco e check-in
    def humor(self):
        return int(self.dados["config"].get("humor", 5))

    def definir_humor(self, v):
        agora = datetime.now()
        self.dados["config"]["humor"] = v
        hist = self.dados.setdefault("humor_hist", [])
        # mudanças seguidas em menos de 2 min contam como uma só
        if hist and agora - datetime.fromisoformat(hist[-1]["t"]) < timedelta(minutes=2):
            hist.pop()
        hist.append({"t": agora.isoformat(timespec="seconds"), "v": v})
        self.dados["humor_hist"] = hist[-2000:]
        self.mudou()

    def foco_item(self):
        """(tipo, item, desde) do que está em foco, ou None se não houver/já foi feito."""
        f = self.dados["config"].get("foco")
        if not f:
            return None
        it = self.achar(f["tipo"], f["id"])
        if not it or it.get("feito"):
            return None
        if f["tipo"] == "rotinas" and date.today().isoformat() in it.get("historico", []):
            return None
        return f["tipo"], it, datetime.fromisoformat(f["desde"])

    def definir_foco(self, tipo, item):
        self.dados["config"]["foco"] = {"tipo": tipo, "id": item["id"],
                                        "desde": datetime.now().isoformat(timespec="seconds")}
        self.mudou()

    def limpar_foco(self):
        self.dados["config"].pop("foco", None)
        self.mudou()

    def concluir(self, tipo, item):
        if tipo == "tarefas":
            self.marcar_tarefa(item, True)
        elif tipo == "rotinas":
            self.marcar_rotina(item, True)
        else:
            item["progresso"] = min(100, item.get("progresso", 0) + 10)
            item["feito"] = item["progresso"] >= 100
            self.mudou()
            self.evento("planos", item, datetime.now().isoformat(timespec="seconds"))

    def cfg_animo(self):
        c = self.dados["config"].setdefault("animo", {})
        c.setdefault("url", core.ANIMO_URL)
        c.setdefault("musicas", [])
        return c

    def tocar_musica_animo(self, abrir=None):
        """Abre o vídeo de músicas boas numa música sorteada. Retorna o nome mostrado."""
        import webbrowser
        abrir = abrir or webbrowser.open
        c = self.cfg_animo()
        if not c.get("url"):
            return None
        i = core.escolher_musica(c["musicas"], c.get("ultima"))
        if i is None:
            abrir(c["url"])
            return "playlist do começo (cole a descrição no ⚙ para sortear músicas)"
        m = c["musicas"][i]
        c["ultima"] = i
        self.salvar()
        abrir(core.url_no_tempo(c["url"], m["t"]))
        return m["titulo"]

    def status_checkin(self, agora):
        """(texto, [(link, ação)]) para o rodapé."""
        c = self.dados["config"]

        def ligar():
            c["checkin"] = True
            c.pop("pausa_ate", None)
            self.checkin_ultimo = datetime.now()
            self.salvar()
            self.barra_humor.render_status(datetime.now())

        agora_link = ("check-in agora", self.abrir_checkin)
        if not c.get("checkin", True):
            return "Check-ins desligados", [("ligar", ligar)]
        if c.get("pausa_ate") and agora < datetime.fromisoformat(c["pausa_ate"]):
            return (f"Check-ins pausados até {datetime.fromisoformat(c['pausa_ate']).strftime('%H:%M')}",
                    [("retomar", ligar), agora_link])
        if self._noite(agora):
            return "Check-ins em silêncio até 7h", [agora_link]
        falta = self.checkin_intervalo - int((agora - self.checkin_ultimo).total_seconds() // 60)
        return f"Próximo check-in em {max(1, falta)} min", [agora_link]

    def _noite(self, agora):
        return self.dados["config"].get("silencio_noite", True) and (agora.hour >= 23 or agora.hour < 7)

    def abrir_checkin(self):
        if self.checkin_janela and self.checkin_janela.winfo_exists():
            self.checkin_janela.lift()
            return
        self.checkin_janela = CheckIn(self)

    def verificar_checkin(self, agora):
        c = self.dados["config"]
        if not c.get("checkin", True) or self.checkin_janela or self._noite(agora):
            return
        if c.get("pausa_ate"):
            if agora < datetime.fromisoformat(c["pausa_ate"]):
                return
            c.pop("pausa_ate")
        if agora - self.checkin_ultimo >= timedelta(minutes=self.checkin_intervalo):
            self.abrir_checkin()

    def adiar_tarefa(self, t, dt):
        t.update(lembrete=dt.isoformat(timespec="minutes"), avisado=False)
        self.mudou()

    # -- menus
    def _menu(self, itens, e):
        m = tk.Menu(self.root, tearoff=0, bg=CARD, fg=TEXTO, activebackground=CARD_HOVER,
                    activeforeground=TEXTO, font=F_TXT, borderwidth=0)
        for it in itens:
            if it is None:
                m.add_separator()
            else:
                m.add_command(label=it[0], command=it[1])
        m.tk_popup(e.x_root, e.y_root)

    def menu_tarefa(self, t, e):
        agora = datetime.now().replace(second=0, microsecond=0)
        amanha9 = datetime.combine(date.today() + timedelta(days=1), datetime.min.time()).replace(hour=9)
        etapa = core.etapa_tarefa(t)
        etapas = {"aberta": [("▶ Iniciar", lambda: self.marcar_tarefa(t)),
                             ("✔ Concluir direto", lambda: self.marcar_tarefa(t, True))],
                  "andamento": [("✔ Concluir", lambda: self.marcar_tarefa(t, True)),
                                ("○ Voltar para não iniciada", lambda: self.marcar_tarefa(t, False))],
                  "feita": [("○ Reabrir", lambda: self.marcar_tarefa(t, False))]}[etapa]
        self._menu(etapas + [
            None,
            ("Editar…", lambda: EditarTarefa(self, t)),
            ("Remover urgência" if t.get("urgente") else "Marcar como urgente",
             lambda: (t.update(urgente=not t.get("urgente")), self.mudou())),
            None,
            ("Lembrar daqui a 1 hora", lambda: self.adiar_tarefa(t, agora + timedelta(hours=1))),
            ("Lembrar amanhã às 9h", lambda: self.adiar_tarefa(t, amanha9)),
            ("Tirar lembrete", lambda: (t.update(lembrete="", avisado=False), self.mudou())),
            None,
            ("Mover para Rotina", lambda: self.mover("tarefas", t, "rotinas")),
            ("Mover para Planos", lambda: self.mover("tarefas", t, "planos")),
            None,
            self._item_reg("tarefas", t),
        ], e)

    def menu_rotina(self, r, e):
        self._menu([
            ("Editar…", lambda: EditarRotina(self, r)),
            None,
            ("Mover para Fazer", lambda: self.mover("rotinas", r, "tarefas")),
            ("Mover para Planos", lambda: self.mover("rotinas", r, "planos")),
            None,
            self._item_reg("rotinas", r),
        ], e)

    def menu_plano(self, p, e):
        def prog(n):
            p["progresso"] = max(0, min(100, p.get("progresso", 0) + n))
            p["feito"] = p["progresso"] >= 100
            self.mudou()
        self._menu([
            ("Editar…", lambda: EditarPlano(self, p)),
            ("+10% de progresso", lambda: prog(10)),
            ("−10% de progresso", lambda: prog(-10)),
            None,
            ("Criar tarefa a partir deste plano", lambda: self.copiar_para_tarefa(p)),
            ("Mover para Fazer", lambda: self.mover("planos", p, "tarefas")),
            None,
            self._item_reg("planos", p),
        ], e)

    def menu_config(self, e):
        m = tk.Menu(self.root, tearoff=0, bg=CARD, fg=TEXTO, activebackground=CARD_HOVER,
                    activeforeground=TEXTO, font=F_TXT, selectcolor=TEXTO)
        v_ini = tk.BooleanVar(value=inicio_ativo())
        v_topo = tk.BooleanVar(value=bool(self.dados["config"].get("topo")))

        def alt_inicio():
            try:
                definir_inicio(v_ini.get())
            except OSError as ex:
                messagebox.showerror(NOME, f"Não consegui alterar a inicialização:\n{ex}")

        def alt_topo():
            self.dados["config"]["topo"] = v_topo.get()
            self.root.attributes("-topmost", v_topo.get())
            self.salvar()

        m.add_command(label=f"{NOME} {__version__} — {SUBTITULO}", state="disabled")
        m.add_separator()
        m.add_command(label="Ajuda: tour pelo aplicativo (5 etapas)   F1", command=self.tour)
        m.add_command(label="Ajuda: atalhos e entrada rápida…", command=self.ajuda)
        m.add_separator()
        m.add_command(label="Exportar configurações…", command=self.exportar_config)
        m.add_command(label="Importar configurações…", command=self.importar_config)
        m.add_separator()
        m.add_checkbutton(label="Iniciar com o Windows", variable=v_ini, command=alt_inicio)
        m.add_checkbutton(label="Sempre por cima das outras janelas", variable=v_topo, command=alt_topo)
        v_chk = tk.BooleanVar(value=self.dados["config"].get("checkin", True))
        v_noite = tk.BooleanVar(value=self.dados["config"].get("silencio_noite", True))

        def alt(chave, var):
            self.dados["config"][chave] = var.get()
            if chave == "checkin" and var.get():
                self.checkin_ultimo = datetime.now()
                self.dados["config"].pop("pausa_ate", None)
            self.salvar()
            self.barra_humor.render_status(datetime.now())

        m.add_separator()
        m.add_checkbutton(label=f"Check-in a cada {self.intervalo_padrao()} min", variable=v_chk,
                          command=lambda: alt("checkin", v_chk))
        m.add_checkbutton(label="Silêncio à noite (23h–7h)", variable=v_noite,
                          command=lambda: alt("silencio_noite", v_noite))
        m.add_command(label="Músicas para quando estiver desanimado…",
                      command=lambda: EditarMusicas(self))
        m.add_separator()
        m.add_command(label="Abrir pasta dos dados", command=lambda: plataforma.abrir_pasta(core.pasta_dados()))
        m.add_command(label="Abrir relatórios (dias fechados)", command=self.abrir_relatorios)
        m.add_separator()
        m.add_command(label="Sair de vez (desliga os lembretes)", command=self.sair)
        v_pil = tk.BooleanVar(value=self.monitor.visivel())
        m.add_separator()
        m.add_checkbutton(label="Mostrar indicador de uso do Claude", variable=v_pil,
                          command=lambda: self.monitor.definir_visivel(v_pil.get()))
        m.add_command(label="Calibrar indicador do Claude…", command=self.monitor.abrir_calibrar)
        m._vars = (v_ini, v_topo, v_chk, v_noite, v_pil)  # mantém as variáveis vivas
        m.tk_popup(e.x_root, e.y_root)

    # -- configurações: exportar / importar
    def exportar_config(self):
        hoje = date.today().strftime("%Y-%m-%d")
        arq = filedialog.asksaveasfilename(
            parent=self.root, title="Exportar configurações do Sentinela", defaultextension=".json",
            initialfile=f"Sentinela-configuracoes-{hoje}.json",
            filetypes=[("Configurações do Sentinela", "*.json"), ("Todos os arquivos", "*.*")])
        if not arq:
            return
        self._guardar_geometria()
        conteudo = core.exportar_config(self.dados, iniciar_windows=inicio_ativo())
        try:
            with open(arq, "w", encoding="utf-8") as f:
                json.dump(conteudo, f, ensure_ascii=False, indent=2)
        except OSError as ex:
            return messagebox.showerror(NOME, f"Não consegui salvar o arquivo:\n{ex}", parent=self.root)
        messagebox.showinfo(NOME, f"Configurações exportadas ({len(conteudo['config'])} itens).\n\n"
                                  "Suas tarefas não vão no arquivo, só as preferências.", parent=self.root)

    def importar_config(self):
        arq = filedialog.askopenfilename(
            parent=self.root, title="Importar configurações do Sentinela",
            filetypes=[("Configurações do Sentinela", "*.json"), ("Todos os arquivos", "*.*")])
        if not arq:
            return
        try:
            with open(arq, encoding="utf-8-sig") as f:
                conteudo = json.load(f)
            previa = core.importar_config({"config": {}}, conteudo)  # só valida
        except (OSError, ValueError) as ex:
            return messagebox.showerror(NOME, f"Não consegui importar:\n{ex}", parent=self.root)
        if not messagebox.askyesno(
                NOME, f"Aplicar {len(previa)} configurações deste arquivo?\n\n"
                      "Isso substitui as preferências atuais. Suas tarefas, rotinas e planos não mudam.",
                parent=self.root):
            return
        aplicadas = core.importar_config(self.dados, conteudo)
        cfg = self.dados["config"]
        # efeitos imediatos
        self.root.attributes("-topmost", bool(cfg.get("topo")))
        for chave, col in self.colunas.items():
            col.pintar_registro(self.registro_ligado(chave))
        self.checkin_intervalo = self.intervalo_padrao()
        if "geometria" in aplicadas and self.root.state() == "normal":
            self.root.geometry(cfg["geometria"])
        if isinstance(conteudo.get("iniciar_windows"), bool):
            try:
                definir_inicio(conteudo["iniciar_windows"])
            except OSError:
                pass
        self.salvar()
        self.monitor.definir_visivel(self.monitor.visivel())
        self.redesenhar_tudo()
        messagebox.showinfo(NOME, f"Pronto: {len(aplicadas)} configurações aplicadas.", parent=self.root)

    # -- ajuda
    def tour(self, _e=None):
        self.mostrar()
        self.root.update()
        c = self.colunas
        Tour(self.root, [
            Etapa("Barra HOJE",
                  "O resumo do seu dia. À esquerda, quantas coisas já foram feitas e quantas faltam. "
                  "À direita, o ▶ AGORA mostra no que você está focado. Embaixo ficam os itens do dia "
                  "em ordem de prioridade: clique num item para focar nele, no ▶ para iniciar e no ✓ "
                  "para concluir. Role com a roda do mouse.",
                  COR["planos"], lambda: [self.barra_hoje.frame]),
            Etapa("Entrada rápida",
                  "Cada coluna tem uma caixa assim: digite e aperte Enter. Marcadores ajudam:\n"
                  "!  urgente     @14h  horário     @amanha  @sex  @25/12  data\n"
                  "+30m  daqui a pouco     #seg,qua,sex  vira rotina\n"
                  "Ctrl+1 a Ctrl+5 pulam direto para a caixa de cada coluna.",
                  COR["tarefas"], lambda: [c["tarefas"].caixa]),
            Etapa("Fazer, Rotina e Planos",
                  "Fazer: urgências e lembretes — o círculo avança ○ → ▶ iniciar → ✔ concluir. "
                  "Rotina: o que se repete (todo dia, dias da semana, mensal). "
                  "Planos: médio prazo, com prazo e barra de progresso (clique na barra para ajustar).\n"
                  "Duplo clique edita, botão direito abre mais opções, e o ☐ ✎ no título liga o "
                  "registro, que classifica cada clique.",
                  COR["rotinas"], lambda: [c["tarefas"].frame, c["rotinas"].frame, c["planos"].frame]),
            Etapa("Lazer e Problemas",
                  "Lazer: cadastre a atividade uma vez; cada clique no cartão soma 30 min. "
                  "Problemas: maus hábitos; cada clique conta +1 vez hoje, com comparação com ontem "
                  "e um mini-gráfico de 7 dias.\nClicou sem querer? Ctrl+Z desfaz.",
                  COR["lazer"], lambda: [c["lazer"].frame, c["problemas"].frame]),
            Etapa("Humor, check-in e a engrenagem",
                  "No rodapé, diga como você está de 0 a 10. O check-in aparece de tempos em tempos, "
                  "pergunta como vai e sugere o que fazer — mais firme quando você está motivado, "
                  "mais leve quando está desanimado.\n"
                  "Na engrenagem ⚙ ficam a ajuda (este tour volta com F1), exportar e importar suas "
                  "configurações e as outras opções. Fechar no X deixa o Sentinela perto do relógio; "
                  "Ctrl+Alt+T abre de qualquer lugar.",
                  COR["problemas"], lambda: [self.barra_humor.frame], lambda: [self.b_engrenagem]),
        ])

    def ajuda(self, _e=None):
        d = tk.Toplevel(self.root)
        d.title("Como usar")
        d.configure(bg=COL_BG)
        d.transient(self.root)
        d.resizable(False, False)
        tk.Label(d, text=AJUDA, font=F_MONO, fg=TEXTO, bg=COL_BG, justify="left"
                 ).pack(padx=22, pady=18)
        d.bind("<Escape>", lambda e: d.destroy())
        estilizar(d, COR["planos"])
        d.focus_set()

    # -- desenho
    def render(self):
        self._render_pendente = None
        agora = datetime.now()
        hoje = agora.date()
        self.l_data.configure(text=f"{core.DIAS_CURTOS[hoje.weekday()]}, {hoje.strftime('%d/%m/%Y')}")
        minuto = agora.strftime("%Y%m%d%H%M")
        foco = self.dados["config"].get("foco")
        # só redesenha o que mudou: clicar num cartão não refaz as outras colunas
        if self._mudou("hoje", self.dados["tarefas"], self.dados["rotinas"], self.dados["planos"],
                       foco, minuto):
            self.barra_hoje.render(agora)
        self.barra_humor.render(agora)
        for chave, func, arg in (("tarefas", self._render_tarefas, agora),
                                 ("rotinas", self._render_rotinas, hoje),
                                 ("planos", self._render_planos, hoje),
                                 ("lazer", self._render_lazer, agora),
                                 ("problemas", self._render_problemas, hoje)):
            col = self.colunas[chave]
            if self._mudou(chave, self.dados.get(chave), minuto, col.largura):
                func(arg)
                col.trocar()

    def _mudou(self, chave, *partes):
        assin = json.dumps(partes, sort_keys=True, default=str)
        if self._assinaturas.get(chave) == assin:
            return False
        self._assinaturas[chave] = assin
        return True

    def redesenhar_tudo(self):
        self._assinaturas.clear()
        self.render()

    # -- problemas (maus hábitos): contar quantas vezes por dia
    def _render_problemas(self, hoje):
        col = self.colunas["problemas"]
        col.limpar_lista()
        col.mostrar_limpar(False)
        itens = self.dados.setdefault("problemas", [])
        tot_hoje = sum(core.vezes_no_dia(p, hoje) for p in itens)
        tot_ontem = sum(core.vezes_no_dia(p, hoje - timedelta(days=1)) for p in itens)
        col.contagem.configure(text=f"hoje {tot_hoje}×" if itens else "")
        if not itens:
            col.vazio("Anote seus maus hábitos.\nCada clique conta +1 vez hoje.\n"
                      "Ex.: Celular na cama, Adiar tarefa")
            return
        comp = ("" if tot_hoje == tot_ontem else
                ("  ▲" if tot_hoje > tot_ontem else "  ▼"))
        col.secao(f"Hoje {tot_hoje}×  ·  ontem {tot_ontem}×{comp}")
        cor = COR["problemas"]
        for it in itens:
            n_hoje, n_ontem, media = core.problema_resumo(it, hoje)
            c = tk.Frame(col.lista, bg=CARD, cursor="hand2", highlightthickness=1,
                         highlightbackground=BORDA)
            c.pack(fill="x", padx=4, pady=3)
            if n_hoje:
                tk.Frame(c, bg=cor, width=3).pack(side="left", fill="y")
            lado = tk.Frame(c, bg=CARD)
            lado.pack(side="right", padx=(2, 10), pady=6)
            num = tk.Label(lado, text=f"{n_hoje}×", font=fs(15),
                           fg=cor if n_hoje else MUDO, bg=CARD)
            num.pack()
            mais = tk.Label(lado, text="+1", font=fs(10), fg="#111", bg=cor,
                            padx=10, pady=1, cursor="hand2")
            mais.pack(pady=(2, 0))
            meio = tk.Frame(c, bg=CARD)
            meio.pack(side="left", fill="x", expand=True, padx=(10, 4), pady=7)
            larg = max(70, col.largura - 110)
            tk.Label(meio, text=it["titulo"], font=F_TXT, fg=TEXTO, bg=CARD, anchor="w",
                     justify="left", wraplength=larg).pack(fill="x")
            meta = f"ontem {n_ontem}×  ·  média {core.fmt_media(media)}/dia"
            tk.Label(meio, text=meta, font=F_META, fg=MUDO, bg=CARD, anchor="w",
                     justify="left", wraplength=larg).pack(fill="x")
            # mini-gráfico: 7 dias (hoje à direita)
            dias = core.ultimos_dias(it, hoje, 7)
            g = tk.Canvas(meio, width=7 * 9, height=16, bg=CARD, highlightthickness=0)
            g.pack(anchor="w", pady=(3, 0))
            topo = max(dias) or 1
            for i, v in enumerate(dias):
                h = 2 + round(13 * v / topo) if v else 1
                g.create_rectangle(i * 9, 16 - h, i * 9 + 6, 16, width=0,
                                   fill=(cor if i == 6 else "#8a3a44") if v else LINHA)
            pular = (mais,) + ((c.winfo_children()[0],) if n_hoje else ())
            col.realce(c, pular)
            ligar(c, "<Button-1>", lambda e, it=it: self.marcar_problema(it))
            ligar(c, "<Button-3>", lambda e, it=it: self.menu_problema(it, e))

    def marcar_problema(self, it):
        t = datetime.now().isoformat(timespec="seconds")
        it.setdefault("ocorrencias", []).append(t)
        self.lixeira.append(("problema_vez", it))
        self.lixeira = self.lixeira[-30:]
        self.mudou()
        self.piscar("problemas")
        self.evento("problemas", it, t)

    def desfazer_problema(self, it):
        if it.get("ocorrencias"):
            core.remover_evento(self.dados, it["id"], it["ocorrencias"].pop())
            self.mudou()

    def menu_problema(self, it, e):
        n = core.vezes_no_dia(it, date.today())
        itens = []
        if n:
            itens.append((f"Desfazer última vez (hoje: {n}×)", lambda: self.desfazer_problema(it)))
        itens += [("Renomear…", lambda: EditarLazer(self, it, "problemas")), None,
                  self._item_reg("problemas", it), ("Excluir", lambda: self.excluir("problemas", it["id"]))]
        self._menu(itens, e)

    def intervalo_padrao(self):
        m = self.dados["config"].get("checkin_min", INTERVALO_CHECKIN)
        return m if m in OPCOES_VOLTA else INTERVALO_CHECKIN

    def abrir_relatorios(self):
        p = os.path.join(core.pasta_dados(), "relatorios")
        os.makedirs(p, exist_ok=True)
        plataforma.abrir_pasta(p)

    def fechar_dias(self):
        """Fecha os dias que já terminaram: resumo em dados.json + relatorios/."""
        novos = core.fechar_dias(self.dados, date.today())
        if novos:
            self.salvar()
            try:
                core.gravar_relatorio(novos, os.path.join(core.pasta_dados(), "relatorios"))
            except OSError:
                pass  # o resumo já está no dados.json; o arquivo é só uma cópia

    def _render_lazer(self, agora):
        col = self.colunas["lazer"]
        col.limpar_lista()
        col.mostrar_limpar(False)
        itens = self.dados.setdefault("lazer", [])
        mh, ms = core.lazer_total(itens, agora)
        col.contagem.configure(text=f"hoje {core.fmt_duracao(mh)}" if mh else "")
        if not itens:
            col.vazio("Cadastre o que você faz para relaxar.\nCada clique marca +30 min.\n"
                      "Ex.: Videogame, YouTube, Série")
            return
        col.secao(f"Hoje {core.fmt_duracao(mh)}  ·  semana {core.fmt_duracao(ms)}")
        cor = COR["lazer"]
        for it in itens:
            hoje_n, sem_n = core.lazer_contagem(it, agora)
            c = tk.Frame(col.lista, bg=CARD, cursor="hand2", highlightthickness=1,
                         highlightbackground=BORDA)
            c.pack(fill="x", padx=4, pady=3)
            mais = tk.Label(c, text=f"+{core.LAZER_MIN} min", font=fs(9), fg="#111",
                            bg=cor, padx=8, pady=3, cursor="hand2")
            mais.pack(side="right", padx=(4, 10))
            meio = tk.Frame(c, bg=CARD)
            meio.pack(side="left", fill="x", expand=True, padx=(12, 4), pady=7)
            tk.Label(meio, text=it["titulo"], font=F_TXT, fg=TEXTO, bg=CARD, anchor="w",
                     justify="left", wraplength=max(80, col.largura - 130)).pack(fill="x")
            if hoje_n:
                meta = (f"{'●' * min(hoje_n, 8)}{'+' if hoje_n > 8 else ''}  hoje {hoje_n}× · "
                        f"{core.fmt_duracao(hoje_n * core.LAZER_MIN)}")
                cor_meta = cor
            else:
                meta, cor_meta = "ainda não hoje", MUDO
            if sem_n:
                meta += f"  ·  semana {core.fmt_duracao(sem_n * core.LAZER_MIN)}"
            tk.Label(meio, text=meta, font=F_META, fg=cor_meta, bg=CARD, anchor="w", justify="left",
                     wraplength=max(80, col.largura - 130)).pack(fill="x")
            col.realce(c, (mais,))
            ligar(c, "<Button-1>", lambda e, it=it: self.usar_lazer(it))
            ligar(c, "<Button-3>", lambda e, it=it: self.menu_lazer(it, e))

    def usar_lazer(self, it):
        t = datetime.now().isoformat(timespec="seconds")
        it.setdefault("usos", []).append(t)
        self.lixeira.append(("lazer_uso", it))
        self.lixeira = self.lixeira[-30:]
        self.mudou()
        self.piscar("lazer")
        self.evento("lazer", it, t)

    def desfazer_uso_lazer(self, it):
        if it.get("usos"):
            core.remover_evento(self.dados, it["id"], it["usos"].pop())
            self.mudou()

    def menu_lazer(self, it, e):
        hoje_n, _ = core.lazer_contagem(it, datetime.now())
        itens = []
        if it.get("usos"):
            itens.append((f"Desfazer último uso (hoje: {hoje_n}×)", lambda: self.desfazer_uso_lazer(it)))
        itens += [("Renomear…", lambda: EditarLazer(self, it)), None,
                  self._item_reg("lazer", it), ("Excluir", lambda: self.excluir("lazer", it["id"]))]
        self._menu(itens, e)

    def _render_tarefas(self, agora):
        col = self.colunas["tarefas"]
        col.limpar_lista()
        ts = sorted(self.dados["tarefas"], key=lambda t: (
            t.get("feito", False), -core.pontuar_tarefa(t, agora), t.get("criado", "")))
        abertas = [t for t in ts if not t.get("feito")]
        feitas = [t for t in ts if t.get("feito")]
        urg = sum(1 for t in abertas if t.get("urgente"))
        col.contagem.configure(text=f"{len(abertas)} abertas" + (f" · {urg} urgente{'s' if urg > 1 else ''}" if urg else ""))
        col.mostrar_limpar(bool(feitas))
        if not ts:
            col.vazio("Nada pendente.\nDigite acima e aperte Enter.")
        for t in ts:
            meta, cor = [], MUDO
            if t.get("lembrete"):
                dt = datetime.fromisoformat(t["lembrete"])
                meta.append("⏰ " + core.fmt_quando(dt, agora))
                if not t.get("feito"):
                    if dt <= agora:
                        meta.append("atrasado")
                        cor = VERMELHO
                    elif dt - agora < timedelta(hours=2):
                        cor = AMARELO
            if t.get("urgente") and not t.get("feito"):
                meta.insert(0, "URGENTE")
                cor = VERMELHO if cor == MUDO else cor
            parada = core.dias_parada(t, agora)
            if parada >= 2 and core.etapa_tarefa(t) == "aberta":
                meta.append(f"parada há {parada} dias")
                cor = AMARELO if cor == MUDO else cor
            if t.get("notas"):
                meta.append("✎")
            andamento = core.etapa_tarefa(t) == "andamento"
            if andamento:
                meta.insert(0, "▶ EM ANDAMENTO " + core.tempo_em_andamento(t, agora))
                cor = COR["tarefas"] if cor == MUDO else cor
            col.cartao(t["titulo"], "  ·  ".join(meta), cor, feito=t.get("feito"),
                       andamento=andamento,
                       marcador=VERMELHO if t.get("urgente") and not t.get("feito") else None,
                       ao_marcar=lambda t=t: self.marcar_tarefa(t),
                       ao_editar=lambda t=t: EditarTarefa(self, t),
                       ao_menu=lambda e, t=t: self.menu_tarefa(t, e))

    def _render_rotinas(self, hoje):
        col = self.colunas["rotinas"]
        col.limpar_lista()
        col.mostrar_limpar(False)
        rs = self.dados["rotinas"]
        iso = hoje.isoformat()
        de_hoje = [r for r in rs if core.rotina_no_dia(r["rep"], hoje)]
        outras = [r for r in rs if not core.rotina_no_dia(r["rep"], hoje)]
        pend = sorted([r for r in de_hoje if iso not in r.get("historico", [])],
                      key=lambda r: (r.get("hora") or "99", r["titulo"].lower()))
        feitas = [r for r in de_hoje if iso in r.get("historico", [])]
        col.contagem.configure(text=f"{len(feitas)}/{len(de_hoje)} hoje" if de_hoje else "")
        if not rs:
            col.vazio("Nenhuma rotina ainda.\nEx.: Academia #seg,qua,sex @7h")
            return
        if de_hoje:
            col.secao("Hoje")
        for r in pend + feitas:
            meta = [core.descrever_rep(r["rep"])]
            if r.get("hora"):
                meta.append("⏰ " + r["hora"])
            seq = core.sequencia(r, hoje)
            if seq >= 2:
                meta.append(f"{seq} seguidas")
            col.cartao(r["titulo"], "  ·  ".join(meta), feito=iso in r.get("historico", []),
                       ao_marcar=lambda r=r: self.marcar_rotina(r),
                       ao_editar=lambda r=r: EditarRotina(self, r),
                       ao_menu=lambda e, r=r: self.menu_rotina(r, e))
        if outras:
            col.secao("Outros dias")
            outras.sort(key=lambda r: core.proxima_ocorrencia(r["rep"], hoje) or date.max)
            for r in outras:
                prox = core.proxima_ocorrencia(r["rep"], hoje)
                meta = [core.descrever_rep(r["rep"])]
                if prox:
                    meta.append("próxima: " + ("amanhã" if prox == hoje + timedelta(days=1)
                                               else f"{core.DIAS_CURTOS[prox.weekday()]} {prox.strftime('%d/%m')}"))
                col.cartao(r["titulo"], "  ·  ".join(meta), apagado=True,
                           ao_editar=lambda r=r: EditarRotina(self, r),
                           ao_menu=lambda e, r=r: self.menu_rotina(r, e))

    def _render_planos(self, hoje):
        col = self.colunas["planos"]
        col.limpar_lista()
        ps = core.ordenar_planos(self.dados["planos"])
        abertos = [p for p in ps if not p.get("feito")]
        col.contagem.configure(text=f"{len(abertos)} em andamento" if abertos else "")
        col.mostrar_limpar(any(p.get("feito") for p in ps))
        if not ps:
            col.vazio("Sem planos ainda.\nEx.: Tirar a CNH @30/03")
        for p in ps:
            meta, cor = [f"{p.get('progresso', 0)}%"], MUDO
            if p.get("prazo") and not p.get("feito"):
                txt, estado = core.fmt_prazo(date.fromisoformat(p["prazo"]), hoje)
                meta.append(txt)
                cor = {"atrasado": VERMELHO, "perto": AMARELO}.get(estado, MUDO)
            if p.get("notas"):
                meta.append("✎")

            def set_prog(v, p=p):
                subiu = v > p.get("progresso", 0)
                p["progresso"] = v
                p["feito"] = v >= 100
                self.mudou()
                if subiu:
                    self.evento("planos", p, datetime.now().isoformat(timespec="seconds"))

            def marcar(p=p):
                p["feito"] = not p.get("feito")
                if p["feito"]:
                    p["progresso"] = 100
                elif p.get("progresso", 0) >= 100:
                    p["progresso"] = 90
                self.mudou()
                if p["feito"]:
                    self.evento("planos", p, datetime.now().isoformat(timespec="seconds"))

            col.cartao(p["titulo"], "  ·  ".join(meta), cor, feito=p.get("feito"),
                       progresso=p.get("progresso", 0), ao_progresso=set_prog,
                       ao_marcar=marcar,
                       ao_editar=lambda p=p: EditarPlano(self, p),
                       ao_menu=lambda e, p=p: self.menu_plano(p, e))

    # -- relógio
    def tick(self):
        agora = datetime.now()
        try:
            self.verificar_lembretes(agora)
            self.verificar_checkin(agora)
            minuto = agora.strftime("%Y%m%d%H%M")
            if minuto != self._ultimo_minuto:
                if self._ultimo_minuto and minuto[:8] != self._ultimo_minuto[:8]:
                    self.fechar_dias()  # virou o dia: salva o resumo de ontem
                self._ultimo_minuto = minuto
                if not self._render_pendente:
                    self.render()
        finally:
            self.root.after(15000, self.tick)

    def verificar_lembretes(self, agora):
        mudou = False
        for t in self.dados["tarefas"]:
            if t.get("feito") or t.get("avisado") or not t.get("lembrete"):
                continue
            dt = datetime.fromisoformat(t["lembrete"])
            if dt <= agora and t["id"] not in Aviso.abertos:
                t["avisado"] = True
                mudou = True
                Aviso(self, "tarefas", t, core.fmt_quando(dt, agora))
        hoje = agora.date()
        iso = hoje.isoformat()
        for r in self.dados["rotinas"]:
            adiado = r.get("adiado_ate")
            if adiado and iso not in r.get("historico", []):
                dt = datetime.fromisoformat(adiado)
                if dt <= agora and r["id"] not in Aviso.abertos:
                    r.pop("adiado_ate")
                    mudou = True
                    Aviso(self, "rotinas", r, f"adiado para {dt.strftime('%H:%M')}")
                continue
            if not r.get("hora") or r.get("avisado_em") == iso:
                continue
            if not core.rotina_no_dia(r["rep"], hoje) or iso in r.get("historico", []):
                continue
            if agora.strftime("%H:%M") >= r["hora"] and r["id"] not in Aviso.abertos:
                r["avisado_em"] = iso
                mudou = True
                Aviso(self, "rotinas", r, f"hoje {r['hora']}")
        if mudou:
            self.salvar()


# ---------------------------------------------------------------- início

def main():
    if not plataforma.instancia_unica(TITULO):
        return
    plataforma.migrar_inicio(__file__)
    plataforma.preparar_processo()
    integ = integracao.Integracao(recurso("icone.ico"), NOME)
    integ.iniciar()
    root = tk.Tk()
    App(root, integ)
    root.mainloop()
    integ.parar()


if __name__ == "__main__":
    main()
