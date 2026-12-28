"""Checking and resizing (FR-14 to FR-17), with real images made in memory."""

from __future__ import annotations

import struct
from io import BytesIO
from unittest import mock

import pytest
from PIL import Image, ImageCms

from apps.images import processing
from apps.images.kinds import KINDS
from apps.images.processing import ImageRejected, image_process
from apps.images.tests.factories import image_bytes


def _open(data: bytes) -> Image.Image:
    image = Image.open(BytesIO(data))
    image.load()
    return image


def _large(data: bytes, kind: str = "event_cover") -> Image.Image:
    return _open(image_process(data=data, kind=kind).large)


def _saved(image: Image.Image, format: str, **options: object) -> bytes:
    output = BytesIO()
    image.save(output, format, **options)
    return output.getvalue()


def _near(pixel: object, expected: tuple[int, ...], tolerance: int = 12) -> bool:
    assert isinstance(pixel, tuple)
    return all(abs(a - b) <= tolerance for a, b in zip(pixel, expected, strict=True))


def _code(data: bytes, kind: str = "avatar") -> str:
    with pytest.raises(ImageRejected) as caught:
        image_process(data=data, kind=kind)
    return caught.value.code


@pytest.mark.parametrize("format", ["JPEG", "PNG", "WEBP"])
@pytest.mark.parametrize("kind", list(KINDS))
def test_each_format_gives_two_webp_files_in_the_right_sizes(
    format: str, kind: str
) -> None:
    result = image_process(data=image_bytes(format, (2400, 1200)), kind=kind)
    large, small = _open(result.large), _open(result.small)
    sizes = KINDS[kind]

    assert (large.format, small.format) == ("WEBP", "WEBP")
    ratio = 1 if sizes.square else 2
    assert large.size == (sizes.large, sizes.large // ratio)
    assert small.size == (sizes.small, sizes.small // ratio)
    assert _near(large.getpixel((5, 5)), (255, 0, 0))


@pytest.mark.parametrize(
    ("kind", "expected"), [("avatar", (30, 30)), ("event_cover", (40, 30))]
)
def test_a_small_image_is_never_enlarged(kind: str, expected: tuple[int, int]) -> None:
    result = image_process(data=image_bytes(size=(40, 30)), kind=kind)
    assert _open(result.large).size == _open(result.small).size == expected


def test_a_very_narrow_image_keeps_one_pixel() -> None:
    assert _large(image_bytes(size=(5000, 1))).size == (1920, 1)


def test_an_avatar_is_cut_from_the_centre() -> None:
    image = Image.new("RGB", (900, 300), "red")
    image.paste("blue", (300, 0, 600, 300))
    large = _large(_saved(image, "PNG"), "avatar")
    assert large.size == (300, 300)
    for x in (5, 150, 294):
        assert _near(large.getpixel((x, 150)), (0, 0, 255))


@pytest.mark.parametrize("orientation", range(1, 9))
@pytest.mark.parametrize("format", ["JPEG", "PNG", "WEBP"])
def test_a_turned_photo_comes_out_upright(orientation: int, format: str) -> None:
    upright = Image.new("RGB", (120, 80), "white")
    upright.paste("red", (0, 0, 60, 40))
    upright.paste("blue", (60, 40, 120, 80))
    undo = {6: Image.Transpose.ROTATE_90, 8: Image.Transpose.ROTATE_270}
    turn = undo.get(orientation, processing._TURNS.get(orientation))
    stored = upright.transpose(turn) if turn is not None else upright
    exif = Image.Exif()
    exif[0x0112] = orientation

    options = {"quality": 95} if format != "PNG" else {}
    large = _large(_saved(stored, format, exif=exif, **options))

    assert large.size == (120, 80)
    assert _near(large.getpixel((20, 15)), (255, 0, 0), 30)
    assert _near(large.getpixel((100, 65)), (0, 0, 255), 30)
    assert _near(large.getpixel((100, 15)), (255, 255, 255), 30)


def test_location_camera_text_and_profile_are_gone() -> None:
    exif = Image.Exif()
    exif[0x010F] = "SecretCamera"
    exif.get_ifd(0x8825).update({1: "N", 2: (59.0, 54.0, 0.0)})
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    data = image_bytes(
        "JPEG",
        exif=exif,
        icc_profile=profile,
        xmp=b"<x:xmpmeta>SecretPlace</x:xmpmeta>",
        comment=b"SecretComment",
    )
    assert b"SecretCamera" in data and b"SecretPlace" in data

    result = image_process(data=data, kind="event_cover")

    for output in (result.large, result.small):
        assert not any(
            word in output for word in (b"Secret", b"EXIF", b"XMP ", b"ICCP", b"Exif")
        )
        assert not _open(output).getexif()


def test_transparency_is_kept() -> None:
    image = Image.new("RGBA", (60, 40), (0, 0, 0, 0))
    image.paste((0, 128, 0, 255), (0, 0, 30, 40))
    large = _large(_saved(image, "PNG"), "organization_logo")
    assert large.mode == "RGBA"
    pixel = large.getpixel((50, 20))
    assert isinstance(pixel, tuple) and pixel[3] == 0
    assert _near(large.getpixel((10, 20)), (0, 128, 0, 255))


def test_a_palette_with_a_transparent_colour() -> None:
    image = Image.new("P", (60, 40), 0)
    image.putpalette([255, 0, 0, 0, 0, 255])
    image.paste(1, (30, 0, 60, 40))
    large = _large(_saved(image, "PNG", transparency=0))
    pixel = large.getpixel((10, 20))
    assert isinstance(pixel, tuple) and pixel[3] == 0
    assert _near(large.getpixel((50, 20)), (0, 0, 255, 255))


def test_cmyk_becomes_rgb() -> None:
    large = _large(image_bytes("JPEG", mode="CMYK", colour=(0, 255, 255, 0)))
    assert large.mode == "RGB"
    assert _near(large.getpixel((5, 5)), (255, 0, 0), 40)


@pytest.mark.parametrize(
    ("mode", "colour", "expected"),
    [("L", 128, 128), ("1", 1, 255), ("I;16", 128 * 256, 128)],
)
def test_grey_images(mode: str, colour: int, expected: int) -> None:
    large = _large(image_bytes(mode=mode, colour=colour))
    assert _near(large.getpixel((5, 5)), (expected,) * 3)


def test_colours_are_converted_from_the_profile() -> None:
    lab = ImageCms.createProfile("LAB")
    seen: list[str] = []
    real = ImageCms.profileToProfile

    def spy(*args: object, **options: object) -> object:
        seen.append(str(options["outputMode"]))
        return real(*args, **options)  # type: ignore[arg-type]

    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    with mock.patch.object(ImageCms, "profileToProfile", spy):
        large = _large(image_bytes("JPEG", icc_profile=profile))
    assert seen == ["RGB"]
    assert _near(large.getpixel((5, 5)), (255, 0, 0))

    # A profile for other colours, and one that is no profile, are ignored.
    for wrong in (ImageCms.ImageCmsProfile(lab).tobytes(), b"not a profile"):
        large = _large(image_bytes("JPEG", icc_profile=wrong))
        assert _near(large.getpixel((5, 5)), (255, 0, 0))


@pytest.mark.parametrize("format", ["PNG", "WEBP"])
def test_an_animation_gives_its_first_frame(format: str) -> None:
    frames = [Image.new("RGB", (40, 30), colour) for colour in ("red", "blue")]
    data = _saved(frames[0], format, save_all=True, append_images=frames[1:])
    assert getattr(Image.open(BytesIO(data)), "n_frames", 1) == 2
    large = _large(data)
    assert getattr(large, "n_frames", 1) == 1
    assert _near(large.getpixel((5, 5)), (255, 0, 0))


def test_a_phone_photo_with_several_pictures_is_a_jpeg() -> None:
    frames = [Image.new("RGB", (40, 30), colour) for colour in ("red", "blue")]
    data = _saved(frames[0], "MPO", save_all=True, append_images=frames[1:])
    assert Image.open(BytesIO(data)).format == "MPO"
    assert _near(_large(data).getpixel((5, 5)), (255, 0, 0))


@pytest.mark.parametrize(
    "data",
    [b"just text", b"", b"<svg xmlns='x'/>", image_bytes("GIF"), image_bytes("BMP")],
)
def test_other_files_are_the_wrong_type(data: bytes) -> None:
    assert _code(data) == "wrong_type"


@pytest.mark.parametrize("format", ["JPEG", "PNG", "WEBP"])
def test_a_damaged_file_is_unreadable(format: str) -> None:
    noise = Image.effect_noise((200, 200), 80).convert("RGB")
    data = _saved(noise, format)
    assert _code(data[: len(data) // 2]) == "unreadable"
    assert _code(data[:14]) == "unreadable"


def _png_header(width: int, height: int) -> bytes:
    """A PNG that claims a size. Its pixels are missing, so decoding would fail."""

    data = bytearray(image_bytes("PNG"))
    data[16:24] = struct.pack(">II", width, height)
    import zlib

    data[29:33] = struct.pack(">I", zlib.crc32(data[12:29]))
    return bytes(data)


@pytest.mark.parametrize(
    ("size", "code"),
    [
        ((5000, 5000), "unreadable"),  # Allowed, but this one has no pixels.
        ((5000, 5001), "too_many_pixels"),
        ((10_000, 10_000), "too_many_pixels"),
        ((60_000, 60_000), "too_many_pixels"),  # Pillow itself refuses this one.
    ],
)
def test_png_pixels_are_counted_before_decoding(
    size: tuple[int, int], code: str
) -> None:
    assert _code(_png_header(*size)) == code


def test_a_jpeg_may_have_twice_as_many_pixels(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(processing, "MAX_JPEG_PIXELS", 2000)
    monkeypatch.setattr(processing, "MAX_OTHER_PIXELS", 1000)
    assert _large(image_bytes("JPEG", (50, 40)))
    assert _code(image_bytes("JPEG", (50, 41))) == "too_many_pixels"
    assert _large(image_bytes("WEBP", (50, 20)))
    assert _code(image_bytes("WEBP", (50, 21))) == "too_many_pixels"
