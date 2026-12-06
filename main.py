#!/usr/bin/env python3
"""Entry point for the NI1205 front page.

The front page was rendered at build time (render.py, Pillow plus real
system fonts) into entry.png, which ships in this repository. This script
is standard library only: it copies the rendered image to /output/entry.png.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "entry.png")
DST = "/output/entry.png"


def main():
    os.makedirs("/output", exist_ok=True)
    shutil.copyfile(SRC, DST)


if __name__ == "__main__":
    main()
