"""Opens a folder in the OS's file browser."""
from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path


def open_in_file_browser(path: str | Path) -> None:
    path = Path(path)
    system = platform.system()
    try:
        if system == "Windows":
            os.startfile(path)  # type: ignore[attr-defined]
        elif system == "Linux":
            subprocess.Popen(["xdg-open", str(path)])
        elif system == "Darwin":
            subprocess.Popen(["open", str(path)])
    except Exception as exc:
        print(f"[vault-guard] Could not open file browser: {exc}")
