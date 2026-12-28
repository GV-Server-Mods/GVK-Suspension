---
title: GVK treads
checked: 2026-12-28
covers:
  - Content/Models/KharakTread*.mwm
  - Content/Models/KharakDoubleTread*.mwm
  - Content/Models/TankWheel*Double*.mwm
  - Content/Models/RubberTrack*.mwm
  - Content/Data/TankTracks.ini
  - Content/Data/Icons.sbc
---

# GVK treads

GVK's own track designs for Digi's Tank Tracks (Framework 3208995513, Builder 3209005014), on large grid and, at 0.2 scale, small grid. They replace the Morue pack (3225398014), so nothing reads as a copy of Morue's. Every value lives in `Content/Data/TankTracks.ini`; this page says what the values mean and how to work them out. All are modeled from scratch. Icons: [icons.md](icons.md).

![The four GVK designs on Lifted Short 3x3: the front bend and the whole side](gvk-treads/tracks-3x3.jpg)

| Design | Ids (`_Large`, `_Small`) | Link models | Source |
|---|---|---|---|
| Kharak Tread | `KharakTread` | `KharakTread` | `Source/KharakTread/` |
| Kharak Double Tread | `KharakDoubleTread` | `KharakDoubleTread` | the link in `KharakTread.blend`, the wheels in `Source/TrackWheels/TrackWheelStudy.blend` |
| Kharak Tread Mk II | `KharakTreadMk2` | `KharakTreadMk2`, `KharakTreadMk2_5x5` | `Source/KharakTreadMk2/` |
| Rubber Track | `GVK_RubberTrack` | `RubberTrack`, `RubberTrack5x5` | `Source/RubberTread/` |

Small grid: [track-wheel-swap.md](track-wheel-swap.md#small-grid).

## How Tank Tracks draws a design

Read in Tank Tracks v1.1.5 and v1.1.6.

- **Design and style.** A `[Design:<Id>]` is what the player picks; a saved track remembers it. A `[Track:<Id>]` style sets the link model, scale, offset and wheel swap; `Inherit` copies a style and `Merge` changes another mod's. `[Blocks]` maps wheel and suspension blocks to styles, and mappings from all mods add up.
- **Visual only.** Grip, speed, collision and suspension stay the wheels' own.
- **One style per track.** The track is drawn with the style of its biggest wheel (largest Width + Radius, from `WheelOverride`, else the model on screen), so a track has one width and one Y. Each wheel swaps by its own block's style, so a mixed track can swap some wheels and not others.
- **Link model.** The empties `track_pivot*` are the hinges. Only their Z (Blender Y) counts: pitch = pivot gap x `SegmentScale` Z. Keep them at height 0 (over 1 mm off logs a notice per style). `track_collider` is the ground-contact box, and its scale is read as half its size. Names match by prefix. Axes: X across the track, Y outward from the wheel, Z along it.
- **Scale and offset.** `SegmentScale` goes into each link's world matrix. `SegmentOffset` (X outward, Y radial) is in meters and is not scaled.
- **Link spacing.** Links are laid on each wheel's reported radius, with the hull points at sqrt(R² + (pitch/2)²). Y moves links in or out without changing the angle between them, so a large negative Y bunches them on curves.
- **Ground.** `GroundCollide` lifts long straight runs onto terrain, lower half only. Its rays reach only to the link's inner face.
- **LODs** come from the `.mwm`. Distance is measured to the link's origin, divided by its Z scale and multiplied by the Model Quality setting.
- **Wheel swap.** `ReplaceWheelModel` draws another model while the wheel is under a track and keeps the wheel's collision. On a static wheel the block itself swaps. Tank Tracks measures the wheel before the swap and draws the swap model where the wheel attaches. A wheel spins at track speed / reported radius.
- **Saved tracks.** A track whose design id no longer exists does not load (the save keeps it). Never rename or remove a design id.
- **Traps.** Two styles of one design on a block break the builder. A later mod's `WheelOverride` replaces the whole entry, so GVK restates Digi's values and GVK_Suspension must load after his vanilla track pack (3209008231).

## Wheels, radii and drops

All designs run on the GVK track wheels ([track-wheel-swap.md](track-wheel-swap.md)), drawn smaller than their collision sphere so the tread's outer face ends where the sphere touches the ground.

| Size | Drawn radius | Collision sphere | Reported radius | Offroad tire reports | Small grid reports |
|---|---|---|---|---|---|
| 1x1 | 0.833 | 1.1 | 0.897 | 0.897 | 0.179 |
| 2x2 | 2.033 | 2.278 | 2.121 | 2.143 | 0.424 |
| 3x3 | 3.165 | 3.4 | 3.255 | 3.288 | 0.651 |
| 5x5 | 5.288 | 5.8 | 5.478 | 5.520 | 1.096 |

- Drawn radius is half the wheel model's width. The spheres are the vanilla tire values, which keep vanilla top speed. The reported radius (`WheelOverride` `Radius`) affects no physics.
- **One radius per size**, so a one-size track is exact with GVK track wheels or swapped tires (owner: "I really want these to play nicely with vanilla blocks").
- `Radius` is set per wheel block, for every design on it. Keen's tires get it too, because new tracks are built on Keen's tires and swapped. Keen's Wheel 1x1 reports the Track Wheel 1x1's radius and width 1.0 ([Wheel 1x1 rollers](track-wheel-swap.md#wheel-1x1-rollers)).
- Keen's tires have a fixed track `Width` (their own), so a wider [picked wheel look](wheel-look-picker.md) can't change which wheel is a track's biggest.
- **Y** = sphere − link thickness − sqrt(R² + (pitch/2)²). The 1x1 to 3x3 share one Y, so mixed 1x1 to 3x3 tracks are exact. Offroad tires report a larger radius on 2x2, 3x3 and 5x5, so `_Swap_Offroad` styles lower Y by the difference (0.022, 0.033, 0.042); the 1x1 keeps the same Y.
- **X** puts the guide horn on the [groove line](track-wheel-swap.md#center-groove-line): .554 / 1.326 / .757 / .529 for 1x1 / 2x2 / 3x3 / 5x5, and 0 on `_Static`.
- `RealTrackWheel1x1` reports Width 4.55, so it stays the biggest wheel next to a vanilla 2x2 (Width + Radius 5.447 against 5.191, offroad 5.341). A track can't fit inside a smaller wheel.
- GVK wheels turn 3 to 7% slower than the tread moves.

Style suffixes: `_Track` (GVK track suspensions), `_Swap` and `_Swap_Offroad` (Keen's tires, swapped to `TankWheel<size>` and its BS2), `_Static` (Track Wheel blocks, whose `OutOffset` 0.14 puts the groove on the line; `AllowOnRotors`), `_1x1_Static_Wheel1x1` (Keen's Wheel 1x1), `_Flip` ([right-hand side](#which-way-the-tongue-points)).

### Link bunching on curves

Every wheel reports the radius the links are drawn at, and Y sits near 0, so links neither bunch nor gap (owner: "Shrink all radii"). The price falls on Digi's own tracks, which share the wheels: the ini moves his `VanillaOTT_*` styles (`Merge`) and the `LiftedOTT_*` styles out to match, so they gap a little on curves and unswapped tires spin faster than drawn. Rejected: a per-design spacing radius (needs Digi), and shrinking only the GVK-only wheels (a mixed track would have two radii under one Y).

## Kharak Tread

Wide flat plates with a raised rubber pattern on dark worn metal, after the original Deserts of Kharak tracks. One link for every size, modeled at 3x3 size.

| Part | Spec |
|---|---|
| Plate | 2.80 m wide, 0.75 m long, 0.78 m pitch; pivots at +0.456 and −0.324 m |
| Pads and rib | 0.075 m thick, tops at 0.215 m. Per half: a top strip, a side strip, a recessed triangle, upper and lower diagonal pads and a small bottom pad. The center rib has two slots |
| Gaps | 0.048 m everywhere, the plate edge's 12 mm bevel included |
| Hinges | 0.093 m knuckles merged into the plate, flush with its underside |
| Guide horn | 0.40 m wide, 0.32 m long, 0.44 m deep, tapered; runs in the wheel's 0.57 m groove |

- **Materials:** plate, knuckles, horn and rod `PaintedMetal_VeryDark`; pads in Keen's tire rubber. No edge wear or decals. It never takes the grid's paint.
- **LODs** at 10 / 20 / 40 m: LOD1 keeps the plate bevels but drops the pad chamfers, LOD2 drops the bevels, LOD3 drops rib slots, rod and rod slot. Construction model (LODs at 15 / 40 m): the metal without pads or rib, so only the rubber grows.
- **SegmentScale** 1.104, 1, 1 (3.09 m, about 4 cm past each wheel face). 5x5: 2.318, 2.13, 2.13 (6.49 m wide, 1.66 m pitch, 0.458 m thick).

### Kharak Tread detail pass

`Source/KharakTread/scripts/kt1_finish.py`, run in `KharakTread.blend`. Both Kharak treads have it.

- **Rubber** as the Mk II's: `RubberWheels` tops, `RubberWheelsScratched` chamfers, `RubberDry` walls; one flat 2 cm chamfer on top edges and outside upright corners (main model only); undersides deleted; Keen's shading; box UVs at 0.245 per meter, streaks along the track.
- **Hinge rod:** 9 cm, on the back pivot through the knuckles, ends inside the outer ones.
- **Underside slot** along each link's front edge, as deep as the rod's center, so the rod of the link ahead shows from below and on the return run. The cutters are in the collection "Rod slot cutters (not exported)".

## Kharak Double Tread

Twin tracks like the bigger Deserts of Kharak cruisers: two road wheels side by side under one tread with two bands, narrow enough to fit between blocks. It is a swap, so a wheel looks double only under this design and keeps its tire's collision, grip and radius.

| Part | Spec |
|---|---|
| `TankWheelDouble1x1`, `2x2`, `3x3` | 4.78 m: two 2.24 m bands (the single wheel at 0.80 width) and a 0.30 m plain steel channel |
| `TankWheelDouble5x5` | 9.78 m: two 4.64 m bands and a 0.50 m channel |
| `TankWheelBlockDouble1x1`, `3x3` | The double on the Track Wheel block's post and flange, inside the 1x1x2 or 3x3x2 block |
| Link | Two Kharak bands at 0.864 width, 1.27 m either side of center, 4.96 m in all; the Kharak pitch, pivots and finish |
| In game | SegmentScale 0.979, 1, 1 (4.86 m, inside the rim faces); 5x5 1.987, 2.13, 2.13 (9.86 m) |

- Placement: the 5 m doubles span 2.5 to 7.5 m from the mounting face and the 10 m double 5 to 15 m, so wheels fill whole cells (Keen's 5x5 is about 0.1 m off). The meshes sit 0.137 m nearer the hull than the single groove line: X is .417 / 1.188 / .613 / .401, and −.14 / −.132 on the Track Wheel blocks. Y matches the Kharak Tread.
- Styles are swaps only: `_Swap`, `_Swap_Offroad`, `_1x1_Static`, `_3x3_Static`. The Short Track and Lifted Short Track suspensions use `_Swap`.
- Each link LOD is two single links one level down, so it costs about two single links at the next LOD. Link LODs as the Kharak Tread; wheels at 25 / 50 / 100 m, BS1 (bare wheel) for construction, no collision.

## Rubber Track (T6)

A pure rubber track with lugs in the style of Keen's tire tread, overhanging the wheels well past their tread, for the single track wheels only.

| Part | `RubberTrack` (1x1 to 3x3) | `RubberTrack5x5` |
|---|---|---|
| Width | 4.00 m, 0.6 m past the tread each side | 8.52 m, 1.28 m past |
| Thickness | 0.30 m modeled; SegmentScale Y 0.50 / 0.65 / 0.80 gives 0.15 / 0.195 / 0.24 m | 0.42 m |
| Pitch | 0.90 m; noses overlap 0.23 m | 1.25 m; noses overlap 0.31 m |
| Underside | Flat across the wheel's tread, a 0.25 m lip over each rim | The same |
| Guide horn | 0.40 x 0.32 m, 0.355 m below the inner face | In the 5x5 groove |
| Pockets | Two in the back edge, 15.5 cm deep, and four corner notches | Four staggered pockets and four notches |
| Bevel | 3 cm | 4 cm |

- **Shape:** a flat crown, double-chamfered shoulders and a recessed underside. Each end is a full-width triangular nose that tucks inside the next link, so curves show no gap; its underside rises 2° so two noses cross instead of sharing a plane. The middle of each side bulges 0.115 m, and the sides angle in about 3° through the nose.
- **Bevel:** one round 3-segment bevel on every top and outer edge sharper than 30°, each edge limited by its own neighbors (`bevel_limits()`), because Blender's clamp shrinks the whole bevel to the tightest spot. Underside and inner lips stay sharp. Smooth to 60°, weighted normals.
- **Look:** Keen's tire split (`rubber_split()`): `RubberWheels` tops and underside, `RubberWheelsScratched` bevels, `RubberDry` faces steeper than about 53°; streaks along the track. 0.5 UV per meter along and up. Keen's rubber textures don't tile, so across the track the small link is one repeat (0.245 per meter) and each half of the 5x5 is one (0.2325), with one seam down the center.
- **Checks on every level:** no coplanar faces between neighbors, straight or bent; no zero-area or bad-UV faces.

| Level | What it drops | `RubberTrack` | `RubberTrack5x5` |
|---|---|---|---|
| LOD1 | bevels | 10 m | 20 m |
| LOD2 | corner notches | 30 m | 60 m |
| LOD3 | pockets, side steps | 60 m | 120 m |
| Construction (LOD1, LOD2) | notches; top 8 cm lower (0.11 m on 5x5) | 10 / 30 m | 20 / 60 m |

**Placement.** A link thinner than the space between drawn wheel and sphere sits halfway: inner face r0 = (sphere − thickness + drawn radius) / 2, else r0 = sphere − thickness; Y = r0 − sqrt(R² + (pitch/2)²). Y per size 1x1 to 5x5: −0.113 / −0.109 / −0.125 / −0.179, offroad −0.113 / −0.131 / −0.159 / −0.221.

Build: `Source/RubberTread/scripts/rt_build.py` and `rt5_build.py` rebuild every level of the two `.blend` files (arguments in each script's header).

Rejected: a band joining the lugs (buries the side detail), the 3x3 link scaled up for the 5x5 (cartoonish, rover looks small), mirrored UVs across the link, seamless copies of Keen's rubber maps shipped in the mod, `RubberScratched` on the whole link.

## Kharak Tread Mk II

The second new style, from the owner's mockups: two equal rubber chevrons on a metal plate, joined by a visible hinge rod. Single track wheels only. Sizes are the small link's (modeled at 3x3 size):

| Part | Spec |
|---|---|
| Plate | 2.80 x 0.68 m, pitch 0.736 m; 0.14 m plate and 0.10 m pads |
| Plate ends | Part of the plate, each a truncated prism over its last 9 cm (front and back taper 5 cm, top and bottom 2 cm) |
| Pads | Two chevrons 19 cm wide, one 5 cm gap between them and to the back edge, ends and notch |
| Tongue | Metal only, 1.03 m across the front, 45° sides, reaching 0.59 m from center, in a notch with a 4 cm gap. The plate stops straight across its front edge, so only rubber overhangs it |
| Shoulders | The front pad rises 5 cm up the tongue's sides, 24 cm long |
| Seam and knuckle | The tongue is cut straight across 0.85 cm ahead of the hinge. The front slice belongs to the next link and carries a knuckle (10.5 cm arc turning 80°, then straight down): hidden when straight, it fills the split on a wheel |
| Rod | 9 cm, 0.51 m from center, showing beside the tongue and through a 0.56 m notch in the slice. No floor in the gap, so the rod visibly holds the links |
| Horn | The Kharak Tread's |

- On tight bends the shoulders lift over the slice (1.4 cm on 3x3, 2.1 on 2x2, 4.9 on 1x1). The owner accepted this for a straight seam.
- **It takes paint:** plate, slice and horn are `PaintedMetal_Colorable` with a 1 cm chamfer. End caps are unpainted `PaintedMetal_VeryDark` with `PaintedMetalScratched_VeryDark` chamfers, edged by a 16 mm seam decal (`Atlas4_Colorable` piece 3, which takes some paint). Rod `PaintedMetal_VeryDark`.
- **Rubber:** Keen's tire split, one flat 3 cm chamfer on top edges and outside upright corners, none underneath; 0.245 UV per meter on every face, shaded by Keen's rule. No chamfer on the knuckle where it meets the plate behind.
- Styles are the Kharak Tread's with this model and Y 2 cm lower (the hinge sits 0.113 m up, not 0.093).

### Mk II round 3: the 5x5 link

Its own full-size model: every outline x 2.129 (5.96 m wide, 1.567 m pitch), thickness x 2 (0.28 + 0.20 m), hinge 0.214 m up, rod 19 cm, chamfers 2 and 6 cm. The seam line stays 16 mm and textures keep real size; the rubber wraps once, down the center. The front pad's shoulders reach twice as far over the slice (21 cm).

- **SegmentScale** 1.119, 1, 1 (6.67 m, 13 cm past each rim, about the small link's overhang). Y −0.214, offroad −0.256.
- **Scale decals**, 5x5 only, 18 per link: 8 cross-head bolts (`Atlas3_Chrome` piece 17 cut inside its silver ring, 9.1 cm), 4 per pad; 8 slots (piece 20, 6 x 27 cm) on the end caps' top and bottom; 2 plates (`Atlas3_Colorable` piece 34, 44 x 24 cm) on the outer corners. `kt2_r3_decals.py` builds them narrower by the style's SegmentScale X, read from `TankTracks.ini`, so they come out round; rebuild after changing that scale.

### Mk II finish

| Level | What it keeps | Small link | 5x5 link |
|---|---|---|---|
| LOD1 | no chamfers; seam and decals stay | 10 m | 20 m |
| LOD2 | no seam or decals | 30 m | 60 m |
| LOD3 | no rod or rod notch; horn stays | 60 m | 120 m |
| Construction (LOD1, LOD2) | metal only, so the rubber is what the build adds | 10 / 30 m | 20 / 60 m |

Each level is the same build with fewer features (`LEVEL` in `kt2_r3_geom.py`, `LINK` picks small or 5x5), with no decimation. Scripts in `Source/KharakTreadMk2/scripts/`: `kt2_r3.py`, `kt2_r3_detail.py`, then on main and LOD1 `kt2_r3_seam.py` and `kt2_r3_decals.py`, then `kt2_r3_export.py`.

Every style sets `SegmentConstruction`; Tank Tracks reads that it shows on a whole track while any of its wheels or suspensions is unfinished. Dummies are read from `SegmentModel` only, so the construction empties' `.c` suffix is harmless.

## Which way the tongue points

Tank Tracks lays links round a track's outline in one direction and never mirrors them, so on a symmetric rover the tongues would point opposite ways on the two sides. A style's `SegmentFlip = true` turns the link end for end. Every design has a `_Flip` copy of each style, named on the right-hand suspension blocks (plain and `_Right` names; `mirrored` and `_Left` are left-hand), so the player still picks one design. Digi's over-the-tire styles on GVK's Lifted blocks are flipped too; on Keen's own suspensions his pack assigns them and mappings add up, so this mod can't swap them.

## [Blocks]

"The designs" means all four GVK designs. Keen's suspension SBC stays untouched.

| Blocks | Styles |
|---|---|
| Short Track, Lifted Short Track | `LiftedOTT_Large_<size>_Offroad_TrackWheel`; the designs' `_Track` (Double: `_Swap`) |
| Lifted Short | `LiftedOTT_Large_<size>_Offroad`; `_Swap` |
| Offroad Lifted Short, Offroad Lifted | `LiftedOTT_Large_<size>_Offroad`; `_Swap_Offroad` |
| Lifted (Zantulo) | `LiftedOTT_Large_<size>`; `_Swap` |
| Keen's large suspensions, plain and short | `_Swap` (Digi's vanilla track comes from his pack) |
| Keen's large offroad suspensions | `_Swap_Offroad` |
| Track Wheel and Short Track Wheel 1x1, 3x3 | `VanillaOTT_Large_<size>_Static_TrackWheel`; `_Static` |
| Keen's Wheel 1x1 | `_1x1_Static_Wheel1x1` |
| Small GVK suspensions | `LiftedOTT_Small_<size>` (offroad and Lifted Short: `_Offroad`); `_Small_<size>_Swap` |
| Keen's small suspensions and Wheel 1x1 | `_Small_<size>_Swap` / `_Small_1x1_Static_Wheel1x1` |

### Picker order

The builder lists a block's designs in the order its `[Blocks]` line names them, after Digi's: every line names Kharak Tread, Kharak Double Tread, Kharak Tread Mk II, Rubber Track. The picker shows only icons, so each icon carries its design's name.

## Limits

- A bump lower than the tread's thickness (0.215 m; 0.458 m on 5x5) pokes through a straight run of 3 or more links.
- With no track, track wheels and swapped tires hover 0.27 / 0.25 / 0.24 / 0.51 m (1x1 to 5x5).
- A tire on the other kind of suspension gets the wrong style: a Keen tire on a Short Track suspension without a swap is cut into by the tread, and a GVK track wheel under Digi's track on a Keen suspension floats.
- The collision sphere reaches past the drawn wheel, so a wheel can bump a wall it seems to clear.
- Under a 5x5's thicker tread a smaller wheel's tread sits 0.22 m (3x3) to 0.38 m (1x1) below the ground line.

## Rules for new links and wheels

- Trace the owner's markup over concept art: it sets the layout, not the proportions.
- Judge a link at the wheel size it is seen on.
- Measure a gap at its opening, bevels included.
- No part under about 0.08 m wide, no chamfer slivers, no bevels under raised parts, and each hinge knuckle merged into the plate as one profile.
- Don't scale up a link for the biggest wheel: a full-size model with finer detail at the same texture density makes the wheel look big.
- Neighbor links never share a face; check every level straight and bent round a wheel.
- Put a drop in the reported radius, not in Y. Thin a link per size with `SegmentScale` Y.
- Set the `track_collider` empty at half size.
- Keep dummies on wheel exports ([track-wheel-swap.md](track-wheel-swap.md#the-track-wheel-models)).
