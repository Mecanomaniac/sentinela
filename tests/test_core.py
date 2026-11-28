import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, time, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core  # noqa: E402

# quarta-feira, 27/11/2026, 10:00
AGORA = datetime(2026, 11, 25, 10, 0)


class TestParse(unittest.TestCase):
    def test_titulo_simples(self):
        p = core.parse_rapido("Comprar pão", AGORA)
        self.assertEqual(p["titulo"], "Comprar pão")
        self.assertFalse(p["urgente"])

    def test_urgente_e_hora(self):
        p = core.parse_rapido("Pagar boleto ! @18h", AGORA)
        self.assertEqual(p["titulo"], "Pagar boleto")
        self.assertTrue(p["urgente"])
        self.assertEqual(core.momento(p, AGORA), datetime(2026, 11, 25, 18, 0))

    def test_hora_passada_vai_para_amanha(self):
        p = core.parse_rapido("x @8:30", AGORA)
        self.assertEqual(core.momento(p, AGORA), datetime(2026, 11, 26, 8, 30))

    def test_data_e_hora_separadas(self):
        p = core.parse_rapido("Reunião @25/12 14:30", AGORA)
        self.assertEqual(p["titulo"], "Reunião")
        self.assertEqual(core.momento(p, AGORA), datetime(2026, 12, 25, 14, 30))

    def test_amanha_hora(self):
        p = core.parse_rapido("Dentista @amanha @9h", AGORA)
        self.assertEqual(core.momento(p, AGORA), datetime(2026, 11, 26, 9, 0))
        p = core.parse_rapido("Dentista @amanhã 9h", AGORA)
        self.assertEqual(core.momento(p, AGORA), datetime(2026, 11, 26, 9, 0))

    def test_dia_da_semana(self):
        p = core.parse_rapido("x @sex", AGORA)  # quarta -> sexta 27
        self.assertEqual(p["data"], date(2026, 11, 27))
        p = core.parse_rapido("x @qua", AGORA)  # mesma semana -> próxima
        self.assertEqual(p["data"], date(2026, 12, 2))

    def test_data_ja_passada_vira_ano_que_vem(self):
        p = core.parse_rapido("x @05/01", AGORA)
        self.assertEqual(p["data"], date(2027, 1, 5))

    def test_relativo(self):
        p = core.parse_rapido("Tirar bolo +40m", AGORA)
        self.assertEqual(p["titulo"], "Tirar bolo")
        self.assertEqual(core.momento(p, AGORA), AGORA + timedelta(minutes=40))

    def test_repeticoes(self):
        self.assertEqual(core.parse_rapido("a #diario", AGORA)["rep"], {"tipo": "diario"})
        self.assertEqual(core.parse_rapido("a #util", AGORA)["rep"]["dias"], [0, 1, 2, 3, 4])
        self.assertEqual(core.parse_rapido("a #seg,qua,sex", AGORA)["rep"]["dias"], [0, 2, 4])
        self.assertEqual(core.parse_rapido("a #seg #sex", AGORA)["rep"]["dias"], [0, 4])
        self.assertEqual(core.parse_rapido("a #mensal15", AGORA)["rep"], {"tipo": "mensal", "dia": 15})
        self.assertEqual(core.parse_rapido("a #semanal", AGORA)["rep"]["dias"], [2])

    def test_marcadores_desconhecidos_ficam_no_titulo(self):
        p = core.parse_rapido("Ver #hashtag e @fulano", AGORA)
        self.assertEqual(p["titulo"], "Ver #hashtag e @fulano")

    def test_hora_invalida(self):
        p = core.parse_rapido("x @25:00", AGORA)
        self.assertIsNone(p["hora"])


class TestCampos(unittest.TestCase):
    def test_data_hora_livre(self):
        self.assertEqual(core.parse_data_hora_livre("25/12/2026 14:30", AGORA), datetime(2026, 12, 25, 14, 30))
        self.assertEqual(core.parse_data_hora_livre("amanha 9h", AGORA), datetime(2026, 11, 26, 9, 0))
        self.assertEqual(core.parse_data_hora_livre("25/12", AGORA), datetime(2026, 12, 25, 9, 0))
        self.assertIsNone(core.parse_data_hora_livre("  ", AGORA))
        self.assertIs(core.parse_data_hora_livre("banana", AGORA), False)

    def test_data_livre(self):
        hoje = AGORA.date()
        self.assertEqual(core.parse_data_livre("15/03/2027", hoje), date(2027, 3, 15))
        self.assertEqual(core.parse_data_livre("+30d", hoje), hoje + timedelta(days=30))
        self.assertIs(core.parse_data_livre("xyz", hoje), False)


class TestRotina(unittest.TestCase):
    def test_no_dia(self):
        self.assertTrue(core.rotina_no_dia({"tipo": "semana", "dias": [2]}, date(2026, 11, 25)))
        self.assertFalse(core.rotina_no_dia({"tipo": "semana", "dias": [3]}, date(2026, 11, 25)))
        # dia 31 em fevereiro cai no último dia
        self.assertTrue(core.rotina_no_dia({"tipo": "mensal", "dia": 31}, date(2027, 2, 28)))

    def test_proxima(self):
        self.assertEqual(core.proxima_ocorrencia({"tipo": "semana", "dias": [0]}, date(2026, 11, 25)),
                         date(2026, 11, 30))

    def test_sequencia(self):
        hoje = date(2026, 11, 25)
        r = {"rep": {"tipo": "diario"}, "historico": ["2026-11-22", "2026-11-23", "2026-11-24"]}
        self.assertEqual(core.sequencia(r, hoje), 3)  # hoje ainda não feito não quebra
        r["historico"].append("2026-11-25")
        self.assertEqual(core.sequencia(r, hoje), 4)
        r = {"rep": {"tipo": "semana", "dias": [0, 2]}, "historico": ["2026-11-23", "2026-11-18"]}
        self.assertEqual(core.sequencia(r, hoje), 2)  # seg 23, qua 18 (dias sem rotina não contam)

    def test_descricao(self):
        self.assertEqual(core.descrever_rep({"tipo": "semana", "dias": [0, 1, 2, 3, 4]}), "Dias úteis")
        self.assertEqual(core.descrever_rep({"tipo": "semana", "dias": [0]}), "Toda seg")
        self.assertEqual(core.descrever_rep({"tipo": "mensal", "dia": 5}), "Todo dia 5 do mês")


class TestCriar(unittest.TestCase):
    def test_tarefa(self):
        col, t = core.criar_item("tarefas", "Ligar banco ! +1h", AGORA)
        self.assertEqual(col, "tarefas")
        self.assertTrue(t["urgente"])
        self.assertEqual(t["lembrete"], "2026-11-25T11:00")

    def test_rep_em_qualquer_coluna_vira_rotina(self):
        col, r = core.criar_item("tarefas", "Academia #seg,qua,sex @7h", AGORA)
        self.assertEqual(col, "rotinas")
        self.assertEqual(r["hora"], "07:00")

    def test_plano_com_prazo(self):
        col, p = core.criar_item("planos", "Tirar CNH @30/03", AGORA)
        self.assertEqual(col, "planos")
        self.assertEqual(p["prazo"], "2027-03-30")

    def test_vazio(self):
        self.assertIsNone(core.criar_item("tarefas", "! @14h", AGORA))


def _dados():
    d = core.dados_vazios()
    d["tarefas"] = [
        {"id": "t1", "titulo": "normal", "criado": "2026-11-25T08:00:00", "lembrete": ""},
        {"id": "t2", "titulo": "urgente", "urgente": True, "criado": "2026-11-25T09:00:00", "lembrete": ""},
        {"id": "t3", "titulo": "parada", "criado": "2026-11-20T08:00:00", "lembrete": ""},
        {"id": "t4", "titulo": "semana que vem", "criado": "2026-11-25T08:00:00",
         "lembrete": "2026-12-02T09:00"},
        {"id": "t5", "titulo": "feita", "feito": True, "feito_em": "2026-11-25T09:30:00",
         "criado": "2026-11-25T08:00:00", "lembrete": ""},
    ]
    d["rotinas"] = [
        {"id": "r1", "titulo": "água", "rep": {"tipo": "diario"}, "historico": []},
        {"id": "r2", "titulo": "academia", "rep": {"tipo": "semana", "dias": [0]}, "historico": []},
        {"id": "r3", "titulo": "ler", "rep": {"tipo": "diario"}, "historico": ["2026-11-25"]},
    ]
    d["planos"] = [{"id": "p1", "titulo": "CNH", "prazo": "", "criado": "2026-11-01T00:00:00"}]
    return d


class TestDia(unittest.TestCase):
    def test_ordem_fazer_rotina_planos(self):
        dia = core.itens_do_dia(_dados(), AGORA)
        self.assertEqual([x["item"]["id"] for x in dia], ["t2", "t3", "t1", "r1", "p1"])
        self.assertEqual([x["nivel"] for x in dia], ["alta", "media", "media", "baixa", "nenhuma"])

    def test_feitos_hoje(self):
        self.assertEqual(core.feitos_hoje(_dados(), AGORA.date()), 2)  # t5 + r3

    def test_sugestao_por_humor(self):
        d = _dados()
        self.assertEqual(core.sugerir(d, 8, AGORA)["item"]["id"], "t2")
        self.assertEqual(core.sugerir(d, 5, AGORA)["item"]["id"], "t2")
        self.assertEqual(core.sugerir(d, 2, AGORA)["item"]["id"], "r1")
        self.assertEqual(core.sugerir(d, 9, AGORA, desanimado=True)["tipo"], "rotinas")

    def test_outra_sugestao(self):
        d = _dados()
        self.assertEqual(core.sugerir(d, 5, AGORA, evitar={"t2"})["item"]["id"], "t3")
        todos = {"t1", "t2", "t3", "r1", "p1"}
        self.assertIsNotNone(core.sugerir(d, 5, AGORA, evitar=todos))  # recomeça a lista

    def test_sem_nada(self):
        self.assertIsNone(core.sugerir(core.dados_vazios(), 5, AGORA))

    def test_cobranca_cresce_com_humor(self):
        _, alto = core.tom_checkin(9, 2)
        _, baixo = core.tom_checkin(2, 2)
        self.assertIn("Chega de adiar", alto)
        self.assertIn("pequeno", baixo)
        tit, _ = core.tom_checkin(5, 0, foco="Site")
        self.assertIn("Site", tit)


class TestLazer(unittest.TestCase):
    def test_criar_sem_marcadores(self):
        col, it = core.criar_item("lazer", "Jogar #fds @20h", AGORA)
        self.assertEqual(col, "lazer")
        self.assertEqual(it["titulo"], "Jogar #fds @20h")
        self.assertEqual(it["usos"], [])

    def test_contagem(self):
        it = {"usos": ["2026-11-25T09:00:00", "2026-11-25T09:30:00",  # hoje (quarta)
                       "2026-11-23T20:00:00",                          # segunda
                       "2026-11-22T20:00:00"]}                         # domingo passado
        self.assertEqual(core.lazer_contagem(it, AGORA), (2, 3))
        self.assertEqual(core.lazer_total([it, it], AGORA), (120, 180))

    def test_duracao(self):
        self.assertEqual(core.fmt_duracao(30), "30 min")
        self.assertEqual(core.fmt_duracao(60), "1h")
        self.assertEqual(core.fmt_duracao(90), "1h30")


class TestEtapas(unittest.TestCase):
    def test_ciclo_iniciar_concluir_reabrir(self):
        t = {"titulo": "x", "feito": False}
        ag = datetime(2026, 11, 27, 10, 0)
        self.assertEqual(core.etapa_tarefa(t), "aberta")
        self.assertEqual(core.avancar_tarefa(t, ag), "andamento")
        self.assertEqual(core.tempo_em_andamento(t, ag + timedelta(minutes=75)), "há 1h15")
        self.assertEqual(core.avancar_tarefa(t, ag), "feita")
        self.assertTrue(t["feito"])
        self.assertEqual(core.avancar_tarefa(t, ag), "aberta")
        self.assertFalse(t["feito"])

    def test_iniciada_vem_primeiro(self):
        ag = datetime(2026, 11, 27, 10, 0)
        urg = {"titulo": "u", "urgente": True, "criado": ag.isoformat()}
        ini = {"titulo": "i", "iniciado": ag.isoformat(), "criado": ag.isoformat()}
        self.assertGreater(core.pontuar_tarefa(ini, ag), core.pontuar_tarefa(urg, ag))


class TestProblemas(unittest.TestCase):
    def setUp(self):
        self.hoje = date(2026, 11, 27)
        _, self.p = core.criar_item("problemas", "Celular na cama #diario", AGORA)
        self.p["ocorrencias"] = ["2026-11-27T08:00:00", "2026-11-27T22:10:00",
                                 "2026-11-26T23:00:00", "2026-11-20T10:00:00"]

    def test_criar_mantem_titulo(self):
        self.assertEqual(self.p["titulo"], "Celular na cama #diario")

    def test_contagens(self):
        self.assertEqual(core.vezes_no_dia(self.p, self.hoje), 2)
        h, o, m = core.problema_resumo(self.p, self.hoje)
        self.assertEqual((h, o), (2, 1))
        self.assertAlmostEqual(m, 2 / 7)
        self.assertEqual(core.ultimos_dias(self.p, self.hoje, 3), [0, 1, 2])

    def test_fechar_dias_e_relatorio(self):
        d = core.dados_vazios()
        d["problemas"] = [self.p]
        d["config"]["diario_ate"] = "2026-11-24"
        novos = core.fechar_dias(d, self.hoje)
        self.assertEqual([r["data"] for r in novos], ["2026-11-25", "2026-11-26"])
        self.assertEqual(d["diario"]["2026-11-26"]["problemas"], {"Celular na cama #diario": 1})
        self.assertEqual(d["config"]["diario_ate"], "2026-11-26")
        self.assertEqual(core.fechar_dias(d, self.hoje), [])  # não fecha duas vezes
        pasta = tempfile.mkdtemp()
        core.gravar_relatorio(novos, pasta)
        with open(os.path.join(pasta, "problemas.csv"), encoding="utf-8-sig") as f:
            linhas = f.read().splitlines()
        self.assertEqual(linhas[0], "data;problema;vezes")
        self.assertIn("2026-11-26;Celular na cama #diario;1", linhas)


class TestRegistros(unittest.TestCase):
    def test_categorias_remover_e_relatorio(self):
        d = core.dados_vazios()
        it = {"id": "p1", "titulo": "Celular na cama"}
        d["eventos"] = [core.novo_evento("problemas", it, "2026-11-26T22:00:00", "tédio"),
                        core.novo_evento("problemas", it, "2026-11-26T23:00:00", "ansiedade", "  notícia "),
                        core.novo_evento("problemas", it, "2026-11-27T08:00:00", "ansiedade"),
                        core.novo_evento("lazer", {"id": "l", "titulo": "Jogo"}, "2026-11-26T20:00:00", "relaxar")]
        self.assertEqual(core.categorias(d, "problemas"), ["ansiedade", "tédio"])
        self.assertEqual(d["eventos"][1]["nota"], "notícia")
        r = core.resumo_dia(d, date(2026, 11, 26))
        self.assertEqual(len(r["registros"]), 3)
        pasta = tempfile.mkdtemp()
        core.gravar_relatorio([r], pasta)
        with open(os.path.join(pasta, "registros.csv"), encoding="utf-8-sig") as f:
            linhas = f.read().splitlines()
        self.assertEqual(linhas[0], "data;hora;coluna;item;categoria;nota")
        self.assertIn("2026-11-26;23:00;problemas;Celular na cama;ansiedade;notícia", linhas)
        self.assertTrue(core.remover_evento(d, "p1", "2026-11-27T08:00:00"))
        self.assertEqual(len(core.eventos_do_item(d, "p1")), 2)


class TestMusicas(unittest.TestCase):
    def test_tracklist(self):
        desc = """Good vibes playlist!
Tracklist:
0:00 Artista A - Música Um
03:25 - Artista B - Música Dois
1:02:30 Artista C – Três
4. (1:05:10) Artista D - Quatro
Música Cinco 1:10:00
Inscreva-se! Me siga no insta
2:61 não é tempo"""
        l = core.parse_tracklist(desc)
        self.assertEqual([x["t"] for x in l], [0, 205, 3750, 3910, 4200])
        self.assertEqual(l[0]["titulo"], "Artista A - Música Um")
        self.assertEqual(l[1]["titulo"], "Artista B - Música Dois")
        self.assertEqual(l[3]["titulo"], "Artista D - Quatro")
        self.assertEqual(l[4]["titulo"], "Música Cinco")

    def test_url(self):
        self.assertEqual(core.url_no_tempo(core.ANIMO_URL, 205), core.ANIMO_URL + "&t=205s")
        self.assertEqual(core.url_no_tempo("https://youtu.be/x?t=9s", 5), "https://youtu.be/x?t=5s")

    def test_nao_repete(self):
        import random
        r = random.Random(1)
        self.assertTrue(all(core.escolher_musica([1, 2], ultima=0, rng=r) == 1 for _ in range(20)))
        self.assertIsNone(core.escolher_musica([]))


class TestArmazenamento(unittest.TestCase):
    def test_ida_e_volta_e_backup(self):
        with tempfile.TemporaryDirectory() as d:
            arq = os.path.join(d, "dados.json")
            dados = core.dados_vazios()
            dados["tarefas"].append({"id": "1", "titulo": "ação"})
            core.salvar(dados, arq)
            core.salvar(dados, arq)
            self.assertTrue(os.path.exists(arq + ".bak"))
            self.assertEqual(core.carregar(arq)["tarefas"][0]["titulo"], "ação")
            with open(arq, "w") as f:
                f.write("{corrompido")
            self.assertEqual(core.carregar(arq)["tarefas"][0]["titulo"], "ação")


class TestConfigExportar(unittest.TestCase):
    def test_ida_e_volta(self):
        origem = core.dados_vazios()
        origem["config"].update(checkin=False, checkin_min=30, topo=True, registro={"lazer": True},
                                foco={"tipo": "tarefas"}, humor=8, pausa_ate="x")
        arq = core.exportar_config(origem, iniciar_windows=True)
        self.assertNotIn("foco", arq["config"])
        self.assertNotIn("humor", arq["config"])
        self.assertTrue(arq["iniciar_windows"])
        destino = core.dados_vazios()
        destino["config"]["humor"] = 2
        aplic = core.importar_config(destino, json.loads(json.dumps(arq)))
        self.assertEqual(set(aplic), {"checkin", "checkin_min", "topo", "registro"})
        self.assertEqual(destino["config"]["checkin_min"], 30)
        self.assertEqual(destino["config"]["humor"], 2)

    def test_rejeita_arquivo_errado_e_tipos_ruins(self):
        with self.assertRaises(ValueError):
            core.importar_config(core.dados_vazios(), {"tarefas": []})
        d = core.dados_vazios()
        aplic = core.importar_config(d, {"tipo": core.TIPO_ARQ_CONFIG, "config": {
            "checkin_min": True, "topo": "sim", "foco": {}, "silencio_noite": False}})
        self.assertEqual(aplic, ["silencio_noite"])


if __name__ == "__main__":
    unittest.main()
