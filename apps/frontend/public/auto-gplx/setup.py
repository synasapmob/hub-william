"""Build the macOS app: .venv/bin/python setup.py py2app  ->  dist/Auto GPLX.app"""
from setuptools import setup

setup(
    app=["autogplx.py"],
    name="Auto GPLX",
    options={
        "py2app": {
            "includes": ["objc", "AppKit", "Foundation", "Quartz", "ApplicationServices", "Vision", "app_state", "click_timing", "engine", "key_sequence", "screen_ocr", "screen_region"],
            "plist": {
                "CFBundleName": "Auto GPLX",
                "CFBundleDisplayName": "Auto GPLX",
                "CFBundleIdentifier": "dev.personal.autoclick",
                "CFBundleShortVersionString": "0.1.0",
                "NSHighResolutionCapable": True,
            },
        }
    },
    setup_requires=["py2app"],
)
