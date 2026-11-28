"""Tour (5 etapas) e exportar/importar configurações, com dados temporários.

Uso: python tests/fumaca_tour.py [pasta_das_capturas]
"""
import json
import os
import sys
import tempfile
import time

tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = tmp
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = sys.argv[1] if len(sys.argv) > 1 else tmp
os.makedirs(OUT, exist_ok=True)

import tkinter as tk  # noqa: E402
from PIL import ImageGrab  # noqa: E402
import app as A  # noqa: E402

A.plataforma.preparar_processo()
A.definir_inicio = lambda v: None  # o teste não mexe no registro do Windows
A.inicio_ativo = lambda: False
root = tk.Tk()
a = A.App(root)
for col, txt in [("tarefas", "Pagar boleto da luz ! @18h"), ("tarefas", "Ligar pro dentista"),
                 ("rotinas", "Beber 2L de água #diario"), ("planos", "Tirar a CNH @30/03"),
                 ("lazer", "Videogame"), ("problemas", "Celular na cama")]:
    a.adicionar(col, txt)
root.geometry("1480x800+20+40")
root.update()

# --- tour: 5 etapas, captura cada uma (só a janela + balão, recortando o que é do app)
a.tour()
t = A.Tour.aberto
assert t and len(t.etapas) == 5
b0 = t.balao
for _ in range(10):
    root.update()
    time.sleep(0.06)
assert t.balao is b0, "balão está sendo recriado sem parar"
assert b0.winfo_rooty() > t.molduras[0].winfo_rooty(), "balão deveria ficar abaixo da barra HOJE"


def captura(nome):
    root.update()
    time.sleep(0.4)
    root.update()
    b = t.balao
    x0, y0 = root.winfo_rootx(), root.winfo_rooty()
    x1, y1 = x0 + root.winfo_width(), y0 + root.winfo_height()
    bx, by = b.winfo_rootx(), b.winfo_rooty()
    assert x0 <= bx and bx + b.winfo_width() <= x1 + 40 and y0 - 40 <= by, (nome, bx, by)
    try:
        ImageGrab.grab((x0, y0, x1, y1)).save(os.path.join(OUT, nome))  # só a janela do app
    except OSError:
        pass


for i in range(5):
    assert t.i == i
    assert len(t.molduras) == (2 if i == 4 else 1)  # áreas destacadas
    captura(f"tour_{i + 1}.png")
    t.proxima()
assert A.Tour.aberto is None and not t.molduras and t.balao is None

# voltar e Esc
a.tour()
t = A.Tour.aberto
t.proxima(); t.anterior()
assert t.i == 0
t.fechar()
assert A.Tour.aberto is None

# --- exportar / importar
arq = os.path.join(tmp, "cfg.json")
a.dados["config"].update(checkin_min=30, topo=False, registro={"lazer": True})
A.filedialog.asksaveasfilename = lambda **k: arq
A.filedialog.askopenfilename = lambda **k: arq
A.messagebox.showinfo = lambda *x, **k: None
A.messagebox.askyesno = lambda *x, **k: True
a.exportar_config()
conteudo = json.load(open(arq, encoding="utf-8"))
assert conteudo["config"]["checkin_min"] == 30 and "humor" not in conteudo["config"]
a.dados["config"].update(checkin_min=5, registro={})
a.importar_config()
assert a.dados["config"]["checkin_min"] == 30 and a.registro_ligado("lazer")
assert "☑" in a.colunas["lazer"].chk_reg.cget("text")
# arquivo errado: mostra erro e não aplica
erros = []
A.messagebox.showerror = lambda *x, **k: erros.append(x)
json.dump({"tarefas": []}, open(arq, "w", encoding="utf-8"))
a.importar_config()
assert erros and a.dados["config"]["checkin_min"] == 30
root.destroy()
print("OK")
