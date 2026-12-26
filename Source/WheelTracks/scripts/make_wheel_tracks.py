"""Make the soft ruts wheels leave on the ground, in place of Keen's tire prints.

    python Source/WheelTracks/scripts/make_wheel_tracks.py [--preview <file.png>]

Writes Content/Textures/Decals/Trails/WheelRut<marks>_ng.dds and Content/Data/Decals_wheel_ruts.sbc. With --preview it
only draws a turning 3x3 with Keen's prints and with the ruts, shaded the way the game's Decals.hlsl does it.

How the ruts win over Keen's prints: a wheel first looks for a print made for the ground's own material (Sand, Soil,
...) and only then for GenericMaterial (MyWheel.ProcessTrails). Keen's are all GenericMaterial, and a second one for
that would be mixed with Keen's at random, so ours name the material.

Why a print every metre: the game holds the distance between prints squared (size x Spacing), but after a skipped print
MyWheel.CheckTrail steps by that squared number. With Keen's 3.2 m it steps 10.4 m, overshoots and strews prints far off
the path; near 1 m both numbers are the same. So a picture only has marks in a short band across its middle, and they
stop short of the band's ends, so no line runs across a joint between two prints.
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
STEP_SQUARED = 1.1                      # between two prints, metres squared; below 1, big wheels lose prints after a jump
MARK = 0.147                            # one mark's share of the way the wheel rolls, in decal widths
EDGE = 0.105                            # the rut's edge, share of the decal's width in from its side
BAR_SLOPE = 0.50                        # steepest slopes; what shows grows with about their cube
EDGE_SLOPE = 0.36                       # much stronger edges look like a flat tire rolling on its rim

# Ground materials on the GVK planets. Keen's own prints still show on any other.
GROUNDS = ("Sand", "Soil", "SoilDry", "Grass", "GrassDry", "Snow", "Rock", "Ice")


@dataclass
class Wheel:
    """A wheel's print, metres. Keen's numbers, except the 5x5's size: Keen's print fills less of its picture there."""
    subtype: str
    size: float
    offset: float           # along the axle, toward the suspension

    @property
    def step_squared(self) -> float:
        return STEP_SQUARED if self.size > 1 else (6 * MARK * self.size) ** 2

    @property
    def seen_from(self) -> int:
        """Metres at which the print has faded out, on high particle quality. Keen's 120 hides it long before it gets too small."""
        return 300 if self.size > 2 else 200

    @property
    def marks(self) -> int:
        """Marks in one print, as many as fill the way to the next one."""
        return max(1, round(self.step_squared ** 0.5 / self.size / MARK))


WHEELS = [Wheel("RealWheel1x1", 2.5, -0.1), Wheel("RealWheel2x2", 2.3, -0.6), Wheel("RealWheel", 3.7, -0.9),
          Wheel("RealWheel5x5", 7.1, -0.8), Wheel("SmallRealWheel1x1", 0.55, -0.02), Wheel("SmallRealWheel2x2", 0.5, -0.12),
          Wheel("SmallRealWheel", 0.7, -0.2), Wheel("SmallRealWheel5x5", 1.42, -0.15)]


# ---- the picture ----------------------------------------------------------

def bump(x: np.ndarray, flat: float, soft: float) -> np.ndarray:
    """1 up to flat on both sides of 0, then easing to 0 over soft."""
    return np.cos(np.clip((np.abs(x) - flat) / soft, 0, 1) * np.pi / 2) ** 2


def rut(marks: int) -> np.ndarray:
    """Normals: soft bars across the whole tread, deepest in the middle, between two faint edges. Rows run along the way the wheel rolls."""
    middles = (np.arange(N) + 0.5) / N - 0.5
    across, along = np.meshgrid(middles, middles)
    slope_across, slope_along = np.zeros((N, N)), np.zeros((N, N))
    for i in range(marks):
        y = along - MARK * (i - (marks - 1) / 2)
        bent = y + MARK * (0.13 * np.cos(2 * np.pi * across) + 0.05 * np.sin(14 * across + 2 * i) - 0.02)
        press = (0.76 + 0.24 * np.cos(np.pi * across / 0.8) ** 2) * bump(across, 0.30, 0.10) * (0.90 + 0.10 * np.sin(21 * across + 2.4 * i + 0.6))
        slope_along += BAR_SLOPE * press * (bump(bent - 0.17 * MARK, 0.06 * MARK, 0.13 * MARK) - bump(bent + 0.17 * MARK, 0.06 * MARK, 0.13 * MARK))
        for side in (-1, 1):
            inward = 0.5 - side * across - EDGE
            # a groove, not one slope: a slope facing the sun nearly vanishes, the groove's other half doesn't
            groove = bump(inward, 0.004, 0.045) - bump(inward - 0.05, 0.004, 0.045)
            slope_across -= side * EDGE_SLOPE * bump(y, 0.33 * MARK, 0.19 * MARK) * groove
    n = np.stack([slope_across, slope_along, np.ones((N, N))], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def write_texture(marks: int) -> None:
    """Gloss, in the alpha, is 0 as in Keen's prints. The game takes what shows from the slopes, so no mask is needed."""
    rgba = np.zeros((N, N, 4), np.uint8)
    rgba[..., :3] = np.round((rut(marks) + 1) * 127.5)
    out = ROOT / "Content" / TEXTURES
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        png = Path(temp) / f"WheelRut{marks}_ng.png"
        Image.fromarray(rgba).save(png)
        subprocess.run([str(TEXCONV), "-nologo", "-y", "-sepalpha", "-w", str(N // 2), "-h", str(N // 2), "-f", "BC7_UNORM",
                        "-o", str(out), str(png)], check=True, stdout=subprocess.DEVNULL)
    (out / f"WheelRut{marks}_ng.DDS").rename(out / f"WheelRut{marks}_ng.dds")      # texconv writes the ending in capitals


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
             f"\t\t<NormalmapTexture>{TEXTURES}WheelRut{wheel.marks}_ng.dds</NormalmapTexture>",
             f"\t\t<AlphamaskTexture>{TEXTURES}Wheel3x3_alphamask.dds</AlphamaskTexture>", "\t</Material>", "\t<Rotation>0</Rotation>",
             f"\t<MinSize>{wheel.size}</MinSize>", f"\t<MaxSize>{wheel.size}</MaxSize>", f"\t<Spacing>{wheel.step_squared / wheel.size:.4f}</Spacing>",
             f"\t<XOffset>{wheel.offset}</XOffset>", "\t<Depth>0.2</Depth>", f"\t<RenderDistance>{wheel.seen_from}</RenderDistance>"]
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

METRE = 60                              # pixels

def picture(name: str) -> np.ndarray:
    n = np.array(Image.open(name).convert("RGB")).astype(float) / 127.5 - 1
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def track(prints: np.ndarray, size: float, step: float, sun_from: float = 0) -> Image.Image:
    """A bend on sand in a low sun. Slopes show as in PixelUtils.hlsli: 4 x (1 - z), darkened by z^4. The sun turns by sun_from, degrees."""
    high, wide, bend = 17 * METRE, 9 * METRE, 11.0
    rows, cols = np.mgrid[0:high, 0:wide]
    x, y = cols / METRE + 0.5, (high - rows) / METRE
    ground = np.zeros((high, wide, 3))
    ground[..., 2] = 1
    dark = np.ones((high, wide, 1))
    turns = np.arange(-2.0, 19.0, step) / bend
    for turn in turns:
        right, ahead = np.array([np.cos(turn), -np.sin(turn)]), np.array([np.sin(turn), np.cos(turn)])
        dx, dy = x - 3.0 - bend * (1 - np.cos(turn)), y - bend * np.sin(turn)
        u, v = (dx * right[0] + dy * right[1]) / size + 0.5, 0.5 - (dx * ahead[0] + dy * ahead[1]) / size
        inside = (abs(u - 0.5) < 0.5) & (abs(v - 0.5) < 0.5)
        pixels = len(prints)
        n = prints[(v[inside] * pixels).astype(int), (u[inside] * pixels).astype(int)]
        shows = np.clip((1 - n[:, 2:]) * 4, 0, 1)
        world = np.column_stack([n[:, 0] * right[0] + n[:, 1] * ahead[0], n[:, 0] * right[1] + n[:, 1] * ahead[1], n[:, 2]])
        ground[inside] = ground[inside] * (1 - shows) + world * shows
        dark[inside] = dark[inside] * (1 - shows) + n[:, 2:] ** 4 * shows
    rng = np.random.default_rng(9)
    grain = np.zeros((high, wide))
    for cell, share in ((4, 0.5), (16, 0.3), (64, 0.25)):
        dots = Image.fromarray((rng.random((high // cell + 2, wide // cell + 2)) * 255).astype(np.uint8)).resize((wide, high), Image.Resampling.BICUBIC)
        grain += share * (np.array(dots) / 255 - 0.5)
    gy, gx = np.gradient(grain * 0.6)
    ground += np.stack([-gx, gy, np.zeros_like(gx)], -1)
    ground /= np.linalg.norm(ground, axis=-1, keepdims=True)
    turn, up = np.radians(35 + sun_from), np.radians(45)
    sun = np.clip(ground @ np.array([-np.cos(up) * np.cos(turn), np.cos(up) * np.sin(turn), np.sin(up)]), 0, 1)[..., None]
    sand = np.array([0.60, 0.44, 0.28]) * (1 + 0.25 * grain[..., None])
    lit = 1.15 * sand * dark * (sun * np.array([1, 0.96, 0.88]) + 0.30 * np.array([0.9, 0.95, 1.0]))
    return Image.fromarray((np.clip(lit, 0, 1) ** 0.5 * 255).astype(np.uint8))


def preview(path: str) -> None:
    wheel = WHEELS[2]
    keen = [track(picture(str(KEEN / TEXTURES / name)), wheel.size, 3.2) for name in ("Wheel3x3_ng.dds", "Wheel3x3_Racing_ng.dds")]
    views = keen + [track(rut(wheel.marks), wheel.size, wheel.step_squared ** 0.5)]
    sheet = Image.new("RGB", ((views[0].width + 10) * len(views), views[0].height), (24, 24, 28))
    for i, view in enumerate(views):
        sheet.paste(view, ((view.width + 10) * i, 0))
    sheet.save(path)


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--preview")
    options = args.parse_args()
    if options.preview:
        preview(options.preview)
        return
    pictures = sorted({wheel.marks for wheel in WHEELS})
    for marks in pictures:
        write_texture(marks)
    print("wrote pictures with %s marks and %d definitions" % (pictures, write_definitions()))


if __name__ == "__main__":
    main()
