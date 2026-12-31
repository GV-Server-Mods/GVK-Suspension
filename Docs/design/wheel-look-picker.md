---
title: Wheel look picker (players choose a wheel's look on the suspension)
checked: 2026-12-31
covers:
  - ModScripts/WheelLook/*.cs
  - Content/Data/EntityComponents_WheelLook.sbc
  - Source/WheelLooks/scripts/*.py
  - Source/WheelTracks/scripts/*.py
  - Content/Data/Decals_wheel_ruts.sbc
  - Content/Models/WheelBaserunner*.mwm
  - Content/Models/WheelLAV*.mwm
  - Content/Models/WheelMecanum*.mwm
  - Content/Models/SmallWheelBaserunner*.mwm
  - Content/Models/SmallWheelLAV*.mwm
  - Content/Models/SmallWheelMecanum*.mwm
---

# Wheel look picker

A "Wheel look" list in the suspension's terminal picks how its wheel looks: Stock, Baserunner, LAV, Mecanum or Monster (hub [#922](https://github.com/GV-Server-Mods/GVK-Settings/issues/922)). Looks only: the wheel keeps its own collision and definition, so no look has an advantage in speed, ride height, grip or strength.

![The Baserunner, LAV, Mecanum and Monster on the 3x3](wheel-look-picker/hero.jpg)

## What the player sees

- The list is on every 1x1 to 5x5 suspension of both grid sizes, regular and offroad, Keen's included. The 7x7 has none: its only wheel is the Monster.
- **Stock** is the wheel the block builds. The offroad tire is never a choice, so players without the Wasteland DLC can't get it on other blocks.
- **A track always wins:** its wheels hide the pick (an over-the-tire track shows stock tires). A pick made meanwhile shows when the track comes off.
- The pick is saved on the suspension, so it stays when a wheel is swapped or destroyed.
- The grid's majority owner, their faction and admins can change it; on an unowned grid, anyone.
- An unfinished wheel shows its stock build stage.

## How it works

The script is `ModScripts/WheelLook/`; its comments explain each step. It swaps the wheel's model on each player's own game, passing the wheel's current collision so physics never changes, and runs on events only.

**Two mods that each put their own model back crash the game with nothing in the log**, and Tank Tracks swaps wheels too (hub #345). So the script:

1. shows no pick while Tank Tracks reports a track on the suspension;
2. replaces only the stock model or our own look. Any other model belongs to another mod, except the one a destroyed track leaves behind;
3. skips the event its own swap raises.

A new look goes at the end of the list in `WheelLookTable.cs`, since suspensions save its place in the list. Never reorder or remove one.

The scenarios are `tests/live/scenarios/wheel-look*.txt`.

## Looks

- A look matches the stock tire's diameter, or it floats or sinks. Width is free, and all extra width goes outward so the suspension side stays clear.
- The GVK track wheels are not looks: without a track they would hover.

### Shared style rules (owner)

- Keen's tire style: its rubber textures at its scale, worn rubber on a bevel along every lug edge, texture running along walls and bevels. Texture repeats fall near the shoulder, never down the middle of the tread.
- Grooves are flat facets meeting on straight creases. Lugs stand on a smooth tire body and run flush into the sidewall.
- Tall sidewalls and a stretched tire: the tread is narrower than the rim, and the sidewall is widest just outside it.
- The rim takes the block's paint; bolts, mount and marks don't. Marks are white, with no text.
- Only vanilla, non-DLC materials. Model from scratch from reference art; take no geometry or textures from the game.
- The suspension side has a deep barrel with a bolted drum, and Keen's own axle and attach point.

### Baserunner

Military truck wheel, directional; from the owner's concept art. 32 blocky lugs on each shoulder, their grooves ending in a slanted point toward a solid center band with V slots. A deep steel wheel with a J-lip, two rings of bolts and a domed hub cap. White double stripes and hollow triangles on the sidewall. The large 5x5 also has rock ejectors.

### LAV

Road-going all-terrain wheel, directional; from the owner's concept art. A mirrored herringbone of 20 rows with diamond lugs down the center and low wear bars; no groove runs round the edge. A flat full-face cover in the block's paint, with one notch at each end. Two triangle marks.

### Mecanum

From the owner's Deserts of Kharak concept picture. Seven smooth barrel rollers, each held at its middle, round a seven-sided painted hub. The art has six, which leaves gaps, and eight would touch. They don't turn.

### Monster

A monster truck tire, also the 7x7 blocks' own wheel: [monster-wheel.md](monster-wheel.md).

### Models and rebuilding

1. Change the scripts in `Source/WheelLooks/scripts/`, never the `.blend`: a rebuild overwrites it. `tire.py` makes the Baserunner and LAV treads, `mecanum.py` and `monster.py` those wheels, `build.py` the rims, sizes and detail levels.
2. `build.py -- Source/WheelLooks/<look>-<size>.blend --only <look> --size <size>` builds one wheel, left and right. Materials link to `C:\SE_Assets\Materials`.
3. Export with se-dev-blender's `export_scenes.py`, then look at the wheel from outside for inside-out faces: the checks miss them on small parts.

The owner's art stays on this PC, out of the public repo: `Source/BaserunnerWheel/art/` and `Source/LavWheel/art/` in the main checkout.

### Small grid

Build with `--small`, export, then run `make_small_looks.py Source/WheelLooks <size>` to shrink the wheels into `Content/Models`. A plain 0.2 copy of the large wheel doesn't fit: Keen's small tires have their own attach points and axles.

## Ruts on the ground

Every 1x1 to 5x5 tire and the mod's own wheels leave one plain, soft rut in place of Keen's tire prints, so the marks suit any look. They are faint on purpose, because many wheels stack prints (owner).

- The game picks a print by the wheel's subtype, not its model. A print per look would mean rewriting wheel tracks, which the owner declined.
- `Source/WheelTracks/scripts/make_wheel_tracks.py` writes the pictures and `Decals_wheel_ruts.sbc`, and explains the spacing and shading. Its `SLOPE` sets how strong the ruts show.
- The 7x7 and track wheel entries are made by hand in `Decals_trails.sbc`.
- **Known limit:** big wheels make more prints than Keen's, so on low particle quality a rover's ruts reach back only about 85 m.
