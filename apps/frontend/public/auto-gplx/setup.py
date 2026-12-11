"""Build the macOS app: .venv/bin/python setup.py py2app  ->  dist/Auto GPLX.app"""
import os

from setuptools import setup

BANK = "questions.json"  # the bank of questions of the Smart Pointer tab: not in the repository (see .gitignore), so the app has it only when this folder does

setup(
    app=["qt_app.py"],
    name="Auto GPLX",
    options={
        "py2app": {
            "includes": ["objc", "AppKit", "Foundation", "Quartz", "ApplicationServices", "app_state", "click_timing", "engine", "key_sequence", "mac_system", "question_bank"],
            "packages": ["PySide6", "shiboken6"],
            "excludes": ["windows_system", "tkinter"],
            "resources": [BANK] if os.path.exists(BANK) else [],
            "iconfile": "AutoGPLX.icns",  # made by make_icns.py before the build
            "plist": {
                "CFBundleName": "Auto GPLX",
                "CFBundleDisplayName": "Auto GPLX",
                "CFBundleIdentifier": "dev.personal.autoclick",
                "CFBundleShortVersionString": "0.2.0",
                "NSHighResolutionCapable": True,
            },
        }
    },
    setup_requires=["py2app"],
)
