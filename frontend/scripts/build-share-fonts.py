"""Builds the TTF fonts used in share images from the WOFF2 files in src/app/fonts.

`next/og` cannot read WOFF2 or variable fonts. Run after the fonts change, from frontend/:

    uv run --with fonttools --with brotli python scripts/build-share-fonts.py

Also writes `share-font-coverage.json`: the letters these fonts can draw in a
player's name. For any other letter `next/og` would send the text to Google
Fonts, which must not happen with names. To write only that file:

    uv run --with fonttools python scripts/build-share-fonts.py --coverage

`NotoSansEthiopic-700.ttf` is made from a file that is not in this repository,
`ofl/notosansethiopic/NotoSansEthiopic[wdth,wght].ttf` of github.com/google/fonts.
To make it again, and the coverage with it:

    uv run --with fonttools python scripts/build-share-fonts.py --ethiopic <file>
"""

import json
import sys
import tempfile
from pathlib import Path

from fontTools.merge import Merger
from fontTools.subset import Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONTS = Path(__file__).resolve().parent.parent / "src" / "app" / "fonts"

# The fonts for names in the story image. Keep in step with `loadShareAssets` in src/app/og/_lib/render.tsx.
NAME_FONTS = ("SourceSans3-700.ttf", "NotoSansEthiopic-700.ttf")

# Everything from U+1200 to U+139F, and the later extensions.
ETHIOPIC = [*range(0x1200, 0x13A0), *range(0x2D80, 0x2DE0), *range(0xAB00, 0xAB30), *range(0x1E7E0, 0x1E800)]


def build_fonts() -> None:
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


def build_ethiopic(source: str) -> None:
    font = instantiateVariableFont(TTFont(source), {"wght": 700, "wdth": 100})
    # Only Ethiopic, so that Latin letters always come from Source Sans 3.
    subsetter = Subsetter()
    subsetter.populate(unicodes=ETHIOPIC)
    subsetter.subset(font)

    for table in ("GSUB", "GDEF", "STAT"):
        if table in font:
            del font[table]

    font["OS/2"].usWeightClass = 700
    font.save(FONTS / "NotoSansEthiopic-700.ttf")
    print("Wrote NotoSansEthiopic-700.ttf")


def write_coverage() -> None:
    """Write the covered code points as a flat list: first, last, first, last…"""

    codes = sorted({code for name in NAME_FONTS for code in TTFont(FONTS / name).getBestCmap()})
    ranges: list[int] = []

    for code in codes:
        if ranges and code == ranges[-1] + 1:
            ranges[-1] = code
        else:
            ranges += [code, code]

    (FONTS / "share-font-coverage.json").write_text(json.dumps(ranges, separators=(",", ":")) + "\n")
    print(f"Wrote share-font-coverage.json: {len(codes)} letters")


if "--ethiopic" in sys.argv:
    build_ethiopic(sys.argv[sys.argv.index("--ethiopic") + 1])
elif "--coverage" not in sys.argv:
    build_fonts()

write_coverage()
