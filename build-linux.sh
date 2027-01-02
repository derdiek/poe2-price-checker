#!/bin/bash
# Baut die Linux-Version: ./build-linux.sh [Zielordner]. Braucht python3, python3-tk, python3-venv und binutils.
set -e
here=$(cd "$(dirname "$0")" && pwd); out=$(realpath -m "${1:-$here/dist}"); work=${LOOTSCALE_BUILD:-$here/build/linux}
version=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$here/pricecheck/version.py")
mkdir -p "$work" "$out"
[ -d "$work/venv" ] || python3 -m venv --system-site-packages "$work/venv"
"$work/venv/bin/python" -m pip install -q pyinstaller
cp "$here/main.pyw" "$work/main.py"
cd "$work"
venv/bin/python -m PyInstaller --noconfirm --clean --onefile --name lootscale --paths "$here" --hidden-import tkinter.messagebox \
  --add-data "$here/pricecheck/icon.png:pricecheck" --add-data "$here/pricecheck/seed:pricecheck/seed" \
  --add-data "$here/tools/mods.json:pricecheck/seed" --add-data "$here/tools/names.json:pricecheck/seed" \
  --distpath "$work/exe" --workpath "$work/tmp" --specpath "$work" main.py
pack="$work/LootScale"; rm -rf "$pack"; mkdir "$pack"
cp exe/lootscale "$here/LINUX.txt" "$here/THIRD-PARTY.txt" "$pack/"; cp "$here/LICENSE" "$pack/LICENSE.txt"
chmod 755 "$pack/lootscale"; chmod 644 "$pack"/*.txt
tar -C "$work" --owner=0 --group=0 -czf "$out/LootScale-$version-linux-x86_64.tar.gz" LootScale
ls -la "$out/LootScale-$version-linux-x86_64.tar.gz"
