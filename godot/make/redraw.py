"""Pixel art redrawn smooth and large (smooth.c), for the scripts beside this one. Needs a C compiler (Xcode's command line tools)."""
import subprocess
import tempfile
from pathlib import Path

import pygame

HERE = Path(__file__).resolve().parent
_tool = Path(tempfile.gettempdir()) / "ddf-smooth"


def redraw(picture, scale, near=0.7, alike=30, detail=1):
    if not _tool.exists() or _tool.stat().st_mtime < (HERE / "smooth.c").stat().st_mtime:
        subprocess.run(["cc", "-O3", "-ffast-math", "-mcpu=native", "-o", str(_tool), str(HERE / "smooth.c"), "-lm"], check=True)
    size = picture.get_size()
    made = subprocess.run([str(_tool), *map(str, (*size, scale, near, alike, detail))], input=pygame.image.tobytes(picture, "RGBA"),
                          capture_output=True, check=True).stdout
    wide, tall = (int(side * scale + 0.5) for side in size)
    return pygame.image.frombuffer(made, (wide, tall), "RGBA").copy()
