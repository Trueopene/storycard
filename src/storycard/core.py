"""Core card-building logic for storycard.

A card is a 1080x1920 (9:16) image designed for Instagram Story, WhatsApp
Status and Snapchat. The product photo is fitted *inside* the middle band
without cropping or stretching, so the whole product always stays visible.
Brand text sits in the top band; a price and a contact sit in the bottom
band. No text is drawn over the photo.
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple, Union

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

CARD_WIDTH = 1080
CARD_HEIGHT = 1920

Color = Tuple[int, int, int]
PathLike = Union[str, os.PathLike]

# Common font locations searched when the user does not pass explicit paths.
_FONT_DIRS = [
    "/usr/share/fonts",
    "/usr/local/share/fonts",
    "/Library/Fonts",
    "/System/Library/Fonts",
    os.path.expanduser("~/Library/Fonts"),
    os.path.expanduser("~/.fonts"),
    os.path.expanduser("~/.local/share/fonts"),
    "C:\\Windows\\Fonts",
]

_DISPLAY_FONT_NAMES = [
    "NotoSerifDisplay-SemiBold.ttf",
    "NotoSerifDisplay-Bold.ttf",
    "NotoSerif-Bold.ttf",
    "DejaVuSerif-Bold.ttf",
    "LiberationSerif-Bold.ttf",
    "Georgia Bold.ttf",
    "georgiab.ttf",
]
_BOLD_FONT_NAMES = [
    "NotoSans-SemiBold.ttf",
    "NotoSans-Bold.ttf",
    "DejaVuSans-Bold.ttf",
    "LiberationSans-Bold.ttf",
    "Arial Bold.ttf",
    "arialbd.ttf",
]
_REGULAR_FONT_NAMES = [
    "NotoSans-Regular.ttf",
    "DejaVuSans.ttf",
    "LiberationSans-Regular.ttf",
    "Arial.ttf",
    "arial.ttf",
]

_warned_about_fonts = False


def parse_color(value: Union[str, Sequence[int]]) -> Color:
    """Parse ``#rgb``, ``#rrggbb`` or an ``(r, g, b)`` sequence into a tuple."""
    if isinstance(value, (tuple, list)):
        if len(value) != 3 or not all(0 <= int(c) <= 255 for c in value):
            raise ValueError(f"Invalid colour: {value!r}")
        return tuple(int(c) for c in value)  # type: ignore[return-value]
    text = str(value).strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        raise ValueError(f"Invalid colour {value!r}; expected #rgb or #rrggbb")
    try:
        return tuple(int(text[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        raise ValueError(f"Invalid colour {value!r}; expected #rgb or #rrggbb") from None


def _find_font_file(names: Sequence[str]) -> Optional[str]:
    for directory in _FONT_DIRS:
        if not os.path.isdir(directory):
            continue
        for root, _dirs, files in os.walk(directory):
            for name in names:
                if name in files:
                    return os.path.join(root, name)
    return None


def load_font(
    size: int,
    explicit_path: Optional[PathLike] = None,
    kind: str = "regular",
) -> ImageFont.ImageFont:
    """Load a TrueType font at ``size`` px.

    ``explicit_path`` wins when given (and must exist). Otherwise common
    system font locations are searched for a suitable font of the requested
    ``kind`` (``"display"``, ``"bold"`` or ``"regular"``). If nothing is
    found, Pillow's built-in bitmap font is returned and a warning is
    issued once, so the tool still works on minimal systems.
    """
    global _warned_about_fonts
    if explicit_path is not None:
        path = Path(explicit_path)
        if not path.is_file():
            raise FileNotFoundError(f"Font file not found: {path}")
        return ImageFont.truetype(str(path), size)
    names = {
        "display": _DISPLAY_FONT_NAMES,
        "bold": _BOLD_FONT_NAMES,
        "regular": _REGULAR_FONT_NAMES,
    }.get(kind, _REGULAR_FONT_NAMES)
    found = _find_font_file(names)
    if found:
        return ImageFont.truetype(found, size)
    if not _warned_about_fonts:
        warnings.warn(
            "No suitable system font found; falling back to Pillow's small "
            "built-in font. Pass --font/--font-bold/--font-display for "
            "proper typography.",
            stacklevel=2,
        )
        _warned_about_fonts = True
    try:
        return ImageFont.load_default(size=size)  # Pillow >= 10.1
    except TypeError:  # pragma: no cover - very old Pillow
        return ImageFont.load_default()


@dataclass
class CardConfig:
    """Everything that varies between cards. All text is user-supplied."""

    brand: str
    subtitle: str = ""
    price_label: str = "PRICE"
    price: str = ""
    contact_label: str = "CALL / WHATSAPP"
    contact: str = ""
    accent: Union[str, Sequence[int]] = "#c62f24"
    background: Union[str, Sequence[int]] = "#050507"
    text_color: Union[str, Sequence[int]] = "#f5f2ee"
    muted_color: Union[str, Sequence[int]] = "#aaaaaf"
    enhance: bool = True
    quality: int = 92
    font: Optional[PathLike] = None
    font_bold: Optional[PathLike] = None
    font_display: Optional[PathLike] = None
    width: int = CARD_WIDTH
    height: int = CARD_HEIGHT

    def __post_init__(self) -> None:
        if not str(self.brand).strip():
            raise ValueError("brand must not be empty")
        # Normalise colours early so bad values fail before any file work.
        self.accent = parse_color(self.accent)  # type: ignore[assignment]
        self.background = parse_color(self.background)  # type: ignore[assignment]
        self.text_color = parse_color(self.text_color)  # type: ignore[assignment]
        self.muted_color = parse_color(self.muted_color)  # type: ignore[assignment]
        if not 1 <= int(self.quality) <= 100:
            raise ValueError("quality must be between 1 and 100")


def fit_photo(photo: Image.Image, box_width: int, box_height: int) -> Image.Image:
    """Return ``photo`` scaled to fit inside the box, never cropped/stretched."""
    fitted = photo.copy()
    fitted.thumbnail((box_width, box_height), Image.LANCZOS)
    return fitted


def _fit_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width: int,
    start_size: int,
    explicit_path: Optional[PathLike],
    kind: str,
) -> ImageFont.ImageFont:
    """Largest font (up to ``start_size``) at which ``text`` fits ``max_width``."""
    size = start_size
    while size > 12:
        font = load_font(size, explicit_path, kind)
        if draw.textlength(text, font=font) <= max_width:
            return font
        size -= 2
    return load_font(size, explicit_path, kind)


def _draw_tracked_centered(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    font: ImageFont.ImageFont,
    fill: Color,
    canvas_width: int,
    tracking: int,
) -> None:
    widths = [draw.textlength(ch, font=font) for ch in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    x = (canvas_width - total) / 2
    for ch, w in zip(text, widths):
        draw.text((x, y), ch, font=font, fill=fill)
        x += w + tracking


def build_card(
    source: PathLike,
    destination: PathLike,
    config: CardConfig,
) -> Path:
    """Build one story card from ``source`` and save it to ``destination``.

    Raises ``FileNotFoundError`` when the source image does not exist.
    Returns the destination path.
    """
    src = Path(source)
    if not src.is_file():
        raise FileNotFoundError(f"Source image not found: {src}")
    dest = Path(destination)
    dest.parent.mkdir(parents=True, exist_ok=True)

    width, height = config.width, config.height
    scale = width / CARD_WIDTH  # layout numbers below are for 1080 wide

    def px(value: float) -> int:
        return int(round(value * scale))

    canvas = Image.new("RGB", (width, height), config.background)  # type: ignore[arg-type]
    draw = ImageDraw.Draw(canvas)

    # --- Top band: brand, accent rule, subtitle ---------------------------
    brand = config.brand.strip().upper()
    tracking = px(14)
    brand_font = _fit_font(
        draw, brand, width - px(96) - tracking * max(0, len(brand) - 1),
        px(76), config.font_display, "display",
    )
    _draw_tracked_centered(
        draw, brand, px(118), brand_font, config.text_color, width, tracking  # type: ignore[arg-type]
    )
    draw.rectangle(
        (width // 2 - px(150), px(238), width // 2 + px(150), px(244)),
        fill=config.accent,  # type: ignore[arg-type]
    )
    if config.subtitle.strip():
        subtitle_font = _fit_font(
            draw, config.subtitle.strip(), width - px(96), px(31),
            config.font, "regular",
        )
        draw.text(
            (width // 2, px(262)), config.subtitle.strip(),
            font=subtitle_font, fill=(205, 205, 210), anchor="ma",
        )

    # --- Middle: the whole photo, fitted, never cropped -------------------
    with Image.open(src) as opened:
        photo = opened.convert("RGB")
    photo = fit_photo(photo, width, px(1080))
    if config.enhance:
        photo = ImageEnhance.Color(photo).enhance(1.08)
        photo = ImageEnhance.Contrast(photo).enhance(1.05)
        photo = photo.filter(
            ImageFilter.UnsharpMask(radius=2, percent=45, threshold=2)
        )
    photo_y = px(330) + (px(1080) - photo.height) // 2
    canvas.paste(photo, ((width - photo.width) // 2, photo_y))

    # --- Bottom band: price left, contact right ---------------------------
    draw = ImageDraw.Draw(canvas)
    margin = px(64)
    draw.line(
        (margin, px(1485), width - margin, px(1485)),
        fill=config.accent, width=max(1, px(3)),  # type: ignore[arg-type]
    )
    label_font = load_font(px(27), config.font, "regular")
    half = width // 2 - margin - px(16)
    if config.price.strip():
        if config.price_label.strip():
            draw.text(
                (margin, px(1545)), config.price_label.strip().upper(),
                font=label_font, fill=config.muted_color,  # type: ignore[arg-type]
            )
        price_font = _fit_font(
            draw, config.price.strip(), half, px(43), config.font_bold, "bold"
        )
        draw.text(
            (margin, px(1592)), config.price.strip(),
            font=price_font, fill=config.text_color,  # type: ignore[arg-type]
        )
    if config.contact.strip():
        if config.contact_label.strip():
            draw.text(
                (width - margin, px(1545)), config.contact_label.strip().upper(),
                font=label_font, fill=config.muted_color, anchor="ra",  # type: ignore[arg-type]
            )
        contact_font = _fit_font(
            draw, config.contact.strip(), half, px(43), config.font_bold, "bold"
        )
        draw.text(
            (width - margin, px(1592)), config.contact.strip(),
            font=contact_font, fill=config.text_color, anchor="ra",  # type: ignore[arg-type]
        )

    canvas.save(dest, quality=int(config.quality), subsampling=1)
    return dest


def output_name(source: PathLike, index: int, prefix: Optional[str] = None) -> str:
    """Deterministic output filename for a batch item (1-based ``index``)."""
    if prefix:
        return f"{prefix}-{index}.jpg"
    stem = Path(source).stem or f"card-{index}"
    return f"{stem}-card.jpg"


def build_cards(
    sources: Iterable[PathLike],
    out_dir: PathLike,
    config: CardConfig,
    prefix: Optional[str] = None,
) -> List[Path]:
    """Build cards for every source image into ``out_dir``.

    Output names are deterministic (see :func:`output_name`); if two inputs
    would collide, later ones get a ``-2``, ``-3`` … suffix. A missing
    source raises ``FileNotFoundError`` before anything is written.
    """
    source_list = [Path(s) for s in sources]
    for src in source_list:
        if not src.is_file():
            raise FileNotFoundError(f"Source image not found: {src}")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    written: List[Path] = []
    used = set()
    for index, src in enumerate(source_list, start=1):
        name = output_name(src, index, prefix)
        candidate = name
        counter = 2
        while candidate in used:
            candidate = f"{Path(name).stem}-{counter}.jpg"
            counter += 1
        used.add(candidate)
        written.append(build_card(src, out / candidate, config))
    return written
