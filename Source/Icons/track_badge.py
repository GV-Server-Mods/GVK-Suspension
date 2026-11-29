"""Compose the track badge (Textures/Icons/Track_Icon.dds) from a top-view mask of one Kharak Tread link.

1. blender -b Source/KharakTread/KharakTread.blend --python Source/Icons/link_silhouette.py -- <dir>
   (writes <dir>/link_top.png: the link's ground face, white on transparent)
2. python Source/Icons/track_badge.py <dir>/link_top.png <out.png>
3. texconv.exe <out.png> -ft DDS -f BC7_UNORM_SRGB -pmalpha -srgb -y -o <dir>  (SEUT's preset), then copy it to
   Content/Textures/Icons/Track_Icon.dds.

The badge sits in the top-left corner of the 128 px icon canvas, white with a black outline like the lifted badge
(Lifted_Icon, bottom left), so it reads on light and dark icons. The bottom corners stay clear for the lifted badge
and the game's DLC icon.
"""
import sys
from PIL import Image, ImageFilter

CANVAS, MARGIN, BOX_W, BOX_H, OUTLINE = 128, 5, 50, 42, 2

src, out = sys.argv[1], sys.argv[2]
link = Image.open(src).convert("RGBA")
link = link.crop(link.split()[-1].getbbox())
k = min(BOX_W / link.width, BOX_H / link.height)
w, h = max(1, round(link.width * k)), max(1, round(link.height * k))
link = link.resize((w, h), Image.LANCZOS)
pad = OUTLINE + 1
big = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
big.paste(link, (pad, pad))
ring = big.split()[-1].filter(ImageFilter.MaxFilter(2 * OUTLINE + 1))
badge = Image.new("RGBA", big.size, (0, 0, 0, 0))
badge.paste((0, 0, 0, 255), (0, 0), ring)
badge.alpha_composite(big)
icon = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
icon.alpha_composite(badge, (MARGIN - pad + OUTLINE, MARGIN - pad + OUTLINE))
icon.save(out)
print("badge", badge.size, "at", (MARGIN, MARGIN))
