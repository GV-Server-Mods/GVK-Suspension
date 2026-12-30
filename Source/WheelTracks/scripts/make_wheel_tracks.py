"""Make the soft ruts wheels leave on the ground, in place of Keen's tire prints.

    python Source/WheelTracks/scripts/make_wheel_tracks.py [--preview <file.png>]

Writes the pictures (Content/Textures/Decals/Trails/WheelRut*.dds) and Content/Data/Decals_wheel_ruts.sbc. With --preview
it only draws Keen's 3x3 print and the rut on a bend under four suns, shaded the way the game's Decals.hlsl does it.

How the ruts win over Keen's prints: a wheel first looks for a print made for the ground's own material (Sand, Soil,
...) and only then for GenericMaterial (MyWheel.ProcessTrails). Keen's are all GenericMaterial, and a second one for
that would be mixed with Keen's at random, so ours name the material.

Why a print every 1 to 1.4 m: the game holds the distance between prints squared (size x Spacing), but after a skipped print
MyWheel.CheckTrail steps by that squared number. With Keen's 3.2 m it steps 10.4 m, overshoots and strews prints far off
the path; near 1 m both numbers are about the same. So a picture only has marks in a short band across its middle, and none
runs along the track, so none has a joint between two prints to kink at.

Why three pictures: with only a normal map, the game darkens every slope, lit ones too (z^4), so a rut is all shadow and
rovers with many wheels leave black tracks. WheelRut_add.dds is a shading map that says "not darkened". WheelRut_cm.dds
paints nothing: the game reads the shading map only from a print that has a colour map as well.
"""
import argparse
import re
import struct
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
WIDE_STEP_SQUARED = 1.96                # 3x3 and up, room for two grooves a print; more strews more stray prints after a jump
SMALL_STEP = 0.882                      # small wheels, share of the print's size
SLOPE = 0.48                            # steepest slope; what shows grows with its cube
SHADED_FROM = 35.0                      # metres from the camera; past it the marks darken, or light and shadow would blend to nothing

# Ground materials on the GVK planets. Keen's own prints still show on any other.
GROUNDS = ("Sand", "Soil", "SoilDry", "Grass", "GrassDry", "Snow", "Rock", "Ice")


@dataclass
class Wheel:
    """A wheel's print, metres. Keen's numbers, except the 5x5's size: Keen's print fills less of its picture there."""
    subtype: str
    size: float
    offset: float           # along the axle, toward the suspension
    grooves: int            # in one print

    @property
    def step_squared(self) -> float:
        if self.size > 3:
            return WIDE_STEP_SQUARED
        return STEP_SQUARED if self.size > 1 else (SMALL_STEP * self.size) ** 2

    @property
    def seen_from(self) -> int:
        """Metres at which the print has faded out, on high particle quality. Keen's 120 hides it long before it gets too small."""
        return 300 if self.size > 2 else 200

    @property
    def step(self) -> float:
        """The way to the next print, decal widths."""
        return self.step_squared ** 0.5 / self.size

    @property
    def picture(self) -> str:
        return f"WheelRut{100 * self.step:.0f}_ng"


WHEELS = [Wheel("RealWheel1x1", 2.5, -0.1, 3), Wheel("RealWheel2x2", 2.3, -0.6, 3), Wheel("RealWheel", 3.7, -0.9, 2),
          Wheel("RealWheel5x5", 7.1, -0.8, 2), Wheel("SmallRealWheel1x1", 0.55, -0.02, 4), Wheel("SmallRealWheel2x2", 0.5, -0.12, 4),
          Wheel("SmallRealWheel", 0.7, -0.2, 4), Wheel("SmallRealWheel5x5", 1.42, -0.15, 4)]
# Defined by hand in Decals_trails.sbc; only their pictures are made here
HAND_MADE = [Wheel("RealWheel7x7", 8.0, -0.99, 2), Wheel("SmallRealWheel7x7", 1.6, -0.34, 5)]


# ---- the picture ----------------------------------------------------------

def noise(seed: int, spots: int) -> np.ndarray:
    """Smooth bumps, -1 to 1."""
    coarse = np.fft.fft2(np.random.default_rng(seed).random((spots, spots)) * 2 - 1)
    full = np.zeros((N, N), complex)
    where = np.fft.fftfreq(spots, 1 / spots).astype(int) % N
    full[np.ix_(where, where)] = coarse
    smooth = np.fft.ifft2(full).real
    return smooth / np.abs(smooth).max()


def ease(x: np.ndarray, flat: float, soft: float) -> np.ndarray:
    """1 up to flat on both sides of 0, then easing to 0 over soft."""
    return np.cos(np.clip((np.abs(x) - flat) / soft, 0, 1) * np.pi / 2) ** 2


def groove(x: np.ndarray) -> np.ndarray:
    """Depth across a groove, 1 at 0 and 0 at 1 on both sides. Its light and dark halves are fuller than a cosine's."""
    way = np.linspace(0, 1, 500)
    wall = np.cumsum(np.sin(np.pi * way) ** 0.6)
    return 1 - np.interp(np.abs(x), way, wall / wall[-1])


def rut(wheel: Wheel) -> np.ndarray:
    """Normals: broad grooves side by side, each one rounded dip along the track, fading out toward the tire's sides."""
    apart = wheel.step / wheel.grooves
    middles = (np.arange(N) + 0.5) / N - 0.5
    across, along = np.meshgrid(middles, middles)
    uneven = along + 0.03 * apart * noise(4, 7)
    depth = sum(groove((uneven / apart - i + (wheel.grooves - 1) / 2) * 2) for i in range(wheel.grooves))
    depth *= ease(across + 0.012 * noise(3, 9), 0.17, 0.29) * (1 + 0.12 * noise(8, 7))
    down, right = np.gradient(-depth)
    right *= 0.6                                       # the ends add up to dark side bands behind many wheels
    steep = np.hypot(down, right)
    # The game shows a slope by about its cube, so a plain dip would show only as two thin lines where it is steepest.
    scale = SLOPE * np.cbrt(steep / np.quantile(steep, 0.999)) / np.maximum(steep, 1e-12)
    n = np.stack([-right * scale, down * scale, np.ones((N, N))], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def write_texture(wheel: Wheel) -> None:
    """Gloss, in the alpha, is 0 as in Keen's prints. The game takes what shows from the slopes, so no mask is needed."""
    rgba = np.zeros((N, N, 4), np.uint8)
    rgba[..., :3] = np.round((rut(wheel) + 1) * 127.5)
    out = ROOT / "Content" / TEXTURES
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        png = Path(temp) / f"{wheel.picture}.png"
        Image.fromarray(rgba).save(png)
        subprocess.run([str(TEXCONV), "-nologo", "-y", "-sepalpha", "-w", str(N // 2), "-h", str(N // 2), "-f", "BC7_UNORM",
                        "-o", str(out), str(png)], check=True, stdout=subprocess.DEVNULL)
    (out / f"{wheel.picture}.DDS").rename(out / f"{wheel.picture}.dds")      # texconv writes the ending in capitals


def write_flat(name: str, four_cc: int, pixel: bytes) -> None:
    """A one-colour 64 x 64 picture with all its smaller sizes. four_cc 113 is four half floats, 0 is four bytes."""
    sizes = [64 >> i for i in range(7)]
    kind = struct.pack("<8I", 32, 4, four_cc, 0, 0, 0, 0, 0) if four_cc else struct.pack("<8I", 32, 0x41, 0, 32, 0xFF, 0xFF00, 0xFF0000, 0xFF000000)
    header = struct.pack("<7I", 124, 0x2100F, 64, 64, 64 * len(pixel), 0, len(sizes)) + bytes(44) + kind + struct.pack("<5I", 0x401008, 0, 0, 0, 0)
    (ROOT / "Content" / TEXTURES / name).write_bytes(b"DDS " + header + b"".join(pixel * size * size for size in sizes))


def write_shading() -> None:
    """The game multiplies the shading map by (14 m / distance)^2 and cuts it at 1, so a value above 1 keeps marks undarkened further out."""
    write_flat("WheelRut_add.dds", 113, np.array([(SHADED_FROM / 14) ** 2, 0, 0, 0], np.float16).tobytes())
    write_flat("WheelRut_cm.dds", 0, bytes(4))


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
             f"\t<Target>{ground}</Target>", f"\t<Source>{source}</Source>", "\t<Material>", "\t\t<DecalType>NormalColorExtMap</DecalType>",
             f"\t\t<NormalmapTexture>{TEXTURES}{wheel.picture}.dds</NormalmapTexture>",
             f"\t\t<ColorMetalTexture>{TEXTURES}WheelRut_cm.dds</ColorMetalTexture>",
             f"\t\t<ExtensionsTexture>{TEXTURES}WheelRut_add.dds</ExtensionsTexture>",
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

METRE = 70                              # pixels

def picture(name: str) -> np.ndarray:
    n = np.array(Image.open(name).convert("RGB")).astype(float) / 127.5 - 1
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def track(prints: np.ndarray, size: float, step: float, shaded: bool, sun_from: float, sun_height: float, wheels: int = 1) -> Image.Image:
    """A bend on sand, seen from above. shaded: the game's own darkening, z^4, as on Keen's prints. The sun is in degrees."""
    high, wide, bend = 448, 420, 14.0
    rows, cols = np.mgrid[0:high, 0:wide]
    x, y = (cols - wide / 2) / METRE + 0.5, (high - rows) / METRE
    ground, light = np.zeros((high, wide, 3)), np.ones((high, wide, 1))
    ground[..., 2] = 1
    for wheel in range(wheels):
        for turn in np.arange(-size + 0.37 * wheel, high / METRE + size, step) / bend:
            right, ahead = np.array([np.cos(turn), -np.sin(turn)]), np.array([np.sin(turn), np.cos(turn)])
            dx, dy = x - 0.04 * wheel - bend * (1 - np.cos(turn)), y - bend * np.sin(turn)
            u, v = (dx * right[0] + dy * right[1]) / size + 0.5, 0.5 - (dx * ahead[0] + dy * ahead[1]) / size
            inside = (abs(u - 0.5) < 0.5) & (abs(v - 0.5) < 0.5)
            n = prints[(v[inside] * len(prints)).astype(int), (u[inside] * len(prints)).astype(int)]
            shows = np.clip((1 - n[:, 2:]) * 4, 0, 1)
            world = np.column_stack([n[:, 0] * right[0] + n[:, 1] * ahead[0], n[:, 0] * right[1] + n[:, 1] * ahead[1], n[:, 2]])
            ground[inside] = ground[inside] * (1 - shows) + world * shows
            light[inside] = light[inside] * (1 - shows) + (n[:, 2:] ** 4 if shaded else 1.0) * shows
    rng = np.random.default_rng(9)
    grain = np.zeros((high, wide))
    for cell, share in ((3, 0.5), (12, 0.3), (50, 0.25)):
        dots = Image.fromarray((rng.random((high // cell + 2, wide // cell + 2)) * 255).astype(np.uint8)).resize((wide, high), Image.Resampling.BICUBIC)
        grain += share * (np.array(dots) / 255 - 0.5)
    gy, gx = np.gradient(grain * 0.5)
    ground += np.stack([-gx, gy, np.zeros_like(gx)], -1)
    ground /= np.linalg.norm(ground, axis=-1, keepdims=True)
    up, turn = np.radians(sun_height), np.radians(sun_from)
    sun = np.clip(ground @ np.array([np.cos(up) * np.cos(turn), np.cos(up) * np.sin(turn), np.sin(up)]), 0, None)[..., None]
    lit = light * (sun * np.array([1, 0.95, 0.85]) + 0.13 * np.array([0.9, 0.95, 1])) / (np.sin(up) + 0.13)
    sand = np.array([0.42, 0.30, 0.19]) * (1 + 0.2 * grain[..., None])
    return Image.fromarray((np.clip(sand * lit, 0, 1) ** 0.5 * 255).astype(np.uint8))


def preview(path: str) -> None:
    wheel = WHEELS[2]
    keen, ours = picture(str(KEEN / TEXTURES / "Wheel3x3_ng.dds")), rut(wheel)
    sheet = Image.new("RGB", (430 * 4, 458 * 4), (24, 24, 28))
    for column, (sun_from, sun_height) in enumerate(((180, 20), (270, 20), (180, 45), (225, 45))):
        for row, wheels in enumerate((1, 5)):
            sheet.paste(track(keen, wheel.size, 3.2, True, sun_from, sun_height, wheels), (430 * column, 916 * row))
            sheet.paste(track(ours, wheel.size, wheel.step_squared ** 0.5, False, sun_from, sun_height, wheels), (430 * column, 916 * row + 458))
    sheet.save(path)


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--preview")
    options = args.parse_args()
    if options.preview:
        preview(options.preview)
        return
    pictures = {wheel.picture: wheel for wheel in WHEELS + HAND_MADE}
    for wheel in pictures.values():
        write_texture(wheel)
    write_shading()
    print("wrote %s and %d definitions" % (", ".join(pictures), write_definitions()))


if __name__ == "__main__":
    main()
