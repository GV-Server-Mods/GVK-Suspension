# Large Lifted Short suspension model, 1x1 to 3x3

**What:** `LiftedMotorSuspensionCompact`, the model of the large Lifted Short, Offroad Lifted Short and Lifted Short Track blocks, 1x1 to 3x3, rebuilt on 2026-12-04 from Keen's large `MotorSuspensionCompact`. The model it replaces (2024, no source) was Keen's turned end for end with its UP end pulled out by moving vertices, so about 53 m² of tiling texture was smeared along the arm (Keen's original: about 3 m²), and it had one build stage of its own (the other two were Keen's unlifted ones). The owner asked for the stretches and decals to be cleaned up, and then: "on the large grid ones, you need to extend the DOWN side, not the up side again" (2026-12-04).

**Source:** Keen's base-game model, imported with SEUT. SEUT's W012 on `BraidedSteel` and `WarningSignsEaster` comes from Keen's own model, which ships on the non-DLC short suspensions.

## Shape

- **Direction:** not turned. Keen's DOWN end (the DOWN label, model +Z) is the end that runs out, as on the small Lifted Short (`Source/LiftedShortSmall/design.md`). The mount points and mirroring in the SBC are Keen's short suspension's, so the base now sits exactly as on Keen's block.
- **Lift:** 2.7 m. The wheel point (`electric_motor`) is at (0, 1.425, 2.6) as before, with Keen's rotation, so the ride height is unchanged. The plate reaches z 5.2 (was 5.02).
- **What stretches:** the plate stack, every island that starts at or above z −0.03 (rails, oval, backplate, side frame, buffer ring, rubber, damper parts, and the rubber pad under the dark beam with its label). The base, S-link and body under the plate keep Keen's shape. At 0.02 the rubber pad stayed behind its beam, as the small models' damper joint did.
- **Cut:** 0.10 m from the block centre toward UP, the one place along the plate where no face across the cut turns into a ramp, in Main, the build stages or the LODs (`cutscan`). Tiling materials get their UVs refit; long decal strips across the cut get a band; other decals move or stay whole.
- **Decals:** a plate decal moves only when the surface under it moves. Picking by height alone moved a small side plate on the body 2.7 m out into the air. Checked: no decal sits further from its surface than Keen's own do (6 cm), in Main, the build stages or LODs 1 and 2.
- **Collision:** two boxes inside the 1x1x1 cell, base (full width, up to the backplate's underside at 0.341) and plate (±1.148 wide, to the top). The plate past the cell has none, as Keen's.
- **LODs and build stages:** Keen's four LODs and three build stages with their LODs, all stretched the same way. LOD1 to LOD3 distances are Keen's: 8 / 25 / 45 m.
- Renders: `lift_options.png`, old (left) and new (right): side, angle, back angle, underside.

## Build

The scripts are in `Source/LiftedShortSmall/scripts` (shared with the small Lifted Short); run them in a background Blender 5.3 with SEUT:
1. `import_keen.py -- MotorSuspensionCompact LiftedMotorSuspensionCompact 1 <LiftedShortCompact_before_lift.blend> large`
2. `lift_small.py -- 2.7 -0.10 -0.03 <LiftedShortCompact.blend>`
3. `finish_scene.py -- 1.25 0.341 1.148`
4. se-dev-seut `scripts/export_scenes.py`. Its face check reports one sliver on `MSC_WheelRailsOut` (about 370 cm²) as missing. It is in the `.mwm`: Blender's nearest-point lookup returns the neighbouring sliver, 4.4 mm away.

## Blocks

18 definitions in `CubeBlocks_Suspension_LiftedShort_Regular.sbc`, `_Offroad.sbc` and `_Tracks.sbc` use the model. Their second and third build stages pointed at Keen's unlifted `MotorSuspensionCompactConstruction_2/_3`; they now use the lifted `_BS2` and `_BS3`.

## Gates

1. Shape and direction, from renders (owner, 2026-12-04: extend the DOWN side).
2. Built model: dummy and bounds read back from the `.mwm`; decal gaps checked. Done 2026-12-04.
3. In-game test: place a Lifted Short 3x3, Left and Right, on a rover. The vehicle stands as high as before; the plate runs out toward the end marked DOWN, with the wheel under it; no smeared texture along the plate or side window; weld one from a projection and check the three build stages; drive away and watch the LODs switch. Passed (owner, 2026-12-04: "these look great"). The icons stay as they are; the small blocks share the large ones (owner: "you really can't tell because the wheel takes up a lot of the icon space anyway").
