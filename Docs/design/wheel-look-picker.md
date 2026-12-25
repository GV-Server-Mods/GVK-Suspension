---
title: Wheel look picker (players choose a wheel's look on the suspension)
covers:
  - ModScripts/WheelLook/*.cs
  - Content/Data/EntityComponents_WheelLook.sbc
  - Source/WheelLooks/scripts/*.py
  - Content/Models/WheelBaserunner*.mwm
  - Content/Models/WheelLAV*.mwm
  - Content/Models/WheelMecanum*.mwm
---

# Wheel look picker: design

Status 2026-12-25: **the list works for the large 3x3 wheels, with all three looks; the 1x1, 2x2, 5x5 and small-grid models are not started** (hub [#922](https://github.com/GV-Server-Mods/GVK-Settings/issues/922)). Checked against Tank Tracks v1.1.6 (Workshop 3208995513, `Data/Scripts/TankTracks`) and the decompiled game code, 1.211.019. [HARD] = read in source, [SOFT] = inferred.

## Goal

- A "Wheel look" list in the suspension's terminal lets a player choose how the wheel on it looks: the stock tire, the Baserunner wheel, the LAV wheel or the Mecanum wheel.
- Looks only. The wheel keeps its own collision and definition, so no choice changes speed, ride height, grip or strength. This meets the rule that no version of a wheel size may have an advantage over another.
- It works with Digi's Tank Tracks: while a wheel is part of a track, the track style decides its look; when the track is removed, the player's choice comes back.
- No new mod: the script goes into GVK_Suspension.

## What the player sees

- **Terminal:** a "Wheel look" dropdown, last in the suspension's settings: "Stock" first, then "Baserunner", "LAV" and "Mecanum". It shows only on suspensions whose wheel has looks: today every large 3x3 one, regular and offroad, Keen's included; the goal is every 1x1 to 5x5 on both grid sizes. The game doesn't tell a mod which block a list is drawn for (`IMyTerminalControlCombobox.ComboBoxContent`) [HARD], so a size gets the list once all three styles exist in it. Several suspensions can be set at once. The tooltip says that a track hides the choice.
- **Stock** is the wheel the suspension block builds. The offroad tire (Wasteland DLC) is never a choice on another block (owner, 2026-12-25: "I dont want to allow players that dont own the wasteland DLC to be able to pick those wheels on vanilla-style suspension blocks").
- **On a track:** the track's wheels show whatever is picked. A track that keeps the tires (Digi's over-the-tire design) shows the stock tires. A choice made while the track is on is saved, and shows when the track comes off (owner, 2026-12-25: "if you add a suspension track then that needs to override anything set in this selector").
- **Saved on the suspension:** the choice belongs to the suspension, not the wheel, so it stays when a wheel is swapped or destroyed.
- **Who can change it:** whoever can open the suspension's terminal (owner and faction share), the same as any other terminal setting.
- **Under construction:** a wheel that is not fully built shows its stock build-stage model. The chosen look appears when the wheel is finished.

## How it works

- **The swap** is the call Tank Tracks makes [HARD, `Roller.cs:126-145`]: `RefreshModels(newModel, currentColliderPath)` on the wheel, then re-adding its render objects. Passing the wheel's current collision file keeps the physics untouched.
- **Players only.** The swap runs on each player's game; the dedicated server never swaps (Tank Tracks does the same: `IsPlayer = !IsDS`, `TankTracksMod.cs:81`).
- **Sync:** the client sends the choice to the server, and the server checks that the player may use the suspension, saves the choice in its mod storage and sends it to every player. A refused player gets the old choice back. A player who joins later gets it with the grid, because mod storage travels in the block's object builder. Mod storage needs its GUID declared in an EntityComponents SBC file, or it is not saved.
- **Staying applied:** the game rebuilds the wheel's model on painting, build stages, merging and grid changes, and fires `OnModelRefresh` each time [HARD, `MyEntity.cs:2118-2192`]. The script listens on each wheel and applies the look again. It also listens to the suspension's attach event so a new wheel gets the look.
- **No updates:** the script runs on events only, so an idle suspension costs nothing.
- **When the list is added:** not before the first suspension exists. If a mod adds a control to a block type earlier, the game takes that type's controls as made and leaves out all of its own [HARD, `MyTerminalControlFactory.AreControlsCreated`; seen in setk].
- **Whitelist:** all of it is allowed in mods [HARD]: `IMyEntity.RefreshModels`, `MyEntity.OnModelRefresh`, `IMySlimBlock.CalculateCurrentModel`, terminal combobox controls on `IMyMotorSuspension`, and `MyAPIGateway.Multiplayer` secure messages. Tank Tracks uses each of them.

## Working with Tank Tracks

Both mods listen to the same wheel event, and each would put its own model back when the other changes it. Two mods that both insist can bounce off each other until the stack overflows, which crashes the game with nothing in the log (the failure behind hub #345). Five rules keep the two mods from fighting:

1. **The track wins.** The script asks the Tank Tracks API whether the wheel belongs to a track (`GetTrackIdFromBlockId`, which covers both the suspension and the wheel [HARD, `Roller.cs:543-547`, `Track.cs:460-473`]). If it does, the script never shows a pick. On the API's track-removed callback (`RegisterTrackRemoved`), which Tank Tracks sends after it has let go of the wheels [HARD, `TrackHandler.cs:203-212`], it applies the player's choice again.
2. **Only replace the stock model.** Tank Tracks swaps each wheel in the track's constructor, before it lists the wheel as part of a track [HARD, `Track.cs:316-320` runs before `SaveToBlock` at `TrackHandler.cs:112`], so rule 1 alone misses that first swap. The script acts only when the wheel shows its default model (`CalculateCurrentModel`) or a look this script put there. Any other model means another mod changed it, so the script leaves it alone. When a track is removed, Tank Tracks puts the default model back [HARD, `Roller.cs:107-118`], and rule 2 lets the script apply the choice again.
3. **A loop guard per wheel.** The script skips the event its own swap fires. Tank Tracks v1.1.6 guards its own swaps the same way (`Roller.cs:63`).
4. **Built wheels only** (see "Under construction" above), so the script never fights the game over build-stage models.
5. **Stock under a track that keeps the tires.** On the track-created callback the script puts the stock tire back if a look still shows, so a pick never shows on a track.

A destroyed track (rather than a removed one) leaves Tank Tracks' wheels showing [HARD, `Roller.cs:113`]. The removed callback fires for it too [HARD, `TrackHandler.cs:541-544`], so there the script puts back the player's choice, or the stock model. This is the one exception to rule 2. Digi's client API class keeps both track callbacks private, so `TankTracksLink.cs` reads the three calls the script needs from the framework's message itself.

**Track size:** Tank Tracks picks a track's main wheel by width plus radius and reads the width from the model on screen [HARD, `Roller.cs:519-522`, `Track.cs:166-190`]. `TankTracks.ini` already fixes every tire's `Radius`; the 3x3 tires also have a fixed `Width`, their stock 4.605 m (offroad 4.799 m), so a look can't give players and the server different main wheels. On screen the looks measure 4.69 to 5.10 m. The 2x2 and 5x5 tires need the same line when their looks are made.

## Looks

- `WheelLookTable.cs` lists the looks and the wheel subtypes that have them. A look's model is `Models\Wheel<look><size>.mwm`, so a new size needs its models, one line per wheel in that table, and a `Width` in `TankTracks.ini`.
- A look is saved by its place in the list, so new looks go at the end and none is ever removed or moved.
- **Every look must match the stock tire's diameter.** A look that is too big or too small floats or sinks visibly. The width is free, since the wheel keeps its own collision: the Baserunner and the LAV are 12% wider than Keen's tire, 3.56 m on the 3x3 (owner, 2026-12-25: "I kinda want these wheels to be a bit wider, i know it is just visual"). All the extra goes outward, so the inner side stays clear of the suspension.
- **Not a look: the GVK track wheels.** They are drawn smaller than the tires to fit under the treads and hover 0.24 to 0.51 m with no track ([gvk-treads.md](gvk-treads.md)); the owner left them out (2026-12-25).
- Every look is a new model in Blender, with LODs and a mirrored copy where its tread has a direction. Build-stage models are not needed (rule 4).

### New wheel styles

Three styles, all from art the owner supplied: **Baserunner** and **LAV** (owner, 2026-11-22), and **Mecanum**, a roller wheel (owner, 2026-12-25: "I have one more wheel"). No others are planned. All three have a direction, so all need mirrored models.

- **Concept render** of the first two beside the owner's art (not game models): `C:\Users\blayl\source\reference\GVK_Suspension\wheel-looks\wheel-concepts-round13.png` (lettering masks drawn by `letters.py`), drawn by `render_concepts.py` beside it, whose `carve()` functions hold both tread layouts. The owner's tread markups (2026-12-25) are in the same folder as `owner-markup-*.png`, and they win over the other references where they differ. It uses the stock large 3x3 proportions, tread width 0.41 of the diameter (the models are 12% wider since). The other sizes differ (1x1 0.84, 2x2 0.41, 5x5 0.52), so a style is refitted per size, not only scaled.
- **Models:** `Source/WheelLooks/scripts/build.py` builds every style as SEUT scenes (LODs and mirrored copies included; `tire.py` draws the treads, `mecanum.py` the roller wheel, `parts.py` holds the shared mesh helpers), and se-dev-blender's `export_scenes.py` exports them. Built so far: large 3x3, `WheelBaserunner3x3`, `WheelLAV3x3` and `WheelMecanum3x3`, each with a `mirrored` copy (Keen's plain model is the right-hand wheel, and so is ours). The script is the source; the .blend files are rebuilt from it.

  ![Keen's 3x3, the Baserunner, the LAV and the Mecanum in the same light, from outside and from the suspension side](wheel-look-picker/wheels-3x3.jpg)

  - **Keen's style, measured on its 3x3 tire:** rubber textures at 0.40 tiles per metre, `RubberWheels` on the lugs and sidewall, `RubberDry` on the groove walls, and `RubberWheelsScratched` on a 45-degree bevel along every lug edge. Keen's bevel is mostly 39 to 53 mm wide and ours about 40. **Every edge has a bevel** (owner, 2026-12-25: "every edge needs a chamfer on these tires, even if its small"): one 19 to 27 mm wide where the lug meets the groove floor, one of about 50 mm on every upright corner, lug or groove, and 10 to 20 mm ones on all edges of the wear bars. The bevel along the lug tops stays until 45 m, since a player in third person mostly sees the 10 to 45 m model. Past 10 m the one at the groove floor goes, and on the Baserunner the upright corners' too: that is most of what made the 10 to 45 m models a quarter lighter without an extra model (owner, 2026-12-25: "I don't want to add more models, I'd rather simplify ours a little"). The LAV keeps its upright corners, which looked too sharp without a bevel.
  - **Grooves are flat facets that meet on straight creases** (`loft` in `tire.py`): each groove is one outline moved inward step by step, so every wall and bevel shares its corner lines with its neighbours. Heights worked out point by point instead left "funky cuts" at the corners (owner, 2026-12-25).
  - **Texture repeats:** Keen's rubber textures show a line where they repeat. Keen's own 3x3 has that line down the middle of the tread, and so did the first looks (owner, 2026-12-25: "a large seam line down the center"). Here the repeat falls near the shoulder, each free-standing LAV lug has its own piece of texture, and on walls, bevels and bars the texture runs along the edge.
  - **Faces the right way out:** the game hides the back of a face, so an inside-out one is a hole. The add-on's and the skill's checks don't catch it on small separate parts: the first models had the side walls of every raised letter and the Mecanum's strap blocks inside out. After a change, look at the export from outside and count the triangles whose back shows first.
  - **Only vanilla materials, none of them DLC.** The sidewall marks are white plastic with black rubber sides, so the mod ships no wheel texture. The rim takes the block's paint; the bolts, mount and marks don't.
  - **Triangles:** Baserunner 26,300 / 14,100 / 4,200 / 1,300, LAV 28,900 / 17,400 / 3,600 / 800, Mecanum 26,100 / 9,900 / 2,300 / 1,100, switching at 10, 45 and 110 m. Keen's 3x3 has 14,800 / 7,100 / 1,000 / 500, switching at 5, 60 and 120 m, and its offroad 3x3 44,700 / 21,600 / 12,100 / 4,300, at 8, 25 and 45 m. Past 10 m the marks go flat. They last until 110 m because white still reads at range (owner, 2026-12-25), and the Baserunner's thick stripes never go. Raised outline letters, tried first, took 3,200 up close.
  - **Suspension side:** a barrel 0.26 of the radius deep, about as deep as Keen's, with a bolted drum standing in it to half that depth. An open barrel twice as deep "looks silly", and a drum near the rim's face was "too shallow" (owner, 2026-12-25). The axle keeps Keen's length and attach point, so the wheel sits where the stock one does.
- **Tall sidewalls on both tires** (owner, 2026-12-25: "I want more MEAT on those tires too", "larger ratio sidewall"). The Baserunner's rim is 0.54 of the tire's diameter, against 0.55 in the art; at 0.51 the owner wanted it "just a little bigger" (2026-12-25). The LAV's cover is 0.59, against about two thirds in the art; 0.53 was "a little too much sidewall" (owner, 2026-12-25). The tire stays at the stock radius.
- **Stretched tires on both** (owner, 2026-12-25: "more tire stretch meaning I should be able to see the sidewall better edge on"). The tread is narrower than the rim, and the sidewall slopes out, close to straight, from the shoulder to its widest point just outside the rim. From shoulder to widest point the sidewall leans out by 0.05 of the radius on the Baserunner, half of what it first had (owner, 2026-12-25: "widen the track a little more, don't widen the overall width", "maybe 50% less 'stretch'"), and by 0.08 on the LAV. That makes the tread 89% of the tire's width on the Baserunner and 83% on the LAV.
- **Lugs stand on the tire, they are not cut into it** (owner, 2026-12-25: "the lugs should be added on top of the tire"). The tire is a plain body, and the valleys are that body, in the same rubber as the sidewall. The lugs' outer faces follow the sidewall's slope and run flush into it, with no groove round the tire between them. Lug height is 0.031 of the radius on the Baserunner (0.038 until the owner asked for "just a little bit shallower", 2026-12-25), close to even from the crown over the shoulder, and 0.025 on the LAV (0.032 was "a little too deep", owner, 2026-12-25). At 0.055, and deeper at the shoulder, the Baserunner's grooves looked cut in (owner, 2026-12-25).
- **Inspired, not copied:** each style is modeled from scratch from reference art, with no geometry or textures taken from the game.
- **Per style, large grid:** one model per wheel size (1x1, 2x2, 3x3, 5x5), each with LOD1 to LOD3. Each size must match the diameter of the stock tire it replaces (see the size rule above).
- **Mirrored copies:** Keen's mirrored tires use their own models (`WheelSuspension1x1mirrored.mwm` next to `WheelSuspension1x1.mwm`). Each size of each style needs one too, so a style is 8 large-grid models.
- **Small grid** gets 0.2 copies made by script, the way `Source/TrackWheels/scripts/make_small_wheels.py` makes the small track wheels, each moved to its small tire's attach point.
- **Baserunner main reference:** `Source/BaserunnerWheel/art/baserunner-detailed.jpg`, the owner's AI-generated, high-detail concept of the Baserunner's wheels, which look inspired by Stryker armored-car wheels (owner, 2026-11-22). It is the owner's own art and stays local (`.gitignore` keeps `Source/*/art/` out of git; owner, 2026-11-29). It replaces the game screenshot below where the two differ: a block-lug military tire instead of a smooth balloon tire, and a bolted steel rim instead of a plain dish. Ratios are read from the side view and are approximate:
  - **Tire:** a military off-road tire with a tall sidewall. The tread is big, separate chunky blocks that wrap round the shoulder, with deep gaps between them, so the lugs show in the wheel's outline. The lug tips sit at the stock tire's radius and the gaps go below it, so the look stays the stock size (collision is the stock sphere). The tread points one way, so mirrored copies are needed.
  - **Tread face** (from `Source/BaserunnerWheel/reference/baserunner-tread.png`, a game screenshot looking at the tread from the front; owner, 2026-11-22): it fills in the detailed art, which shows the tread only edge-on. Proportions are fractions of the tread's width and approximate:
    - A light crown, dropping 0.034 of the radius from the center line to the shoulder (owner, 2026-12-25: "just a little bit more crown"), and a firm but eased shoulder: the lug tops meet their outer faces at an edge rounded by 0.05 of the radius. The owner found the fully round version too soft and a 0.016 edge "a little too strong" (2026-12-25).
    - Each shoulder has 32 plain, blocky lugs round the tire, counted from the detailed art's outline. The grooves between them are square to the rolling direction, a little narrower than the lugs, 0.47 of the spacing at the lug tops (15% narrower than the first in-game models; owner, 2026-12-25), and keep that full width out over the shoulder until they run out on the sidewall. The sidewall and the groove floor are one continuous curve, with no step where they meet and no crease across the groove at the crown or the shoulder (owner, 2026-12-25). The same goes for the LAV. The inner end is slanted, parallel to the middle Vs' slots on that side (owner, 2026-12-25), and its lower corner runs on toward the center in a short point, like the tear duct of an eye (owner markup, 2026-12-25). The point ends at 0.33 of the tire's half width, well short of the middle Vs; at 0.23 it "intrudes too much into the middle grooves" (owner, 2026-12-25). The valley floor is flat, and one flat sloped facet rises from it to the lug surface along the inner end and out to the point, with straight edges and no warping. The upper corner is plain.
    - The grooves are plain. They had rock ejectors, dropped to save triangles (owner, 2026-12-25: "drop the rock ejectors to help cut down some more faces").
    - Down the middle runs a solid band with a row of V shapes at the same spacing. Each V is two short slanted slots, about 0.6 of the spacing long, whose bottoms come close without joining. They are shallower than the notches, and the rows don't touch each other.
    - A plain band of rubber separates the Vs from the shoulder blocks on each side.
    - All the Vs point the same way, so the tread is directional, matching the sidewall arrow.
  - **Rim:** a deep steel wheel, about 0.55 of the tire's diameter in the art and 0.54 on ours. The sidewall stays out all the way to the bead, which seats against a slim J-lip rolled over the rim's edge, so none of the barrel shows outside the lip (owner, 2026-12-25: "The bead should come out to a J-lip on the rim"). The lip sits about 0.01 of the radius in from the sidewall's widest point. Its face has an outer ring of 12 bolts (the split-rim bolts military wheels have), then a raised ring of 12 lug nuts round the hub, and a domed hub cap in the middle, about 0.13 of the tire's diameter. Painted in the vehicle's color, with dark metal on the hub. The bolts are large (owner, 2026-12-25: "much larger"): each is a thin round washer of bare metal, about 0.08 as thick as it is wide, with Keen's nut-on-a-washer decal on top (`Decals`, piece 11). The decal covers the washer's top to its edge, because a bare rim round it made the washer "stick out past the decal" (owner, 2026-12-25). Each is turned to its own angle, 0.091 of the radius across in the outer ring and 0.078 round the hub. They replaced modelled heads to save triangles. A washer 0.026 thick looked "like a giant rod sticking out" (owner, 2026-12-25). The outer ring sits on one flat face, the deepest part of the rim (owner, 2026-12-25).
  - **Sidewall marks:** white, no text (owner, 2026-12-25; they replaced a raised "TERRA-TRACK HD"). They follow the game picture the owner gave, `C:\Users\blayl\source\reference\GVK_Suspension\wheel-looks\owner-reference-baserunner-marks.png`:
    - Four stripes in two pairs opposite each other, each 53 degrees long, 9 degrees apart in a pair. Each is double: "a thick inner one and a thin outer one", 0.036 and 0.013 of the radius wide with 0.009 between. They are centered at 0.661 of the radius, 2/5 of the way from the rim to the ends of the shoulder lugs (owner, 2026-12-25: "closer in to the rim").
    - In each of the two wide gaps, a hollow triangle pointing out and one pointing in, side by side, with a thin line along their outer side. The second group is the mirror image of the first.
  - **Bead shoulder:** the sidewall is one smooth curve up to the rim, then the tire turns on a small, tight shoulder (0.010 of the radius) and goes in behind the rim's lip (owner, 2026-12-25: "the sidewall the smooth curve just up to the rim, then the tire has a small shoulder where it turns and ducks behind the rim lip at the bead"). The tire's inner wall runs into the side of the lip, so no gap shows under the tire from any angle. A raised band beside the lip and a rounder shoulder (0.028) were both turned down. The two thin raised rings the sidewall had are gone.
  - **Detail budget:** the bolts and lugs are many small parts. LOD1 drops the bolts, LOD2 the lug gaps.
- **Baserunner game screenshot:** `Source/BaserunnerWheel/reference/baserunner.png` (from the owner, 2026-11-22). Now used for overall feel only (the tall, wide tire and the deep-set rim). It is a game screenshot and the repo is public, so `.gitignore` keeps `Source/*/reference/` out of git. What the picture shows:
  - A wide flotation (sand) tire with a tall sidewall and a heavily rounded crown: the tread wraps over round shoulders instead of ending at a square edge.
  - A directional chevron tread: broad, shallow V lugs on either side of a center line, running round the shoulder onto the sidewall. Because the tread points one way, mirrored copies are needed.
  - A small, plain rim set deep inside the tire, about half the tire's diameter: a dished face with a round raised hub cap and a lip ring, painted in the vehicle's color. Dusty grey-beige rubber.
  - **Width limit:** the picture's tire is wider for its height than an SE tire. The look can only grow outward, or it clips into the suspension, so the balloon feel comes mostly from the rounded crown, the tall sidewall and the deep-set rim.
- **LAV reference:** `Source/LavWheel/art/lav-concept.jpg`, the owner's AI-generated concept of a four-wheeled armored car (owner, 2026-11-22). It is the owner's own art, in `art/`, which stays local (owner, 2026-11-29). Ratios are read from the side view and are approximate:
  - **Tire:** a road-going all-terrain tire with rounded shoulders (medium sidewall in the art, taller on ours). The tread is a herringbone of straight lugs (pattern under "Tread face" below). It points one way, so mirrored copies are needed.
  - **Tread face** (from `Source/LavWheel/art/lav-tread.png`, a view of the tread with the contrast raised by the owner; owner, 2026-11-22). Proportions are fractions of the tread's width and approximate:
    - Straight lugs about 0.07 of the radius wide with valleys half that width between them, from the owner's markup (2026-12-25), 20 rows round the tire. Both sides mirror each other. In one row:
      - A long V valley runs from the center line to the tread's edge, ending 1.36 rows further round. The edge lies well over the shoulder, at 0.83 of the tire's half width (owner, 2026-12-25: "I'd like the main tread pattern to extend closer to the shoulder").
      - A short link runs down the center from the V's point to the top of a diamond lug. The diamond's two upper sides run out to the next V at 0.28 of the half width.
      - A second valley, halfway between two Vs, runs from the diamond's side to the tread's edge, so each row has two long parallel lugs per side.
      - A small diamond sits on the next V's point, inside the big one.
      - At the shoulder that valley turns back in a slanted cut to the V below, leaving a small triangle lug in the end of every second long lug, about a third the size it first had (owner, 2026-12-25: "the shoulder lugs shrink a lot"). A groove also runs from that turn straight out down the side and splits the shoulder there (owner markup, 2026-12-25).
    - Wear bars (owner, 2026-12-25): low rubber bridges across the two long valleys, near their middle, a little under half the lug height, on both sides of every other row.
    - No valley runs round the edge (owner, 2026-12-25; this replaces the edge line in the markup). The V valleys carry on down the lugs' outer faces and run out on the sidewall. The lugs are low, so the wheel's outline stays smooth, unlike the Baserunner.
  - **Wheel cover:** a flat, full-face disc in the paint color, about two thirds of the tire's diameter in the art and 0.59 on ours, with a bevelled outer edge sitting almost flush with the sidewall. A center plate about 0.3 of the tire's diameter sits inside a thin seam ring. Two trapezoid notches, at the top and the bottom of the disc's edge, show the dark metal rim behind it, never the tire's sidewall. Each notch's inner cut is straight, about 0.21 of the cover's diameter long, with slanted ends out to 0.29 at the edge (owner, 2026-12-25: "a tad longer and straighter along that inner cut").
  - **Sidewall marks:** white, no text (owner, 2026-12-25: "just drop the text and reuse those little underlined triangle groups but done a little smaller"). The Baserunner's two triangle groups at 75% of their size, opposite each other, centered at 0.707 of the radius, also 2/5 of the way out from the rim.
  - **Width:** about the same width for its height as an SE tire, so it fits the stock width without changing the look.
- **Mecanum reference:** two crops of a Deserts of Kharak concept picture (owner, 2026-12-25), kept outside git beside the .blend files as `mecanum-concept-art-*.png`. `mecanum_art_fit.py` there fits a wheel to points read off each crop. Both crops gave the same answer: six rollers, 46 degrees off the axle, roller diameter about a quarter of the wheel's.
  - **Rollers:** smooth, plain rubber barrels with one seam per half (a big V-groove decal, `Atlas4_VeryDark` piece 3), a blunt nose and a flat end with a hub cap decal on it (`Atlas3_Darker` piece 4; the owner ruled out the speaker grille), which stays until 110 m. Each is held at its middle by a black cradle with a pin on each side, and the cradle's strap ends under the pin's round boss, on a short arm from the hub, and both ends are free (owner: "free floating on the ends and attached to the hub at the center"). They don't turn (owner: "they just need to look convincing").
  - **Hub:** a seven-sided block whose edges and big chamfers are rounded by narrow strips, so the light bends smoothly over them, under a round stepped cap. The flat details are vanilla decals (owner, 2026-12-25): the two big bolts (`Decals` piece 11, the Baserunner's hex nut on a washer; the owner turned down a cross-head cap), the eight slots on the cap's rim (`Atlas3_Colorable` piece 38), and the hex socket on each roller pin (`Decals` piece 9). The slots take the block's paint.
  - **Seven rollers, not six** (owner, 2026-12-25: "ok with adding an extra roller or two to make it look better as a wheel"). Six leave gaps in the outline, and eight turn stubby and touch.
  - **Fitted to the stock width:** the art's wheel is about 45% wider for its height, so ours has shorter rollers, set 52 degrees off the axle. The outline is round to within 2% and stays inside the stock tire's size.
  - **Hub:** a seven-sided block in the block's paint, with a round cap on the outside: a flat face, two stepped rings, small dark slots and two hex bolts.
  - **End faces** are `BlackMattePlastic`. `BlackMetal` glares in the sun, and SEUT flags `FabricBlack` as DLC.
- **Workflow:** each style gets a design doc and reference sheet in `Source/<Style>/` before any modeling, with the owner's model-style rules (gvk-wiki `wiki/systems/model-style.md`: match the art, silhouette signed off before detail). That page is written for weapons; agree with the owner which parts apply to wheels.

## Limits

- **Tire type no longer shows, and doesn't matter:** regular and offroad suspensions have the same power, steering and height range, and their tires share cost and collision sphere.
- **Not on the 7x7 suspensions.**
- **One look per wheel at a time.** On a track, the track style's swap shows; the picker's choice waits.

## Settled

Both carry white sidewall marks and no text; both wheels were signed off to model (owner, 2026-12-25: "lets start making them SE wheels").

Settled by the owner on 2026-12-25: three new styles (Baserunner, LAV and Mecanum), no offroad tire in the list, no hovering track wheel, a track always wins.

## Tests

`setk test <name>` runs these in the game's engine; the track ones use the test helper's `track` and `untrack` commands.

| Scenario | What it proves |
|---|---|
| `wheel-look` | The list shows on 3x3 suspensions only, beside all of Keen's own settings; every look shows, left and right, with the stock collision; it stays through paint, grinding and welding, a save and reload, and a new wheel; Stock brings the stock wheel back |
| `wheel-look-tracks` | A track's wheels, or the stock tires under an over-the-tire track, hide the pick; a pick made on a track waits; the pick returns when the track is removed or breaks, also after a reload |
| `wheel-look-players`, `wheel-look-players-dedicated` | A pick reaches the other player both ways, a player who joins later sees it, and a player without access can't change it |
| `wheel-look-projector` | A suspension welded from a projection keeps its look |

In game (the season test runbook in the GVK wiki has the steps): how the wheels look on a rover, and the list in the terminal.
