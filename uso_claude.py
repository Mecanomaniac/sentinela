"""Estimativa do uso da cota do Claude a partir dos registros locais do Claude Code.

Não usa login nem internet: soma os números de tokens que o Claude Code grava em
~/.claude/projects/**/*.jsonl (só o campo "usage"; o texto das conversas é ignorado).
A % vem de uma calibração: o usuário informa uma vez a % semanal que o /usage mostra,
e daí se deduz quantos tokens equivalem a 100% da semana.

Limitações: não vê o uso feito no site/app do Claude nem em outros computadores,
e os pesos reais de cada modelo podem mudar; recalibrar de vez em quando corrige.
"""
import glob
import json
import os
import threading
from datetime import datetime, timedelta

PASTA_PADRAO = os.path.join(os.path.expanduser("~"), ".claude", "projects")
GUARDAR_DIAS = 9


def tokens_de(usage):
    """Tokens que contam para a cota. Leituras de cache ficam de fora (custam bem menos)."""
    return (int(usage.get("input_tokens") or 0) + int(usage.get("output_tokens") or 0)
            + int(usage.get("cache_creation_input_tokens") or 0))


def _epoch(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()


class LeitorUso:
    """Lê os .jsonl de forma incremental (só o que foi acrescentado desde a última vez)."""

    def __init__(self, pasta=PASTA_PADRAO):
        self.pasta = pasta
        self._pos = {}        # arquivo -> bytes já lidos
        self._eventos = {}    # id da mensagem -> (epoch, tokens)
        self._trava = threading.Lock()

    def atualizar(self, agora_epoch=None):
        agora_epoch = agora_epoch or datetime.now().timestamp()
        limite = agora_epoch - GUARDAR_DIAS * 86400
        novos = {}
        for arq in glob.glob(os.path.join(self.pasta, "**", "*.jsonl"), recursive=True):
            try:
                st = os.stat(arq)
            except OSError:
                continue
            pos = self._pos.get(arq, 0)
            if st.st_mtime < limite and arq not in self._pos:
                self._pos[arq] = st.st_size  # arquivo antigo: ignora
                continue
            if st.st_size < pos:  # arquivo recriado
                pos = 0
            if st.st_size == pos:
                continue
            try:
                with open(arq, "rb") as f:
                    f.seek(pos)
                    bloco = f.read()
            except OSError:
                continue
            fim = bloco.rfind(b"\n") + 1  # linha incompleta fica para a próxima leitura
            self._pos[arq] = pos + fim
            for linha in bloco[:fim].splitlines():
                if b'"usage"' not in linha:
                    continue
                try:
                    j = json.loads(linha)
                except ValueError:
                    continue
                if j.get("type") != "assistant":
                    continue
                msg = j.get("message")
                if not isinstance(msg, dict) or not isinstance(msg.get("usage"), dict):
                    continue
                if msg.get("model") == "<synthetic>":
                    continue
                try:
                    t = _epoch(j["timestamp"])
                except (KeyError, ValueError):
                    continue
                if t < limite:
                    continue
                chave = f"{msg.get('id')}:{j.get('requestId')}" if msg.get("id") else j.get("uuid")
                novos[chave] = (t, tokens_de(msg["usage"]))
        with self._trava:
            self._eventos.update(novos)  # a mesma mensagem gravada 2x conta uma vez
            self._eventos = {k: v for k, v in self._eventos.items() if v[0] >= limite}

    def tokens_entre(self, ini_epoch, fim_epoch=None):
        fim_epoch = fim_epoch or float("inf")
        with self._trava:
            return sum(tok for t, tok in self._eventos.values() if ini_epoch <= t < fim_epoch)


# ---------------------------------------------------------------- cálculo

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def ultimo_reset(agora, dia_semana, hora):
    """Último momento de renovação semanal (dia_semana 0=seg, hora 0-23) até agora."""
    base = agora.replace(hour=hora, minute=0, second=0, microsecond=0)
    base -= timedelta(days=(agora.weekday() - dia_semana) % 7)
    if base > agora:
        base -= timedelta(days=7)
    return base


def calibrar(tokens_semana, pct_semana):
    """Quantos tokens valem 100% da semana. None se não der para calcular."""
    if pct_semana <= 0 or tokens_semana <= 0:
        return None
    return round(tokens_semana / (pct_semana / 100))


def calcular(leitor, cfg, agora=None):
    """Situação atual. cfg: limite_tokens, reset_dia, reset_hora, meta_dia (%)."""
    agora = agora or datetime.now()
    reset = ultimo_reset(agora, cfg.get("reset_dia", 0), cfg.get("reset_hora", 0))
    proximo = reset + timedelta(days=7)
    meia_noite = agora.replace(hour=0, minute=0, second=0, microsecond=0)
    tok_sem = leitor.tokens_entre(reset.timestamp())
    tok_dia = leitor.tokens_entre(meia_noite.timestamp())
    meta = cfg.get("meta_dia", 15)
    res = {"calibrado": bool(cfg.get("limite_tokens")), "tokens_semana": tok_sem,
           "tokens_dia": tok_dia, "meta_dia": meta, "reset": reset, "proximo_reset": proximo}
    if not res["calibrado"]:
        return res
    lim = cfg["limite_tokens"]
    usado = tok_sem / lim * 100
    restante = max(0.0, 100 - usado)
    dias_rest = max((proximo - agora).total_seconds() / 86400, 0.01)
    res.update(
        semana_usado=usado,
        semana_restante=restante,
        dia_usado=tok_dia / lim * 100,
        dias_ate_reset=dias_rest,
        ritmo_ideal=restante / dias_rest,   # %/dia para usar tudo até renovar
    )
    return res
