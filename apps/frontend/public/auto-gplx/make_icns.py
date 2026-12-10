"""Writes the icon of the Mac app (an .icns file): `python make_icns.py AutoGPLX.icns`. The picture is the one the window draws (qt_app.app_icon)."""
import os
import subprocess
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication

import qt_app

SIZES = (16, 32, 128, 256, 512)  # the points of an iconset; each is also made at twice the pixels


def main(target):
    app = QGuiApplication([])

    with tempfile.TemporaryDirectory() as folder:
        iconset = os.path.join(folder, "AutoGPLX.iconset")

        os.makedirs(iconset)

        for points in SIZES:
            for scale in (1, 2):
                pixels = points * scale
                name = f"icon_{points}x{points}" + ("@2x" if scale == 2 else "") + ".png"

                if not qt_app.app_icon(pixels // 2, qt_app.DOCK_MARGIN).save(os.path.join(iconset, name)):  # app_icon(n) is 2n pixels wide
                    raise SystemExit(f"could not write {name}")

        subprocess.run(["iconutil", "-c", "icns", iconset, "-o", target], check=True)

    del app


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "AutoGPLX.icns")
