"""Testa bandeja, atalho global e o aviso entre instâncias com dados temporários.

Uso: python tests/fumaca_bandeja.py   (abre e fecha janelas sozinho por ~5 s)
"""
import ctypes
import os
import subprocess
import sys
import tempfile

os.environ["APPDATA"] = tempfile.mkdtemp()
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import tkinter as tk  # noqa: E402
import app as A  # noqa: E402
import integracao  # noqa: E402

resultados = {}
integ = integracao.Integracao(os.path.join(RAIZ, "icone.ico"), A.NOME)
integ.iniciar()
resultados["bandeja"] = integ.tem_bandeja
resultados["atalho registrado"] = integ.atalho_ok
root = tk.Tk()
a = A.App(root, integ)
root.update()


def passo1():  # fechar no X -> esconde
    a.fechar_janela()
    root.update()
    resultados["X esconde (não sai)"] = root.state() == "withdrawn"
    # lembrete com a janela escondida
    a.adicionar("tarefas", "teste lembrete")
    a.dados["tarefas"][-1].update(lembrete="2000-01-01T00:00", avisado=False)
    a.verificar_lembretes(A.datetime.now())
    root.update()
    av = next(iter(A.Aviso.abertos.values()), None)
    resultados["aviso aparece escondido"] = bool(av and av.winfo_viewable())
    if av:
        av.fechar()
    # outra "instância" pede para mostrar
    subprocess.run([sys.executable, "-c",
                    "import sys; sys.path.insert(0, r'%s'); import plataforma; "
                    "sys.exit(0 if plataforma.avisar_instancia_aberta() else 1)" % RAIZ])
    root.after(800, passo2)


def passo2():
    resultados["2ª instância mostra janela"] = root.state() == "normal"
    root.withdraw()
    # simula Ctrl+Alt+T
    u = ctypes.windll.user32
    for vk in (0x11, 0x12, 0x54):
        u.keybd_event(vk, 0, 0, 0)
    for vk in (0x54, 0x12, 0x11):
        u.keybd_event(vk, 0, 2, 0)
    root.after(800, passo3)


def passo3():
    resultados["Ctrl+Alt+T mostra janela"] = root.state() == "normal"
    resultados["foco na entrada de tarefas"] = root.focus_get() is a.colunas["tarefas"].entrada
    integ.fila.put("sair")
    root.after(600, lambda: root.winfo_exists() and root.destroy())


root.after(300, passo1)
root.mainloop()
ok = True
for k, v in resultados.items():
    print(("OK   " if v else "FALHA"), k)
    ok &= bool(v)
sys.exit(0 if ok else 1)
