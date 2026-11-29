"""Kharak Tread Mk II detail sketch: the offered details drawn over the links' exact top outlines and plate end faces.

    uv run -q --no-project --with pillow python -I kt2_sketch.py

Reads review/kt2_outlines.json (the top faces of KT2_C and KT2_G6, dumped from KharakTreadMk2.blend) and writes
review/board_details.png. Red: pad bolts (6 cm counterbores, one real size on both links). Blue: sipes across the
side bars. Green: pockets in the plate's end faces.
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "review"
COL_W, MARGIN, HEAD = 1250, 40, 90
PLATE, PAD, GAP_FLOOR, BG = (128, 128, 128), (18, 18, 18), (85, 85, 85), (255, 255, 255)
RED, BLUE, GREEN = (225, 30, 30), (30, 110, 235), (20, 170, 60)
K = 5.96 / 2.80
BOLT_R = 0.03

LINKS = {
    "KT2_C": {
        "title": "Small link (3x3 size, 2.80 m)", "half_w": 1.40, "half_l": 0.34, "plate_t": 0.14, "pad_t": 0.10,
        "draw": ["KT2_C_gap_floor", "KT2_C_plate", "KT2_C_plate_tongue", "KT2_C_pads", "KT2_C_pads_tongue"],
        "bolts": [(sx * x, y) for sx in (-1, 1) for x, y in ((0.28, 0.15), (1.18, 0.038), (1.18, -0.193))],
        "sipes": [(sx * 1.00, y0, y1) for sx in (-1, 1) for y0, y1 in ((-0.036, 0.112), (-0.28, -0.106))],
        "sipe_w": 0.015,
        "pocket": (0.24, 0.035, 0.105, 0.02),
        "notes": ["Red: 6 pad bolts, 6 cm counterbores", "Blue: 4 sipes, 1.5 cm wide, 5 cm deep",
                  "Green: end-face pockets 0.48 x 0.07 m, 3 cm deep"],
    },
    "KT2_G6": {
        "title": "5x5 link G6 (5.96 m)", "half_w": 2.98, "half_l": 0.723, "plate_t": 0.28, "pad_t": 0.20,
        "draw": ["G6_gap_floor", "G6_plate", "G6_tip_plate", "G6_pads_0", "G6_pads_1", "G6_pads_2", "G6_pads_3",
                 "G6_tip_pads"],
        "bolts": [(sx * x, y) for sx in (-1, 1) for x, y in (
            (0.42, 0.60), (1.15, 0.60), (1.90, 0.0465), (2.67, 0.0465),
            (0.42, 0.094), (1.10, 0.094), (1.64, -0.434), (2.67, -0.434), (2.50, 0.481))],
        "sipes": [(sx * 2.30, y0, y1) for sx in (-1, 1) for y0, y1 in ((-0.146, 0.239), (-0.659, -0.209))],
        "sipe_w": 0.032,
        "pocket": (0.24 * K, 0.035 * K, 0.105 * K, 0.02 * K),
        "notes": ["Red: 18 pad bolts, the same 6 cm counterbores", "Blue: 4 sipes, 3.2 cm wide, 10 cm deep",
                  "Green: end-face pockets 1.02 x 0.15 m, 6.4 cm deep"],
    },
}


def font(size):
    try:
        return ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", size)
    except OSError:
        return ImageFont.load_default()


def column(name, spec, outlines):
    ppm = (COL_W - 2 * MARGIN) / (2 * spec["half_w"] + 0.2)
    top_h = round(2 * (spec["half_l"] + 0.12) * ppm)
    side_h = round((spec["plate_t"] + spec["pad_t"] + 0.1) * ppm)
    h = 50 + top_h + 60 + side_h + 40 + 4 * 34
    im = Image.new("RGB", (COL_W, h), BG)
    d = ImageDraw.Draw(im)
    d.text((MARGIN, 8), spec["title"] + ", top view, tip up", fill=(20, 20, 20), font=font(28))
    cx, cy = COL_W / 2, 50 + top_h / 2

    def tp(x, y):
        return cx + x * ppm, cy - y * ppm

    for part in spec["draw"]:
        o = outlines[part]
        if not o["pts"]:
            continue
        fill = GAP_FLOOR if "gap_floor" in part else PAD if "pads" in part else PLATE
        d.polygon([tp(x, y) for x, y in o["pts"]], fill=fill)
    w = max(3, round(spec["sipe_w"] * ppm))
    for x, y0, y1 in spec["sipes"]:
        d.line([tp(x, y0), tp(x, y1)], fill=BLUE, width=w)
    r = BOLT_R * ppm
    for x, y in spec["bolts"]:
        px, py = tp(x, y)
        d.ellipse([px - r, py - r, px + r, py + r], outline=RED, width=3)
        d.ellipse([px - r * 0.55, py - r * 0.55, px + r * 0.55, py + r * 0.55], fill=RED)

    # Side view of the plate's end face (x = +half_w), looking in from beside the vehicle; +Y to the right.
    sy0 = 50 + top_h + 60
    d.text((MARGIN, sy0 - 42), "End of the plate, seen from beside the vehicle (tip to the right)", fill=(20, 20, 20),
           font=font(24))
    base = sy0 + side_h - 20

    def sp(y, z):
        return cx + y * ppm, base - z * ppm

    pads = outlines[spec["draw"][3]]["pts"]
    xs = [x for x, _ in pads]
    edge = max(xs)
    ys_edge = sorted({round(y, 4) for x, y in pads if abs(x - edge) < 1e-3})
    d.rectangle([sp(-spec["half_l"], spec["plate_t"]), sp(spec["half_l"], 0)], fill=PLATE)
    if name == "KT2_G6":
        bars = [(-0.659, -0.209), (-0.146, 0.239), (0.303, 0.659)]
    else:
        bars = [(ys_edge[i], ys_edge[i + 1]) for i in range(0, len(ys_edge) - 1, 2)]
    for y0, y1 in bars:
        d.rectangle([sp(y0, spec["plate_t"] + spec["pad_t"]), sp(y1, spec["plate_t"])], fill=PAD)
    py, z0, z1, ch = spec["pocket"]
    d.polygon([sp(-py + ch, z0), sp(py - ch, z0), sp(py, z0 + ch), sp(py, z1 - ch), sp(py - ch, z1),
               sp(-py + ch, z1), sp(-py, z1 - ch), sp(-py, z0 + ch)], fill=(70, 70, 70), outline=GREEN, width=4)

    ny = base + 30
    for line, col in zip(spec["notes"], (RED, BLUE, GREEN)):
        d.text((MARGIN, ny), line, fill=col, font=font(26))
        ny += 34
    return im


def main():
    outlines = json.loads((OUT / "kt2_outlines.json").read_text(encoding="utf-8"))
    cols = [column(n, s, outlines[n]) for n, s in LINKS.items()]
    h = HEAD + max(c.height for c in cols) + 70
    board = Image.new("RGB", (COL_W * 2 + 20, h), BG)
    d = ImageDraw.Draw(board)
    d.text((MARGIN, 18), "Kharak Tread Mk II: details offered (each link drawn to fill its column)", fill=(10, 10, 10),
           font=font(38))
    for i, c in enumerate(cols):
        board.paste(c, (i * (COL_W + 20), HEAD))
    d.line([(COL_W + 10, HEAD), (COL_W + 10, h - 70)], fill=(200, 200, 200), width=2)
    d.text((MARGIN, h - 55), "Bolts are one real size on both links; sipes and pockets scale with the link. "
           "Every option comes with the finish: Keen's rubber split, dark metal, small bevels.",
           fill=(60, 60, 60), font=font(24))
    path = OUT / "board_details.png"
    board.save(path)
    print(path, board.size)


if __name__ == "__main__":
    main()
