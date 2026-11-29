"""Render every Icon_* scene in SuspensionIcons.blend with icon_render.py (SEUT's icon rig, full colour, lighting
and tone matched to Keen's WheelSuspension3x3Right icon), frame each at 75% fill like Keen's, and convert to
128 px BC7 sRGB DDS with SEUT's texconv preset.
    python render_all.py <out dir> [name regex]
PNG and DDS land in <out dir>; copy the DDS files into Content/Textures/Icons yourself.
"""
import os, re, subprocess, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
TEXCONV = os.path.expandvars(r"%APPDATA%\Blender Foundation\Blender\4.5\scripts\addons\space-engineers-utilities\tools\texconv.exe")
FRAME = os.path.join(HERE, "..", "..", "..", "GVK_Settings", "tools", "models", "frame_icon.py")
BLEND = os.environ.get("ICON_BLEND", os.path.join(HERE, "SuspensionIcons.blend"))
# Lighting and tone fitted on Keen's own suspension and 3x3 wheel rendered through this rig (2026-11-22).
LOOK = {"VT": "Standard", "CC_GAINS": "1,1", "BC": "0,0.25", "FILL_SCALE": "0.15", "KEY_SCALE": "1.6",
        "KEY_COLOR": "1,0.95,0.95", "EXPOSURE": "1.4", "TONE": "0:0,0.16:0.15,0.36:0.44,0.68:0.70,0.82:0.80,1:0.90"}   # 0.82+ shoulder: big flat lit faces stop clipping

out = os.path.abspath(sys.argv[1])
pick = re.compile(sys.argv[2]) if len(sys.argv) > 2 else None
os.makedirs(out, exist_ok=True)
names = subprocess.run([BLENDER, "-b", BLEND, "--python-expr",
                        "import bpy; print('NAMES', ' '.join(s.name[5:] for s in bpy.data.scenes if s.name.startswith('Icon_')))"],
                       capture_output=True, text=True).stdout
names = next(l for l in names.splitlines() if l.startswith("NAMES ")).split()[1:]
env = dict(os.environ, **LOOK)
def left_of(n):
    return n[:-5] + "Left" if n.endswith("Right") else None


for n in names:
    if pick and not pick.search(n):
        continue
    if n.endswith("Left"):     # Left = the Right render flipped, so a pair is lit as one block mirrored
        continue
    big, png = os.path.join(out, n + "_512.png"), os.path.join(out, n + ".png")
    r = subprocess.run([BLENDER, "-b", BLEND, "--python", os.path.join(HERE, "icon_render.py"), "--", big, "512", "Icon_" + n],
                       capture_output=True, text=True, env=env)
    if not os.path.exists(big):
        print("FAILED", n, r.stdout[-800:], r.stderr[-800:]); continue
    print(subprocess.run([sys.executable, FRAME, big, big, png, "0.75"], capture_output=True, text=True).stdout.strip())
    im = Image.open(png).convert("RGBA")
    px = im.load()
    for y in range(im.height):              # valid premultiplied colour: no channel above alpha
        for x in range(im.width):
            r, g, b, a = px[x, y]
            px[x, y] = (min(r, a), min(g, a), min(b, a), a)
    im.save(png)
    pngs = [png]
    if left_of(n) and left_of(n) in names:
        im.transpose(Image.FLIP_LEFT_RIGHT).save(os.path.join(out, left_of(n) + ".png"))
        pngs.append(os.path.join(out, left_of(n) + ".png"))
    # frame_icon.py already wrote premultiplied colour, so no -pmalpha here (it would premultiply twice)
    for p_ in pngs:
        subprocess.run([TEXCONV, p_, "-ft", "DDS", "-f", "BC7_UNORM_SRGB", "-srgb", "-y", "-o", out],
                       capture_output=True, text=True, check=True)
    os.remove(big)
print("done", out)
