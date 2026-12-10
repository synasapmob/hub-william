#!/usr/bin/env bash
# AUTO GPLX — builds the Auto GPLX app on this Mac and installs it in ~/Applications. (The window is Qt, the same as on Windows.)
#
#   curl -fsSL https://hub-william.site/auto-gplx.sh | bash -s -- --url=https://hub-william.site
#
# Options:   --url=ORIGIN  where the source is downloaded from (default: https://hub-william.site)
#            --no-open     do not open the app once it is installed
# Settings:  AUTO_GPLX_HOME    working folder with the source and its Python (default: ~/.auto-gplx)
#            AUTO_GPLX_APPS    where the app is installed (default: ~/Applications)
#            AUTO_GPLX_PYTHON  the Python that builds the app (default: /usr/bin/python3)
#
# The app is built here, not downloaded, so macOS does not block it as an app from the internet.
set -euo pipefail

SITE_URL="https://hub-william.site"
OPEN_APP=1

for argument in "$@"; do
  case "$argument" in
    --url=*) SITE_URL="${argument#--url=}" ;;
    --no-open) OPEN_APP=0 ;;
    *)
      echo "Unknown option: $argument" >&2
      exit 2
      ;;
  esac
done

SITE_URL="${SITE_URL%/}"
APP_NAME="Auto GPLX"
# The permission macOS gives the app belongs to this name, so it stays the same across rebuilds.
IDENTIFIER="dev.personal.autoclick"
PYTHON="${AUTO_GPLX_PYTHON:-/usr/bin/python3}"
HOME_DIR="${AUTO_GPLX_HOME:-$HOME/.auto-gplx}"
APPS_DIR="${AUTO_GPLX_APPS:-$HOME/Applications}"
SOURCE_DIR="$HOME_DIR/source"
VENV_DIR="$HOME_DIR/venv"
LOG_FILE="$HOME_DIR/install.log"
BUILT_APP="$SOURCE_DIR/dist/$APP_NAME.app"
INSTALLED_APP="$APPS_DIR/$APP_NAME.app"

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

# py2app copies all of PySide6 (about 330 MB); the window needs QtCore, QtGui, QtWidgets (and QtDBus, which QtGui loads) and a few plugins.
# What is left is about a third of that. Done before the app is signed, since it changes what is in it.
prune_qt() {
  local pyside
  local module
  local framework

  while IFS= read -r -d "" pyside; do
    for module in "$pyside"/Qt*.abi3.so; do
      case "$(basename "$module")" in QtCore.abi3.so | QtGui.abi3.so | QtWidgets.abi3.so) ;; *) rm -f "$module" ;; esac
    done

    for framework in "$pyside"/Qt/lib/Qt*.framework; do
      case "$(basename "$framework")" in QtCore.framework | QtDBus.framework | QtGui.framework | QtWidgets.framework) ;; *) rm -rf "$framework" ;; esac
    done

    rm -rf "$pyside"/*.app "$pyside"/qml* "$pyside"/lupdate "$pyside"/lrelease "$pyside"/libpyside6qml* "$pyside"/include "$pyside"/glue "$pyside"/doc
    rm -rf "$pyside"/Qt/qml "$pyside"/Qt/translations "$pyside"/Qt/metatypes "$pyside"/Qt/libexec
    rm -rf "$pyside"/Qt/plugins/designer "$pyside"/Qt/plugins/qml* "$pyside"/Qt/plugins/sqldrivers "$pyside"/Qt/plugins/tls "$pyside"/Qt/plugins/networkinformation
    rm -rf "$pyside"/Qt/plugins/generic "$pyside"/Qt/plugins/iconengines "$pyside"/Qt/plugins/platforminputcontexts
    rm -rf "$pyside"/Qt/plugins/imageformats/libqpdf.dylib "$pyside"/Qt/plugins/imageformats/libqsvg.dylib
    find "$pyside" -name "*.pyi" -delete
  done < <(find "$1/Contents/Resources" -maxdepth 4 -type d -name PySide6 -print0 2>/dev/null)
}

[ "$(uname -s)" = "Darwin" ] || fail "$APP_NAME only runs on macOS here. On Windows: & ([scriptblock]::Create((irm $SITE_URL/auto-gplx-windows.ps1))) -Url $SITE_URL"
command -v curl >/dev/null 2>&1 || fail "$APP_NAME needs curl."
xcode-select -p >/dev/null 2>&1 || fail "Install the Xcode Command Line Tools first (run: xcode-select --install), then run this again."
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1 || fail "$APP_NAME needs Python 3.9 or newer; $PYTHON is not."

mkdir -p "$HOME_DIR"
: >"$LOG_FILE"

step "Downloading the source from $SITE_URL"
rm -rf "$SOURCE_DIR"
mkdir -p "$SOURCE_DIR"

for file in qt_app.py mac_system.py make_icns.py app_state.py click_timing.py engine.py key_sequence.py setup.py requirements-mac.txt; do
  curl -fsSL "$SITE_URL/auto-gplx/$file" -o "$SOURCE_DIR/$file" || fail "Could not download $SITE_URL/auto-gplx/$file"
done

step "Setting up Python (the first time takes a few minutes)"
[ -x "$VENV_DIR/bin/python" ] || run "$PYTHON" -m venv "$VENV_DIR"
# The Python that macOS ships has a pip too old to find the wheels of recent macOS versions.
run "$VENV_DIR/bin/python" -m pip install --quiet --upgrade pip
run "$VENV_DIR/bin/python" -m pip install --quiet -r "$SOURCE_DIR/requirements-mac.txt" py2app

step "Building $APP_NAME"
(cd "$SOURCE_DIR" && run "$VENV_DIR/bin/python" make_icns.py AutoGPLX.icns)
(cd "$SOURCE_DIR" && run "$VENV_DIR/bin/python" setup.py py2app)
prune_qt "$BUILT_APP"
run codesign --force --sign - "-r=designated => identifier \"$IDENTIFIER\"" "$BUILT_APP"
run codesign --verify --deep --strict "$BUILT_APP"

step "Installing it in $APPS_DIR"
mkdir -p "$APPS_DIR"
pkill -x "$APP_NAME" 2>/dev/null || true
rm -rf "$INSTALLED_APP"
run ditto "$BUILT_APP" "$INSTALLED_APP"
run codesign --verify --deep --strict "$INSTALLED_APP"

echo
echo "Installed: $INSTALLED_APP"
echo "The first time, macOS asks for the Accessibility permission. Allow it and the app works at once."
echo "To remove it: rm -rf \"$INSTALLED_APP\" \"$HOME_DIR\""

if [ "$OPEN_APP" = 1 ]; then
  open "$INSTALLED_APP"
fi
