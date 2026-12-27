"""Capa Infrastructure: utilidades compartidas (localización de ffmpeg/ffprobe)."""
from __future__ import annotations

import glob
import os
import shutil


def find_ffmpeg_binary(name: str = "ffmpeg") -> str:
    exe = f"{name}.exe" if os.name == "nt" else name
    which = shutil.which(name) or shutil.which(exe)
    if which:
        return which
    candidates = glob.glob(
        os.path.expandvars(rf"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\**\{exe}"),
        recursive=True,
    ) + glob.glob(
        os.path.expandvars(rf"%LOCALAPPDATA%\Microsoft\WinGet\Links\{exe}"),
    )
    for c in candidates:
        if os.path.isfile(c):
            return c
    raise FileNotFoundError(f"No se encontró {exe} en PATH ni en WinGet.")
