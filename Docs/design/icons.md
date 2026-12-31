---
title: Block icons (full color)
checked: 2026-12-31
covers:
  - Content/Textures/Icons/*.dds
  - Content/Textures/Icons/Vanilla/*.dds
  - Content/Textures/GUI/Icons/Cubes/Wheel1x1.dds
  - Content/Textures/GUI/Icons/Cubes/WheelSuspension3x3_RacingRight.dds
  - Content/Data/ModAdjuster/CubeBlocks/CubeBlocks_Wheels.xml
  - Content/Data/ModAdjuster/BlockVariantGroups_Suspension.xml
  - Source/Icons/*.py
---

# Block icons

Every suspension, wheel and track design has a full-color icon in the style of Keen's Warfare III icons. The blue ones are gone (owner: "need full color").

![Suspensions with their badges, the 7x7, wheels and the four tread designs](icons/hero.jpg)

## How they look

- **The block's own model with its own wheel**, wheel in front, wheel mount at the bottom, as Keen draws its suspensions. Angle, light and tone match Keen's `WheelSuspension3x3Right`.
- **Left is the Right icon flipped**, so a pair is lit the same way.
- **Badges:** three tread links top left where the block takes a GVK tread, the lifted badge bottom left. Bottom right stays empty, since the game draws the DLC icon there.
- **Treads** lie on their 3x3 wheel, which fades out below them, with a short name on top: the track picker draws only the icon.

## Which icon a block uses

- GVK's blocks and Keen's Short 2x2 to 5x5 use our renders in `Textures/Icons/`. `ICONS` in `build_icon_scenes.py` lists the suspension and wheel in each.
- GVK's copies of Keen's other suspensions and wheels name Keen's current icons. Keen has only Right ones, so the flipped Left ones are in `Textures/Icons/Vanilla/`.
- Keen's older blue icons are still in the game's files, so naming one gives no error. `check_icons.py` fails on them.
- Small-grid blocks share the large grid's icon, as Keen's do. The exception is the small Zantulo 1x1, whose arm looks different.

## Track badge

A block gets the badge when its `[Blocks]` line in `TankTracks.ini` names a GVK tread, and a variant group when any member does (hub [#822](https://github.com/GV-Server-Mods/GVK-Settings/issues/822)). It is always the last `<Icon>`. `check_icons.py` holds the rule, and `--fix` adds missing badges.

- The G menu, variant picker and toolbar draw a block's whole icon list. The build planner draws only the first, so no badge shows there.
- Keen's offroad groups and Wheel 1x1 get the badge through ModAdjuster, its plain suspension groups through GVK's copy in `BlockVariantGroups.sbc`. The comments in those files say why.

## Making an icon

**Suspensions and wheels.** Icon Studio can't put the wheel on a suspension, so SEUT's renderer does it:

1. Add the icon to `ICONS` in `Source/Icons/build_icon_scenes.py` and run it. It makes `SuspensionIcons.blend`, which git ignores; rebuild it when needed.
2. `Source/Icons/render_all.py` renders the Right icons, flips them for Left and writes the DDS files. Copy those into `Content/Textures/Icons/`.
3. Run `Source/Icons/check_icons.py`.

**Treads.** Three scripts in `Source/KharakTreadMk2/scripts/`, in this order:

1. `kt2_icon_wheel.py` renders five links on `TankWheel3x3` (`TankWheelDouble3x3` for the Double) from `Source/TrackWheels/TrackWheelStudy.blend`. Each design's link sizes are in the head of `kt2_icon.py`. The Rubber Track ends its arguments with `0 40 35 7 0.9 0.3 8`: the shared light plus a rim light and darker grooves, without which its flat crown is a black blob.
2. `icon_compose.py`, ending in `0.38 0.05 0.05`, fades the wheel out below the links.
3. `icon_label.py` adds the name. Pass all four names, or the letters come out in different sizes: "Kharak Tread", "Kharak Double", "Kharak Mk II", "Rubber Tread".

Convert the treads and badges to DDS with the `texconv` line in `track_badge.py`, which also draws the track badge.
