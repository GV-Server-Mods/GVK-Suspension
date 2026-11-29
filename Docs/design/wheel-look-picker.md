---
title: Wheel look picker (players choose a wheel's look on the suspension)
covers:
  - Content/Data/Scripts/WheelLook/*.cs
  - Content/Data/EntityComponents_WheelLook.sbc
---

# Wheel look picker: design

Status 2026-11-22: **proposal, nothing built.** Everything below comes from reading Tank Tracks v1.1.5 (Workshop 3208995513, `Data/Scripts/TankTracks`) and the decompiled game code. None of it has been tested in game. [HARD] = read in source, [SOFT] = inferred.

## Goal

- A "Wheel look" list in the suspension's terminal lets a player choose how the wheel on it looks: the stock tire, the GVK track wheel, or any other model the same size.
- Looks only. The wheel keeps its own collision and definition, so no choice changes speed, ride height, grip or strength. This meets the rule that no version of a wheel size may have an advantage over another.
- It works with Digi's Tank Tracks: while a wheel is part of a track, the track style decides its look; when the track is removed, the player's choice comes back.
- No new mod: the script goes into GVK_Suspension.

## What the player sees

- **Terminal:** a "Wheel look" dropdown on every GVK suspension, listing only the looks made for the wheel currently on it ("Stock" first). The tooltip says that a track overrides the choice.
- **Saved on the suspension:** the choice belongs to the suspension, not the wheel, so it stays when a wheel is swapped or destroyed. If the new wheel is a different size and has no matching look, it shows stock.
- **Who can change it:** whoever can open the suspension's terminal (owner and faction share), the same as any other terminal setting.
- **Under construction:** a wheel that is not fully built shows its stock build-stage model. The chosen look appears when the wheel is finished.

## How it works

- **The swap** is the call Tank Tracks makes [HARD, `Roller.cs:123-141`]: `RefreshModels(newModel, currentColliderPath)` on the wheel, then re-adding its render objects. Passing the wheel's current collision file keeps the physics untouched.
- **Players only.** The swap runs on each player's game; the dedicated server never swaps (Tank Tracks does the same: `IsPlayer = !IsDS`, `TankTracksMod.cs:81`).
- **Sync:** the client sends the choice to the server, and the server saves it in the suspension's mod storage and sends it to every player. A player who joins later gets it with the grid [SOFT: mod storage travels in the block's object builder; Tank Tracks relies on the same thing for saved tracks]. Mod storage needs its GUID declared in an EntityComponents SBC file, or it is not saved.
- **Staying applied:** the game rebuilds the wheel's model on painting, build stages, merging and grid changes, and fires `OnModelRefresh` each time [HARD, `MyEntity.cs:2118-2192`]. The script listens on each wheel and applies the look again. It also listens to the suspension's attach event so a new wheel gets the look.
- **Whitelist:** all of it is allowed in mods [HARD]: `IMyEntity.RefreshModels`, `MyEntity.OnModelRefresh`, `IMySlimBlock.CalculateCurrentModel`, terminal combobox controls on `IMyMotorSuspension`, and `MyAPIGateway.Multiplayer` secure messages. Tank Tracks uses each of them.

## Working with Tank Tracks

Both mods listen to the same wheel event, and each would put its own model back when the other changes it. Two mods that both insist bounce off each other forever: an endless loop, a stack overflow and a game crash with nothing in the log. That is the same failure behind the current Tank Tracks swap crash (hub #345). Four rules keep the two mods from ever fighting:

1. **The track wins.** The script asks the Tank Tracks API whether the wheel belongs to a track (`GetTrackIdFromBlockId`, which covers both the suspension and the wheel [HARD, `Roller.cs:542-546`, `Track.cs:473`]). If it does, it does nothing. On the API's track-removed callback (`RegisterTrackRemoved`) it applies the player's choice again.
2. **Only replace the stock model.** Tank Tracks swaps each wheel in the track's constructor, before it lists the wheel as part of a track [HARD, `Track.cs:316-320` runs before `SaveToBlock` at `TrackHandler.cs:112`], so rule 1 alone misses that first swap. The script acts only when the wheel shows its default model (`CalculateCurrentModel`). Any other model means another mod changed it, so the script leaves it alone. When a track is removed, Tank Tracks puts the default model back [HARD, `Roller.cs:107-118`], and rule 2 lets the script apply the choice again.
3. **A loop guard per wheel.** The script skips the event its own swap fires, keyed by the wheel's entity ID. Tank Tracks keys its guard to each of its own roller objects (`Roller.cs:60`), and two objects on one wheel are what loop today.
4. **Built wheels only** (see "Under construction" above), so the script never fights the game over build-stage models.

Tank Tracks' existing bug stays: on the player who built a track, a second, unregistered copy of the track keeps the swapped model on the wheels after the track is removed (hub #345). On that player's game, the chosen look comes back only after a relog, the same as the stock tire today. The picker neither makes that bug worse nor fixes it.

## Looks

- A table in the script lists the looks for each wheel subtype, with one model path per look (plus a mirrored path where the wheel has a mirrored variant).
- **Every look must match the stock tire's size** (diameter and width). Tank Tracks measures the wheel from the model on screen when a track is built [HARD, `Roller.cs:517-518`, then `WheelOverride` values from `TankTracks.ini`], so a look of a different size would build the track at the wrong size. A look that is too big or too small also floats or sinks visibly.
- **First looks, already made:** the GVK track wheels `TankWheel1x1`, `TankWheel2x2`, `TankWheel3x3` and `TankWheel5x5` match the vanilla regular tires (radius, attach point; see [track-wheel-swap.md](track-wheel-swap.md)). On offroad tires they sit 2 to 5 cm inside the tread, which is hard to see.
- More looks are new models in Blender, each needing LODs and a mirrored copy where the tire is mirrored. Build-stage models are not needed (rule 4).

### New wheel styles (owner, 2026-11-22)

The owner plans two new wheel styles for the picker: one inspired by the Kharak Coalition Baserunner, and one from the owner's LAV concept art (owner, 2026-11-22).
- **Inspired, not copied:** each style is modeled from scratch from reference art, with no geometry or textures taken from the game.
- **Per style, large grid:** one model per wheel size (1x1, 2x2, 3x3, 5x5, and 7x7 if it gets the picker), each with LOD1 to LOD3. Each size must match the stock tire it replaces (see the size rule above).
- **Mirrored copies:** Keen's mirrored tires use their own models (`WheelSuspension1x1mirrored.mwm` next to `WheelSuspension1x1.mwm`). A style with a non-directional tread might reuse one model for both sides [SOFT, unchecked: compare a vanilla pair in Blender first]. Otherwise each size needs a mirrored copy, doubling the count to 8 to 10 models per style.
- **Small grid** doubles it again, if it is in scope (open decision 3).
- **Baserunner main reference:** `Source/BaserunnerWheel/art/baserunner-detailed.jpg`, the owner's AI-generated, high-detail concept of the Baserunner's wheels, which look inspired by Stryker armored-car wheels (owner, 2026-11-22). It is the owner's own art and stays local (`.gitignore` keeps `Source/*/art/` out of git; owner, 2026-11-29). It replaces the game screenshot below where the two differ: a block-lug military tire instead of a smooth balloon tire, and a bolted steel rim instead of a plain dish. Ratios are read from the side view and are approximate:
  - **Tire:** a military off-road tire with a tall sidewall. The tread is big, separate chunky blocks that wrap round the shoulder, with deep gaps between them, so the lugs show in the wheel's outline. The lug tips sit at the stock tire's radius and the gaps go below it, so the look stays the stock size (collision is the stock sphere). A rotation arrow on the sidewall marks the tread as directional, so mirrored copies are needed.
  - **Tread face** (from `Source/BaserunnerWheel/reference/baserunner-tread.png`, a game screenshot looking at the tread from the front; owner, 2026-11-22): it fills in the detailed art, which shows the tread only edge-on. Proportions are fractions of the tread's width and approximate:
    - A flat crown with rounded shoulders.
    - Each shoulder has a column of straight grooves across the tread, square to the rolling direction, about 0.2 apart. They run from the shoulder about 0.28 of the way in and wrap down onto the sidewall, cutting the shoulder into rectangular blocks. These are the blocks that show in the detailed art's outline, so they are cut deep.
    - Down the middle runs a row of V shapes about 0.3 wide, at the same spacing as the shoulder grooves. Each V is two short slanted slots that meet near the center line without joining. They are shallower than the shoulder grooves.
    - A plain band of rubber separates the Vs from the shoulder blocks on each side.
    - All the Vs point the same way, so the tread is directional, matching the sidewall arrow.
  - **Rim:** a deep steel wheel about 0.55 of the tire's diameter, set slightly in from the sidewall, with an outer lip ring. Its face has an outer ring of about 14 bolts (the split-rim bolts military wheels have), then a raised ring of about 10 lug nuts round the hub, and a domed hub cap in the middle, about 0.12 of the tire's diameter. Painted in the vehicle's color, with dark metal on the hub.
  - **Sidewall lettering:** "TERRA-TRACK HD", a size code "395/85R20", small print and the arrow. As on the LAV, text needs a custom texture (open decision 4). The arrow could be modeled as a raised shape.
  - **Detail budget:** the bolts and lugs are many small parts. LOD1 drops the bolts, LOD2 the lug gaps.
- **Baserunner game screenshot:** `Source/BaserunnerWheel/reference/baserunner.png` (from the owner, 2026-11-22). Now used for overall feel only (the tall, wide tire and the deep-set rim). It is a game screenshot and the repo is public, so `.gitignore` keeps `Source/*/reference/` out of git. What the picture shows:
  - A wide flotation (sand) tire with a tall sidewall and a heavily rounded crown: the tread wraps over round shoulders instead of ending at a square edge.
  - A directional chevron tread: broad, shallow V lugs on either side of a center line, running round the shoulder onto the sidewall. Because the tread points one way, mirrored copies are needed.
  - A small, plain rim set deep inside the tire, about half the tire's diameter: a dished face with a round raised hub cap and a lip ring, painted in the vehicle's color. Dusty grey-beige rubber.
  - **Width limit:** the picture's tire is wider for its height than an SE tire. The look has to keep the stock tire's width or it clips into the suspension and nearby blocks, so the balloon feel comes from the rounded crown, the tall sidewall and the deep-set rim, not from extra width.
- **LAV reference:** `Source/LavWheel/art/lav-concept.jpg`, the owner's AI-generated concept of a four-wheeled armored car (owner, 2026-11-22). It is the owner's own art, in `art/`, which stays local (owner, 2026-11-29). Ratios are read from the side view and are approximate:
  - **Tire:** a road-going all-terrain tire with a medium sidewall and rounded shoulders. The tread is fine and swept, like a sport tire (pattern under "Tread face" below). It points one way, so mirrored copies are needed.
  - **Tread face** (from `Source/LavWheel/art/lav-tread.png`, a view of the tread with the contrast raised by the owner; owner, 2026-11-22). Proportions are fractions of the tread's width and approximate:
    - A herringbone (chevron) pattern: unbroken narrow grooves run out from the center line, and the long ones wrap over the shoulder onto the sidewall. There is no separate center row and there are no blocks.
    - The two arms of each chevron meet at the center line and sweep back at roughly 40 degrees from the rolling direction.
    - The grooves are about 0.12 apart, and the rubber ribs between them are about three times as wide as the grooves. They are shallow, so the wheel's outline stays smooth, unlike the Baserunner.
    - The grooves alternate in length (owner, 2026-11-22): a long groove, then a short one, round the tire. Both arms of a chevron are the same length. How far a short groove reaches is read off the shot during the silhouette pass and signed off with it.
    - Every chevron points the same way, so the tread is directional.
  - **Wheel cover:** a flat, full-face disc in the paint color, about two thirds of the tire's diameter, with a bevelled outer edge sitting almost flush with the sidewall. A center plate about 0.3 of the tire's diameter sits inside a thin seam ring. Two trapezoid notches, at the top and the bottom of the disc's edge, show a dark recess under it.
  - **Sidewall lettering:** "TERRA-TRACK HD", twice, in raised white letters. Text needs a texture of its own, since no vanilla atlas has it, so it is left out unless the owner wants a custom texture for it (open decision 4).
  - **Width:** about the same width for its height as an SE tire, so it fits the stock width without changing the look.
- **Workflow:** each style gets a design doc and reference sheet in `Source/<Style>/` before any modeling, with the owner's model-style rules (gvk-wiki `wiki/systems/model-style.md`: match the art, silhouette signed off before detail). That page is written for weapons; agree with the owner which parts apply to wheels.

## Limits

- **Tire type no longer shows.** If an offroad tire can look like a regular one, players can't tell an enemy's tire type by eye.
- **Only GVK suspensions** get the dropdown. Keen's own suspension blocks keep the rule that GVK does not change Keen's blocks.
- **One look per wheel at a time.** On a track, the track style's swap shows; the picker's choice waits.

## Open decisions

1. **Which looks at launch:** stock, the GVK track wheel, the Baserunner-inspired style and the LAV style are planned (owner, 2026-11-22). Still open: whether the picker ships before the new styles are done.
2. **Cross-type looks:** may a regular tire show an offroad look, and the reverse (see "Tire type no longer shows")?
3. **Small grid:** large grid only at first, or both.
4. **Sidewall lettering (LAV and Baserunner):** leave it out, or make one small custom texture for "TERRA-TRACK HD" and the Baserunner's size code (the mod ships no textures of its own for wheels yet).

## Build and test

1. Script (`Content/Data/Scripts/WheelLook/`): the terminal control, the look table, the swap with rules 1 to 4, network messages, and mod storage. Tank Tracks API files copied in per its `API/for modders.txt`.
2. `EntityComponents_WheelLook.sbc` declaring the mod storage GUID.
3. MDK2 build, then check the deployed copy.
4. In game, on a dedicated server with two players:
   - Pick a look on one player; the other sees it at once, and a player who joins later sees it too.
   - Paint the wheel, grind it to a build stage and weld it back: the look stays, and the game does not crash.
   - Build a track over picked wheels: the track's look shows. Remove the track: the picked look comes back (on the builder's game, expect stock until a relog; see the Tank Tracks bug above).
   - Speed and ride height are the same for every look.
   - Restart the server: the choice is still there.
