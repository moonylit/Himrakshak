"""Build the WhatsApp crop pictures from real photographs.

Every photo is freely licensed (public domain, CC0 or CC BY) and listed with
its author, licence and source page in backend/assets/crop_photos/CREDITS.md.
The photos are kept there, cropped to 800x600, one per crop.

Writes to backend/src/whatsapp/images/, which the webhook Lambda ships with:
  <crop>.jpg                  the picture on a crop's button card (800x450)
  crop_groups.jpg             the crop groups, numbered 1-4 (numbered menus)
  crop_group_<group>.jpg      one group's crops, with their fixed numbers

Run from the repo root: python backend/scripts/build_crop_pictures.py
Needs Pillow (not a Lambda dependency).
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "src"))
from whatsapp import menus, pictures  # noqa: E402

PHOTOS = BACKEND / "assets" / "crop_photos"
OUT = pictures.IMAGES
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
TILE_W, TILE_H, GAP = 480, 360, 28
# The photo that stands for each group on the groups picture.
GROUP_FACE = {"main": "wheat", "vegetables": "cauliflower", "pulses": "lentil", "fruit": "mango"}


def photo(crop):
    return Image.open(PHOTOS / f"{crop}.jpg").convert("RGB")


def fit(img, w, h):
    """Centre-crop to the w:h shape, then resize."""
    src_w, src_h = img.size
    scale = max(w / src_w, h / src_h)
    img = img.resize((round(src_w * scale), round(src_h * scale)), Image.LANCZOS)
    left, top = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def badge(draw, x, y, number, font):
    """A big white number on a dark green disc, at the tile's top-left corner."""
    r = 58 if len(number) < 2 else 66
    cx, cy = x + r + 12, y + r + 12
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#1f5130", outline="white", width=6)
    draw.text((cx, cy), number, font=font, fill="white", anchor="mm")


def grid(tiles, cols, out):
    """tiles: [(crop photo, number shown)]. Rows are centred; lots of white space."""
    rows = (len(tiles) + cols - 1) // cols
    width = cols * TILE_W + (cols + 1) * GAP
    height = rows * TILE_H + (rows + 1) * GAP
    sheet = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(FONT, 76)
    for i, (crop, number) in enumerate(tiles):
        row, col = divmod(i, cols)
        in_row = min(cols, len(tiles) - row * cols)
        offset = (cols - in_row) * (TILE_W + GAP) // 2
        x = GAP + col * (TILE_W + GAP) + offset
        y = GAP + row * (TILE_H + GAP)
        sheet.paste(fit(photo(crop), TILE_W, TILE_H), (x, y))
        badge(draw, x, y, number, font)
    sheet.save(out, "JPEG", quality=80, optimize=True, progressive=True)
    print(out.name, sheet.size, out.stat().st_size, "bytes")


def have(crops):
    return all((PHOTOS / f"{c}.jpg").is_file() for c in crops)


def build(crops, make, out):
    """Make one picture if every photo it needs is here. Otherwise remove any old
    copy, so the farmer gets that step's numbered text list alone."""
    if have(crops):
        make()
    else:
        out.unlink(missing_ok=True)
        print(out.name, "skipped: no photo yet for", [c for c in crops if not have([c])])


def main():
    for crop, _, _ in pictures.CARDS:  # the button-card pictures
        out = OUT / f"{crop}.jpg"
        build([crop], lambda o=out, c=crop: fit(photo(c), 800, 450).save(
            o, "JPEG", quality=82, optimize=True, progressive=True), out)
    faces = [GROUP_FACE[g] for g, _, _ in pictures.GROUPS]
    out = OUT / f"{pictures.GROUPS_PICTURE}.jpg"
    build(faces, lambda: grid([(f, str(n)) for n, f in enumerate(faces, 1)], 2, out), out)
    for group, _, crops in pictures.GROUPS:
        tiles = [(c, str(menus.number_for(pictures.choice_id(c)))) for c in crops]
        out = OUT / f"crop_group_{group}.jpg"
        build(crops, lambda t=tiles, o=out: grid(t, 2 if len(t) <= 4 else 3, o), out)


if __name__ == "__main__":
    main()
