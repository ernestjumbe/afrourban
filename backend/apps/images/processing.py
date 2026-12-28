"""Making the large and the small file from what a person sent (FR-14 to FR-17).

Pillow only: no database and no storage. Large images need much memory, so run this in
the Celery worker, one at a time, and never in a web container (design 7.5).
"""

from __future__ import annotations

import struct
import warnings
import zlib
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageCms, UnidentifiedImageError

from apps.images.kinds import (
    KINDS,
    MAX_JPEG_PIXELS,
    MAX_OTHER_PIXELS,
    FailureCode,
    KindSizes,
)

QUALITY = 80
_FORMATS = ("JPEG", "PNG", "WEBP")
# What Pillow raises for damaged files, depending on where the damage is.
_DAMAGED = (
    OSError,
    SyntaxError,
    ValueError,
    EOFError,
    IndexError,
    KeyError,
    TypeError,
    OverflowError,
    struct.error,
    zlib.error,
)
_ORIENTATION_TAG = 0x0112
_TURNS = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_270,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}


class ImageRejected(Exception):
    """The image cannot be used. ``code`` is a ``FailureCode``."""

    def __init__(self, code: FailureCode) -> None:
        super().__init__(code.value)
        self.code = code


@dataclass(frozen=True)
class ProcessedImage:
    """The two files, as WebP."""

    large: bytes
    small: bytes


def image_process(*, data: bytes, kind: str) -> ProcessedImage:
    """Return the large and the small file. Raises ``ImageRejected``."""

    sizes = KINDS[kind]
    image = _open(data)
    try:
        large = _make_large(image, sizes)
        small = _shrink(large, sizes.small)
        return ProcessedImage(large=_encode(large), small=_encode(small))
    except _DAMAGED as error:
        raise ImageRejected(FailureCode.UNREADABLE) from error


def _open(data: bytes) -> Image.Image:
    """Open the file without decoding it, and refuse what is too much work."""

    try:
        with warnings.catch_warnings():
            # Our own limit below is lower than the one Pillow warns about.
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image = Image.open(BytesIO(data), formats=_FORMATS)
    except Image.DecompressionBombError as error:
        raise ImageRejected(FailureCode.TOO_MANY_PIXELS) from error
    except UnidentifiedImageError as error:
        code = (
            FailureCode.UNREADABLE if _looks_allowed(data) else FailureCode.WRONG_TYPE
        )
        raise ImageRejected(code) from error
    except _DAMAGED as error:
        raise ImageRejected(FailureCode.UNREADABLE) from error

    # Phones also write "MPO": a JPEG with more pictures behind the first.
    is_jpeg = image.format in ("JPEG", "MPO")
    if image.width * image.height > (MAX_JPEG_PIXELS if is_jpeg else MAX_OTHER_PIXELS):
        raise ImageRejected(FailureCode.TOO_MANY_PIXELS)
    return image


def _looks_allowed(data: bytes) -> bool:
    """Whether the file starts like one of our formats, so that it is only damaged."""

    return (
        data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"))
        or data[:4] == b"RIFF"
        and data[8:12] == b"WEBP"
    )


def _make_large(image: Image.Image, sizes: KindSizes) -> Image.Image:
    orientation = _orientation(image)
    profile = image.info.get("icc_profile")
    # JPEG only: decode at a reduced size, still twice as large as needed.
    image.draft(image.mode, (sizes.large * 2, sizes.large * 2))
    image = _simple_mode(image)

    if sizes.square:
        side = min(image.size)
        target = min(side, sizes.large)
        left, top = (image.width - side) / 2, (image.height - side) / 2
        large = image.resize(
            (target, target),
            Image.Resampling.LANCZOS,
            box=(left, top, left + side, top + side),
        )
    else:
        large = _shrink(image, sizes.large)

    large = _to_srgb(large, profile)
    if orientation in _TURNS:
        large = large.transpose(_TURNS[orientation])
    return large


def _orientation(image: Image.Image) -> int:
    try:
        return int(image.getexif().get(_ORIENTATION_TAG, 1))
    except _DAMAGED:
        # Damaged photo details do not make the picture unusable.
        return 1


def _simple_mode(image: Image.Image) -> Image.Image:
    """Decode the first frame as grey, RGB, CMYK or RGB with transparency."""

    if image.has_transparency_data:
        return image if image.mode == "RGBA" else image.convert("RGBA")
    if image.mode.startswith("I"):
        # 16 bits of grey for each pixel. Converting alone would cut off, not scale.
        return image.point(lambda value: value * (1 / 256)).convert("L")
    if image.mode in ("L", "RGB", "CMYK"):
        image.load()
        return image
    return image.convert("RGB")


def _shrink(image: Image.Image, longest: int) -> Image.Image:
    """Fit the image in a square with this side. Never enlarges."""

    scale = min(1.0, longest / max(image.size))
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    return image if size == image.size else image.resize(size, Image.Resampling.LANCZOS)


def _to_srgb(image: Image.Image, profile: bytes | None) -> Image.Image:
    """Return RGB or RGBA in sRGB. An unusable colour profile is ignored."""

    alpha = image.getchannel("A") if image.mode == "RGBA" else None
    colours = image.convert("RGB") if alpha else image
    if profile:
        try:
            converted = ImageCms.profileToProfile(
                colours,
                ImageCms.ImageCmsProfile(BytesIO(profile)),
                ImageCms.createProfile("sRGB"),
                outputMode="RGB",
            )
            colours = converted or colours
        except (ImageCms.PyCMSError, *_DAMAGED):
            pass
    colours = colours.convert("RGB")
    if alpha:
        colours.putalpha(alpha)
    return colours


def _encode(image: Image.Image) -> bytes:
    """Write WebP with the pixels only: no location, camera, text or profile."""

    clean = image.copy()
    # Pillow would copy a profile it finds here into the file.
    clean.info = {}
    output = BytesIO()
    clean.save(output, "WEBP", quality=QUALITY, method=4)
    return output.getvalue()
