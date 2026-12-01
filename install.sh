#!/usr/bin/env bash
# Installs "Desktop Pet" as a clickable app (app menu + desktop icon).
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"

python3 "$DIR/desktop_pet.py" --make-icon "$DIR/icon.png"
chmod +x "$DIR/desktop_pet.py"

ENTRY="[Desktop Entry]
Type=Application
Name=Desktop Pet
Comment=A little animal that roams around your screen
Exec=python3 \"$DIR/desktop_pet.py\"
Icon=$DIR/icon.png
Terminal=false
Categories=Game;Amusement;"

mkdir -p "$HOME/.local/share/applications"
echo "$ENTRY" > "$HOME/.local/share/applications/desktop-pet.desktop"
chmod +x "$HOME/.local/share/applications/desktop-pet.desktop"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

DESKTOP="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$DESKTOP" ]; then
  echo "$ENTRY" > "$DESKTOP/desktop-pet.desktop"
  chmod +x "$DESKTOP/desktop-pet.desktop"
  gio set "$DESKTOP/desktop-pet.desktop" metadata::trusted true 2>/dev/null || true
fi

echo "Installed! Find 'Desktop Pet' in your app menu (Super key) or double-click the icon on your desktop."
