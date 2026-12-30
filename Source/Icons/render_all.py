"""Render every Icon_* scene in SuspensionIcons.blend with the se-dev-blender skill's icon_render_bg.py (SEUT's icon rig,
full colour, lighting and tone matched to Keen's icons), each filling 75% of the frame like Keen's, and convert to
128 px BC7 sRGB DDS with SEUT's texconv preset.
    python render_all.py <out dir> [name regex]
PNG and DDS land in <out dir>; copy the DDS files into Content/Textures/Icons yourself.
"""
import os, re, subprocess, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
TEXCONV = os.path.expandvars(r"%APPDATA%\Blender Foundation\Blender\5.3\scripts\addons\space-engineers-utilities\tools\texconv.exe")
RENDER = os.path.expanduser(r"~\.agents\skills\se-dev-blender\scripts\icon_render_bg.py")
BLEND = os.environ.get("ICON_BLEND", os.path.join(HERE, "SuspensionIcons.blend"))

out = os.path.abspath(sys.argv[1])
pick = re.compile(sys.argv[2]) if len(sys.argv) > 2 else None
os.makedirs(out, exist_ok=True)
names = subprocess.run([BLENDER, "-b", BLEND, "--python-expr",
                        "import bpy; print('NAMES', ' '.join(s.name[5:] for s in bpy.data.scenes if s.name.startswith('Icon_')))"],
                       capture_output=True, text=True).stdout
names = next(l for l in names.splitlines() if l.startswith("NAMES ")).split()[1:]


def left_of(n):
    return n[:-5] + "Left" if n.endswith("Right") else None


for n in names:
    if pick and not pick.search(n):
        continue
    if n.endswith("Left"):     # Left = the Right render flipped, so a pair is lit as one block mirrored
        continue
    png = os.path.join(out, n + ".png")
    r = subprocess.run([BLENDER, "-b", BLEND, "--python", RENDER, "--", png, "128", "Icon_" + n, "--fit", "0.75"],
                       capture_output=True, text=True)
    if not os.path.exists(png):
        print("FAILED", n, r.stdout[-800:], r.stderr[-800:]); continue
    print(next((l for l in r.stdout.splitlines() if l.startswith("ICON ")), n))
    pngs = [png]
    if left_of(n) and left_of(n) in names:
        pngs.append(os.path.join(out, left_of(n) + ".png"))
        Image.open(png).transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(pngs[1])
    for p_ in pngs:
        subprocess.run([TEXCONV, p_, "-ft", "DDS", "-f", "BC7_UNORM_SRGB", "-pmalpha", "-srgb", "-y", "-o", out],
                       capture_output=True, text=True, check=True)
print("done", out)
