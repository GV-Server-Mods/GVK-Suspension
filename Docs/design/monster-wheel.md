---
title: Monster truck tire (the 7x7 wheel, and a look on every other size)
checked: 2026-12-31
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

A round balloon tire with straight worn bars on a plain windowed wheel, in the block's paint (hub [#984](https://github.com/GV-Server-Mods/GVK-Settings/issues/984)). It is the wheel of every 7x7 suspension, and the "Monster" entry of the [wheel look list](wheel-look-picker.md) on 1x1 to 5x5, large and small grid.

![The five large-grid sizes](monster-wheel/hero.jpg)

## How it looks

- **Tread:** bars that read straight from above, cut along the tire's centerline. Past the shoulder each one runs down a long straight face into the sidewall, with no inward corner and no end face on the sidewall. The 5x5 and 7x7 have rock ejectors in the grooves.
- **Edges:** narrow, soft bevels of worn rubber as on Keen's tires. They keep their real width as the wheel grows. Wide, flat chamfers look huge and rough.
- **Sidewall:** one thin mold line, two thirds of the way up from the rim.
- **Rim:** a J lip on both faces that never curls back down, one soft step in the barrel (without it the barrel looks flat in daylight), and a big curve that ends beside the windows.
- **Hub:** a straight steel locking hub with a yellow LOCK and UNLOCK dial, on the outer face only. Bolts are flat hexes with a bolt head decal.
- **Bigger wheels get more of the same shapes**, not bigger or new ones.

## The 7x7 on its arms

![The short, the lifted short and the regular 7x7 from the hull side, a hull block on each arm](monster-wheel/7x7-arms.jpg)

One wheel serves all three blocks: the 7x7 Short, the 7x7 Lifted Short and the 7x7, each on the matching 5x5 arm.

- The Short blocks are the old 7x7 blocks and keep their subtypes and stats. Vehicles built with them keep their wheel position and ride height only while the wheel's origin (11.24 m from the hull, small 1.99 m), the collision ball and the short arm's `ModelOffset` stay as they are.
- The Lifted Short has the Short's stats and rides 3.86 m higher (small 0.81 m). The small one also keeps the small Short's travel: the other small Lifted Short blocks take theirs from Zantulo's blocks, and he made no 7x7.

## Changing it

`monster.py` draws the tire in tire radii and the rim in meters on the 7x7, then scales both; `hub.py` draws the hub and `body.py` fits the tire body round the bars. Build, export and shrink it like the other looks ([wheel-look-picker.md](wheel-look-picker.md#models-and-rebuilding)).

- **Fit:** extra width goes outward, so the arm side stays where Keen's is. The 3x3, 5x5 and 7x7 must touch no arm at any height or steering angle. The tightest is the small 7x7 on Keen's regular arm, with 14 mm to spare.
- **Known limit:** the 2x2 on Keen's regular arm (both grids) and the small 1x1 on four of its arms cut into the arm at the steering slider's maximum, 45.8 degrees, and not at 35 or less. The owner accepts that.
- **Triangles:** stay near Keen's standard wheel of the same size.
- **Texture:** the rubber keeps one scale round the tire and down the sidewall, or it looks stretched. It turns back at every repeat, so mesh edges must lie on those lines.
- **Cracks:** faces that meet must share every point along their edge, or the game's rounding of positions opens a gap to the sky.
- **Collision:** only the 7x7 uses its own; on the other sizes the swap keeps Keen's. `make_small_looks.py` doesn't shrink it, so `build.py --small` makes the ball at its final size. A ball left at large size stops the second wheel on a vehicle from being placed.
- **No blurred spinning model:** the game has that swap switched off (`MyFakes.WHEEL_ALTERNATIVE_MODELS_ENABLED`).
