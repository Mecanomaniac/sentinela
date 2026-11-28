"""Lógica do Sentinela: entrada rápida, repetição de rotinas e armazenamento.

Sem dependência de interface, para poder ser testado isoladamente.
"""
import calendar
import json
import os
import re
import shutil
import uuid
from datetime import date, datetime, time, timedelta

DIAS_CURTOS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]

_DIA_NOMES = {
    "seg": 0, "segunda": 0,
    "ter": 1, "terca": 1, "terça": 1,
    "qua": 2, "quarta": 2,
    "qui": 3, "quinta": 3,
    "sex": 4, "sexta": 4,
    "sab": 5, "sáb": 5, "sabado": 5, "sábado": 5,
    "dom": 6, "domingo": 6,
}

RE_HORA = re.compile(r"^(\d{1,2})(?::(\d{2})|h(\d{2})?)$")          # 14:30 14h 14h30
RE_DATA = re.compile(r"^(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?$")   # 25/12 25/12/26 25/12/2026
RE_REL = re.compile(r"^\+(\d+)(m|min|h|d)$")                        # +30m +2h +3d
RE_MENSAL = re.compile(r"^(?:mensal|dia)(\d{1,2})$")                # #mensal15 #dia15


def novo_id():
    return uuid.uuid4().hex[:10]


# ---------------------------------------------------------------- parsing

def parse_hora(txt):
    m = RE_HORA.match(txt.strip().lower())
    if not m:
        return None
    h = int(m.group(1))
    mi = int(m.group(2) or m.group(3) or 0)
    if h > 23 or mi > 59:
        return None
    return time(h, mi)


def parse_data(txt, hoje):
    t = txt.strip().lower()
    if t == "hoje":
        return hoje
    if t in ("amanha", "amanhã"):
        return hoje + timedelta(days=1)
    if t in _DIA_NOMES:  # próximo dia da semana (nunca hoje)
        alvo = _DIA_NOMES[t]
        dif = (alvo - hoje.weekday()) % 7 or 7
        return hoje + timedelta(days=dif)
    m = RE_DATA.match(t)
    if not m:
        return None
    d, mes = int(m.group(1)), int(m.group(2))
    ano = m.group(3)
    try:
        if ano:
            ano = int(ano)
            if ano < 100:
                ano += 2000
            return date(ano, mes, d)
        res = date(hoje.year, mes, d)
        if res < hoje:  # 05/01 digitado em dezembro = ano que vem
            res = date(hoje.year + 1, mes, d)
        return res
    except ValueError:
        return None


def _parse_rep(corpo, hoje):
    """Interpreta o que vem depois de '#'. Retorna (rep, dias_extra) ou None."""
    c = corpo.lower()
    if c in ("diario", "diário", "todo", "sempre", "dia"):
        return {"tipo": "diario"}
    if c in ("util", "útil", "uteis", "úteis"):
        return {"tipo": "semana", "dias": [0, 1, 2, 3, 4]}
    if c in ("fds", "fimdesemana"):
        return {"tipo": "semana", "dias": [5, 6]}
    if c == "semanal":
        return {"tipo": "semana", "dias": [hoje.weekday()]}
    if c == "mensal":
        return {"tipo": "mensal", "dia": hoje.day}
    m = RE_MENSAL.match(c)
    if m and 1 <= int(m.group(1)) <= 31:
        return {"tipo": "mensal", "dia": int(m.group(1))}
    partes = [p for p in c.split(",") if p]
    if partes and all(p in _DIA_NOMES for p in partes):
        return {"tipo": "semana", "dias": sorted({_DIA_NOMES[p] for p in partes})}
    return None


def parse_rapido(texto, agora=None):
    """Lê a linha digitada e separa título e marcadores.

    !            urgente
    @14:30 @14h  horário       @amanha @hoje @sex @25/12 @25/12/2026  data
    +30m +2h +1d daqui a pouco
    #diario #util #fds #semanal #mensal #mensal15 #seg,qua,sex  repetição
    """
    agora = agora or datetime.now()
    hoje = agora.date()
    res = {"titulo": "", "urgente": False, "data": None, "hora": None,
           "rel": None, "rep": None}
    palavras = []
    tokens = texto.split()
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        low = tok.lower()
        if low in ("!", "!!", "!!!"):
            res["urgente"] = True
        elif low.startswith("!") and len(low) > 1 and set(low) == {"!"}:
            res["urgente"] = True
        elif RE_REL.match(low.lstrip("@")):
            m = RE_REL.match(low.lstrip("@"))
            n, u = int(m.group(1)), m.group(2)
            res["rel"] = timedelta(days=n) if u == "d" else (
                timedelta(hours=n) if u == "h" else timedelta(minutes=n))
        elif low.startswith("@") and len(low) > 1:
            corpo = low[1:]
            h = parse_hora(corpo)
            d = None if h else parse_data(corpo, hoje)
            if h:
                res["hora"] = h
            elif d:
                res["data"] = d
                # "@25/12 14:30": aceita a hora logo em seguida sem @
                if i + 1 < len(tokens) and parse_hora(tokens[i + 1]):
                    res["hora"] = parse_hora(tokens[i + 1])
                    i += 1
            else:
                palavras.append(tok)
        elif low.startswith("#") and len(low) > 1:
            rep = _parse_rep(low[1:], hoje)
            if rep:
                if res["rep"] and rep["tipo"] == "semana" and res["rep"]["tipo"] == "semana":
                    rep = {"tipo": "semana",
                           "dias": sorted(set(res["rep"]["dias"]) | set(rep["dias"]))}
                res["rep"] = rep
            else:
                palavras.append(tok)
        else:
            palavras.append(tok)
        i += 1
    res["titulo"] = " ".join(palavras).strip()
    return res


def momento(p, agora=None):
    """Data/hora de lembrete a partir do resultado de parse_rapido."""
    agora = agora or datetime.now()
    if p["rel"]:
        return (agora + p["rel"]).replace(second=0, microsecond=0)
    if p["data"] and p["hora"]:
        return datetime.combine(p["data"], p["hora"])
    if p["data"]:
        dt = datetime.combine(p["data"], time(9, 0))
        return dt if dt > agora else None
    if p["hora"]:
        dt = datetime.combine(agora.date(), p["hora"])
        if dt <= agora:
            dt += timedelta(days=1)
        return dt
    return None


def parse_data_hora_livre(txt, agora=None):
    """Para os campos de edição: '25/12 14:30', 'amanha 9h', '+2h'... -> datetime ou None.

    Retorna False se o texto não for vazio e não puder ser entendido.
    """
    txt = txt.strip()
    if not txt:
        return None
    toks = []
    for t in txt.split():
        toks.append(t if t.startswith(("@", "+")) else "@" + t)
    p = parse_rapido(" ".join(toks), agora)
    if p["titulo"]:
        return False
    if p["data"] and not p["hora"] and not p["rel"]:
        return datetime.combine(p["data"], time(9, 0))
    dt = momento(p, agora)
    return dt if dt else False


def parse_data_livre(txt, hoje=None):
    """'25/12', 'sex', '+10d' -> date; None se vazio; False se inválido."""
    txt = txt.strip()
    if not txt:
        return None
    hoje = hoje or date.today()
    tok = txt if txt.startswith(("@", "+")) else "@" + txt
    p = parse_rapido(tok, datetime.combine(hoje, time(12, 0)))
    if p["titulo"]:
        return False
    if p["data"]:
        return p["data"]
    if p["rel"]:
        return hoje + timedelta(days=max(1, p["rel"].days))
    return False


# ---------------------------------------------------------------- rotinas

def _dia_mensal(dia, d):
    return min(dia, calendar.monthrange(d.year, d.month)[1])


def rotina_no_dia(rep, d):
    tipo = rep.get("tipo")
    if tipo == "diario":
        return True
    if tipo == "semana":
        return d.weekday() in rep.get("dias", [])
    if tipo == "mensal":
        return d.day == _dia_mensal(rep.get("dia", 1), d)
    return False


def proxima_ocorrencia(rep, depois_de):
    d = depois_de + timedelta(days=1)
    for _ in range(400):
        if rotina_no_dia(rep, d):
            return d
        d += timedelta(days=1)
    return None


def sequencia(rotina, hoje):
    """Quantas ocorrências seguidas foram cumpridas (hoje só conta se já feita)."""
    feitos = set(rotina.get("historico", []))
    rep = rotina["rep"]
    d = hoje
    if rotina_no_dia(rep, d) and d.isoformat() not in feitos:
        d -= timedelta(days=1)
    n = 0
    for _ in range(400):
        if rotina_no_dia(rep, d):
            if d.isoformat() in feitos:
                n += 1
            else:
                break
        d -= timedelta(days=1)
    return n


def descrever_rep(rep):
    tipo = rep.get("tipo")
    if tipo == "diario":
        return "Todo dia"
    if tipo == "mensal":
        return f"Todo dia {rep.get('dia', 1)} do mês"
    dias = sorted(rep.get("dias", []))
    if dias == list(range(7)):
        return "Todo dia"
    if dias == [0, 1, 2, 3, 4]:
        return "Dias úteis"
    if dias == [5, 6]:
        return "Fins de semana"
    if len(dias) == 1:
        return "Toda " + DIAS_CURTOS[dias[0]] if dias[0] < 5 else "Todo " + DIAS_CURTOS[dias[0]]
    return ", ".join(DIAS_CURTOS[x] for x in dias)


# ---------------------------------------------------------------- formatação

def fmt_quando(dt, agora):
    hoje = agora.date()
    hm = dt.strftime("%H:%M")
    if dt.date() == hoje:
        return f"hoje {hm}"
    if dt.date() == hoje + timedelta(days=1):
        return f"amanhã {hm}"
    if dt.date() == hoje - timedelta(days=1):
        return f"ontem {hm}"
    base = f"{DIAS_CURTOS[dt.weekday()]} {dt.strftime('%d/%m')}"
    if dt.year != hoje.year:
        base = dt.strftime("%d/%m/%Y")
    return f"{base} {hm}"


def fmt_prazo(d, hoje):
    """Texto e estado ('ok', 'perto', 'atrasado') para o prazo de um plano."""
    dias = (d - hoje).days
    data_txt = d.strftime("%d/%m") if d.year == hoje.year else d.strftime("%d/%m/%Y")
    if dias < 0:
        n = -dias
        return f"atrasado {n} dia{'s' if n > 1 else ''} ({data_txt})", "atrasado"
    if dias == 0:
        return f"vence hoje ({data_txt})", "perto"
    if dias == 1:
        return f"vence amanhã ({data_txt})", "perto"
    if dias < 60:
        return f"faltam {dias} dias ({data_txt})", "perto" if dias <= 7 else "ok"
    meses = round(dias / 30)
    return f"faltam ~{meses} meses ({data_txt})", "ok"


# ---------------------------------------------------------------- armazenamento

def pasta_dados():
    from plataforma import pasta_base_dados
    base = pasta_base_dados()
    p = os.path.join(base, "Sentinela")
    antiga = os.path.join(base, "TarefasRapidas")  # nome antigo do app: copia os dados uma vez
    if not os.path.exists(p) and os.path.isdir(antiga):
        import shutil
        shutil.copytree(antiga, p)
    os.makedirs(p, exist_ok=True)
    return p


def dados_vazios():
    return {"versao": 1, "tarefas": [], "rotinas": [], "planos": [], "lazer": [],
            "problemas": [], "humor_hist": [], "diario": {}, "eventos": [], "config": {}}


def carregar(caminho=None):
    caminho = caminho or os.path.join(pasta_dados(), "dados.json")
    for arq in (caminho, caminho + ".bak"):
        if os.path.exists(arq):
            try:
                with open(arq, encoding="utf-8-sig") as f:  # aceita BOM (Bloco de Notas)
                    d = json.load(f)
                base = dados_vazios()
                base.update(d)
                return base
            except (OSError, ValueError):
                continue
    return dados_vazios()


def salvar(dados, caminho=None):
    caminho = caminho or os.path.join(pasta_dados(), "dados.json")
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    if os.path.exists(caminho):
        shutil.copyfile(caminho, caminho + ".bak")
    os.replace(tmp, caminho)


# ---------------------------------------------------------------- criação

def criar_item(coluna, texto, agora=None):
    """Cria o item a partir da linha digitada. Retorna (coluna_final, item) ou None.

    Se o texto tiver marcador de repetição (#...), vira rotina em qualquer coluna.
    """
    agora = agora or datetime.now()
    if coluna in ("lazer", "problemas"):  # só um nome; marcadores não se aplicam
        titulo = texto.strip()
        if not titulo:
            return None
        return coluna, {"id": novo_id(), "titulo": titulo,
                        ("usos" if coluna == "lazer" else "ocorrencias"): [],
                        "criado": agora.isoformat(timespec="seconds")}
    p = parse_rapido(texto, agora)
    if not p["titulo"]:
        return None
    if p["rep"] or coluna == "rotinas":
        h = p["hora"]
        return "rotinas", {
            "id": novo_id(), "titulo": p["titulo"],
            "rep": p["rep"] or {"tipo": "diario"},
            "hora": h.strftime("%H:%M") if h else "",
            "historico": [], "avisado_em": "",
            "criado": agora.isoformat(timespec="seconds"),
        }
    if coluna == "planos":
        dt = momento(p, agora)
        prazo = p["data"] or (dt.date() if dt else None)
        return "planos", {
            "id": novo_id(), "titulo": p["titulo"],
            "prazo": prazo.isoformat() if prazo else "",
            "progresso": 0, "notas": "", "feito": False,
            "criado": agora.isoformat(timespec="seconds"),
        }
    dt = momento(p, agora)
    return "tarefas", {
        "id": novo_id(), "titulo": p["titulo"], "urgente": p["urgente"],
        "lembrete": dt.isoformat(timespec="minutes") if dt else "",
        "avisado": False, "notas": "", "feito": False, "feito_em": "",
        "criado": agora.isoformat(timespec="seconds"),
    }


def ordenar_tarefas(tarefas):
    def chave(t):
        return (t.get("feito", False), not t.get("urgente", False),
                t.get("lembrete") or "9999", t.get("criado", ""))
    return sorted(tarefas, key=chave)


def dias_parada(t, agora):
    """Há quantos dias uma tarefa aberta está esperando."""
    try:
        return (agora.date() - datetime.fromisoformat(t["criado"]).date()).days
    except (KeyError, ValueError):
        return 0


def pontuar_tarefa(t, agora):
    """Quanto maior, mais urgente. Usado na barra Hoje e nas sugestões."""
    p = 0
    if t.get("urgente"):
        p += 100
    if t.get("lembrete"):
        dt = datetime.fromisoformat(t["lembrete"])
        if dt <= agora:
            p += 80
        elif dt.date() == agora.date():
            p += 50 + (10 if dt - agora < timedelta(hours=2) else 0)
        elif dt.date() == agora.date() + timedelta(days=1):
            p += 5
    p += min(30, dias_parada(t, agora) * 5)  # quanto mais parada, mais cobra
    if t.get("iniciado") and not t.get("feito"):
        p += 150  # já começou: termina primeiro
    return p


# ---------------------------------------------------------------- etapas da tarefa

def etapa_tarefa(t):
    """aberta (○) → andamento (▶) → feita (✔)."""
    if t.get("feito"):
        return "feita"
    return "andamento" if t.get("iniciado") else "aberta"


def avancar_tarefa(t, agora):
    """Um clique no círculo: inicia, depois conclui; clicar na feita volta ao começo."""
    iso = agora.isoformat(timespec="seconds")
    e = etapa_tarefa(t)
    if e == "aberta":
        t["iniciado"] = iso
    elif e == "andamento":
        t.update(feito=True, feito_em=iso)
    else:
        t.update(feito=False, feito_em="", iniciado="")
    return etapa_tarefa(t)


def tempo_em_andamento(t, agora):
    """Texto 'há X' desde que a tarefa foi iniciada."""
    mins = max(0, int((agora - datetime.fromisoformat(t["iniciado"])).total_seconds() // 60))
    return "agora" if mins < 1 else "há " + fmt_duracao(mins)


def tarefa_e_de_hoje(t, agora):
    if t.get("feito"):
        return False
    if t.get("iniciado"):  # em andamento é sempre do dia
        return True
    if t.get("lembrete"):
        return datetime.fromisoformat(t["lembrete"]).date() <= agora.date()
    return True


def itens_do_dia(dados, agora):
    """Lista ordenada do dia: Fazer (prioridade) → Rotina (baixa) → Planos (nenhuma).

    Cada item: {"tipo", "item", "nivel"} com nivel em alta/media/baixa/nenhuma.
    """
    hoje = agora.date()
    iso = hoje.isoformat()
    res = []
    fazer = [t for t in dados["tarefas"] if tarefa_e_de_hoje(t, agora)]
    fazer.sort(key=lambda t: (-pontuar_tarefa(t, agora), t.get("criado", "")))
    for t in fazer:
        atrasada = t.get("lembrete") and datetime.fromisoformat(t["lembrete"]) <= agora
        nivel = "alta" if (t.get("urgente") or atrasada) else "media"
        res.append({"tipo": "tarefas", "item": t, "nivel": nivel})
    rot = [r for r in dados["rotinas"]
           if rotina_no_dia(r["rep"], hoje) and iso not in r.get("historico", [])]
    rot.sort(key=lambda r: (r.get("hora") or "99", r["titulo"].lower()))
    res += [{"tipo": "rotinas", "item": r, "nivel": "baixa"} for r in rot]
    pl = [p for p in ordenar_planos(dados["planos"]) if not p.get("feito")]
    res += [{"tipo": "planos", "item": p, "nivel": "nenhuma"} for p in pl]
    return res


def feitos_hoje(dados, hoje):
    iso = hoje.isoformat()
    n = sum(1 for t in dados["tarefas"] if t.get("feito") and (t.get("feito_em") or "").startswith(iso))
    n += sum(1 for r in dados["rotinas"] if iso in r.get("historico", []))
    return n


# ---------------------------------------------------------------- humor e check-in

HUMOR_TXT = ["totalmente desmotivado", "muito desanimado", "desanimado", "meio pra baixo",
             "um pouco devagar", "neutro", "ok", "animado", "motivado", "muito motivado",
             "totalmente motivado"]


def humor_desc(v):
    return HUMOR_TXT[max(0, min(10, int(v)))]


def sugerir(dados, humor, agora, evitar=(), desanimado=False):
    """Escolhe o que fazer agora conforme o humor.

    Desanimado (humor <= 3 ou pediu ajuda): rotina primeiro, algo leve para destravar.
    Médio: o Fazer mais urgente.  Motivado (>= 7): Fazer, depois avançar um plano.
    Retorna {"tipo", "item", "motivo"} ou None.
    """
    dia = itens_do_dia(dados, agora)
    por = {k: [x["item"] for x in dia if x["tipo"] == k] for k in ("tarefas", "rotinas", "planos")}
    if desanimado or humor <= 3:
        ordem = ("rotinas", "tarefas", "planos")
    elif humor <= 6:
        ordem = ("tarefas", "rotinas", "planos")
    else:
        ordem = ("tarefas", "planos", "rotinas")
    cand = [(k, it) for k in ordem for it in por[k]]
    if not cand:
        return None
    livres = [c for c in cand if c[1]["id"] not in evitar] or cand
    tipo, it = livres[0]
    if tipo == "rotinas":
        motivo = ("Algo da rotina, leve e conhecido, para destravar." if (desanimado or humor <= 3)
                  else "Da sua rotina de hoje.")
    elif tipo == "planos":
        motivo = "Você está com energia: avance um pouco neste plano."
    else:
        motivos = []
        if it.get("urgente"):
            motivos.append("urgente")
        if it.get("lembrete") and datetime.fromisoformat(it["lembrete"]) <= agora:
            motivos.append("lembrete já passou")
        d = dias_parada(it, agora)
        if d >= 2:
            motivos.append(f"parada há {d} dias")
        motivo = ("É " + ", ".join(motivos) + ".") if motivos else "A próxima da sua lista Fazer."
    return {"tipo": tipo, "item": it, "motivo": motivo}


def tom_checkin(humor, nao_seguidos, foco=None):
    """(título, mensagem) do check-in. Quanto mais motivado, mais firme a cobrança."""
    min_parado = 15 * nao_seguidos
    if foco:
        titulo = f"Conseguiu avançar em “{foco}”?"
    else:
        titulo = "Está tudo bem? Conseguiu fazer alguma coisa?"
    if humor >= 7:
        if nao_seguidos >= 2:
            msg = (f"Você está {humor}/10 e já são {min_parado} min sem avançar. "
                   "Chega de adiar: comece a sugestão agora, sem negociar.")
        elif nao_seguidos == 1:
            msg = f"Você disse que está motivado ({humor}/10). Use isso: 10 minutos focado na sugestão."
        else:
            msg = f"Energia boa ({humor}/10). Ataque o mais importante enquanto dura!"
    elif humor >= 4:
        if nao_seguidos >= 2:
            msg = f"Já são {min_parado} min parado. Faça só os primeiros 5 minutos da sugestão."
        elif nao_seguidos == 1:
            msg = "Sem problema, mas vamos destravar: escolha uma coisa pequena e comece."
        else:
            msg = "Um passo de cada vez. Que tal a sugestão abaixo?"
    else:
        if nao_seguidos >= 1:
            msg = "Tudo bem. Um passo bem pequeno já conta — só começar a sugestão abaixo."
        else:
            msg = "Tudo bem ir devagar hoje. Algo leve da rotina ajuda a destravar."
    return titulo, msg


# ---------------------------------------------------------------- músicas para animar

ANIMO_URL = "https://www.youtube.com/watch?v=H2fRcQquKsA"
RE_TEMPO = re.compile(r"(?<![\d:])(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?![\d:])")


def parse_tracklist(texto):
    """Lê a descrição de um vídeo e devolve [{"t": segundos, "titulo": str}] em ordem.

    Aceita '0:00 Música', '01:02:30 - Artista - Música', 'Música 3:25', '1. (03:25) Música'.
    """
    res, vistos = [], set()
    for linha in texto.splitlines():
        m = RE_TEMPO.search(linha)
        if not m:
            continue
        h, mi, s = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
        if s > 59 or (m.group(1) and mi > 59):
            continue
        t = h * 3600 + mi * 60 + s
        titulo = (linha[:m.start()] + " " + linha[m.end():])
        titulo = re.sub(r"^[\s\d.)(\[\]|\-–—:•]+", "", titulo.strip())
        titulo = re.sub(r"[\s()\[\]|\-–—:•]+$", "", titulo).strip() or f"Música em {linha.strip()}"
        if t not in vistos:
            vistos.add(t)
            res.append({"t": t, "titulo": titulo})
    return sorted(res, key=lambda x: x["t"])


def url_no_tempo(url, segundos):
    base = re.sub(r"[?&]t=\d+s?", "", url)
    return f"{base}{'&' if '?' in base else '?'}t={int(segundos)}s"


def escolher_musica(musicas, ultima=None, rng=None):
    """Sorteia uma música (índice), evitando repetir a última."""
    import random
    rng = rng or random
    if not musicas:
        return None
    opcoes = [i for i in range(len(musicas)) if i != ultima] or [0]
    return rng.choice(opcoes)


# ---------------------------------------------------------------- lazer

LAZER_MIN = 30  # cada clique = meia hora


def fmt_duracao(minutos):
    h, m = divmod(int(minutos), 60)
    if not h:
        return f"{m} min"
    return f"{h}h{m:02d}" if m else f"{h}h"


def inicio_semana(agora):
    """Segunda-feira 00:00 da semana atual."""
    d = agora.date() - timedelta(days=agora.weekday())
    return datetime.combine(d, time(0, 0))


def lazer_contagem(item, agora):
    """(usos hoje, usos na semana) de uma atividade de lazer."""
    hoje = agora.date().isoformat()
    sem = inicio_semana(agora).isoformat()
    usos = item.get("usos", [])
    return (sum(1 for u in usos if u.startswith(hoje)),
            sum(1 for u in usos if u >= sem))


def lazer_total(lazer, agora):
    """(minutos hoje, minutos na semana) somando todas as atividades."""
    h = s = 0
    for it in lazer:
        a, b = lazer_contagem(it, agora)
        h, s = h + a, s + b
    return h * LAZER_MIN, s * LAZER_MIN


# ---------------------------------------------------------------- problemas (maus hábitos)

def vezes_no_dia(item, dia):
    """Quantas vezes o problema aconteceu no dia (date)."""
    iso = dia.isoformat()
    return sum(1 for o in item.get("ocorrencias", []) if o.startswith(iso))


def ultimos_dias(item, hoje, n=7):
    """Contagem dos últimos n dias, do mais antigo até hoje."""
    return [vezes_no_dia(item, hoje - timedelta(days=i)) for i in range(n - 1, -1, -1)]


def fmt_media(v):
    return f"{v:.1f}".replace(".", ",").replace(",0", "")


def problema_resumo(item, hoje):
    """(hoje, ontem, média/dia dos 7 dias anteriores a hoje)."""
    d = ultimos_dias(item, hoje, 8)
    return d[-1], d[-2], sum(d[:-1]) / 7


# ---------------------------------------------------------------- mini registros (classificar eventos)

COLUNAS_REGISTRO = ("tarefas", "rotinas", "planos", "lazer", "problemas")


def novo_evento(chave, item, t_iso, cat, nota=""):
    return {"t": t_iso, "col": chave, "id": item["id"], "titulo": item["titulo"],
            "cat": cat.strip(), "nota": nota.strip()}


def categorias(dados, chave):
    """Categorias já usadas na coluna, das mais usadas para as menos (desempate: nome)."""
    cont = {}
    for e in dados.get("eventos", []):
        if e["col"] == chave and e.get("cat"):
            c = e["cat"]
            cont[c] = cont.get(c, 0) + 1
    return sorted(cont, key=lambda c: (-cont[c], c.lower()))


def eventos_do_item(dados, item_id):
    return [e for e in dados.get("eventos", []) if e["id"] == item_id]


def remover_evento(dados, item_id, t_iso):
    """Tira o registro ligado a um clique desfeito (só um, o mais recente)."""
    ev = dados.get("eventos", [])
    for i in range(len(ev) - 1, -1, -1):
        if ev[i]["id"] == item_id and ev[i]["t"] == t_iso:
            del ev[i]
            return True
    return False


# ---------------------------------------------------------------- fechamento do dia (relatórios)

def resumo_dia(dados, dia):
    """Fotografia de um dia: problemas, feitos, lazer e humor. Base dos relatórios."""
    iso = dia.isoformat()
    probs = {p["titulo"]: vezes_no_dia(p, dia) for p in dados.get("problemas", [])}
    hum = [h["v"] for h in dados.get("humor_hist", []) if h["t"].startswith(iso)]
    lz = {it["titulo"]: sum(1 for u in it.get("usos", []) if u.startswith(iso)) * LAZER_MIN
          for it in dados.get("lazer", [])}
    return {
        "data": iso,
        "problemas": probs,
        "problemas_total": sum(probs.values()),
        "tarefas_feitas": [t["titulo"] for t in dados.get("tarefas", [])
                           if t.get("feito") and (t.get("feito_em") or "").startswith(iso)],
        "rotinas_feitas": [r["titulo"] for r in dados.get("rotinas", [])
                           if iso in r.get("historico", [])],
        "lazer_min": {k: v for k, v in lz.items() if v},
        "humor_medio": round(sum(hum) / len(hum), 1) if hum else None,
        "registros": [e for e in dados.get("eventos", []) if e["t"].startswith(iso)],
    }


def fechar_dias(dados, hoje):
    """Salva o resumo de cada dia já terminado que ainda não foi fechado.

    Retorna a lista de resumos novos (para gravar também nos arquivos de relatório).
    """
    cfg = dados["config"]
    diario = dados.setdefault("diario", {})
    ate = cfg.get("diario_ate")
    dia = date.fromisoformat(ate) + timedelta(days=1) if ate else hoje - timedelta(days=7)
    novos = []
    while dia < hoje:
        r = resumo_dia(dados, dia)
        diario[r["data"]] = r
        novos.append(r)
        dia += timedelta(days=1)
    if novos:
        cfg["diario_ate"] = novos[-1]["data"]
    return novos


def gravar_relatorio(novos, pasta):
    """Acrescenta os dias fechados em relatorios/diario.jsonl e relatorios/problemas.csv."""
    if not novos:
        return
    os.makedirs(pasta, exist_ok=True)
    with open(os.path.join(pasta, "diario.jsonl"), "a", encoding="utf-8") as f:
        for r in novos:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    csv = os.path.join(pasta, "problemas.csv")
    novo_arq = not os.path.exists(csv)
    with open(csv, "a", encoding="utf-8-sig" if novo_arq else "utf-8") as f:
        if novo_arq:
            f.write("data;problema;vezes\n")
        for r in novos:
            for nome, n in r["problemas"].items():
                f.write(f"{r['data']};{nome.replace(';', ',')};{n}\n")
    regs = [e for r in novos for e in r.get("registros", [])]
    if regs:
        csv = os.path.join(pasta, "registros.csv")
        novo_arq = not os.path.exists(csv)
        with open(csv, "a", encoding="utf-8-sig" if novo_arq else "utf-8") as f:
            if novo_arq:
                f.write("data;hora;coluna;item;categoria;nota\n")
            for e in regs:
                campos = [e["t"][:10], e["t"][11:16], e["col"], e["titulo"], e["cat"],
                          e.get("nota", "").replace("\n", " ")]
                f.write(";".join(c.replace(";", ",") for c in campos) + "\n")


def ordenar_planos(planos):
    def chave(p):
        return (p.get("feito", False), p.get("prazo") or "9999", p.get("criado", ""))
    return sorted(planos, key=chave)


# ---------------------------------------------------------------- exportar/importar configurações

# o que é preferência do usuário (vai no arquivo); o resto do config é estado do momento
CONFIG_EXPORTAVEL = {
    "checkin": bool, "checkin_min": int, "silencio_noite": bool, "topo": bool, "registro": dict,
    "animo": dict, "claude": dict, "pilula": bool, "pilula_pos": list, "geometria": str,
}
TIPO_ARQ_CONFIG = "sentinela-configuracoes"


def exportar_config(dados, iniciar_windows=None, agora=None):
    cfg = dados.get("config", {})
    saida = {"tipo": TIPO_ARQ_CONFIG, "versao": 1,
             "exportado_em": (agora or datetime.now()).isoformat(timespec="seconds"),
             "config": {k: cfg[k] for k in CONFIG_EXPORTAVEL if k in cfg}}
    if iniciar_windows is not None:
        saida["iniciar_windows"] = bool(iniciar_windows)
    return saida


def importar_config(dados, conteudo):
    """Aplica as configurações de um arquivo exportado. Retorna as chaves aplicadas.
    Levanta ValueError se o arquivo não for de configurações do Sentinela."""
    if not isinstance(conteudo, dict) or conteudo.get("tipo") != TIPO_ARQ_CONFIG \
            or not isinstance(conteudo.get("config"), dict):
        raise ValueError("Este arquivo não é uma exportação de configurações do Sentinela.")
    cfg = dados.setdefault("config", {})
    aplicadas = []
    for k, v in conteudo["config"].items():
        tipo = CONFIG_EXPORTAVEL.get(k)
        if tipo is None or not isinstance(v, tipo) or (tipo is int and isinstance(v, bool)):
            continue  # chave desconhecida ou com tipo errado: ignora
        if k == "checkin_min" and not 1 <= v <= 240:
            continue
        cfg[k] = v
        aplicadas.append(k)
    return aplicadas
