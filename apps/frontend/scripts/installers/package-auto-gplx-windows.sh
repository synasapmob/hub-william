#!/usr/bin/env bash
# Packs Auto GPLX for Windows into one file, auto-gplx-windows.zip: the installer and the files it installs.
#
#   ./package-auto-gplx-windows.sh [OUTPUT_DIR]      (default: the current folder)
#
# On the machine that has it (PowerShell):
#   Expand-Archive auto-gplx-windows.zip . ; powershell -ExecutionPolicy Bypass -File .\auto-gplx-windows\install.ps1
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PUBLIC="$HERE/../../public"
OUTPUT="$(cd "${1:-.}" && pwd)"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

# The files are the ones the installer lists, so what is packed and what is installed cannot drift apart.
FILES="$(sed -n 's/^\$Files = @(\(.*\))$/\1/p' "$PUBLIC/auto-gplx-windows.ps1" | tr -d '", ' | sed 's/\.py/.py /g; s/\.txt/.txt /g; s/\.json/.json /g')"
[ -n "$FILES" ] || { echo "Could not read the list of files from auto-gplx-windows.ps1" >&2; exit 1; }

mkdir -p "$STAGE/auto-gplx-windows/files"
cp "$PUBLIC/auto-gplx-windows.ps1" "$STAGE/auto-gplx-windows/install.ps1"

for file in $FILES; do
  cp "$PUBLIC/auto-gplx/$file" "$STAGE/auto-gplx-windows/files/$file"
done

# A double click on install.ps1 opens it in Notepad, and Windows will not run a script by itself, so install.cmd is the file to
# double click: it runs install.ps1 and keeps its window open until a key is pressed. (CRLF line ends, as cmd likes them.)
cat >"$STAGE/auto-gplx-windows/install.cmd" <<'CMD'
@echo off
title Auto GPLX installer
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
echo.
pause
CMD
sed -i.bak 's/$/\r/' "$STAGE/auto-gplx-windows/install.cmd" && rm "$STAGE/auto-gplx-windows/install.cmd.bak"

cat >"$STAGE/auto-gplx-windows/README.txt" <<'TEXT'
Auto GPLX for Windows (Windows 10 or newer)

Double click install.cmd. (install.ps1 is the script it runs: a double click on it only opens Notepad.)

From PowerShell, in this folder, it is the same as:

  powershell -ExecutionPolicy Bypass -File .\install.ps1

It needs Python 3.10 or newer (winget installs it when it is missing) and internet, to download PySide6.
Then open Auto GPLX from the Start menu.
To remove it: delete the folder %LOCALAPPDATA%\Auto GPLX and the Start menu entry.
TEXT

# -X leaves out who made the file and when it was last looked at, so no name of this machine is in the zip
rm -f "$OUTPUT/auto-gplx-windows.zip"
(cd "$STAGE" && zip -q -r -X "$OUTPUT/auto-gplx-windows.zip" auto-gplx-windows)
echo "$OUTPUT/auto-gplx-windows.zip"
