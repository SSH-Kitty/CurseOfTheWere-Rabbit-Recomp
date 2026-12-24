#!/usr/bin/env python3
"""Makes resources/ui/, the files the game's "Preparing the game" window draws with, from the launcher's own:
the garden snapshots (one per season and time of day, bottom band as JPEG), the Cheese Moon logos and the fonts
(Fredoka 600, Nunito 600/800 from @fontsource, WOFF turned into TTF for Dear ImGui).

Needs Pillow (with WebP) and fontTools, the launcher's node_modules (npm install in launcher/ui) and the logo
cutouts in temp-assets/logo/. Run from anywhere: python3 tools/ui_assets.py
"""
import pathlib
import shutil

from fontTools.ttLib import TTFont
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "resources" / "ui"
SNAPS = ROOT / "launcher" / "ui" / "public" / "garden" / "snaps"
FONTS = ROOT / "launcher" / "ui" / "node_modules" / "@fontsource"
LOGOS = ROOT / "temp-assets" / "logo"

W, H = 1280, 640  # 2:1, the window is a little wider; it is drawn bottom aligned and cut at the sides


def main():
    (OUT / "garden").mkdir(parents=True, exist_ok=True)
    for webp in sorted(SNAPS.glob("*.webp")):
        img = Image.open(webp).convert("RGB")
        band = img.crop((0, img.height - img.width // 2, img.width, img.height))  # the garden, not the extra sky
        band.resize((W, H), Image.LANCZOS).save(OUT / "garden" / (webp.stem + ".jpg"), quality=84, optimize=True)
    for png in sorted(LOGOS.glob("logo-*.png")):
        img = Image.open(png).convert("RGBA")
        img.thumbnail((160, 160), Image.LANCZOS)
        img.save(OUT / png.name, optimize=True)
    for family, weight in (("fredoka", 600), ("nunito", 600), ("nunito", 800)):
        font = TTFont(FONTS / family / "files" / f"{family}-latin-{weight}-normal.woff")
        font.flavor = None
        font.save(OUT / f"{family}-{weight}.ttf")
    shutil.copy(FONTS / "fredoka" / "LICENSE", OUT / "OFL-Fredoka.txt")
    shutil.copy(FONTS / "nunito" / "LICENSE", OUT / "OFL-Nunito.txt")
    for f in sorted(OUT.rglob("*")):
        if f.is_file():
            print(f"{f.stat().st_size:>8}  {f.relative_to(OUT)}")


if __name__ == "__main__":
    main()
