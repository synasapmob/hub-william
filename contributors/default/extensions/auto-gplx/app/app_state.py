"""What Auto GPLX keeps from one run of the app to the next: a small JSON file, read when the app opens and written as
things change. No macOS needed, so the tests run anywhere.

The file is state.json in ~/Library/Application Support/Auto GPLX on macOS and in %APPDATA%\\Auto GPLX on Windows (any other system
keeps it in ~/.auto-gplx, so the tests run anywhere). AUTO_GPLX_STATE names another file, for tests.
Deleting it brings every setting back to what it is on a first run.
"""
import json
import os
import sys

VERSION = 2
FILE_NAME = "state.json"


def state_folder(platform=None, environment=None):
    """Where the file lives on a system: the place that system keeps the settings of an app."""
    platform = sys.platform if platform is None else platform
    environment = os.environ if environment is None else environment

    if platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Auto GPLX")

    if platform == "win32":
        return os.path.join(environment.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming"), "Auto GPLX")

    return os.path.expanduser("~/.auto-gplx")  # not a system the app runs on yet: a place of its own, in the home folder


def state_path():
    return os.environ.get("AUTO_GPLX_STATE") or os.path.join(state_folder(), FILE_NAME)


def load_state(path):
    """The saved state, or {} when there is none, it is of another version, or it cannot be read.

    A file that cannot be read is put aside as state.json.bad, so that what it holds is not written over.
    """
    try:
        with open(path, encoding="utf-8") as file:
            state = json.load(file)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        try:
            os.replace(path, path + ".bad")
        except OSError:
            pass

        return {}

    if not isinstance(state, dict) or state.get("version") not in (1, VERSION):
        return {}

    return state


def write_state(path, state):
    """Writes the state whole or not at all: a file half written by a crash would lose everything."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    temporary = path + ".tmp"

    with open(temporary, "w", encoding="utf-8") as file:
        json.dump({"version": VERSION, **state}, file, indent=2, sort_keys=True, ensure_ascii=False)
        file.write("\n")

    os.replace(temporary, path)


def as_text(value, default):
    return value if isinstance(value, str) else default


def as_bool(value, default):
    return value if isinstance(value, bool) else default


def as_int(value, low, high, default):
    """A whole number from low to high; a bool is not one, and neither is a float."""
    return value if type(value) is int and low <= value <= high else default


def as_position(value):
    """(x, y) from a saved [x, y], or None when it is not two numbers (None is how "no position saved" is kept)."""
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None

    x, y = value

    if any(type(part) not in (int, float) or part != part for part in (x, y)):  # a bool or a NaN is not a coordinate
        return None

    return x, y
