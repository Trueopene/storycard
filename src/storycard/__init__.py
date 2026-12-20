"""storycard — product photos to clean 1080x1920 story/status cards."""

from .core import (
    CARD_HEIGHT,
    CARD_WIDTH,
    CardConfig,
    build_card,
    build_cards,
    fit_photo,
    output_name,
    parse_color,
)

__version__ = "0.1.0"

__all__ = [
    "CARD_HEIGHT",
    "CARD_WIDTH",
    "CardConfig",
    "build_card",
    "build_cards",
    "fit_photo",
    "output_name",
    "parse_color",
    "__version__",
]
