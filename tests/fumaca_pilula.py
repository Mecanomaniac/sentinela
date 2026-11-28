"""Abre a pílula com dados temporários (lendo os registros reais do Claude Code só para somar
tokens), calibra, abre detalhes e salva capturas SÓ das janelas da pílula.

Uso: python tests/fumaca_pilula.py <pasta_saida>
"""
import os
import sys
import tempfile
import time

os.environ["APPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402
from PIL import ImageGrab  # noqa: E402
import app as A  # noqa: E402

A.plataforma.preparar_processo()

def grab(caixa, arq):
    """Captura só a região da janela do app (no Linux sem tela gráfica, pula)."""
    try:
        ImageGrab.grab(caixa).save(arq)
    except OSError:
        pass


saida = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
root = tk.Tk()
a = A.App(root)
root.withdraw()
mon = a.monitor
for _ in range(100):
    if mon.pronto:
        break
    root.update()
    time.sleep(0.1)
assert mon.pronto, "leitor não terminou"


def capturar(w, nome):
    w.update()
    time.sleep(0.2)
    w.update()
    x, y = w.winfo_rootx(), w.winfo_rooty()
    grab((x, y, x + w.winfo_width(), y + w.winfo_height()), os.path.join(saida, nome))


mon._tick(reagendar=False)
capturar(mon.pilula, "pilula_sem_calibrar.png")

# calibra pelo diálogo: semana em 40%, renova segunda 8h
cal = A.pilula.Calibrar(mon)
cal.e_pct.insert(0, "40")
cal.v_dia.set("seg")
cal.e_hora.delete(0, "end")
cal.e_hora.insert(0, "8")
capturar(cal, "calibrar.png")
cal.ok()
cfg = mon.cfg()
s = mon.situacao()
print("tokens semana:", s["tokens_semana"], "limite:", cfg.get("limite_tokens"))
if s["tokens_semana"]:
    assert abs(s["semana_usado"] - 40) < 0.5, s["semana_usado"]
else:  # sem uso registrado: força valores para conseguir ver a pílula
    cfg["limite_tokens"] = 10_000_000
s = mon.situacao()
print(f"semana usado {s['semana_usado']:.1f}%  restante {s['semana_restante']:.1f}%  "
      f"hoje {s['dia_usado']:.1f}% / meta {s['meta_dia']}%  ritmo {s['ritmo_ideal']:.1f}%/dia")
mon.atualizar_ja()
capturar(mon.pilula, "pilula.png")
mon.abrir_detalhe()
capturar(mon.detalhe, "detalhe.png")
mon.abrir_detalhe()  # segundo clique fecha
assert mon.detalhe is None

# esconder/mostrar
mon.definir_visivel(False)
assert mon.pilula is None
mon.definir_visivel(True)
assert mon.pilula is not None
root.destroy()
print("OK", saida)
