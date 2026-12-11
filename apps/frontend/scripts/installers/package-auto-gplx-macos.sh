#!/usr/bin/env bash
# Builds the Auto GPLX app for macOS from this checkout and packs it for the GitHub release auto-gplx-macos: auto-gplx-macos.zip, and
# auto-gplx-macos.zip.sha256 with its checksum (what public/auto-gplx.sh downloads and checks).
#
#   ./package-auto-gplx-macos.sh [OUTPUT_DIR]      (default: the current folder)
#
# Run it on a Mac with the Xcode Command Line Tools (it takes a few minutes). Then put it out:
#   gh release upload auto-gplx-macos auto-gplx-macos.zip auto-gplx-macos.zip.sha256 --clobber
#   (and gh release edit auto-gplx-macos --notes-file <notes> with the commit and the checksum it printed)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PUBLIC="$HERE/../../public"
OUTPUT="$(cd "${1:-.}" && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

[ "$(uname -s)" = "Darwin" ] || { echo "The app for macOS is built on a Mac." >&2; exit 1; }

# The build of the installer (its --build), from the files of this checkout and into a folder of its own: nothing of ~/Applications or
# ~/.auto-gplx is touched, and the app that is packed is the one the installer would have made.
AUTO_GPLX_HOME="$WORK/home" AUTO_GPLX_APPS="$WORK/apps" bash "$PUBLIC/auto-gplx.sh" --build --source="$PUBLIC/auto-gplx" --no-open

APP="$WORK/apps/Auto GPLX.app"

codesign --verify --deep --strict "$APP"

# -y keeps the symlinks of the frameworks as symlinks and -X leaves out the extra attributes of macOS: done the other way the zip is a
# different app, and its signature is not valid when it is unpacked.
rm -f "$OUTPUT/auto-gplx-macos.zip" "$OUTPUT/auto-gplx-macos.zip.sha256"
(cd "$WORK/apps" && zip -q -r -y -X "$OUTPUT/auto-gplx-macos.zip" "Auto GPLX.app")
(cd "$OUTPUT" && shasum -a 256 auto-gplx-macos.zip >auto-gplx-macos.zip.sha256)

# Unpacked the way the installer unpacks it, it must be an app with a valid signature.
unzip -q "$OUTPUT/auto-gplx-macos.zip" -d "$WORK/check"
codesign --verify --deep --strict "$WORK/check/Auto GPLX.app"

echo "$OUTPUT/auto-gplx-macos.zip"
echo "$(awk '{print $1}' "$OUTPUT/auto-gplx-macos.zip.sha256")  sha256"

# The bank of questions is not published (see .gitignore): a build from a folder that has it holds it.
if [ -f "$PUBLIC/auto-gplx/questions.json" ]; then
  echo "WARNING: this zip holds the bank of questions (questions.json), which is not published: use it on this computer, and do not upload it to the release." >&2
fi

if git -C "$HERE" rev-parse HEAD >/dev/null 2>&1; then
  echo "$(git -C "$HERE" rev-parse HEAD)  commit"

  if [ -n "$(git -C "$HERE" status --porcelain -- "$PUBLIC/auto-gplx" "$PUBLIC/auto-gplx.sh")" ]; then
    echo "WARNING: the app files have changes that are not committed, so this build is not the build of that commit." >&2
  fi
fi
