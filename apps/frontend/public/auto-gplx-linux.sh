#!/usr/bin/env bash
# AUTO GPLX for Linux — installs the app in your home folder and adds it to the applications menu.
#
#   curl -fsSL https://hub-william.site/auto-gplx-linux.sh | bash -s -- --url=https://hub-william.site
#
# From a folder that holds the files (the .tar.gz of the app): ./install.sh
#
# Options:   --url=ORIGIN  where the source is downloaded from (default: https://hub-william.site)
#            --source=DIR  install the files of this folder, download nothing
#            --no-apt      do not install system packages (the ones missing are only listed)
#            --no-open     do not open the app once it is installed
# Settings:  AUTO_GPLX_HOME    where the app and its Python live (default: ~/.local/share/auto-gplx)
#            AUTO_GPLX_BIN     where the auto-gplx command goes (default: ~/.local/bin)
#            AUTO_GPLX_MENU    where the menu entry goes (default: ~/.local/share/applications)
#            AUTO_GPLX_PYTHON  the Python that makes the venv (default: python3)
#
# Works on Ubuntu 22.04 and newer in an Xorg session (Ubuntu on Xorg, Xfce...): it needs Python 3.10 or newer.
# The only time it asks for administrator rights is `apt-get install`, for what the app needs and the system lacks.
set -euo pipefail

SITE_URL="https://hub-william.site"
SOURCE=""
USE_APT=1
OPEN_APP=1

for argument in "$@"; do
  case "$argument" in
    --url=*) SITE_URL="${argument#--url=}" ;;
    --source=*) SOURCE="${argument#--source=}" ;;
    --no-apt) USE_APT=0 ;;
    --no-open) OPEN_APP=0 ;;
    *)
      echo "Unknown option: $argument" >&2
      exit 2
      ;;
  esac
done

SITE_URL="${SITE_URL%/}"
APP_NAME="Auto GPLX"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
HOME_DIR="${AUTO_GPLX_HOME:-$DATA_HOME/auto-gplx}"
BIN_DIR="${AUTO_GPLX_BIN:-$HOME/.local/bin}"
MENU_DIR="${AUTO_GPLX_MENU:-$DATA_HOME/applications}"
PYTHON="${AUTO_GPLX_PYTHON:-python3}"
APP_DIR="$HOME_DIR/app"
VENV_DIR="$HOME_DIR/venv"
LOG_FILE="$HOME_DIR/install.log"
COMMAND_FILE="$BIN_DIR/auto-gplx"
MENU_FILE="$MENU_DIR/auto-gplx.desktop"
# The libraries Qt needs to open its window, which a desktop Ubuntu has and a minimal one may not.
QT_PACKAGES="libglib2.0-0 libxcb-cursor0 libxkbcommon-x11-0 libegl1 libgl1 libfontconfig1 libdbus-1-3 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1"

fail() {
  echo "$1" >&2
  exit 1
}

step() {
  echo "==> $1"
}

# Runs a command with its output in the log, and shows the end of the log when it fails.
run() {
  if ! "$@" >>"$LOG_FILE" 2>&1; then
    echo "Failed: $*" >&2
    tail -n 15 "$LOG_FILE" >&2
    fail "The full log is in $LOG_FILE"
  fi
}

[ "$(uname -s)" = "Linux" ] || fail "$APP_NAME for Linux only runs on Linux. On a Mac: curl -fsSL $SITE_URL/auto-gplx.sh | bash -s -- --url=$SITE_URL"

# The folder of this script, when it is a file with its files beside it (the .tar.gz), and not `curl | bash`.
if [ -z "$SOURCE" ] && [ -f "${BASH_SOURCE[0]:-}" ] && [ -d "$(dirname "${BASH_SOURCE[0]}")/files" ]; then
  SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")/files" && pwd)"
fi

if [ -z "$SOURCE" ]; then
  command -v curl >/dev/null 2>&1 || fail "$APP_NAME needs curl (sudo apt install curl)."
fi

# ---- what the system lacks

missing=()

have_package() {
  # Ubuntu 24.04 and newer renamed some libraries with a t64 ending (libglib2.0-0 is libglib2.0-0t64 there).
  dpkg -s "$1" >/dev/null 2>&1 || dpkg -s "${1}t64" >/dev/null 2>&1
}

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  missing+=(python3 python3-venv)  # a Python that is not there has no venv either
else
  "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1 \
    || fail "$APP_NAME needs Python 3.10 or newer; $("$PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo "$PYTHON") is older. Ubuntu 22.04 and newer have it."
  "$PYTHON" -c 'import venv, ensurepip' >/dev/null 2>&1 || missing+=(python3-venv)
fi

if command -v dpkg >/dev/null 2>&1; then
  for package in $QT_PACKAGES; do
    have_package "$package" || missing+=("$package")
  done
fi

player=0
for command in paplay pw-play aplay; do command -v "$command" >/dev/null 2>&1 && player=1; done
[ "$player" = 1 ] || missing+=(pulseaudio-utils)

speaker=0
for command in espeak-ng espeak spd-say; do command -v "$command" >/dev/null 2>&1 && speaker=1; done
[ "$speaker" = 1 ] || missing+=(espeak-ng)

mkdir -p "$HOME_DIR"
: >"$LOG_FILE"

if [ "${#missing[@]}" -gt 0 ]; then
  if [ "$USE_APT" = 1 ] && command -v apt-get >/dev/null 2>&1; then
    step "Installing what the system lacks (it may ask for your password): ${missing[*]}"
    if [ "$(id -u)" = 0 ]; then
      SUDO=""
    else
      command -v sudo >/dev/null 2>&1 || fail "Run this as root, or install these first: apt-get install ${missing[*]}"
      SUDO="sudo"
    fi
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get update -qq >>"$LOG_FILE" 2>&1 || echo "apt-get update failed; trying with what is known." >&2
    run $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y "${missing[@]}"
  else
    echo "These packages are missing and were not installed: ${missing[*]}" >&2
    echo "On Ubuntu: sudo apt-get install ${missing[*]}" >&2
  fi
fi

# ---- the app

step "Getting the source"
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR"

for file in linux_app.py linux_system.py engine.py key_sequence.py click_timing.py app_state.py requirements-linux.txt; do
  if [ -n "$SOURCE" ]; then
    cp "$SOURCE/$file" "$APP_DIR/$file" || fail "Could not copy $SOURCE/$file"
  else
    curl -fsSL "$SITE_URL/auto-gplx/$file" -o "$APP_DIR/$file" || fail "Could not download $SITE_URL/auto-gplx/$file"
  fi
done

step "Setting up Python (the first time takes a few minutes)"
[ -x "$VENV_DIR/bin/python" ] || run "$PYTHON" -m venv "$VENV_DIR"
run "$VENV_DIR/bin/python" -m pip install --quiet --upgrade pip
run "$VENV_DIR/bin/python" -m pip install --quiet -r "$APP_DIR/requirements-linux.txt"

step "Checking that the window can open"
check() {
  QT_QPA_PLATFORM="$1" "$VENV_DIR/bin/python" -c "import sys; sys.path.insert(0, '$APP_DIR'); import linux_system; from PySide6.QtWidgets import QApplication; QApplication([])" >>"$LOG_FILE" 2>&1
}
if ! check offscreen; then
  tail -n 8 "$LOG_FILE" >&2
  fail "The app's libraries do not load on this system. The full log is in $LOG_FILE"
fi
if [ -n "${DISPLAY:-}" ] && ! check xcb; then  # on a desktop: the real window system, not only the library
  tail -n 8 "$LOG_FILE" >&2
  fail "Qt cannot open a window on this screen (a library for it is probably missing). The full log is in $LOG_FILE"
fi

step "Adding the command and the menu entry"
mkdir -p "$BIN_DIR" "$MENU_DIR"
cat >"$COMMAND_FILE" <<EOF
#!/bin/sh
exec "$VENV_DIR/bin/python" "$APP_DIR/linux_app.py" "\$@"
EOF
chmod +x "$COMMAND_FILE"
cat >"$MENU_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=$APP_NAME
Comment=Presses keys and clicks for you
Exec=$COMMAND_FILE
Terminal=false
Categories=Utility;
EOF

echo
echo "Installed. Open it from the applications menu, or run: $COMMAND_FILE"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "($BIN_DIR is not in your PATH, so use the full path above, or log in again.)" ;;
esac

if [ "${XDG_SESSION_TYPE:-}" = "wayland" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
  echo
  echo "This is a Wayland session: the clicks and keys only reach the apps that run through XWayland."
  echo "For every app, log out and choose an Xorg session on the login screen (Ubuntu on Xorg, Xfce)."
fi

echo "To remove it: rm -rf \"$HOME_DIR\" \"$COMMAND_FILE\" \"$MENU_FILE\""

if [ "$OPEN_APP" = 1 ] && [ -n "${DISPLAY:-}" ]; then
  nohup "$COMMAND_FILE" >>"$LOG_FILE" 2>&1 &
fi
