"""Make the plain ruts wheels leave on the ground, in place of Keen's tire prints.

    python Source/WheelTracks/scripts/make_wheel_tracks.py [plain|worn] [--preview <file.png>]

Writes Content/Textures/Decals/Trails/WheelRut_ng.dds and Content/Data/Decals_wheel_ruts.sbc. With --preview it only
draws the ruts beside Keen's prints, shaded the way the game's Decals.hlsl does it.

How the ruts win over Keen's prints: a wheel first looks for a print made for the ground's own material (Sand, Soil,
...) and only then for GenericMaterial (MyWheel.ProcessTrails). Keen's are all GenericMaterial, and a second one for
that would be mixed with Keen's at random, so ours name the material.
"""
import argparse
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
STEAM = Path("C:/Program Files (x86)/Steam/steamapps/common")
KEEN = STEAM / "SpaceEngineers" / "Content"
TEXCONV = STEAM / "SpaceEngineersModSDK/Tools/TexturePacking/Tools/texconv.exe"
TEXTURES = "Textures/Decals/Trails/"
N = 1024                                # pixels while drawing; the file is half that
WALL = (0.045, 0.165)                   # where the rut's side runs, share of the decal's width in from its edge
DEEP = 0.046                            # rut depth, share of the decal's width; the game fades slopes gentler than about 1 in 3

# Ground materials on the GVK planets. Keen's own prints still show on any other.
GROUNDS = ("Sand", "Soil", "SoilDry", "Grass", "GrassDry", "Snow", "Rock", "Ice")


@dataclass
class Wheel:
    """A wheel's print, metres. Keen's numbers, except the 5x5's size: Keen's print fills less of its picture there."""
    subtype: str
    size: float
    spacing: float          # metres between two prints, squared, over the size
    offset: float           # along the axle, toward the suspension


WHEELS = [Wheel("RealWheel1x1", 2.5, 2.2, -0.1), Wheel("RealWheel2x2", 2.3, 1.9, -0.6), Wheel("RealWheel", 3.7, 2.8, -0.9),
          Wheel("RealWheel5x5", 7.1, 5.0, -0.8), Wheel("SmallRealWheel1x1", 0.55, 0.5, -0.02),
          Wheel("SmallRealWheel2x2", 0.5, 0.45, -0.12), Wheel("SmallRealWheel", 0.7, 0.6, -0.2), Wheel("SmallRealWheel5x5", 1.42, 1.25, -0.15)]


# ---- the picture ----------------------------------------------------------

def noise(seed: int, across: int, along: int) -> np.ndarray:
    """Smooth bumps that repeat in both directions, -1 to 1."""
    spots = np.fft.fft2(np.random.default_rng(seed).random((along, across)) * 2 - 1)
    full = np.zeros((N, N), complex)
    rows, cols = (np.fft.fftfreq(n, 1 / n).astype(int) for n in (along, across))
    full[np.ix_(rows % N, cols % N)] = spots
    smooth = np.fft.ifft2(full).real
    return smooth / np.abs(smooth).max()


def ease(x: np.ndarray, start: float, end: float) -> np.ndarray:
    t = np.clip((x - start) / (end - start), 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


def rut_height(kind: str) -> np.ndarray:
    """Ground height in decal widths. Columns run across the rut, rows along the way the wheel rolls."""
    middles = (np.arange(N) + 0.5) / N
    across, along = np.meshgrid(middles, middles)
    wander = 0.006 * noise(1, 2, 6)
    inward = np.minimum(across + wander, 1 - across + 0.7 * wander)
    pushed_up = 0.010 * np.exp(-((inward - WALL[0] + 0.008) / 0.020) ** 2)
    floor = ease(inward, WALL[0] + 0.05, WALL[1] + 0.05)
    height = pushed_up - DEEP * ease(inward, *WALL) + floor * (0.0095 * noise(3, 7, 9) + 0.0030 * noise(4, 16, 20))
    if kind == "worn":
        bow = np.sqrt((across - 0.5) ** 2 + 0.006)
        height += floor * 0.0085 * np.cos(2 * np.pi * (7 * along + 1.2 * bow)) * (1 + 0.5 * noise(5, 4, 5))
    return height


def normals(height: np.ndarray) -> np.ndarray:
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * N / 2
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * N / 2
    n = np.stack([-dx, dy, np.ones_like(height)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def write_texture(kind: str) -> None:
    """Gloss, in the alpha, is 0 as in Keen's prints. The game takes what shows from the slopes, so no mask is needed."""
    n = normals(rut_height(kind))
    rgba = np.zeros((N, N, 4), np.uint8)
    rgba[..., :3] = np.round((n + 1) * 127.5)
    out = ROOT / "Content" / TEXTURES
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        png = Path(temp) / "WheelRut_ng.png"
        Image.fromarray(rgba).save(png)
        subprocess.run([str(TEXCONV), "-nologo", "-y", "-sepalpha", "-w", str(N // 2), "-h", str(N // 2), "-f", "BC7_UNORM",
                        "-o", str(out), str(png)], check=True, stdout=subprocess.DEVNULL)
    (out / "WheelRut_ng.DDS").rename(out / "WheelRut_ng.dds")      # texconv writes the ending in capitals


# ---- the definitions ------------------------------------------------------

def keen_blacklist() -> dict[str, list[str]]:
    """Voxel materials Keen shows no prints on, by ground material."""
    kinds: dict[str, str] = {}
    for path in (KEEN / "Data").rglob("*.sbc"):
        text = path.read_text(encoding="utf-8-sig", errors="ignore")
        for block in re.findall(r"<VoxelMaterial [^>]*>.*?</VoxelMaterial>|<Definition xsi:type=\"[^\"]*VoxelMaterial[^\"]*\">.*?</Definition>", text, re.S):
            name, kind = re.search("<SubtypeId>(.*?)<", block), re.search("<MaterialTypeName>(.*?)<", block)
            if name and kind:
                kinds[name[1]] = kind[1]
    prints = (KEEN / "Data" / "Decals_trails.sbc").read_text(encoding="utf-8-sig")
    banned = re.findall("<VoxelMaterial>(.*?)<", prints[prints.index("<Source>RealWheel<"):].split("</Blacklist>")[0])
    return {ground: [v for v in banned if kinds.get(v) == ground] for ground in GROUNDS}


def definition(wheel: Wheel, source: str, ground: str, banned: list[str]) -> str:
    lines = ["<Decal>", "\t<Id>", "\t\t<TypeId>DecalDefinition</TypeId>", f"\t\t<SubtypeId>Rut_{source}_{ground}</SubtypeId>", "\t</Id>",
             f"\t<Target>{ground}</Target>", f"\t<Source>{source}</Source>", "\t<Material>", "\t\t<DecalType>NormalMap</DecalType>",
             f"\t\t<NormalmapTexture>{TEXTURES}WheelRut_ng.dds</NormalmapTexture>",
             f"\t\t<AlphamaskTexture>{TEXTURES}Wheel3x3_alphamask.dds</AlphamaskTexture>", "\t</Material>", "\t<Rotation>0</Rotation>",
             f"\t<MinSize>{wheel.size}</MinSize>", f"\t<MaxSize>{wheel.size}</MaxSize>", f"\t<Spacing>{wheel.spacing}</Spacing>",
             f"\t<XOffset>{wheel.offset}</XOffset>", "\t<Depth>0.2</Depth>", "\t<RenderDistance>120.0</RenderDistance>"]
    if banned:
        lines += ["\t<Blacklist>"] + [f"\t\t<VoxelMaterial>{v}</VoxelMaterial>" for v in banned] + ["\t</Blacklist>"]
    return "\n".join("\t\t" + line for line in lines + ["</Decal>"])


def write_definitions() -> int:
    banned = keen_blacklist()
    blocks = []
    for wheel in WHEELS:
        left = wheel.subtype + ("Mirrored" if wheel.subtype.endswith("2x2") else "mirrored")
        for source in (wheel.subtype, left, "Offroad" + wheel.subtype, "Offroad" + left):
            blocks += [definition(wheel, source, ground, banned[ground]) for ground in GROUNDS]
    text = "\n".join(['<?xml version="1.0"?>', "<!-- Made by Source/WheelTracks/scripts/make_wheel_tracks.py: change that, not this -->",
                      '<Definitions xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema">',
                      "\t<Decals>", *blocks, "\t</Decals>", "</Definitions>", ""])
    (ROOT / "Content" / "Data" / "Decals_wheel_ruts.sbc").write_text(text, encoding="utf-8", newline="\r\n")
    return len(blocks)


# ---- the preview ----------------------------------------------------------

def keen_print(name: str) -> np.ndarray:
    n = np.array(Image.open(KEEN / TEXTURES / name).convert("RGB")).astype(float) / 127.5 - 1
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def shaded(print_normals: np.ndarray) -> Image.Image:
    """Two prints in a row on sand in a low sun. Slopes show as in PixelUtils.hlsli: 4 x (1 - z), and light^4 in the creases."""
    high, wide, edge = N * 2, N + 200, 100
    rng = np.random.default_rng(9)
    grain = np.zeros((high, wide))
    for cell, share in ((4, 0.5), (16, 0.3), (64, 0.25)):
        dots = Image.fromarray((rng.random((high // cell + 2, wide // cell + 2)) * 255).astype(np.uint8)).resize((wide, high), Image.Resampling.BICUBIC)
        grain += share * (np.array(dots) / 255 - 0.5)
    n = np.zeros((high, wide, 3))
    n[..., 2] = 1
    n[:, edge:-edge] = np.concatenate([print_normals] * 2)
    shows = np.clip((1 - n[..., 2:]) * 4, 0, 1)
    n = np.array([0, 0, 1.0]) * (1 - shows) + n * shows
    gy, gx = np.gradient(grain * 3)
    n += np.stack([-gx, gy, np.zeros_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    turn, up = np.radians(35), np.radians(32)
    sun = np.clip(n @ np.array([-np.cos(up) * np.cos(turn), np.cos(up) * np.sin(turn), np.sin(up)]), 0, 1)[..., None]
    sky = np.clip(n[..., 2:], 0, 1) ** 4
    sand = np.array([0.60, 0.47, 0.32]) * (1 + 0.35 * grain[..., None])
    lit = sand * (1.25 * sun * np.array([1, 0.96, 0.88]) + 0.38 * sky * np.array([0.8, 0.9, 1.1]))
    return Image.fromarray((np.clip(lit, 0, 1) ** 0.5 * 255).astype(np.uint8)).resize((400, 670))


def preview(path: str) -> None:
    views = [keen_print("Wheel3x3_ng.dds"), keen_print("Wheel3x3_Racing_ng.dds"), normals(rut_height("plain")), normals(rut_height("worn"))]
    sheet = Image.new("RGB", (415 * len(views) + 5, 680), (24, 24, 28))
    for i, view in enumerate(views):
        sheet.paste(shaded(view), (415 * i + 5, 5))
    sheet.save(path)


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("kind", nargs="?", default="worn", choices=("plain", "worn"))
    args.add_argument("--preview")
    options = args.parse_args()
    if options.preview:
        preview(options.preview)
        return
    write_texture(options.kind)
    print("wrote WheelRut_ng.dds (%s) and %d definitions" % (options.kind, write_definitions()))


main()
