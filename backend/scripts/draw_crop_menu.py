"""Draw one picture of the seven main crops, each with a big number on it.

Twilio's WhatsApp sandbox has no buttons, so a farmer picks a crop by sending
its number. One numbered picture replaces seven picture cards, which keeps a
sign-up to a few messages (Twilio trial accounts cap messages per day).
The numbers match whatsapp/menus.py: 1-7 in the order of pictures.CARDS.

Run from the repo root: python backend/scripts/draw_crop_menu.py
Needs Pillow (not a Lambda dependency). Reads the crop pictures drawn by
draw_crop_pictures.py and writes backend/src/whatsapp/images/crop_menu.jpg.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
from whatsapp.pictures import CARDS, IMAGES  # noqa: E402

TILE_W, TILE_H, GAP, COLS = 400, 225, 12, 4
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def main():
    rows = (len(CARDS) + COLS - 1) // COLS
    width = COLS * TILE_W + (COLS + 1) * GAP
    height = rows * TILE_H + (rows + 1) * GAP
    sheet = Image.new("RGB", (width, height), "white")
    font = ImageFont.truetype(FONT, 72)
    draw = ImageDraw.Draw(sheet)
    last_row = len(CARDS) - (rows - 1) * COLS
    for i, (crop, _, _) in enumerate(CARDS):
        row, col = divmod(i, COLS)
        offset = (COLS - last_row) * (TILE_W + GAP) // 2 if row == rows - 1 else 0  # centre the last row
        x = GAP + col * (TILE_W + GAP) + offset
        y = GAP + row * (TILE_H + GAP)
        tile = Image.open(IMAGES / f"{crop}.jpg").convert("RGB").resize((TILE_W, TILE_H))
        sheet.paste(tile, (x, y))
        r = 52
        cx, cy = x + r + 10, y + r + 10
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#1f5130", outline="white", width=5)
        draw.text((cx, cy), str(i + 1), font=font, fill="white", anchor="mm")
    out = IMAGES / "crop_menu.jpg"
    sheet.save(out, "JPEG", quality=82, optimize=True)
    print(out, sheet.size, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
