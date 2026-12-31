---
title: Track wheel swap (few suspension blocks, track wheels shown on demand)
checked: 2026-12-28
covers:
  - Content/Models/TankWheel*.mwm
  - Content/Models/SmallTankWheel*.mwm
  - Content/Models/SG_3x3_Lifted_Suspension_ZANTULO.mwm
  - Source/TrackWheels/scripts/make_small_wheels.py
  - Content/Data/TankTracks.ini
  - Content/Models/LG_3x3_Lifted_Suspension_ZANTULO.mwm
  - Content/Data/CubeBlocks_Suspension_LiftedVanilla_Regular.sbc
  - Content/Data/CubeBlocks_Suspension_LiftedVanilla_Offroad.sbc
  - Content/Data/CubeBlocks_RealWheels_Tracks.sbc
  - Content/Data/CubeBlocks_TrackWheelBlocks.sbc
  - Content/Data/BlockVariantGroups.sbc
  - Content/Data/BlockCategories.sbc
  - Source/TrackWheels/scripts/shift_mwm.py
  - Content/Models/SmallLiftedMotorSuspension*.mwm
  - Content/Data/CubeBlocks_Suspension_LiftedShort_Regular.sbc
  - Content/Data/CubeBlocks_Suspension_LiftedShort_Offroad.sbc
---

# Track wheel swap

A suspension shows a normal tire until a track is built on it; the track style then swaps the tire's look to a GVK track wheel, and removing the track swaps it back ([how Tank Tracks does it](gvk-treads.md#how-tank-tracks-draws-a-design)). That lets most suspension variants leave the G menu. **Same size, same physics** (owner): no version of a wheel size rides higher or runs faster than another.

![Swapped track wheels under each GVK tread on Lifted Short 3x3](gvk-treads/tracks-3x3.jpg)

## The track wheel models

`TankWheel<size>` (1x1, 2x2, 3x3, 5x5; main, LOD1 to LOD3 at 25 / 50 / 100 m, build stages), exported with SEUT from `Source/TrackWheels/TrackWheelStudy.blend`. One model per size serves both the Track suspensions and the swap, because it matches the vanilla tire:

| Size | `wheel` dummy y (Keen's tire spot) | Collision sphere radius |
|---|---|---|
| 1x1 | −1.901 | 1.1 |
| 2x2 | −1.129 | 2.278 |
| 3x3 | −1.711 | 3.4 |
| 5x5 | −4.071 | 5.8 |

- The collision sphere is built in SEUT, centered under the visible wheel. Grip, power and suspension come from the block definitions.
- Drawn and reported radii: [gvk-treads.md](gvk-treads.md#wheels-radii-and-drops). The double wheels: [Kharak Double Tread](gvk-treads.md#kharak-double-tread).
- **Dummies after every export.** `TrackWheelStudy.blend` holds no empties, so copy the three dummies back into each export (`wheel` at the y above). Without them the wheels swing loose on the suspension. Read them back with se-dev-blender `scripts/mwm_dummies.py`, and restart the game: it loads dummies and collision once.

## Center groove line

Every swapped wheel on one suspension family puts its center groove on one line (owner). On Lifted Short it sits 0.137 / 0.138 / 0.144 / 0.128 m past a 2.5 m grid line (1x1 to 5x5), so the sizes line up within 1.6 cm. Keen's 1x1 to 3x3 sit within 0.04 m of that line and the 5x5 0.15 m from it, so Keen's suspensions share the swap models and Track Wheel blocks.

## Part B: which suspensions swap

Every tire suspension that takes a GVK tread swaps: Lifted Short, Offroad Lifted Short, Zantulo Lifted and Offroad Lifted, and Keen's (plain, short, offroad). Short Track and Lifted Short Track carry track wheels already. No 7x7 takes tracks. The 7x7 Short and 7x7 stay as single icons in the GV Kharak Items and Propulsion tabs (D6) and also sit in Keen's suspension groups. The 7x7 Lifted Short has no single icon: it sits in the Lifted Short groups. Styles per block: [gvk-treads.md, [Blocks]](gvk-treads.md#blocks). On large grid offroad tires are a little bigger, so they get `_Swap_Offroad` styles with a lower Y (D5).

### Zantulo on Keen's line

The Zantulo suspensions reach out from the hull like Keen's, so their wheel mount sits at Keen's spot and they use Keen's swap styles, with no Zantulo-only wheel models or Track Wheel blocks.

- `LG_3x3_Lifted_Suspension_ZANTULO.mwm` `electric_motor` y is 2.635 (Keen's); `SG_3x3_Lifted_Suspension_ZANTULO.mwm` is 0.527 (Keen's small). Only the main model holds the dummy.
- Every Zantulo Lifted and Offroad Lifted size but the 5x5, both grid sizes, uses the 3x3 model and build stages, as Keen's 1x1 does (owner: "borrow the zantulo 2x2/3x3 suspension block").

## Part C: hide Short Track and Lifted Short Track

The 16 Short Track and Lifted Short Track suspensions and the 4 Track Wheel blocks (`TankWheelBlock1x1`/`3x3`, `ShortTankWheelBlock1x1`/`3x3`) are hidden: `GuiVisible` and `Public` false, and out of the variant groups and block categories (D7). Built ones keep working in their tracks, and projections still weld.

- Never delete the definitions: a block with no definition vanishes from grids with no refund.
- `GuiVisible` false alone still lets the G menu's text search find a block; `Public` false removes it.

## Wheel 1x1 rollers

With the Track Wheel blocks hidden, Keen's Wheel 1x1 is the static roller players can build. Under a GVK track it shows the Track Wheel 1x1 block (double under Double Tread); off a track it is Keen's tire. GVK_Derelicts uses it on every NPC and store grid.

- **Where it sits:** against the hull, top facing out, it fills the hull-side cell of a Track Wheel 1x1 block (1x2x1), whose groove is on the track line 1.39 m out from the Wheel 1x1's center. Tank Tracks can't move a swap model.
- **Models:** `TankWheelBlock1x1_Wheel1x1*` and `TankWheelBlockDouble1x1_Wheel1x1*` are the Track Wheel 1x1 models with the mesh moved 1.25 m along the block's up. `Source/TrackWheels/scripts/shift_mwm.py` makes them from the originals; rerun it after any Track Wheel 1x1 export.
- **Styles:** `*_Large_1x1_Static_Wheel1x1` for each design. `WheelOverride` gives it the Track Wheel 1x1's radius 0.897 and width 1.0, so it is never a track's biggest wheel; with no `OutOffset` its center stays in its own cell and passes the alignment check.
- **Limits:** facing in, or one cell further out, the look shows 1.25 m off the line (the track stays right). A track of static rollers alone on Digi's over-the-tire design sinks 0.35 m into the tire.

## Small grid

The swap is on tire suspensions only: no Short Track, Lifted Short Track or Track Wheel blocks, to keep the block count down (owner). All four designs.

- **Swap models:** `SmallTankWheel*` (single, double, Wheel 1x1 rollers; LODs at 5 / 10 / 20 m), made from the large ones by `Source/TrackWheels/scripts/make_small_wheels.py` (`shift_mwm.py --scale 0.2`). Keen's small tires attach at their own point (`wheel` y −0.308 / −0.231 / −0.348 / −0.936), so each mesh also moves along the axle to hang where the tire does. Rerun it after any large track wheel export.
- **Styles:** `<Design>_Small` is a separate design, so tracks can't join across grid sizes. Each `_Small_<size>_Swap` inherits the large `_Swap` with `SegmentScale` x 0.2, X = 0.2 x large X + the axle move, Y = 0.2 x large Y. Links are the large ones scaled, so their LODs switch 5x sooner.
- **Offroad:** Keen's small offroad tires are the size of the plain ones, so there is no `_Swap_Offroad`.
- **Digi's and `LiftedOTT_Small_*` styles** have their Y moved out to match the small radii: Y + sqrt(old R² + (pitch/2)²) − sqrt(new R² + (pitch/2)²), his half pitch 0.2449 x scale.
- **Blocks:** Keen's 32 small suspensions, `SmallWheel1x1`, the 16 small Zantulo blocks and the 16 small Lifted Short and Offroad Lifted Short blocks (`Source/LiftedShortSmall/design.md`).

## Limits

- Every client and the server need Tank Tracks v1.1.6 or later (the swap crash fix).
- A destroyed track leaves the other wheels showing the swap until their next model refresh.
- Keen's small tires collide on a relatively bigger sphere than the large ones, so a small tread may float a few centimeters. The fix is Y per size in the small `_Swap` styles, not a model change.
- The small 5x5 tire's hub reaches 0.12 m less toward the suspension than a 0.2 copy of the large one, so the swapped wheel may show its inner face.
