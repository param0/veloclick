#!/usr/bin/env bash
set -euo pipefail

PREFIX="${PREFIX:-$HOME/.local}"
rm -f "$PREFIX/bin/veloclick" "$PREFIX/bin/veloclick-gui"
rm -rf "$PREFIX/share/veloclick"
rm -f "$PREFIX/share/applications/veloclick.desktop"
rm -f "$PREFIX/share/icons/hicolor/scalable/apps/veloclick.svg"
update-desktop-database "$PREFIX/share/applications" 2>/dev/null || true

echo "[VeloClick] Uninstalled from $PREFIX."
echo "Config preserved at ~/.config/veloclick (remove manually if desired)."
