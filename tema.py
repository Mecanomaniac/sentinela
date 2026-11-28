"""Cores e fontes compartilhadas pela interface."""
import sys

BG = "#17181c"
COL_BG = "#202228"
CARD = "#292c34"
CARD_HOVER = "#31353f"
BORDA = "#2f323b"       # contorno de colunas e cartões
TEXTO = "#e9e9ec"
MUDO = "#8d909a"
LINHA = "#3a3d47"
ENTRADA = "#18191e"
VERMELHO = "#ff5f57"
AMARELO = "#f5b942"
CLAUDE = "#d97757"

COR = {"tarefas": "#ff7a59", "rotinas": "#3fc8a0", "planos": "#7c9dff", "lazer": "#c77dff",
       "problemas": "#ff4d5e"}

if sys.platform == "win32":
    F, _F_FORTE, _F_SIMB, _F_MONO = "Segoe UI", "Segoe UI Semibold", "Segoe UI Symbol", "Consolas"
else:  # fontes presentes na maioria das distribuições Linux
    F, _F_FORTE, _F_SIMB, _F_MONO = "DejaVu Sans", None, "DejaVu Sans", "DejaVu Sans Mono"


def fs(tamanho):
    """Fonte seminegrito (títulos e botões de destaque)."""
    return (_F_FORTE, tamanho) if _F_FORTE else (F, tamanho, "bold")


F_TXT = (F, 10)
F_RISCO = (F, 10, "overstrike")
F_META = (F, 9)
F_TIT = fs(13)
F_SUB = (F, 9)
F_CHECK = (_F_SIMB, 13)
F_MONO = (_F_MONO, 10)
