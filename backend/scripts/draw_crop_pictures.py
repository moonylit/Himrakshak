"""Draw the crop pictures used on the WhatsApp crop buttons (original artwork, no photos).

Run from the repo root: python backend/scripts/draw_crop_pictures.py
Needs cairosvg and Pillow (not Lambda dependencies). Writes JPEGs to
backend/src/whatsapp/images/, which the webhook Lambda ships with.
"""
import io
import math
import random
from pathlib import Path

import cairosvg
from PIL import Image

W, H = 800, 450
OUT = Path(__file__).resolve().parents[1] / "src" / "whatsapp" / "images"

def svg(body, bg):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{bg}{body}</svg>'

def sky(top="#bfe3ff", bottom="#eaf6ff", ground=None, gy=330):
    s = (f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/>'
         f'<stop offset="1" stop-color="{bottom}"/></linearGradient></defs><rect width="{W}" height="{H}" fill="url(#sky)"/>')
    if ground:
        s += f'<path d="M0 {gy} Q {W/2} {gy-30} {W} {gy} L {W} {H} L 0 {H} Z" fill="{ground}"/>'
    return s

# ---- wheat ----
def wheat_ear(x, y, h, angle, rnd):
    parts = []
    # stem
    parts.append(f'<path d="M{x} {H+10} Q {x+angle*0.3} {(y+H)/2} {x+angle} {y+h}" stroke="#c9a227" stroke-width="7" fill="none" stroke-linecap="round"/>')
    cx, cy = x + angle, y
    n = 9
    for i in range(n):
        t = i / (n - 1)
        gy = cy + h - t * h * 0.95
        gx = cx + (1 - t) * 0  # straight ear
        size = 17 - 6 * t
        for side in (-1, 1):
            rot = side * 28
            ox = gx + side * size * 0.55
            parts.append(f'<ellipse cx="{ox:.1f}" cy="{gy:.1f}" rx="{size*0.55:.1f}" ry="{size:.1f}" '
                         f'transform="rotate({rot} {ox:.1f} {gy:.1f})" fill="url(#grain)" stroke="#a07812" stroke-width="1.5"/>')
            # awn
            ax = ox + side * size * 0.6
            parts.append(f'<line x1="{ox:.1f}" y1="{gy - size*0.8:.1f}" x2="{ax + side*30:.1f}" y2="{gy - size*0.8 - 55:.1f}" '
                         f'stroke="#d9b445" stroke-width="2" stroke-linecap="round"/>')
    parts.append(f'<ellipse cx="{cx:.1f}" cy="{cy - 4:.1f}" rx="8" ry="15" fill="url(#grain)" stroke="#a07812" stroke-width="1.5"/>')
    parts.append(f'<line x1="{cx:.1f}" y1="{cy-16:.1f}" x2="{cx:.1f}" y2="{cy-80:.1f}" stroke="#d9b445" stroke-width="2"/>')
    return "".join(parts)

def wheat():
    rnd = random.Random(1)
    defs = ('<defs><radialGradient id="grain" cx="35%" cy="30%"><stop offset="0" stop-color="#ffe9a3"/>'
            '<stop offset="1" stop-color="#e0a92c"/></radialGradient></defs>')
    bg = sky("#9fd3ff", "#fff3d1", ground="#e8c766", gy=380)
    body = defs
    # far field texture
    for i in range(70):
        x = rnd.uniform(0, W); y = rnd.uniform(330, 400)
        body += f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x+rnd.uniform(-6,6):.0f}" y2="{y-28:.0f}" stroke="#d4ab3c" stroke-width="3" stroke-linecap="round"/>'
    for x, y, h, a in [(180, 120, 150, -20), (330, 70, 170, -6), (470, 90, 165, 8), (610, 130, 150, 22)]:
        body += wheat_ear(x, y, h, a, rnd)
    return svg(body, bg)

# ---- potato ----
def potato():
    rnd = random.Random(2)
    defs = ('<defs><radialGradient id="tuber" cx="38%" cy="32%" r="75%"><stop offset="0" stop-color="#f3d29a"/>'
            '<stop offset="0.6" stop-color="#d6a560"/><stop offset="1" stop-color="#a8743a"/></radialGradient>'
            '<linearGradient id="soil" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8a5a33"/>'
            '<stop offset="1" stop-color="#5e3b1f"/></linearGradient></defs>')
    bg = sky("#a9dbff", "#e8f6ff")
    body = defs + f'<path d="M0 230 Q 400 190 800 230 L 800 450 L 0 450 Z" fill="url(#soil)"/>'
    # leaves of the plant on the ridge
    for cx in (140, 400, 660):
        for k in range(7):
            ang = -150 + k * 20
            r = 70
            ex = cx + r * math.cos(math.radians(ang)); ey = 215 + r * math.sin(math.radians(ang))
            body += (f'<path d="M{cx} 220 Q {(cx+ex)/2 - 10} {(215+ey)/2 - 15} {ex:.0f} {ey:.0f}" stroke="#2e7d32" stroke-width="5" fill="none"/>'
                     f'<ellipse cx="{ex:.0f}" cy="{ey:.0f}" rx="24" ry="14" fill="#43a047" transform="rotate({ang+90} {ex:.0f} {ey:.0f})"/>')
    tubers = [(230, 330, 95, 70, -12), (420, 345, 115, 80, 8), (600, 325, 90, 66, 20), (330, 395, 85, 58, 4), (520, 400, 92, 60, -6)]
    for cx, cy, rx, ry, rot in tubers:
        body += (f'<ellipse cx="{cx+6}" cy="{cy+10}" rx="{rx}" ry="{ry}" fill="#000" opacity=".25" transform="rotate({rot} {cx} {cy})"/>'
                 f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="url(#tuber)" stroke="#8b5a2b" stroke-width="2" transform="rotate({rot} {cx} {cy})"/>')
        for _ in range(5):
            ex = cx + rnd.uniform(-rx*0.6, rx*0.6); ey = cy + rnd.uniform(-ry*0.5, ry*0.5)
            body += f'<ellipse cx="{ex:.0f}" cy="{ey:.0f}" rx="4" ry="2.5" fill="#8b5a2b" opacity=".8"/>'
    return svg(body, bg)

# ---- mustard ----
def flower(x, y, r):
    s = ""
    for k in range(4):
        a = 45 + k * 90
        px = x + r * 0.7 * math.cos(math.radians(a)); py = y + r * 0.7 * math.sin(math.radians(a))
        s += f'<ellipse cx="{px:.1f}" cy="{py:.1f}" rx="{r*0.62:.1f}" ry="{r*0.45:.1f}" fill="#ffd600" stroke="#f9a825" stroke-width="1" transform="rotate({a} {px:.1f} {py:.1f})"/>'
    return s + f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r*0.28:.1f}" fill="#f57f17"/>'

def mustard():
    rnd = random.Random(3)
    bg = sky("#8fd0ff", "#eefaff")
    body = '<path d="M0 250 Q 400 220 800 250 L 800 450 L 0 450 Z" fill="#7cb342"/>'
    # distant yellow band
    body += '<path d="M0 255 Q 400 225 800 255 L 800 300 Q 400 275 0 300 Z" fill="#fdd835"/>'
    for i in range(160):
        x = rnd.uniform(0, W); y = rnd.uniform(255, 300)
        body += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rnd.uniform(3,6):.1f}" fill="#ffeb3b"/>'
    # near plants
    for x in range(40, 800, 90):
        top = rnd.uniform(70, 150)
        body += f'<path d="M{x} 460 Q {x+rnd.uniform(-20,20):.0f} {(top+450)/2:.0f} {x+rnd.uniform(-10,10):.0f} {top:.0f}" stroke="#558b2f" stroke-width="6" fill="none"/>'
        for k in range(3):
            ly = 420 - k * 60
            side = 1 if k % 2 else -1
            body += f'<ellipse cx="{x + side*28}" cy="{ly}" rx="32" ry="13" fill="#689f38" transform="rotate({side*-25} {x+side*28} {ly})"/>'
        for k in range(9):
            fx = x + rnd.uniform(-35, 35); fy = top + rnd.uniform(-20, 60)
            body += flower(fx, fy, rnd.uniform(11, 16))
    return svg(body, bg)

# ---- vegetables ----
def vegetables():
    bg = sky("#c8e6c9", "#f1f8e9")
    defs = ('<defs><radialGradient id="tom" cx="35%" cy="30%"><stop offset="0" stop-color="#ff8a80"/><stop offset="1" stop-color="#c62828"/></radialGradient>'
            '<radialGradient id="brin" cx="30%" cy="30%"><stop offset="0" stop-color="#9c6ade"/><stop offset="1" stop-color="#4a148c"/></radialGradient>'
            '<radialGradient id="cau" cx="40%" cy="35%"><stop offset="0" stop-color="#fffef5"/><stop offset="1" stop-color="#e8e0b8"/></radialGradient></defs>')
    body = defs + '<rect x="0" y="360" width="800" height="90" fill="#8d6e63"/>'
    # cauliflower: leaves then curd
    for a in (-160, -120, -60, -20, 200):
        lx = 400 + 150 * math.cos(math.radians(a)); ly = 250 + 110 * math.sin(math.radians(a))
        body += f'<ellipse cx="{lx:.0f}" cy="{ly:.0f}" rx="95" ry="45" fill="#2e7d32" transform="rotate({a+90} {lx:.0f} {ly:.0f})"/>'
    rnd = random.Random(4)
    body += '<ellipse cx="400" cy="230" rx="140" ry="105" fill="url(#cau)"/>'
    for _ in range(55):
        a = rnd.uniform(0, 2*math.pi); r = rnd.uniform(0, 1) ** 0.5
        cx = 400 + 118 * r * math.cos(a); cy = 230 + 85 * r * math.sin(a)
        body += f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{rnd.uniform(14,22):.0f}" fill="url(#cau)" stroke="#d8cfa0" stroke-width="1.5"/>'
    # cabbage left
    body += '<circle cx="165" cy="320" r="100" fill="#9ccc65"/>'
    for k, (rx, ry, rot) in enumerate([(100, 70, -30), (95, 60, 25), (80, 75, 70), (60, 55, 0)]):
        body += (f'<ellipse cx="{165 + (k-1.5)*6}" cy="{320 - k*6}" rx="{rx}" ry="{ry}" fill="{["#7cb342", "#8bc34a", "#aed581", "#c5e1a5"][k]}" '
                 f'stroke="#558b2f" stroke-width="2" transform="rotate({rot} 165 320)"/>')
    body += '<path d="M165 270 q -10 50 0 100 M165 300 q 30 10 50 40 M165 300 q -30 10 -50 40" stroke="#689f38" stroke-width="3" fill="none"/>'
    # brinjal right
    body += ('<ellipse cx="650" cy="330" rx="70" ry="110" fill="url(#brin)" transform="rotate(28 650 330)"/>'
             '<path d="M690 228 q 30 -10 45 -40 q -10 35 -5 55 q -25 0 -40 -15 z" fill="#2e7d32"/>'
             '<path d="M598 262 q 40 -55 112 -40 q -20 25 -40 30 q -30 -5 -72 10 z" fill="#388e3c"/>')
    # green chillies front
    body += ('<path d="M300 420 q 60 -50 140 -20 q -70 -5 -140 32 z" fill="#43a047"/>'
             '<path d="M440 425 q 60 -45 130 -10 q -65 -10 -130 22 z" fill="#2e7d32"/>')
    return svg(body, bg)


# ---- tomato ----
def tomato_fruit(cx, cy, r):
    return (f'<circle cx="{cx+5}" cy="{cy+8}" r="{r}" fill="#000" opacity=".18"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#tom)"/>'
            f'<ellipse cx="{cx - r*0.35:.0f}" cy="{cy - r*0.4:.0f}" rx="{r*0.22:.0f}" ry="{r*0.12:.0f}" fill="#fff" opacity=".45"/>'
            f'<path d="M{cx} {cy-r+6} l{r*0.15:.0f} {r*0.2:.0f} l{r*0.27:.0f} -{r*0.05:.0f} l-{r*0.16:.0f} {r*0.19:.0f} '
            f'l{r*0.12:.0f} {r*0.22:.0f} l-{r*0.25:.0f} -{r*0.09:.0f} l-{r*0.13:.0f} {r*0.21:.0f} l-{r*0.13:.0f} -{r*0.21:.0f} '
            f'l-{r*0.25:.0f} {r*0.09:.0f} l{r*0.12:.0f} -{r*0.22:.0f} l-{r*0.16:.0f} -{r*0.19:.0f} l{r*0.27:.0f} {r*0.05:.0f} z" fill="#2e7d32"/>')


def tomato():
    defs = ('<defs><radialGradient id="tom" cx="35%" cy="30%"><stop offset="0" stop-color="#ff8a80"/>'
            '<stop offset="1" stop-color="#c62828"/></radialGradient></defs>')
    bg = sky("#c8e6c9", "#f1f8e9")
    body = defs
    # vine and leaves
    body += '<path d="M40 60 Q 300 20 420 90 T 780 70" stroke="#33691e" stroke-width="10" fill="none"/>'
    for x, y, rot in [(120, 55, -20), (250, 40, 15), (520, 95, -10), (660, 60, 20), (380, 70, 40)]:
        body += f'<ellipse cx="{x}" cy="{y}" rx="55" ry="22" fill="#43a047" transform="rotate({rot} {x} {y})"/>'
    for cx, cy, r, sx in [(200, 230, 95, 210), (420, 270, 115, 420), (630, 235, 95, 640), (300, 380, 70, 290), (540, 390, 68, 560)]:
        body += f'<path d="M{sx} 70 Q {sx-10} {(70+cy)/2:.0f} {cx} {cy-r}" stroke="#33691e" stroke-width="6" fill="none"/>'
        body += tomato_fruit(cx, cy, r)
    return svg(body, bg)


# ---- peas ----
def pod(cx, cy, length, rot, peas, open_):
    s = f'<g transform="rotate({rot} {cx} {cy})">'
    s += (f'<path d="M{cx-length/2} {cy} Q {cx} {cy-70} {cx+length/2} {cy} Q {cx} {cy+70} {cx-length/2} {cy} z" '
          f'fill="#7cb342" stroke="#33691e" stroke-width="3"/>')
    if open_:
        s += (f'<path d="M{cx-length/2+10} {cy} Q {cx} {cy-40} {cx+length/2-10} {cy} Q {cx} {cy+40} {cx-length/2+10} {cy} z" '
              f'fill="#dcedc8"/>')
        step = (length - 60) / (peas - 1)
        for i in range(peas):
            px = cx - length/2 + 30 + i * step
            s += f'<circle cx="{px:.0f}" cy="{cy}" r="17" fill="url(#pea)" stroke="#2e7d32" stroke-width="1.5"/>'
    else:
        s += f'<path d="M{cx-length/2+15} {cy+5} Q {cx} {cy-40} {cx+length/2-15} {cy+5}" stroke="#558b2f" stroke-width="3" fill="none"/>'
    s += f'<path d="M{cx-length/2} {cy} q -25 -10 -35 -40" stroke="#33691e" stroke-width="5" fill="none"/></g>'
    return s


def peas():
    rnd = random.Random(5)
    defs = ('<defs><radialGradient id="pea" cx="35%" cy="30%"><stop offset="0" stop-color="#ccff90"/>'
            '<stop offset="1" stop-color="#558b2f"/></radialGradient></defs>')
    bg = sky("#e8f5e9", "#fffde7")
    body = defs
    for _ in range(14):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        body += f'<ellipse cx="{x:.0f}" cy="{y:.0f}" rx="34" ry="18" fill="#c5e1a5" transform="rotate({rnd.uniform(0, 180):.0f} {x:.0f} {y:.0f})"/>'
    body += pod(250, 150, 330, -12, 6, False)
    body += pod(470, 300, 420, 6, 7, True)
    body += pod(640, 140, 260, 25, 5, True)
    for x, y in [(140, 390), (190, 410), (110, 430), (720, 400), (680, 425)]:
        body += f'<circle cx="{x}" cy="{y}" r="17" fill="url(#pea)" stroke="#2e7d32" stroke-width="1.5"/>'
    return svg(body, bg)


# ---- chickpea (chana) ----
def chickpea():
    rnd = random.Random(6)
    defs = ('<defs><radialGradient id="seed" cx="35%" cy="30%"><stop offset="0" stop-color="#fbe9c6"/>'
            '<stop offset="1" stop-color="#c8a165"/></radialGradient>'
            '<radialGradient id="cpod" cx="35%" cy="30%"><stop offset="0" stop-color="#dcedc8"/>'
            '<stop offset="1" stop-color="#7cb342"/></radialGradient></defs>')
    bg = sky("#bfe3ff", "#f4fbff", ground="#a1887f", gy=360)
    body = defs
    # bushy plants with small pinnate leaves and puffy pods
    for base in (150, 400, 650):
        for k in range(6):
            ang = -150 + k * 24
            ex = base + 170 * math.cos(math.radians(ang)); ey = 360 + 230 * math.sin(math.radians(ang))
            body += f'<path d="M{base} 360 Q {(base+ex)/2:.0f} {(360+ey)/2 - 20:.0f} {ex:.0f} {ey:.0f}" stroke="#558b2f" stroke-width="4" fill="none"/>'
            for t in (0.45, 0.6, 0.75, 0.9):
                lx = base + (ex - base) * t; ly = 360 + (ey - 360) * t - 10
                for side in (-1, 1):
                    body += (f'<ellipse cx="{lx + side*9:.0f}" cy="{ly - 6:.0f}" rx="9" ry="5" fill="#689f38" '
                             f'transform="rotate({side*40} {lx + side*9:.0f} {ly - 6:.0f})"/>')
            px, py = base + (ex - base) * 0.7, 360 + (ey - 360) * 0.7 + 12
            body += f'<ellipse cx="{px:.0f}" cy="{py:.0f}" rx="20" ry="14" fill="url(#cpod)" stroke="#558b2f" stroke-width="1.5"/>'
    # a heap of chana in front
    for _ in range(45):
        x = rnd.gauss(400, 120); y = rnd.uniform(385, 440)
        body += (f'<circle cx="{x:.0f}" cy="{y:.0f}" r="15" fill="url(#seed)" stroke="#a1783f" stroke-width="1.5"/>'
                 f'<path d="M{x-4:.0f} {y-13:.0f} q 4 6 2 10" stroke="#a1783f" stroke-width="1.5" fill="none"/>')
    return svg(body, bg)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("wheat", wheat), ("potato", potato), ("mustard", mustard), ("chickpea", chickpea),
                     ("peas", peas), ("tomato", tomato), ("vegetables", vegetables)]:
        png = cairosvg.svg2png(bytestring=fn().encode())
        Image.open(io.BytesIO(png)).convert("RGB").save(OUT / f"{name}.jpg", quality=85, optimize=True)
        print("wrote", OUT / f"{name}.jpg")
