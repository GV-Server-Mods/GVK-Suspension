# Small Lifted Short suspension models

**What:** lifted copies of Keen's two small short suspension models, for the 16 small Lifted Short and Offroad Lifted Short blocks (`SmallLiftedShort[Offroad]Suspension<size>[mirrored]`, hub #353). As Keen does, the 1x1, 2x2 and 3x3 share one model and the 5x5 has its own (owner, 2026-12-04: "use the same model for the 1x1 through 3x3 just like keen does").

| Model | From Keen's small | Blocks | Lift |
|---|---|---|---|
| `SmallLiftedMotorSuspensionCompact` | `MotorSuspensionCompact` (1x1x1) | 1x1, 2x2, 3x3 | 0.54 m (0.2 x the large 1x1 Lifted Short's 2.7) |
| `SmallLiftedMotorSuspensionCompactLarge` | `MotorSuspensionCompactLarge` (2x2x2) | 5x5 | 0.812 m (0.2 x the large 5x5's 4.06) |

**Source:** Keen's base-game models, imported with SEUT. SEUT's W012 on `WarningSignsEaster` comes from Keen's own model, which ships on the non-DLC small short suspensions.

## Shape

Keen's small models differ from the large ones, so they are stretched themselves, not scaled down from the large Lifted Short (owner, 2026-12-04).

- **Direction:** the plate runs out toward the end marked DOWN on its face (owner, 2026-12-04: "the down direction should be extended further downward", with a drawing). That end, with the S-link's curve and the wire hook, is already model +Z in Keen's small models, the side the extended wheel lies on (`design.md` of the 5x5, "Which end is the ground"). So unlike the large 5x5 nothing is turned end for end.
- **What stretches:** only the plate stack: rails, oval, bumper, backplate, the damper under the plate and their decals (every mesh island that starts at or above z 0.075, 0.19 on the 5x5). The S-link, the box under the plate and the base keep Keen's shape and stay in the block; the plate runs out past them. The wire hook stays on the plate's DOWN end.
- **Damper joint:** the joint at the DOWN end of the damper's two pipes moves with the plate, and the pipes stretch to end at it (owner, 2026-12-04: "this joint ... should have been moved down with the bottom. The two pipes are supposed to end at it"). The first build cut the plate stack off at the plate's underside (0.085 / 0.2), just above the joint's lowest point, so the joint stayed behind.
- **Cut:** 0.152 m (compact) and 0.165 m (compact large) toward DOWN from the block center. Every face the cut crosses runs along the stretch, except the shock body's slightly tapered tube. The first 5x5 cut, at 0.035 m, crossed a chamfer under the plate and stretched it into a long ramp (owner, 2026-12-04); `cutscan` checks for that. The 5x5 cut crosses one small side decal on each side, which moves whole with the plate end. Tiling materials get their UVs refit, so the texture keeps its scale.
- **Wheel point:** `electric_motor_01` moved 0.54 / 0.812 m toward DOWN, at Keen's rotation and size: (0, 0.273, 0.545) and (0, 0.493, 0.817), read back from the exported models.
- **Collision:** two boxes inside the bounding box, base (full width, up to the plate) and plate (its width, up to the top). The plate past the block has none: collision outside the bounding box makes the game fall back to cube collision.
- **LODs and build stages:** Keen's three LODs and two construction stages with their LODs, all stretched the same way. LOD distances are Keen's: 5 / 15 / 35 m, build stages 5 m.
- Mock: `lift_options.png` (top row compact, bottom row compact large; side, angle, top, end).

## Build

`scripts/` (run in a background Blender 5.3 with SEUT):
1. `import_keen.py`: a new `.blend` with Keen's model through SEUT's Import Complete, and Keen's LOD distances. Saved as `*_before_lift.blend` (local checkpoint, git ignores it).
2. `lift_small.py -- <lift> <cut> <plate underside z> <out.blend>`: bakes the import's transforms, stretches (`Source/LiftedShortSuspension5x5/lift_stretch.py`) and moves the dummy. Compact: `0.54 0.152 0.075`; compact large: `0.812 0.165 0.19`. Since the large rebuild (`Source/LiftedShortCompact`), a plate decal moves only when the surface under it moves; rerun the decal check after rebuilding either small model with it.
3. `finish_scene.py -- <half block> <plate underside z> <plate half width>`: collision and small-grid export settings. Compact: `0.25 0.092 0.22`; compact large: `0.5 0.213 0.403`.
4. se-dev-seut `scripts/export_scenes.py`, which also runs the decal snap.

## Blocks

`CubeBlocks_Suspension_LiftedShort_Regular.sbc` and `_Offroad.sbc`, after the large ones. Shape (size, mount points, mirroring, build time, sound) from Keen's small short suspension of each size; gameplay values (components, power, force, height range, friction, steering) from the small Lifted or Offroad Lifted (Zantulo) block of the same size and side, as the large Lifted Short takes the large Zantulo's. Icons, display names and `BlockPairName` are the large Lifted Short's, so the G menu pairs both sizes as one block. Tracks: Digi's `LiftedOTT_Small_<size>_Offroad` (as the large Lifted Short) and the four `_Small_<size>_Swap` styles.

## Gates

1. Lift direction and shape, from mock renders. The owner's review on 2026-12-04 fixed the direction and the 5x5 ramp; the final shape is confirmed in the in-game test.
2. Built models: no faces missing on export; dummies and bounds read back from the `.mwm`. Done 2026-12-04.
3. In-game test: `Docs/design/track-wheel-swap.md`, "Small grid", step 6. Passed with the damper joint fix (owner, 2026-12-04: "these look great").
