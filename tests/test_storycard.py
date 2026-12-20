"""Tests for storycard core and CLI, using synthetic images only."""

import json

import pytest
from PIL import Image

from storycard import CardConfig, build_card, build_cards, fit_photo, output_name, parse_color
from storycard.cli import build_parser, config_from_args, main


def make_photo(path, size=(1600, 900), colour=(40, 90, 160)):
    """A synthetic 'product photo': solid scene with a bright subject block."""
    image = Image.new("RGB", size, colour)
    w, h = size
    subject = Image.new("RGB", (w // 2, h // 2), (240, 200, 40))
    image.paste(subject, (w // 4, h // 4))
    image.save(path)
    return path


@pytest.fixture()
def config():
    return CardConfig(
        brand="ACME MOTORS",
        subtitle="12 Example Street, Example City",
        price="₦1,000,000",
        contact="+234 800 000 0000",
    )


def test_output_is_1080x1920(tmp_path, config):
    src = make_photo(tmp_path / "car.jpg")
    out = build_card(src, tmp_path / "card.jpg", config)
    with Image.open(out) as card:
        assert card.size == (1080, 1920)
        assert card.mode == "RGB"


def test_portrait_and_square_sources(tmp_path, config):
    for name, size in [("tall.jpg", (900, 1600)), ("square.jpg", (1200, 1200))]:
        src = make_photo(tmp_path / name, size=size)
        out = build_card(src, tmp_path / f"{name}-card.jpg", config)
        with Image.open(out) as card:
            assert card.size == (1080, 1920)


def test_fit_photo_never_crops_or_stretches():
    wide = Image.new("RGB", (2000, 500))
    fitted = fit_photo(wide, 1080, 1080)
    assert fitted.width == 1080
    assert fitted.height == 270  # aspect ratio preserved exactly

    tall = Image.new("RGB", (500, 2000))
    fitted = fit_photo(tall, 1080, 1080)
    assert fitted.height == 1080
    assert fitted.width == 270

    small = Image.new("RGB", (320, 240))
    fitted = fit_photo(small, 1080, 1080)
    assert fitted.size == (320, 240)  # never upscaled


def test_whole_photo_visible_on_card(tmp_path, config):
    # A photo with distinct corner colours: if anything were cropped, the
    # corner colours would be missing from the finished card.
    src = tmp_path / "corners.png"
    image = Image.new("RGB", (1000, 1000), (10, 10, 10))
    for xy, colour in [
        ((0, 0), (255, 0, 0)),
        ((950, 0), (0, 255, 0)),
        ((0, 950), (0, 0, 255)),
        ((950, 950), (255, 255, 0)),
    ]:
        image.paste(Image.new("RGB", (50, 50), colour), xy)
    image.save(src)

    out = build_card(src, tmp_path / "card.jpg", config)
    with Image.open(out) as card:
        pixels = card.convert("RGB")
        found = {pixels.getpixel((x, y)) for x in range(0, 1080, 6)
                 for y in range(300, 1450, 6)}
    # JPEG is lossy, so check for near matches of each corner colour.
    for target in [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]:
        assert any(
            all(abs(a - b) < 40 for a, b in zip(pixel, target)) for pixel in found
        ), f"corner colour {target} missing — photo was cropped"


def test_batch_naming_is_deterministic(tmp_path, config):
    sources = [make_photo(tmp_path / name) for name in ("front.jpg", "side.jpg")]
    written = build_cards(sources, tmp_path / "out", config)
    assert [p.name for p in written] == ["front-card.jpg", "side-card.jpg"]

    written = build_cards(sources, tmp_path / "out2", config, prefix="status")
    assert [p.name for p in written] == ["status-1.jpg", "status-2.jpg"]


def test_batch_name_collisions_get_suffixes(tmp_path, config):
    first = tmp_path / "a"
    second = tmp_path / "b"
    first.mkdir()
    second.mkdir()
    sources = [make_photo(first / "car.jpg"), make_photo(second / "car.jpg")]
    written = build_cards(sources, tmp_path / "out", config)
    assert [p.name for p in written] == ["car-card.jpg", "car-card-2.jpg"]


def test_output_name():
    assert output_name("photos/front.jpg", 1) == "front-card.jpg"
    assert output_name("photos/front.jpg", 3, prefix="card") == "card-3.jpg"


def test_missing_source_raises(tmp_path, config):
    with pytest.raises(FileNotFoundError):
        build_card(tmp_path / "nope.jpg", tmp_path / "card.jpg", config)
    with pytest.raises(FileNotFoundError):
        build_cards([tmp_path / "nope.jpg"], tmp_path / "out", config)
    assert not (tmp_path / "out").exists()  # nothing written on failure


def test_missing_font_raises(tmp_path, config):
    src = make_photo(tmp_path / "car.jpg")
    config.font = tmp_path / "no-such-font.ttf"
    with pytest.raises(FileNotFoundError):
        build_card(src, tmp_path / "card.jpg", config)


def test_parse_color():
    assert parse_color("#c62f24") == (198, 47, 36)
    assert parse_color("#fff") == (255, 255, 255)
    assert parse_color((1, 2, 3)) == (1, 2, 3)
    with pytest.raises(ValueError):
        parse_color("not-a-colour")
    with pytest.raises(ValueError):
        parse_color((300, 0, 0))


def test_config_validation():
    with pytest.raises(ValueError):
        CardConfig(brand="  ")
    with pytest.raises(ValueError):
        CardConfig(brand="ACME", accent="banana")
    with pytest.raises(ValueError):
        CardConfig(brand="ACME", quality=0)


def test_cli_end_to_end(tmp_path, capsys):
    src = make_photo(tmp_path / "car.jpg")
    out_dir = tmp_path / "cards"
    code = main([
        str(src), "--out", str(out_dir), "--brand", "ACME MOTORS",
        "--subtitle", "12 Example Street", "--price", "₦1,000,000",
        "--contact", "+234 800 000 0000",
    ])
    assert code == 0
    produced = out_dir / "car-card.jpg"
    assert produced.is_file()
    assert str(produced) in capsys.readouterr().out


def test_cli_missing_file_returns_error(tmp_path, capsys):
    code = main([str(tmp_path / "missing.jpg"), "--brand", "ACME"])
    assert code == 2
    assert "not found" in capsys.readouterr().err


def test_cli_requires_brand(tmp_path, capsys):
    src = make_photo(tmp_path / "car.jpg")
    assert main([str(src)]) == 2
    assert "--brand is required" in capsys.readouterr().err


def test_config_file_and_cli_override(tmp_path):
    config_path = tmp_path / "storycard.json"
    config_path.write_text(json.dumps({
        "brand": "ACME MOTORS",
        "price": "₦1,000,000",
        "accent": "#0055aa",
        "enhance": False,
    }), encoding="utf-8")
    args = build_parser().parse_args(
        ["photo.jpg", "--config", str(config_path), "--price", "DM / Call"]
    )
    config = config_from_args(args)
    assert config.brand == "ACME MOTORS"
    assert config.price == "DM / Call"  # CLI wins over the file
    assert config.accent == (0, 85, 170)
    assert config.enhance is False


def test_config_file_rejects_unknown_keys(tmp_path):
    config_path = tmp_path / "storycard.json"
    config_path.write_text(json.dumps({"brand": "ACME", "surprise": 1}),
                           encoding="utf-8")
    args = build_parser().parse_args(["photo.jpg", "--config", str(config_path)])
    with pytest.raises(ValueError, match="Unknown config key"):
        config_from_args(args)


def test_no_enhance_flag(tmp_path):
    args = build_parser().parse_args(["photo.jpg", "--brand", "ACME", "--no-enhance"])
    assert config_from_args(args).enhance is False
