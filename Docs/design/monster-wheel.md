---
title: Monster truck tire (the 7x7 wheel, and a look on every other size)
checked: 2026-12-30
covers:
  - Source/WheelLooks/scripts/monster.py
  - Source/WheelLooks/scripts/body.py
  - Source/WheelLooks/scripts/hub.py
  - Source/WheelLooks/*Monster-*.blend
  - Content/Models/WheelMonster*.mwm
  - Content/Models/SmallWheelMonster*.mwm
  - Content/Data/CubeBlocks_Suspension_Vanilla_7x7.sbc
  - Content/Data/CubeBlocks_RealWheels_7x7.sbc
  - Content/Data/CubeBlocks_Suspension_LiftedShort_Regular.sbc
---

# Monster truck tire

A round balloon tire with straight worn bars on a plain windowed wheel, in the block's paint (hub [#984](https://github.com/GV-Server-Mods/GVK-Settings/issues/984)). It is the wheel of every 7x7 suspension, and the "Monster" entry of the [wheel look list](wheel-look-picker.md) on 1x1 to 5x5, large and small grid. Every part is our own; the suspension arms are Keen's or the mod's lifted copy of one, named from the SBC.

![The five large-grid sizes on Keen's regular arms](monster-wheel/sizes.jpg)

## The 7x7 blocks

| Block | Subtypes (large; small has `Small` in front) | Arm |
| --- | --- | --- |
| 7x7 Short Suspension | `Suspension7x7`, `Suspension7x7mirrored` | short 5x5, `MotorSuspensionCompactLarge` |
| 7x7 Suspension | `RegularSuspension7x7`, `RegularSuspension7x7mirrored` | regular 5x5, `MotorSuspensionLarge` |
| 7x7 Lifted Short Suspension | `LiftedShortSuspension7x7`, `LiftedShortSuspension7x7mirrored` | the 5x5 Lifted Short's arm, `LiftedMotorSuspensionCompactLarge` (small `SmallLiftedMotorSuspensionCompactLarge`) |

- The short blocks are the old 7x7 blocks: they keep their subtypes, stats and wheel subtypes, so existing vehicles and blueprints load (owner: "keep it backwards compatible"). `ModelOffset` y -1.25 (small -0.25) sets the short arm on the hull.
- Existing vehicles keep their wheel position and ride height: the wheel's origin stays 11.24 m from the hull (small 1.99 m), and the collision is the old 8.25 m ball (small 1.65 m) at the middle of the tire.
- All three arms share one wheel. The regular arm holds it 2.35 m farther out.
- The Lifted Short (owner, 2026-12-30: "lets do a lifted short 7x7 too") is the 7x7 Short on the 5x5 Lifted Short's arm, made as the other Lifted Short blocks are: the same stats, mount points, `ModelOffset` and sizes of travel as the 7x7 Short, the arm's own build stages, and the lifted badge on its icon. The vehicle rides 3.86 m higher than on the Short (small 0.81 m): the wheel point is 3.96 m down the arm against Keen's 0.10 (`electric_motor` dummy, read from both models). It sits in the Lifted Short groups. The small block keeps the small 7x7 Short's travel (-0.50 to 0.35 m), since the small Lifted Short values come from Zantulo's small Lifted blocks and he made no 7x7.

![The short, the lifted short and the regular 7x7 from the hull side, a hull block on each arm](monster-wheel/7x7-arms.jpg)

## Shape

| | 1x1 | 2x2 | 3x3 | 5x5 | 7x7 |
| --- | --- | --- | --- | --- | --- |
| Width against Keen's tire | same | 1.5 | 1.5 | 1.25 | 11.2 m, its own size |
| Bars a side | 15 | 15 | 15 | 17 | 17 |
| Rock ejectors | no | no | no | yes | yes |
| Windows / wheel nuts | 8 / 8 | 8 / 8 | 8 / 8 | 8 / 16 | 10 / 20 |

- **Bigger wheels get more of the same shapes**, not bigger or new ones. 3x3 and smaller have a little less detail.
- **Tire:** the tread and sidewall are one round curve. Bars on 1x1 to 3x3 are 15% wider than the first design's (owner: "about 15% wider"); the 5x5 and 7x7 keep theirs. The 7x7 has the 5x5's bar count and proportions (owner: "it should have the same qty as 5x5"), at 85% height.
- **Bars:** a bar never turns sideways on the tire, so its top is straight seen from above. Its walls slope 25 degrees and are turned back by most of the tire's roll under the bar, so seen from above both lean 21 to 25 degrees, neither steeper than the other. A bar keeps one height to a hard shoulder corner, then runs down a long straight face into the sidewall (owner's pick C, no inward corner): one wall runs on as the same flat plane, the other leans 31 degrees off square to the face, and the face leans 13.5 to 16.6 degrees the way the bar slants. Its dark wall stops at a clean edge where it is down to 45% of its full height; past that the bevel keeps one width and its light runs over into the sidewall's, so the bar never ends in a point or an end face on the sidewall (owner: never stop the bar on the sidewall).
- **Rock ejectors** (5x5, 7x7): centred in their groove within 3 mm, each long side along the bar beside it (owner's pick 2).
- **Bevels:** every edge of a bar and a rock ejector, its foot in the groove included, has Keen's own narrow bevel: 39 mm wide in worn rubber on every size from 2x2 up (Keen's 3x3 and 5x5: 39 to 53 mm), 37 mm at the foot, smooth shaded so it reads as a soft round. It doesn't grow with the wheel. The 1x1's bars are only 46 mm high, so it has 16 mm, like Keen's 1x1. On the small grid everything is a fifth of that. Wider, flat-shaded chamfers looked huge and rough (owner, 2026-12-30). The tire body is cut round each bar's foot, so the foot is a straight line, and the groove texture has one scale both ways.
- **No daylight:** faces that meet share every point along their edge, so the game's rounding of vertex positions opens no crack.
- **Rim:** a J lip on both faces (owner: "I want a J lip rather than a bead lock looking rim"): the barrel sweeps into an upright wall, steps out flat over the tire's bead and turns up again at its edge, never curling back down. It takes the grid's paint. The lip is 8.3 m across on the 7x7 (owner: "whole rim 10% smaller"). Its bends are soft, about half again the first radius (owner: "a little softer of bends"). On every size a soft step, 0.40 m wide on the 7x7, takes the barrel in halfway; without it the barrel looks flat in daylight. Metal edges have a 17 mm bevel in the plain paint or metal beside them, never scratched strips (owner, 2026-12-30). One big curve takes the barrel into the spoke face and ends just outside the windows, on both faces (owner: "Bigger curve, up close to the windows").
- **Middle:** spokes of one width (0.40 m on the 7x7) between windows whose long sides are arcs round the axle. The outer face has a locking hub: a steel axle end on a flange of six cap screws, with a yellow dial marked LOCK and UNLOCK in dark letters (owner: "Yes, with the yellow dial"), since white letters on a dial in the vehicle's paint fade on pale paint. The arm side has no nuts or hub: a plain axle with one collar.
- Extra width goes outward, so the arm side stays where Keen's is. The 1x1 also sits 0.10 m farther out, and its collar is slimmer than Keen's axle, or it hits the arm's joint.

## Fit on the arms

Checked over 7 heights and 9 steering angles up to full lock, on every arm that takes each size:

- 3x3, 5x5 and 7x7 touch no arm, on either grid. Least room: the small 7x7 on Keen's regular arm, 15 mm (0.03 cells). On the lifted arm the 7x7 keeps 0.53 m (small 40 mm), and its inner face stays 1.22 m off the hull (small 0.13 m), the same as on the Short.
- Large 1x1 touches none. The 2x2 cuts into Keen's regular 3x3 arm in 10 of 63 positions, at full droop and full lock, up to 144 mm deep (small 29 mm); the LAV does in 26.
- The small 1x1 cuts into four of its six arms in 6 to 14 of 63 positions, up to 12 mm deep; the LAV does in 28 to 42.

## Models

`monster.py` draws the tire; `build.py`, the exporter and `make_small_looks.py` work as for the other looks ([wheel-look-picker.md](wheel-look-picker.md#models-and-rebuilding)). The tire is drawn in tire radii and the rim in meters on the 7x7, then scaled.

- Triangles, main to LOD3: 7x7 59,700 / 20,600 / 3,200 / 1,300; 5x5 56,600 / 19,200 / 3,000 / 1,200; 3x3 46,700 / 12,700 / 2,800 / 1,200; 2x2 45,300 / 12,200 / 2,800 / 1,200; 1x1 47,300 / 11,700 / 2,800 / 1,200. LOD1 keeps the tread's bevels, since it takes over at 10 m on the 3x3 (23 m on the 7x7). LOD switches are the other looks' distances, scaled with size.
- Only the 7x7 has build stages and uses its own collision; on the other sizes the swap keeps Keen's.
- `make_small_looks.py` shrinks the mesh but copies the collision as it is, so `build.py --small` makes the ball at its final size. A ball left at large size stops the second wheel on a vehicle from being placed.
- No blurred fast-spinning model: the game has that swap switched off (`MyFakes.WHEEL_ALTERNATIVE_MODELS_ENABLED`).
- The 7x7's ruts are in `Decals_trails.sbc`: 8.0 m wide (small 1.6 m), centered under the tire.
