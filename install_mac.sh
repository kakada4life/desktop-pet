#!/usr/bin/env bash
# Installs "Desktop Pet" on macOS: its Python libraries, plus a clickable
# ~/Applications/Desktop Pet.app with the crab icon (Launchpad / Spotlight / Finder).
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is missing. Install it from https://www.python.org/downloads/ (or 'brew install python') and run this again."
  exit 1
fi

# pycairo needs the cairo library; Homebrew is the easy way to get it.
if command -v brew >/dev/null 2>&1; then
  brew install cairo pkg-config
else
  echo "Note: Homebrew (https://brew.sh) isn't installed. If installing pycairo fails below,"
  echo "install Homebrew, then run this script again."
fi

# A private Python environment just for the pet, so nothing else on the Mac is touched.
python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/python" -m pip install --upgrade pip
"$DIR/.venv/bin/python" -m pip install pycairo pyobjc-framework-Cocoa pyobjc-framework-Quartz

"$DIR/.venv/bin/python" "$DIR/desktop_pet.py" --install
if [ -z "$PET_NO_OPEN" ]; then      # (the automated Mac test sets PET_NO_OPEN)
  open "$HOME/Applications/Desktop Pet.app"
fi
