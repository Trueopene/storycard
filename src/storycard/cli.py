"""Command-line interface for storycard."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .core import CardConfig, build_cards

_CONFIG_KEYS = {
    "brand", "subtitle", "price_label", "price", "contact_label", "contact",
    "accent", "background", "text_color", "muted_color", "enhance",
    "quality", "font", "font_bold", "font_display",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="storycard",
        description=(
            "Turn product photos into clean 1080x1920 story/status cards "
            "(Instagram Story, WhatsApp Status, Snapchat) without cropping "
            "the product."
        ),
    )
    parser.add_argument("images", nargs="+", help="source photo(s)")
    parser.add_argument(
        "--out", default="storycards",
        help="output directory (default: storycards)",
    )
    parser.add_argument("--brand", help="brand name shown in the top band")
    parser.add_argument(
        "--subtitle", default=None,
        help="line under the brand, e.g. an address",
    )
    parser.add_argument("--price-label", default=None, help="default: PRICE")
    parser.add_argument("--price", default=None, help='e.g. "₦1,000,000" or "DM / Call"')
    parser.add_argument(
        "--contact-label", default=None, help="default: CALL / WHATSAPP"
    )
    parser.add_argument("--contact", default=None, help="e.g. a phone number")
    parser.add_argument("--accent", default=None, help="accent colour, #rrggbb")
    parser.add_argument("--background", default=None, help="background colour, #rrggbb")
    parser.add_argument("--text-color", default=None, help="main text colour, #rrggbb")
    parser.add_argument("--muted-color", default=None, help="label colour, #rrggbb")
    parser.add_argument(
        "--no-enhance", action="store_true",
        help="skip the light colour/contrast/sharpen enhancement",
    )
    parser.add_argument("--quality", type=int, default=None, help="JPEG quality 1-100")
    parser.add_argument("--font", default=None, help="regular font file (.ttf/.otf)")
    parser.add_argument("--font-bold", default=None, help="bold font file for price/contact")
    parser.add_argument("--font-display", default=None, help="display font file for the brand")
    parser.add_argument(
        "--prefix", default=None,
        help="output name prefix; files become PREFIX-1.jpg, PREFIX-2.jpg, ...",
    )
    parser.add_argument(
        "--config", default=None,
        help="JSON config file; CLI options override values from the file",
    )
    return parser


def config_from_args(args: argparse.Namespace) -> CardConfig:
    """Merge an optional JSON config file with CLI arguments."""
    values = {}
    if args.config:
        config_path = Path(args.config)
        if not config_path.is_file():
            raise FileNotFoundError(f"Config file not found: {config_path}")
        data = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Config file must contain a JSON object")
        unknown = sorted(set(data) - _CONFIG_KEYS)
        if unknown:
            raise ValueError(f"Unknown config key(s): {', '.join(unknown)}")
        values.update(data)

    cli_values = {
        "brand": args.brand,
        "subtitle": args.subtitle,
        "price_label": args.price_label,
        "price": args.price,
        "contact_label": args.contact_label,
        "contact": args.contact,
        "accent": args.accent,
        "background": args.background,
        "text_color": args.text_color,
        "muted_color": args.muted_color,
        "quality": args.quality,
        "font": args.font,
        "font_bold": args.font_bold,
        "font_display": args.font_display,
    }
    values.update({k: v for k, v in cli_values.items() if v is not None})
    if args.no_enhance:
        values["enhance"] = False
    if not values.get("brand"):
        raise ValueError("--brand is required (or set \"brand\" in the config file)")
    return CardConfig(**values)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = config_from_args(args)
        written = build_cards(args.images, args.out, config, prefix=args.prefix)
    except (FileNotFoundError, ValueError) as exc:
        print(f"storycard: error: {exc}", file=sys.stderr)
        return 2
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
