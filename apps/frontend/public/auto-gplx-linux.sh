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
#            AUTO_GPLX_OS_RELEASE  the file that names the Ubuntu release (default: /etc/os-release)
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
OS_RELEASE="${AUTO_GPLX_OS_RELEASE:-/etc/os-release}"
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

# The first apt-get that could not reach its mirror, in words the person can act on.
network_hint() {
  local url
  url="$(grep -E 'Failed to fetch|^Err:' "$LOG_FILE" 2>/dev/null | grep -o -E 'https?://[^/ ]+' | head -n 1 || true)"
  if [ -n "$url" ]; then
    echo "apt could not reach $url. Check that this machine has internet, or open Software & Updates and set \"Download from\" to \"Main server\"; then run this again."
  fi
}

python_old() {
  "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1 && return 1
  return 0
}

too_old_message() {
  echo "$APP_NAME needs Python 3.10 or newer; $("$PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || echo "$PYTHON") is older. Ubuntu 22.04 and newer have it."
}

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  missing+=(python3 python3-venv)  # a Python that is not there has no venv either
else
  ! python_old || fail "$(too_old_message)"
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
{
  echo "installer: $(date)"
  grep -E '^PRETTY_NAME=' "$OS_RELEASE" 2>/dev/null || true
  echo "machine: $(uname -m); session: ${XDG_SESSION_TYPE:-unknown}; display: ${DISPLAY:-none}"
  echo "missing before: ${missing[*]:-nothing}"
} >>"$LOG_FILE"

unavailable=()  # what the system lacks and apt could not give

# `remaining` is the packages of `missing` that dpkg still lacks.
remaining=()
find_remaining() {
  local package
  remaining=()
  for package in "${missing[@]}"; do
    have_package "$package" || remaining+=("$package")
  done
}

if [ "${#missing[@]}" -gt 0 ]; then
  if [ "$USE_APT" = 1 ] && command -v apt-get >/dev/null 2>&1; then
    step "Installing what the system lacks (it may ask for your password): ${missing[*]}"
    if [ "$(id -u)" = 0 ]; then
      SUDO=""
    else
      command -v sudo >/dev/null 2>&1 || fail "Run this as root, or install these first: apt-get install ${missing[*]}"
      SUDO="sudo"
    fi
    apt_run() {
      $SUDO env DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::http::Timeout=15 -o Acquire::Retries=1 "$@" >>"$LOG_FILE" 2>&1
    }

    # Ubuntu's own archive, for when the mirror in the settings cannot be reached (a mirror that is down, or blocked). Nothing
    # in the settings is changed: its sources live in a temporary folder that only these apt-get calls look at.
    official_dir=""
    official_ready=0
    official_get() {
      apt_run -o Dir::Etc::sourcelist=/dev/null -o Dir::Etc::sourceparts="$official_dir" -o Dir::State::lists="$official_dir/lists" "$@"
    }
    official_prepare() {
      local codename uri
      official_dir="$(mktemp -d)"
      codename="$(. "$OS_RELEASE" 2>/dev/null; echo "${VERSION_CODENAME:-}")"
      case "$(dpkg --print-architecture)" in
        amd64 | i386) uri="http://archive.ubuntu.com/ubuntu" ;;
        *) uri="http://ports.ubuntu.com/ubuntu-ports" ;;
      esac
      [ -n "$codename" ] || return 0
      cat >"$official_dir/ubuntu.sources" <<SOURCES
Types: deb
URIs: $uri
Suites: $codename $codename-updates $codename-security
Components: main universe
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
SOURCES
      mkdir -p "$official_dir/lists/partial"
      if official_get update -qq; then
        official_ready=1
      fi
    }

    # A mirror that cannot be reached must not stop what the other sources can give, so nothing here ends the install: what
    # the app really needs is checked below, by opening it.
    apt_run update -qq || echo "  apt could not update its lists from every source; going on with what it has."
    apt_run install -y "${missing[@]}" || true
    find_remaining

    if [ "${#remaining[@]}" -gt 0 ]; then
      echo "  Your Ubuntu mirror did not give everything; trying Ubuntu's official archive (nothing in your settings is changed)."
      official_prepare
      if [ "$official_ready" = 1 ]; then
        if ! official_get install -y "${remaining[@]}"; then
          for package in "${remaining[@]}"; do  # one that does not exist must not keep the others from being installed
            official_get install -y "$package" || true
          done
        fi
      fi
      find_remaining
    fi

    [ -z "$official_dir" ] || rm -rf "$official_dir"
    [ "${#remaining[@]}" -eq 0 ] || unavailable=("${remaining[@]}")
  else
    echo "These packages are missing and were not installed: ${missing[*]}" >&2
    echo "On Ubuntu: sudo apt-get install ${missing[*]}" >&2
    unavailable=("${missing[@]}")
  fi

  # Python and its venv are the one thing nothing can go on without.
  command -v "$PYTHON" >/dev/null 2>&1 || fail "Python 3 is not installed and could not be. $(network_hint) Later: sudo apt-get install python3 python3-venv"
  ! python_old || fail "$(too_old_message)"
  "$PYTHON" -c 'import venv, ensurepip' >/dev/null 2>&1 || fail "python3-venv is not installed and could not be. $(network_hint) Later: sudo apt-get install python3-venv"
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
"$VENV_DIR/bin/python" -m pip install --quiet --upgrade pip >>"$LOG_FILE" 2>&1 || true  # the pip that comes with Python is enough
if ! "$VENV_DIR/bin/python" -m pip install --quiet -r "$APP_DIR/requirements-linux.txt" >>"$LOG_FILE" 2>&1; then
  tail -n 8 "$LOG_FILE" >&2
  fail "Could not download the Python packages (PySide6 is about 100 MB, from pypi.org). Check that this machine has internet, then run this again. The full log is in $LOG_FILE"
fi

step "Checking that the window can open"
check() {
  QT_QPA_PLATFORM="$1" "$VENV_DIR/bin/python" -c "import sys; sys.path.insert(0, '$APP_DIR'); import linux_system; from PySide6.QtWidgets import QApplication; QApplication([])" >>"$LOG_FILE" 2>&1
}
cannot_open() {
  tail -n 8 "$LOG_FILE" >&2
  [ "${#unavailable[@]}" -eq 0 ] || echo "These could not be installed: ${unavailable[*]}  (later: sudo apt-get install ${unavailable[*]})" >&2
  network_hint >&2
  fail "$1 The full log is in $LOG_FILE"
}
if ! check offscreen; then
  cannot_open "The app's libraries do not load on this system."
fi
if [ -n "${DISPLAY:-}" ] && ! check xcb; then  # on a desktop: the real window system, not only the library
  cannot_open "Qt cannot open a window on this screen (a library for it is probably missing)."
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

if [ "${#unavailable[@]}" -gt 0 ]; then
  echo
  echo "These packages could not be installed: ${unavailable[*]}"
  case " ${unavailable[*]} " in
    *" pulseaudio-utils "*) echo "  - no click sound until pulseaudio-utils is installed" ;;
  esac
  case " ${unavailable[*]} " in
    *" espeak-ng "*) echo "  - no spoken count until espeak-ng is installed" ;;
  esac
  network_hint
  echo "  When it works: sudo apt-get install ${unavailable[*]}"
fi

if [ "${XDG_SESSION_TYPE:-}" = "wayland" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
  echo
  echo "This is a Wayland session: the clicks and keys only reach the apps that run through XWayland."
  echo "For every app, log out and choose an Xorg session on the login screen (Ubuntu on Xorg, Xfce)."
fi

echo "To remove it: rm -rf \"$HOME_DIR\" \"$COMMAND_FILE\" \"$MENU_FILE\""

if [ "$OPEN_APP" = 1 ] && [ -n "${DISPLAY:-}" ]; then
  nohup "$COMMAND_FILE" >>"$LOG_FILE" 2>&1 &
fi
