"""Paths for bundled resources and user-writable game data."""

import sys
from pathlib import Path


def resource_root():
    if getattr(sys, "frozen", False):
        bundled_root = getattr(sys, "_MEIPASS", None)
        if bundled_root is None:
            raise RuntimeError("The frozen resource directory is unavailable.")
        return Path(bundled_root)
    return Path(__file__).resolve().parent.parent
