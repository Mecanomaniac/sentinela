"""Abre o app com dados temporários, cria itens, exercita diálogos e salva uma captura.

Uso: python tests/fumaca_ui.py [saida.png]
"""
import os
import sys
import tempfile
import time

tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = tmp
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk  # noqa: E402
from datetime import date, timedelta  # noqa: E402
from PIL import ImageGrab  # noqa: E402
import app as A  # noqa: E402

A.plataforma.preparar_processo()

def grab(caixa, arq):
    """Captura só a região da janela do app (no Linux sem tela gráfica, pula)."""
    try:
        ImageGrab.grab(caixa).save(arq)
    except OSError:
        pass


root = tk.Tk()
a = A.App(root)
a.dados["config"]["silencio_noite"] = False  # o teste não pode depender da hora
for col, txt in [
    ("tarefas", "Pagar boleto da luz ! @18h"),
    ("tarefas", "Responder e-mail do cliente +2h"),
    ("tarefas", "Comprar presente de aniversário @sex"),
    ("tarefas", "Ligar pro dentista"),
    ("rotinas", "Beber 2L de água #diario"),
    ("rotinas", "Academia #seg,qua,sex @7h"),
    ("rotinas", "Revisar finanças #mensal1"),
    ("rotinas", "Planejar a semana #dom @20h"),
    ("rotinas", "Alongar 5 min #diario"),
    ("planos", "Tirar a CNH @30/03"),
    ("planos", "Ler 6 livros @30/06"),
    ("planos", "Organizar a garagem @+10d"),
]:
    assert a.adicionar(col, txt), txt
# histórico para mostrar sequência
r = a.dados["rotinas"][0]
r["historico"] = [(date.today() - timedelta(days=i)).isoformat() for i in range(1, 6)]
a.dados["planos"][0]["progresso"] = 40
a.dados["planos"][1]["progresso"] = 15
a.marcar_tarefa(a.dados["tarefas"][3], True)
a.marcar_rotina(a.dados["rotinas"][0], True)

# diálogos abrem e salvam sem erro
for cls, chave in ((A.EditarTarefa, "tarefas"), (A.EditarRotina, "rotinas"), (A.EditarPlano, "planos")):
    d = cls(a, a.dados[chave][0])
    root.update()
    d.ok()
# lembrete vencido dispara aviso
a.dados["tarefas"][1]["lembrete"] = "2000-01-01T00:00"
a.dados["tarefas"][1]["avisado"] = False
a.verificar_lembretes(A.datetime.now())
assert A.Aviso.abertos, "aviso não abriu"
# excluir e desfazer
n = len(a.dados["planos"])
a.excluir("planos", a.dados["planos"][2]["id"])
a.desfazer()
assert len(a.dados["planos"]) == n

for av in list(A.Aviso.abertos.values()):
    av.fechar()

# humor, foco e uma tarefa "parada"
a.dados["tarefas"][2]["criado"] = (A.datetime.now() - timedelta(days=4)).isoformat(timespec="seconds")
a.definir_humor(8)
assert a.dados["humor_hist"][-1]["v"] == 8
a.definir_foco("tarefas", a.dados["tarefas"][0])
assert a.foco_item()

# lazer: cadastrar, 3 cliques, desfazer 1 com Ctrl+Z
for nome in ("Videogame", "YouTube", "Série"):
    assert a.adicionar("lazer", nome)
jogo = a.dados["lazer"][0]
for _ in range(3):
    a.usar_lazer(jogo)
a.desfazer()
assert len(jogo["usos"]) == 2, jogo["usos"]
# sem piscar: clicar no lazer não refaz as outras colunas
lista_fazer = a.colunas["tarefas"].lista
lista_lazer = a.colunas["lazer"].lista
a.usar_lazer(a.dados["lazer"][1])
assert a.colunas["tarefas"].lista is lista_fazer, "coluna Fazer foi redesenhada sem mudar"
assert a.colunas["lazer"].lista is not lista_lazer and not lista_lazer.winfo_exists()
assert A.core.lazer_total(a.dados["lazer"], A.datetime.now())[0] == 90

# tarefa em 2 etapas: 1º clique inicia (vira foco), 2º conclui
t2 = a.dados["tarefas"][2]
a.marcar_tarefa(t2)
assert A.core.etapa_tarefa(t2) == "andamento" and a.foco_item()[1] is t2
a.marcar_tarefa(t2)
assert t2["feito"]
a.marcar_tarefa(t2)
a.marcar_tarefa(t2)  # deixa em andamento para aparecer na captura
assert A.core.etapa_tarefa(t2) == "andamento"
a.definir_foco("tarefas", a.dados["tarefas"][0])

root.geometry("1480x800+20+40")
root.update()
root.after(600, root.quit)
root.mainloop()
saida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tmp, "captura.png")


def capturar(w, arq):
    # garante que a janela do teste está por cima: a captura é da região da tela
    w.attributes("-topmost", True)
    w.lift()
    w.update()
    time.sleep(0.4)
    w.update()
    x, y = w.winfo_rootx(), w.winfo_rooty()
    grab((x, y, x + w.winfo_width(), y + w.winfo_height()), arq)


capturar(root, saida)

# check-in: motivado e "ainda não" duas vezes -> cobrança firme
a.nao_seguidos = 1
a.abrir_checkin()
ck = a.checkin_janela
ck.nao()
assert "Chega de adiar" in ck.l_msg.cget("text"), ck.l_msg.cget("text")
capturar(ck, saida.replace(".png", "_checkin.png"))
# músicas: colar descrição no diálogo; no teste o navegador NÃO abre (só registra)
import webbrowser  # noqa: E402
abertos = []
webbrowser.open = abertos.append
dm = A.EditarMusicas(a)
dm.t_desc.insert("1.0", "Tracklist\n0:00 Música A\n3:25 Música B\n1:02:30 Música C\n")
dm._mudou_texto()
assert "3 músicas" in dm.l_info.cget("text"), dm.l_info.cget("text")
dm.ok()
assert len(a.cfg_animo()["musicas"]) == 3
# desanimado -> sugere rotina e abre música sorteada
ck.sem_animo()
assert abertos and "&t=" in abertos[-1], abertos
assert "Abri uma música" in ck.l_msg.cget("text")
assert ck.sug["tipo"] == "rotinas", ck.sug
assert a.humor() == 3
capturar(ck, saida.replace(".png", "_desanimado.png"))
ck.fiz()
ck.vou_fazer()
assert a.checkin_janela is None
assert a.foco_item()[0] == "rotinas"
# "estou fazendo uma das tarefas": mostra a lista; clicar em uma inicia e fecha
a.nao_seguidos = 3
a.abrir_checkin()
ck = a.checkin_janela
capturar(ck, saida.replace(".png", "_botoes.png"))
ck.fazendo()
assert "Qual você está fazendo?" in ck.f_lista.winfo_children()[0].cget("text")
capturar(ck, saida.replace(".png", "_fazendo.png"))
alvo = next(t for t in a.dados["tarefas"] if A.core.etapa_tarefa(t) == "aberta")
ck.fazendo_item("tarefas", alvo)
assert a.checkin_janela is None and a.nao_seguidos == 0
assert A.core.etapa_tarefa(alvo) == "andamento" and a.foco_item()[1] is alvo
# "fale comigo de novo em 5 min": só escolhe (não fecha); vale ao fechar e fica lembrado
a.abrir_checkin()
a.checkin_janela.voltar_em(5)
assert a.checkin_janela is not None, "não deve fechar"
capturar(a.checkin_janela, saida.replace(".png", "_tempo.png"))
a.checkin_janela.fazendo()
a.checkin_janela.fazendo_item(None, None)
assert a.checkin_intervalo == 5 and "em 5 min" in a.status_checkin(A.datetime.now())[0]
a.verificar_checkin(A.datetime.now() + timedelta(minutes=6))
assert a.checkin_janela is not None and a.checkin_janela.intervalo == 5
a.checkin_janela.voltar_em(15)
a.checkin_janela.fechar()
assert a.checkin_intervalo == 15
# problemas: cadastrar, contar, desfazer
for nome in ("Celular na cama", "Adiar tarefa"):
    assert a.adicionar("problemas", nome)
pb = a.dados["problemas"][0]
pb["ocorrencias"] = [(A.datetime.now() - timedelta(days=d)).isoformat(timespec="seconds")
                     for d in (1, 1, 2, 3, 3, 3, 5)]
for _ in range(3):
    a.marcar_problema(pb)
a.desfazer()
assert A.core.vezes_no_dia(pb, date.today()) == 2
a.marcar_problema(a.dados["problemas"][1])
# mini registro: desligado não abre; ligado abre, classifica e fica oculto
assert A.Registro.aberto is None
a.alternar_registro("problemas")
assert a.registro_ligado("problemas") and "☑" in a.colunas["problemas"].chk_reg.cget("text")
assert "LIGADO" in a.colunas["problemas"]._dica_reg
a.marcar_problema(pb)
rg = A.Registro.aberto
assert rg is not None and rg.winfo_exists()
rg.e_cat.insert(0, "tédio")
rg.e_nota.insert(0, "depois do almoço")
rg.salvar(rg.e_cat.get())
assert a.dados["eventos"][-1]["cat"] == "tédio" and a.dados["eventos"][-1]["nota"] == "depois do almoço"
a.marcar_problema(pb)
rg = A.Registro.aberto
root.update()
capturar(rg, saida.replace(".png", "_registro.png"))
rg.salvar("tédio")  # botão da categoria já usada
assert len(A.core.eventos_do_item(a.dados, pb["id"])) == 2
a.desfazer()  # desfazer o clique tira o registro junto
assert len(A.core.eventos_do_item(a.dados, pb["id"])) == 1
a.marcar_problema(pb)
A.Registro.aberto.destroy()  # pular
assert len(A.core.eventos_do_item(a.dados, pb["id"])) == 1
# tarefa com registro: concluir abre; reabrir tira
a.alternar_registro("tarefas")
tt = next(t for t in a.dados["tarefas"] if not t.get("feito"))
a.marcar_tarefa(tt, True)
A.Registro.aberto.salvar("trabalho")
assert A.core.eventos_do_item(a.dados, tt["id"])
a.marcar_tarefa(tt, False)
assert not A.core.eventos_do_item(a.dados, tt["id"])
a.alternar_registro("tarefas")
vr = A.VerRegistros(a, "problemas", pb)
root.update()
capturar(vr, saida.replace(".png", "_verreg.png"))
vr.destroy()
root.update()
capturar(root, saida.replace(".png", "_problemas.png"))
# aviso de rotina: lembrar de novo em 10 min
rot = a.dados["rotinas"][1]
av = A.Aviso(a, "rotinas", rot, "hoje")
capturar(av, saida.replace(".png", "_aviso.png"))
av.adiar(timedelta(minutes=10))
a.verificar_lembretes(A.datetime.now() + timedelta(minutes=11))
assert rot["id"] in A.Aviso.abertos and "adiado_ate" not in rot
A.Aviso.abertos[rot["id"]].fechar()
# fechar sem dizer nada: não mexe em nada
a.nao_seguidos = 2
h = a.humor()
a.abrir_checkin()
a.checkin_janela.fechar()
assert a.checkin_janela is None and a.nao_seguidos == 2 and a.humor() == h
root.destroy()
assert os.path.exists(os.path.join(tmp, "Sentinela", "dados.json"))
print("OK", saida)
