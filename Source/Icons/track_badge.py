"""Draw the track badge (Textures/Icons/Track_Icon.dds): three tread links seen edge on, as flat line art in the style
of the lifted badge (Lifted_Icon: hollow white strokes about 2 px wide with a thin dark edge, set on a diagonal).
Each link is a plate with a grouser on its outer face; a ring marks every hinge pin, like the lifted badge's eyes.
The run rises to the right from the top-left corner of the 128 px canvas, so the bottom corners stay clear for the
lifted badge and the game's DLC icon. Three links, not four: four reach into the wheel (owner, 2026-11-28).

    python Source/Icons/track_badge.py <out.png>
Then texconv.exe <out.png> -ft DDS -f BC7_UNORM_SRGB -pmalpha -srgb -y -o <dir> (SEUT's preset) and copy it to
Content/Textures/Icons/Track_Icon.dds.
"""
import math
import sys
from PIL import Image, ImageDraw, ImageFilter

CANVAS, SS = 128, 8                 # final size, supersampling
STROKE, EDGE = 2.2, 1.0             # white stroke and dark edge, in final pixels
LINKS, PITCH = 3, 15.0              # links in the run, and pin-to-pin length (px)
ANGLE, START = -32, (13.0, 37.0)    # rise of the run (degrees) and the first link's centre (px)

W = CANVAS * SS
lines = Image.new("L", (W, W), 0)
d = ImageDraw.Draw(lines)
sw = round(STROKE * SS)


def P(x, y):
    return (x * SS, y * SS)


def rot(p, c, a):
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a))


a = math.radians(ANGLE)
u = (math.cos(a), math.sin(a))
for i in range(LINKS):
    c = (START[0] + u[0] * PITCH * i, START[1] + u[1] * PITCH * i)
    plate = [(-6.2, 3.0), (6.2, 3.0), (6.2, -3.0), (-6.2, -3.0)]
    lug = [(-3.0, -3.0), (-2.0, -7.0), (2.0, -7.0), (3.0, -3.0)]
    pts = [P(*rot((c[0] + x, c[1] + y), c, a)) for x, y in plate]
    d.line(pts + pts[:1], fill=255, width=sw, joint="curve")
    d.line([P(*rot((c[0] + x, c[1] + y), c, a)) for x, y in lug], fill=255, width=sw, joint="curve")
for i in range(LINKS + 1):
    jx, jy = START[0] + u[0] * PITCH * (i - 0.5), START[1] + u[1] * PITCH * (i - 0.5)
    d.ellipse([P(jx - 2.3, jy - 2.3), P(jx + 2.3, jy + 2.3)], outline=255, width=sw)

lines = lines.filter(ImageFilter.GaussianBlur(SS * 0.25))
edge = lines.filter(ImageFilter.MaxFilter(2 * round(EDGE * SS) + 1))
img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
img.paste((20, 20, 20, 255), (0, 0), edge)
img.paste((255, 255, 255, 255), (0, 0), lines)
img.resize((CANVAS, CANVAS), Image.LANCZOS).save(sys.argv[1])
