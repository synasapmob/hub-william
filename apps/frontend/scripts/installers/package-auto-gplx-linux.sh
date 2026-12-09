#!/usr/bin/env bash
# Packs Auto GPLX for Linux into one file, auto-gplx-linux.tar.gz: the installer and the files it installs.
#
#   ./package-auto-gplx-linux.sh [OUTPUT_DIR]      (default: the current folder)
#
# On the machine that has it:  tar xzf auto-gplx-linux.tar.gz && cd auto-gplx-linux && ./install.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PUBLIC="$HERE/../../public"
OUTPUT="$(cd "${1:-.}" && pwd)"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

# The files are the ones the installer lists, so what is packed and what is installed cannot drift apart.
FILES="$(sed -n 's/^for file in \(.*\); do$/\1/p' "$PUBLIC/auto-gplx-linux.sh")"
[ -n "$FILES" ] || { echo "Could not read the list of files from auto-gplx-linux.sh" >&2; exit 1; }

mkdir -p "$STAGE/auto-gplx-linux/files"
cp "$PUBLIC/auto-gplx-linux.sh" "$STAGE/auto-gplx-linux/install.sh"
chmod +x "$STAGE/auto-gplx-linux/install.sh"

for file in $FILES; do
  cp "$PUBLIC/auto-gplx/$file" "$STAGE/auto-gplx-linux/files/$file"
done

cat >"$STAGE/auto-gplx-linux/README.txt" <<'TEXT'
Auto GPLX for Linux (Ubuntu 22.04 and newer, in an Xorg session)

  ./install.sh

It asks for your password once, to install the system packages the app needs (apt-get). Use --no-apt to skip that.
Then open Auto GPLX from the applications menu, or run ~/.local/bin/auto-gplx
To remove it: rm -rf ~/.local/share/auto-gplx ~/.local/bin/auto-gplx ~/.local/share/applications/auto-gplx.desktop
TEXT

# the owner of every entry is root, so the name of whoever packs it is not in the file
COPYFILE_DISABLE=1 tar --no-xattrs --uid 0 --gid 0 --uname root --gname root -czf "$OUTPUT/auto-gplx-linux.tar.gz" -C "$STAGE" auto-gplx-linux
echo "$OUTPUT/auto-gplx-linux.tar.gz"
