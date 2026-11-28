#!/usr/bin/env bash
# Instala o Sentinela só para o seu usuário (sem sudo): programa, ícone e atalho no menu.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/256x256/apps
install -m 755 Sentinela ~/.local/bin/Sentinela
install -m 644 icone.png ~/.local/share/icons/hicolor/256x256/apps/sentinela.png
sed "s|^Exec=.*|Exec=$HOME/.local/bin/Sentinela|" sentinela.desktop > ~/.local/share/applications/sentinela.desktop
command -v update-desktop-database >/dev/null && update-desktop-database ~/.local/share/applications || true
echo "Sentinela instalado. Procure por \"Sentinela\" no menu de aplicativos."
