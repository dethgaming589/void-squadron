#!/usr/bin/env bash
# Installs the game and adds it to your app launcher. Run:  bash install.sh
set -e
here="$(cd "$(dirname "$0")" && pwd)"
if [ -e "$here/royal_rescue.py" ] || [ -e "$here/RoyalRescue" ]; then
    name=RoyalRescue title="Royal Rescue" source=royal_rescue.py
else
    name=VoidSquadron title="Void Squadron" source=void_squadron.py
fi

if [ -f "$here/$source" ]; then          # downloaded as source: build it first
    cd "$here"
    python3 -m venv env
    env/bin/pip install --quiet pygame-ce pyinstaller
    env/bin/pyinstaller --noconfirm --onefile --log-level WARN --name "$name" "$source"
    program="$here/dist/$name"
else                                     # already built
    program="$here/$name"
fi

data="${XDG_DATA_HOME:-$HOME/.local/share}"
folder="$data/$name"
mkdir -p "$folder" "$data/applications"
install -m755 "$program" "$folder/$name"
install -m644 "$here/intro_video.dat" "$folder/intro_video.dat"
install -m644 "$here/icon.png" "$folder/icon.png"

# bring saves along the first time, never overwriting newer ones
for old in "$here"/*.json "$(dirname "$program")"/*.json; do
    if [ -f "$old" ] && [ ! -e "$folder/$(basename "$old")" ]; then cp "$old" "$folder/"; fi
done

cat > "$data/applications/$name.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=$title
Comment=A pixel space shooter by Deth Media
Exec="$folder/$name"
Icon=$folder/icon.png
Categories=Game;
StartupWMClass=$name
Terminal=false
ENTRY
command -v update-desktop-database >/dev/null && update-desktop-database "$data/applications" || true
# a short command for the terminal: voidsquadron or royalrescue
short="$(echo "$name" | tr '[:upper:]' '[:lower:]')"
mkdir -p "$HOME/.local/bin"
printf '#!/bin/sh\nexec "%s" "$@"\n' "$folder/$name" > "$HOME/.local/bin/$short"
chmod +x "$HOME/.local/bin/$short"
echo "Installed. Look for \"$title\" in your app launcher."
echo "Or type this in a terminal: $short"
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "If \"$short\" is not found, run it as ~/.local/bin/$short" ;;
esac
