"""Builds the TTF fonts used in share images from the WOFF2 files in src/app/fonts.

`next/og` cannot read WOFF2 or variable fonts. Run after the fonts change, from frontend/:

    uv run --with fonttools --with brotli python scripts/build-share-fonts.py
"""

import tempfile
from pathlib import Path

from fontTools.merge import Merger
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONTS = Path(__file__).resolve().parent.parent / "src" / "app" / "fonts"

for family, weight in (("FamiljenGrotesk", 700), ("SourceSans3", 400), ("SourceSans3", 700)):
    with tempfile.TemporaryDirectory() as folder:
        parts = []

        for subset in ("latin", "latin-ext", "vietnamese"):
            font = instantiateVariableFont(TTFont(FONTS / f"{family}-{subset}.woff2"), {"wght": weight})
            font.flavor = None

            for table in ("GSUB", "GDEF", "STAT"):
                if table in font:
                    del font[table]

            part = f"{folder}/{subset}.ttf"
            font.save(part)
            parts.append(part)

        merged = Merger().merge(parts)
        merged["OS/2"].usWeightClass = weight
        merged.save(FONTS / f"{family}-{weight}.ttf")
        print(f"Wrote {family}-{weight}.ttf")
