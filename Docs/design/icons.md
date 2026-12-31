---
title: Block icons (full color)
covers:
  - Content/Textures/Icons/*.dds
  - Content/Textures/Icons/Vanilla/*.dds
  - Content/Textures/GUI/Icons/Cubes/Wheel1x1.dds
  - Content/Textures/GUI/Icons/Cubes/WheelSuspension3x3_RacingRight.dds
  - Content/Data/ModAdjuster/CubeBlocks/CubeBlocks_Wheels.xml
  - Content/Data/ModAdjuster/BlockVariantGroups_Suspension.xml
  - Source/Icons/*.py
---

# Block icons: full-color redo

Status 2026-11-22: round 2 passed in game (owner, 2026-11-22: "E18 all passes"), with the lifted badge moved to the bottom left and the G menu tidied (Home positions, one icon per group). Round 1 (24 icons) was rejected in game. The owner wants every icon in full color, like Keen's Warfare III icons (owner, 2026-11-22: "I want to redo all of the custom icons", "need full color").

## Round 2 (owner, 2026-11-22)

Owner, in game: "every suspension icon you made is upside down, you also forgot to do the lifted suspensions, and theres also a bunch of vanilla ones still with blue icons like offroad short wheel suspension left, also a bunch of icons are just missing straight up like the offroad suspension left".

Causes:
- **Upside down.** Every round 1 icon was rolled 270° about the axle, the roll that matched Keen's suspension. Keen's suspension has its wheel mount at the block center, so that check could not tell up from down. The Zantulo and Lifted Short models put the mount about a third of their depth toward the model's +Z (the ground side in game, which is what lifts them), and roll 270 drew it on top. Keen's compact puts its mount the other way, and Keen's icons draw it at the bottom.
- **Missing.** GVK's copies of Keen's suspensions and wheels (`CubeBlocks_Suspension_Vanilla.sbc`, `_Offroad.sbc`, `CubeBlocks_RealWheels_Vanilla.sbc`, `_Offroad.sbc`) named Keen's `WheelSuspension<size>Left` and `WheelSuspension<size>_RacingLeft` icons, which Warfare III removed (33 blocks).
- **Blue.** Those copies, the Lifted Short blocks and the new Offroad Lifted Short blocks named icons Warfare III left in the game but no longer uses: `ShortWheelSuspension*` (except the 1x1 Right), `SmallShortOffroadWheelsSuspension_*` and every `LargeShortOffroadWheelsSuspension_*_Left`.
- **Wrong tire size** (found by review): the large-grid Zantulo 1x1 and 2x2 showed the 3x3 icon.

Fix (built 2026-11-22):
1. **Roll per model:** the wheel mount is always at the bottom of the icon, as in Keen's. `build_icon_scenes.py` rolls 90° when the model's `electric_motor` dummy sits more than a tenth of the model's depth toward +Z, 270° otherwise.
2. **Every GVK suspension, wheel and track wheel block has a GVK render** (table below). Keen's Short 2x2, 3x3 and 5x5 get GVK renders of Keen's compact too, since Keen gives them its regular suspension icon.
3. **Keen's own icons where Keen has a current one:** GVK's copies of Keen's suspensions name Keen's current Right icon, and Left is that icon flipped (`Textures/Icons/Vanilla/`, 13 files). Keen's wheels name Keen's `Wheel<size>` and `Wheel<size>_Racing` icons, and Keen's small short offroad suspensions name the large one, as vanilla does.
4. The Lifted Short and Offroad Lifted Short variant groups use the 3x3 renders.
5. `Source/Icons/check_icons.py` checks that every block and group icon exists and none is one of Keen's retired blue icons (a suspension icon in the game dated before 2026-11-16): 240 icons, all pass, in the repo and in the deployed copy. An independent review compared all 172 blocks and 8 groups with their icons, and looked at every render.

Accepted (review, minor): the small-grid Zantulo 3x3 and 5x5, Keen's small Short and the small 7x7s use the large-grid render, as Keen does for its own small blocks. On the 7x7 suspensions the big tire hides most of the block.

## Icon files

GVK renders, each with `_Right` and `_Left` unless marked:

| Icon files | Blocks | Model shown |
| --- | --- | --- |
| `3x3_`, `5x5_Lifted_Suspension`, `3x3_`, `5x5_Lifted_Offroad_Suspension` | Zantulo and Offroad Lifted 3x3 and 5x5, large and small; the 3x3 is also the Lifted groups' icon | `LG_3x3` / `LG_5x5_Lifted_Suspension_ZANTULO` with Keen's tire or offroad tire |
| `2x2_Lifted_Suspension`, `LG_1x1_Lifted_Suspension`, and their `_Offroad_` versions | Large-grid Zantulo and Offroad Lifted 2x2 and 1x1 | `LG_3x3_Lifted_Suspension_ZANTULO` with a 2x2 or 1x1 tire |
| `1x1_Lifted_Suspension`, `1x1_Lifted_Offroad_Suspension` | Small-grid Zantulo 1x1 | `SG_3x3_Lifted_Suspension_ZANTULO`, the arm those blocks draw, with a small 1x1 tire |
| `<size>_Lifted_Short_Suspension`, `<size>_Lifted_Short_Offroad_Suspension` | Lifted Short and Offroad Lifted Short, 1x1 to 5x5; the 3x3 is also their groups' icon | `LiftedMotorSuspensionCompact` (`...Large` for 5x5) with Keen's tire or offroad tire |
| `<size>_Lifted_Short_Track_Suspension` | Lifted Short Track (hidden from the G menu) | The same with a track wheel |
| `<size>_Short_Track_Suspension` | Short Track (hidden from the G menu) | Keen's `MotorSuspensionCompact` (`...Large` for 5x5) with a track wheel |
| `2x2_`, `3x3_`, `5x5_Short_Suspension` | Keen's Short and Small Short 2x2 to 5x5 | Keen's compact with Keen's tire |
| `WheelSuspension7x7`, `WheelShortSuspension7x7` | 7x7 suspensions, regular and short | Keen's `MotorSuspensionLarge` and `MotorSuspensionCompactLarge` with the 7x7 tire |
| `7x7_Lifted_Short_Suspension` | 7x7 Lifted Short, large and small (2026-12-30) | `LiftedMotorSuspensionCompactLarge` with the 7x7 tire |
| `TankTrackWheelBlock1x1`, `3x3` (no Left) | Track Wheel 1x1 and 3x3 | `TankWheelBlock1x1`, `TankWheelBlock3x3` |
| `RealTrackWheel<size>`, `Wheel7x7` (no Left) | The GVK track wheels and the 7x7 tire | The wheel alone |

Also: `Lifted_Icon` (the small "lifted" badge drawn over the group icons; flipped to the bottom left on 2026-11-22, since the game draws the DLC icon in the bottom right and the owner saw them collide), and `KharakTread`, `KharakDoubleTread` and `RubberTrack` (the Tank Tracks builder icons; `RubberTrack` added 2026-11-23 and re-rendered the same day from the current link, [gvk-treads.md](gvk-treads.md), "Rubber Track"). `KharakTreadMk2` was added and `KharakTread` and `KharakDoubleTread` re-rendered on 2026-11-24 with `Source/KharakTreadMk2/scripts/kt2_icon.py` (five links on the 3x3 curve; gvk-treads.md, "Kharak Tread detail pass"). The same day all four tread icons got one look: `RubberTrack` re-rendered with `kt2_icon.py` in place of `rt_icon.py`'s back-lit variant (owner: "reshoot the rubber tread icon to match the style of the other 3"), and a short name on top in white Arial Narrow Bold with a black outline, as Digi's "Over the tire" icon has it (`icon_label.py`, one size for all four, set by the longest): "Kharak Tread", "Kharak Double", "Kharak Mk II", "Rubber Tread" (owner, 2026-11-24, "in larger font"). The designs' `DisplayName`s, shown in the "Track created with" message, keep their full names. Then each tread was set on its 3x3 wheel (owner, 2026-11-24: "the treads front and center as they are now, just part of the wheel underneath them"; picked the second mockup, "a little more visible"): `kt2_icon_wheel.py` renders the five links on `TankWheel3x3` (`TankWheelDouble3x3` for the Double) from `Source/TrackWheels/TrackWheelStudy.blend`, the links resting on the tire, same camera and light; `icon_compose.py` lays the links over the wheel and fades it out below them (`0.38 0.05 0.05`: 38% of the links' height below them, the fade starting 5% above their bottom, 5% side fades); then `icon_label.py`. All three scripts are in `Source/KharakTreadMk2/scripts/`. The Rubber Track's flat crown read as "a big black textured blob" under the shared light (owner, 2026-11-24), so its icon keeps that light and adds a rim sun from behind, energy 8, plus 0.3 m ambient occlusion (`kt2_icon_wheel.py` args `0 40 35 7 0.9 0.3 8`; owner picked "Stronger rim light" over energy 4; "I don't want the light to look way different than the other icons"). The picker draws only the icon, so the name has to be in the picture.

## Track badge (GVK-Settings#822)

Built 2026-11-28; large-grid live pass E40 (2026-12-06) passed in the G menu, variant picker and toolbar. `Track_Icon` is a small badge, three tread links, drawn in the top-left corner of every block and group icon that takes a GVK tread, so a player can tell from the G menu which suspensions do (owner, 2026-11-28: a link silhouette, no text, top left, knowing the toolbar draws its slot number there). The lifted badge stays bottom left and the game's DLC icon bottom right.

- **Rule:** a block gets the badge when its `[Blocks]` line in `Content/Data/TankTracks.ini` names a GVK tread design (Kharak Tread, Kharak Double Tread, Kharak Tread Mk II or Rubber Track); a block variant group gets it when any member does, mixed groups included (the variant picker shows which sizes take one). The badge is always the last `<Icon>`, after the lifted badge where there is one. 150 blocks and 12 groups on 2026-12-19 (32 small-grid Keen suspensions added after `#353`, plus Keen's `Wheel/Wheel1x1` and `Wheel/SmallWheel1x1` via ModAdjuster).
- **Where it shows:** the G menu, the variant picker and the toolbar draw a definition's whole `Icons` list, each entry on top of the one before (`MyGuiControlGrid.DrawItems`). The build planner draws only the first icon, so the badge doesn't show there.
- **Keen copies & ModAdjuster:** Keen's `WheelSuspensionRightGroup`/`LeftGroup` stay copied in `BlockVariantGroups.sbc` because GVK adds the 7x7 suspensions to them (recheck against Keen's file after a game update). Keen's `OffroadWheelSuspensionRightGroup`/`LeftGroup` (moved to ModAdjuster on 2026-12-19, `Content/Data/ModAdjuster/BlockVariantGroups_Suspension.xml`) and Keen's `Wheel/Wheel1x1` and `Wheel/SmallWheel1x1` (moved to ModAdjuster on 2026-12-19, `Content/Data/ModAdjuster/CubeBlocks/CubeBlocks_Wheels.xml`, listed in `ModAdjusterFiles.txt`) get their badge through ModAdjuster instead of copying their full definitions — omitting `<Blocks>` on the offroad groups keeps Keen's member list and order intact. Because ModAdjuster V2 prefixes every `<Icon>` with the adjusting mod's root path (`mod.GetPath() + "\\"`), Keen's `Wheel1x1.dds` and `WheelSuspension3x3_RacingRight.dds` are carried unchanged in `Content/Textures/GUI/Icons/Cubes/`.
- **Look:** flat line art in the lifted badge's style (hollow white strokes about 2 px wide with a thin dark edge, on a diagonal): three links seen edge on, each a plate with a grouser, with a ring at every hinge pin, rising to the right from the top-left corner. A single rendered link was hard to read and didn't match the lifted badge, and four links reach into the wheel (owner, 2026-11-28: "a few tread links", picked 3).
- **How it's made:** `Source/Icons/track_badge.py` draws it with Pillow at 8x and scales it to the 128 px canvas; texconv writes BC7 sRGB DDS (SEUT's preset).
- **Check:** `Source/Icons/check_icons.py` derives the badged blocks and groups from `TankTracks.ini`, checks both `Data/*.sbc` and files listed in `Data/ModAdjuster/ModAdjusterFiles.txt` (requiring mod-local icon files for ModAdjuster entries, and reading Keen's `BlockVariantGroups.sbc` when an adjusted group omits `<Blocks>`), and fails on a missing badge, a badge on a block or group that takes no GVK tread, a badge that isn't the last `<Icon>`, or a tread block the mod neither defines nor adjusts. `--fix` adds missing badges.

## How

Icon Studio was tried first and does not put the wheel on a suspension (owner, 2026-11-22), so the icons are rendered with SEUT's icon renderer in full color:

1. `Source/Icons/build_icon_scenes.py` (background Blender 5.3 with SEUT) reads each model's `.mwm` through GVK_Settings `tools/models/mwm_mesh.py` (vanilla models: the `_LOD0` file), links SEUT's vanilla materials and builds one SEUT main scene per icon, `Icon_<file stem>`, in `Source/Icons/SuspensionIcons.blend`. Git ignores that file (about 57 MB of full-detail models): rerun the script to rebuild it (owner, 2026-11-28: "It's easy to redo later if icons need to change drastically"). The wheel's `wheel` dummy sits on the suspension's `electric_motor` dummy and the axle lies flat. The wheel's outer face is toward the camera, with the suspension behind it on the right. `renderColorOverlay` is on (no blue filter). The file also has a mirrored Left scene for each pair, but `render_all.py` renders only the Right one and flips the image for Left, so both icons in a pair are lit the same way (a review found mirrored scenes lit unevenly).
2. `Source/Icons/render_all.py` renders each scene with se-dev-blender's `scripts/icon_render_bg.py`, whose lighting and tone settings started here. The model is scaled to fit SEUT's distance-1 camera, since SEUT's lights get dimmer as the camera moves back. On Blender 5.3 the 5x5 Short icon renders the same as the one made on 4.5 (2026-12-29).
3. Angle and look are matched to Keen's `WheelSuspension3x3Right` icon by rendering Keen's own suspension and 3x3 wheel through the same rig (owner, 2026-11-22: "make the lighting match a little closer to keens", "white balance and tone"):
   - Angle: camera 35° up (Icon Studio's, not SEUT's 20°); block turned 262° about the vertical axis, and rolled about the axle by the rule in Round 2 step 1.
   - Look: view transform Standard instead of Blender's AgX. SEUT's shadow and midtone lift is off (it suits the blue look only). Contrast 0.25, fill light at 15%, key light at 160% with a slight warm tint, exposure +1.4, and a gentle midtone curve.
   - Result on the calibration render: average color 78/76/74 against Keen's 81/77/77, with matching shadow, median and highlight levels.
4. The renderer frames each icon to 75% fill at 128 px (Keen's icons measure 75 to 79%), then texconv writes BC7 sRGB DDS, copied into `Content/Textures/Icons` under lowercase `.dds` names.
5. `check_icons.py`, MDK2 build, `check_icons.py` on the deployed copy, look in game.
