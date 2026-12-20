# storycard

Turn product photos into clean 1080×1920 story/status cards — for Instagram
Story, WhatsApp Status and Snapchat — **without cropping the product**.

Sellers who post stock to stories/statuses usually have landscape or square
photos, but the story canvas is tall (9:16). The usual fixes all hurt: crop
the photo and the product gets cut; stretch it and it looks wrong; lay text
over it and the product is covered. `storycard` instead puts the whole,
uncropped photo in the middle of a tall card, with your brand in the top band
and a price + contact in the bottom band. Every slide carries its own price
and phone number, so a customer screenshotting any single slide still knows
what it costs and how to reach you.

![Sample story card generated from a synthetic demo image](docs/sample-card.jpg)

*Sample generated from a synthetic demo image with placeholder text — see
"Reproducing the sample" below.*

## Install

Requires Python 3.9+ and Pillow.

```bash
pip install git+https://github.com/Trueopene/storycard.git
```

Or from a clone:

```bash
git clone https://github.com/Trueopene/storycard.git
cd storycard
pip install .
```

For development (tests):

```bash
pip install -e ".[dev]"
python -m pytest
```

## Usage

```bash
storycard front.jpg side.jpg interior.jpg \
  --brand "ACME MOTORS" \
  --subtitle "12 Example Street, Example City" \
  --price "₦1,000,000" \
  --contact "+234 800 000 0000" \
  --out cards/
```

This writes `cards/front-card.jpg`, `cards/side-card.jpg` and
`cards/interior-card.jpg`, each 1080×1920. Output names are deterministic;
use `--prefix status` to get `status-1.jpg`, `status-2.jpg`, … instead.

No price yet? Say so on the card:

```bash
storycard front.jpg --brand "ACME MOTORS" --price "DM / Call" \
  --contact "+234 800 000 0000"
```

### Config file

Repeated options can live in a JSON file; command-line options override it:

```json
{
  "brand": "ACME MOTORS",
  "subtitle": "12 Example Street, Example City",
  "price_label": "PRICE",
  "contact_label": "CALL / WHATSAPP",
  "contact": "+234 800 000 0000",
  "accent": "#c62f24",
  "background": "#050507"
}
```

```bash
storycard front.jpg side.jpg --config storycard.json --price "₦1,000,000"
```

### Library use

```python
from storycard import CardConfig, build_cards

config = CardConfig(
    brand="ACME MOTORS",
    subtitle="12 Example Street, Example City",
    price="₦1,000,000",
    contact="+234 800 000 0000",
)
written = build_cards(["front.jpg", "side.jpg"], "cards/", config)
```

## Options

| Option | Default | Meaning |
| --- | --- | --- |
| `images` | — | One or more source photos (positional) |
| `--out` | `storycards` | Output directory |
| `--brand` | *(required)* | Brand name in the top band (shown uppercase, letter-spaced) |
| `--subtitle` | — | Line under the brand, e.g. an address |
| `--price-label` | `PRICE` | Small label above the price |
| `--price` | — | Price text, e.g. `₦1,000,000` or `DM / Call` |
| `--contact-label` | `CALL / WHATSAPP` | Small label above the contact |
| `--contact` | — | Contact text, e.g. a phone number |
| `--accent` | `#c62f24` | Accent colour (rule under the brand, divider line) |
| `--background` | `#050507` | Card background colour |
| `--text-color` | `#f5f2ee` | Main text colour |
| `--muted-color` | `#aaaaaf` | Label colour |
| `--no-enhance` | off | Skip the light colour/contrast/sharpen enhancement |
| `--quality` | `92` | JPEG quality, 1–100 |
| `--font` | auto | Regular font file for subtitle and labels |
| `--font-bold` | auto | Bold font file for price and contact |
| `--font-display` | auto | Display font file for the brand name |
| `--prefix` | — | Output name prefix (`PREFIX-1.jpg`, …) |
| `--config` | — | JSON config file; CLI options override it |

Fonts are auto-detected from common system locations (Noto, DejaVu,
Liberation, Arial/Georgia). If no suitable font is found, the tool warns and
falls back to Pillow's built-in font rather than failing — pass the `--font*`
options for proper typography on minimal systems. Long brand/price/contact
text is automatically shrunk to fit its band.

## How the card is laid out

- Canvas: 1080×1920.
- Top band: brand name, a short accent rule, and the subtitle.
- Middle: the photo fitted inside a 1080×1080 box — whole photo, original
  aspect ratio, never cropped, stretched or upscaled, and no text over it.
  A light enhancement (colour ×1.08, contrast ×1.05, gentle unsharp mask) is
  applied unless `--no-enhance` is given.
- Bottom band: an accent divider, then price (left) and contact (right),
  each with a small label.

## Reproducing the sample

`docs/sample-card.jpg` was generated from a synthetic demo image (a drawn
scene, not a photograph) with placeholder text:

```bash
storycard demo.jpg --brand "ACME MOTORS" \
  --subtitle "12 Example Street, Example City" \
  --price "₦1,000,000" --contact "+234 800 000 0000" \
  --out docs/ --prefix sample-card
mv docs/sample-card-1.jpg docs/sample-card.jpg
```

## Limitations

- One fixed layout and size (1080×1920). It is a card builder, not a general
  image editor: no filters beyond the light enhancement, no stickers, no
  per-photo captions.
- Very small source photos are placed at their natural size (never upscaled),
  so they will sit small in the middle band. Use the largest originals you
  have.
- Text is single-line; very long brand names, prices or contacts shrink to
  fit rather than wrapping.
- Output is JPEG only.

## Contributing

Issues and pull requests are welcome. Please keep changes small and covered by
tests: `pip install -e ".[dev]"`, then `python -m pytest`. The test suite
generates its own synthetic images, so no sample photos are needed.

## License

MIT — see [LICENSE](LICENSE).
