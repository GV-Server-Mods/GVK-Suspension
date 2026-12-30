---
title: Wheel look picker (players choose a wheel's look on the suspension)
checked: 2026-12-29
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

A "Wheel look" list in the suspension's terminal picks how its wheel looks: Stock, Baserunner, LAV, Mecanum or Monster (hub [#922](https://github.com/GV-Server-Mods/GVK-Settings/issues/922)). Looks only: the wheel keeps its own collision and definition, so no choice changes speed, ride height, grip or strength, and no version of a wheel size has an advantage.

![Keen's 3x3, the Baserunner, the LAV and the Mecanum, from outside and from the suspension side](wheel-look-picker/wheels-3x3.jpg)

## What the player sees

- The list is last in the suspension's settings, on every 1x1 to 5x5 suspension of both grid sizes, regular and offroad, Keen's included; not on the 7x7, whose only wheel is the Monster. Several suspensions can be set at once.
- **Stock** is the wheel the block builds. The offroad tire (Wasteland DLC) is never a choice, so players without the DLC can't get it on other blocks.
- **A track always wins:** its wheels hide the pick (an over-the-tire track shows stock tires). A pick made meanwhile is saved and shows when the track comes off.
- The pick is saved on the suspension, so it stays when a wheel is swapped or destroyed.
- The server accepts a change from the grid's majority owner or their faction, from anyone on an unowned grid, and from admins.
- An unfinished wheel shows its stock build-stage model.

## How it works

`ModScripts/WheelLook/`, in this mod rather than a new one.

- The swap is the call Tank Tracks makes: `RefreshModels(newModel, currentColliderPath)`, then re-adding the render objects. Passing the current collision file keeps physics untouched.
- Only players' games swap; a dedicated server never does.
- The client sends the pick to the server, which checks access, saves it in mod storage and sends it to everyone; a refused player gets the old pick back. Late joiners get it with the grid. The storage GUID must be declared in `EntityComponents_WheelLook.sbc`, or the game doesn't save it.
- The game puts the stock model back on painting, build stages, merging and grid changes and raises `OnModelRefresh`; the script applies the look again, and hooks a new wheel on attach. It never updates per frame.
- Model paths are compared as full paths, never as raw text. On Linux without Proton, Pulsar's [linux-compat](https://github.com/CometWorks/linux-compat) gives scripts `\` paths from some calls and `/` paths from others, so a plain compare never recognised the stock wheel and no look showed (hub [#981](https://github.com/GV-Server-Mods/GVK-Settings/issues/981)).
- The list is added only once a suspension exists: a control added earlier makes the game skip all of the block type's own controls.

## Working with Tank Tracks

Both mods listen to the same wheel event. Two mods that each put their own model back recurse until the stack overflows, which crashes the game with nothing in the log (hub #345). The rules:

1. **The track wins.** While Tank Tracks' API reports a track on the suspension, no pick shows. The track-removed callback applies the pick again.
2. **Replace only the stock model or our own look.** Tank Tracks swaps a wheel before it reports the track, so any other model means another mod changed it: leave it. After a destroyed track, whose swap Tank Tracks leaves behind, the script does replace it.
3. **Loop guard:** the script skips the event its own swap raises.
4. **Built wheels only.**
5. When a track that keeps the tires is created, the stock tire goes back.

`TankTracksLink.cs` reads the three API calls from the framework's message, because Digi's client class keeps the track callbacks private. A look can't change a track's biggest wheel, since every tire has a fixed `Width` ([gvk-treads.md](gvk-treads.md#wheels-radii-and-drops)).

## Looks

`WheelLookTable.cs` lists the looks and wheel subtypes. A model is `Models\[Small]Wheel<look><size>[mirrored].mwm`.

- A look is saved by its place in the list: add new ones at the end, never remove or reorder.
- A look matches the stock tire's diameter, or it floats or sinks. Width is free: Baserunner and LAV are 12% wider and the Monster up to 50%, all of it outward so the suspension side stays clear.
- Not looks: the GVK track wheels, which would hover without a track.

### Models and rebuilding

- `Source/WheelLooks/scripts/build.py` builds every look as SEUT scenes (`tire.py` the treads, `mecanum.py` the roller wheel, `monster.py` the monster truck tire, `parts.py` shared helpers); se-dev-blender `export_scenes.py` exports them. The finished scenes are `Source/WheelLooks/[Small]<look>-<size>.blend`. Change the scripts, then rebuild with `build.py -- Source/WheelLooks/<file> --only <look> --size <size>` (`--small` for small grid); a rebuild overwrites hand edits. Materials link to `C:\SE_Assets\Materials`.
- Each size is its own model (not only scaled), with a `mirrored` left-hand copy as Keen has, and LOD1 to LOD3. LODs switch at 10 / 45 / 110 m on the 3x3, scaled with radius so each switch happens at the same screen size. Triangles on the 3x3, main to LOD3: Baserunner 24,300 / 13,700 / 4,100 / 1,300, LAV 26,800 / 12,100 / 3,500 / 800, Mecanum 16,200 / 7,800 / 2,300 / 1,100.
- The 2x2 is the 3x3 at two thirds. The 1x1 is twice as wide for its height, with a pattern 1.45 times bigger (Baserunner 22 lugs against 32, LAV 14 rows against 20). The 5x5 is 28% wider for its height.

### Small grid

The large wheels built at large size with the small tire's attach point and axle (`build.py --small`, which exports into the git-ignored `Source/WheelLooks/Content`), then shrunk into `Content/Models` by `make_small_looks.py Source/WheelLooks <size>`. A plain 0.2 copy would be wrong: Keen's small tires have their own attach points and axles. The small 5x5 Baserunner has no rock ejectors or modeled bolts.

### Shared style rules (owner)

- **Keen's tire style:** rubber at 0.40 tiles per meter, `RubberWheels` on lugs and sidewall, `RubberDry` on groove walls, `RubberWheelsScratched` on a bevel of about 40 mm along every lug edge. Every edge has a bevel; past 10 m the ones at the groove floor and upright corners go.
- Grooves are flat facets meeting on straight creases (`loft` in `tire.py`). Texture repeats fall near the shoulder, never down the middle of the tread; on walls and bevels the texture runs along the edge.
- Lugs stand on a smooth tire body and run flush into the sidewall; they are not cut into it.
- Tall sidewalls and a stretched tire: the tread is narrower than the rim, the sidewall slopes out to its widest just outside it.
- Only vanilla, non-DLC materials; no wheel texture ships. The rim takes the block's paint; bolts, mount and marks don't. White marks, no text, flat past 10 m.
- Suspension side: a barrel 0.26 of the radius deep with a bolted drum to half that depth, and Keen's axle length and attach point. Bolts are nut decals.
- After a change, look at the export from outside for inside-out faces; the checks miss them on small parts.
- Model from scratch from reference art; take no geometry or textures from the game.

### Baserunner

After the owner's concept art (`Source/BaserunnerWheel/art/`, local), after Stryker-style military wheels; directional.

- **Tread:** 32 blocky lugs on each shoulder, grooves 0.47 of the spacing, square to travel and running out on the sidewall; each groove's inner end is slanted with a short point toward the center. A solid center band with a row of V slots, a plain band either side. Light crown; lug height 0.031 of the radius. On the large 5x5 only, a low rock-ejector bar in every other groove, sides alternating.
- **Rim:** a deep steel wheel, 0.54 of the tire's diameter, with a J-lip the bead tucks behind; 12 bolts in the outer ring, 12 lug nuts round the hub, a domed hub cap. Bolts are thin washers carrying a nut decal; the large 5x5's are modeled, with a hex decal on each head.
- **Marks:** two opposite pairs of 53° double stripes (thick inner, thin outer) at 0.661 of the radius, and a pair of hollow triangles in each gap, mirrored.

### LAV

After the owner's concept art (`Source/LavWheel/art/`, local); road-going all-terrain, directional.

- **Tread:** a mirrored herringbone, 20 rows: two long V valleys per side in each row, running out to about 0.83 of the half width and on down the sidewall; diamond lugs down the center; a small triangle lug at the shoulder. Low wear bars bridge the long valleys on every other row. No groove runs round the edge; lug height 0.025 of the radius.
- **Cover:** a flat full-face disc in the paint color, 0.59 of the tire's diameter, a painted panel seam round a center plate, and two trapezoid notches (top and bottom) showing dark metal.
- **Marks:** the Baserunner's triangle groups at 75% size, opposite each other.

### Mecanum

After the owner's Deserts of Kharak concept picture.

- Seven smooth rubber barrel rollers (the art has six, which leaves gaps), 52° off the axle to fit the stock width (34° on the 1x1, 44° on the 5x5). Each has a seam decal per half, a nose, a hub cap decal on the end, and is held at its middle by a cradle with a pin each side on a short arm; both ends are free. They don't turn.
- Seven-sided hub block in the paint color with a 45° bevel lit crisp, under a round cap with one bevel, two painted seam lines, two domed bolts and eight slots (all decals).

### Monster

A monster truck tire, also the 7x7 blocks' own wheel: [monster-wheel.md](monster-wheel.md).

## Ruts on the ground

Every 1x1 to 5x5 tire and the mod's own wheels leave one plain, soft rut in place of Keen's tire prints, so marks suit any look: broad grooves across the tread, fading toward the tire's sides, faint because many wheels stack prints (owner). `Source/WheelTracks/scripts/make_wheel_tracks.py` writes the pictures and `Decals_wheel_ruts.sbc`; its `SLOPE` sets how strong they show. The 7x7 and track wheel entries are hand-made in `Decals_trails.sbc`.

- **Data only:** the game picks a print by the wheel's subtype, not its model, so a print per look would mean rewriting wheel tracks (owner declined).
- **Each entry names a ground material** (Sand, Soil, ...): the game prefers those over Keen's `GenericMaterial` prints. On other materials Keen's show. No marks on the same rock and ice as Keen's.
- **Print spacing about 1.05 m, 1.4 m from 3x3 up** (small wheels less): the game steps by the squared distance after a skipped print, so long spacings strew strays where nobody drove.
- **No line along the track**, which would kink at every joint on a turn.
- **As much light as shadow:** `WheelRut_add.dds` stops the game darkening every slope up to 35 m; it needs the empty color map `WheelRut_cm.dds`. A slope shows by about its cube, so the script takes the cube root to shade a whole dip.
- Fade out at 300 m (small grid 200 m). Large wheels make more prints than Keen's, so on low particle quality a rover's ruts reach back only about 85 m.

## Tests

`setk test wheel-7x7`, `wheel-7x7-small`, `wheel-look`, `-sizes`, `-small`, `-tracks`, `-players`, `-players-dedicated`, `-projector`, `-linux-paths` (scenarios in `tests/live/scenarios/`).
