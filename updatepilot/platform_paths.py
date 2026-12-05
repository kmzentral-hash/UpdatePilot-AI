"""Resolve Windows PowerShell from the Windows system directory."""

import ctypes
import os
from pathlib import Path


def powershell_path() -> str:
    if os.name != "nt":
        raise RuntimeError("Windows PowerShell requires Windows.")

    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetSystemDirectoryW(buffer, len(buffer))

    if not length or length >= len(buffer):
        raise RuntimeError("Windows system directory unavailable.")

    path = Path(buffer.value) / "WindowsPowerShell" / "v1.0" / "powershell.exe"

    if not path.is_absolute() or not path.is_file():
        raise RuntimeError("Windows PowerShell unavailable.")

    return str(path)
