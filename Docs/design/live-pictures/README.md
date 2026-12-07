# Live picture sheets (hub #846)

Taken 2026-12-06 in the game (SETestKit `setk live test`, Kharak's desert, 1920x1080, normal graphics, a rover on an armor platform with a battery, every track design put on it in turn through the Tank Tracks API). The scenarios are `tests/live/scenarios/looks-*.txt`, written by `tests/live/Make-Scenarios.ps1`; the sheets are made by `tests/live/Make-Sheets.ps1` and `tests/live/Stack-Pictures.ps1`. To redo a sheet: `setk live up`, `setk live test looks-lifted-3x3`, then the sheet script. Needs the Tank Tracks framework, Digi's over-vanilla-wheels tracks and the builder from the Workshop, and the `PertamPlanet` extra and the test helper mod in `setk.ini`.

Each track sheet has one row per design (Digi's over-the-tire, Kharak Tread, Kharak Double Tread, Kharak Tread Mk II, Rubber Track) and seven columns: the whole side, the front bend close up, the middle wheel close up, and four camera distances for the levels of detail (15, 35, 70 and 130 m on a 3x3, scaled for the other sizes).

| Sheet | Runbook steps |
| --- | --- |
| `tracks-lifted-1x1.jpg`, `-2x2`, `-3x3`, `-5x5` | E23 (b), (c), (d), (f), (g); E24; E34 (b) to (d), (g); E35 (a) to (c) |
| `tracks-mixed-small.jpg` (1x1, 2x2 and 3x3 in one track) | E23 (e) |
| `tracks-keen-1x1.jpg`, `tracks-keen-3x3.jpg`, `tracks-shorttrack-3x3.jpg` | E24 (c); E36 (each design on each wheel) |
| `tracks-wheel1x1-ends.jpg` (a Wheel 1x1 at each end of a 3x3 track) | E37 |
| `tracks-weld-3x3.jpg` (middle wheel ground to 0 and 50%, welded to 100%, track removed) | E23 (g); E34 (e); E35 (d); E37 |
| `tracks-small-lifted-1x1.jpg`, `-2x2`, `-3x3`, `-5x5`, `tracks-small-keen-1x1.jpg`, `-2x2`, `-3x3` | E39 |
| `badge-icons.jpg` (G menu, variant picker, toolbar) | E40 |
| `tracks-small-zantulo.jpg` (small Zantulo Lifted 1x1, 2x2 and 3x3 in one track) | E39 |
| `tracks-small-wheel1x1-ends.jpg` (a small Wheel 1x1 at each end of a small Lifted Short 3x3 track; "bend" is the front end roller, "mid" the rear one) | E39 |
| `tracks-mixed-3x3-5x5.jpg` (3x3, 5x5, 3x3 in one track, the 3x3 ones one cell further out) | E34 (c) |
| `tracks-ground-wheel-side.jpg`, `-bend`, `-mid` (the middle right wheel ground to 0 and welded back; the whole side, the front bend and the ground wheel) | E23 (g); E34 (e); E35 (d) |

Night pass 2026-12-07 (hub #846): the last four sheets above are framed tighter than the first ones (the whole-side view is centered on the middle wheel's line, so the wheels and links fill the picture) and were taken at 1920x1080 with `LIVE_WIDTH=1920 LIVE_HEIGHT=1080 LIVE_GFX=normal` (setk's window is 960x540 without them, and the crops in the scenarios are pixels).

## What the pictures do not show

- **The links do not change when a wheel is ground (first pass; see the 2026-12-07 note below: Digi's over-the-tire does change).** The wheel goes to the bare construction model at 0%, but every link keeps its full model, in the four Kharak designs, with one wheel ground, with all of them ground, and with a track built after the grind. E34 (e), E35 (d) and E23 (g) expect the bare link while any wheel is not fully built (Tank Tracks `Track.AllBuilt`). setk grinds with `DecreaseMountLevel`, as the grinder does, so this may be the test and not the mod: check it once with a real grinder.
- **Ground wheel, seen 2026-12-07 (`tracks-ground-wheel-*.jpg`):** with the middle right wheel ground to 0%, Digi's over-the-tire track turns every link to the construction wireframe, but the four Kharak designs (Tread, Double Tread, Mk II, Rubber) keep every link at its full model; only the wheel goes bare. Welded back, all five look whole. `wheel-build` cannot hold a middle level in the engine (the first weld step after 0 jumps to 97 to 99%, and "welded back" stops at 97 to 99%), so there is no 50% column.
- **Mixed 3x3, 5x5, 3x3 (`tracks-mixed-3x3-5x5.jpg`):** the builder accepts it in all five designs with the 3x3 arms one cell out. A 5x5 wheel is about 2.2 m bigger in radius, so with the 3x3 arms two cells down (y -2) the 5x5 still carries the rover and the 3x3 wheels hang a little above the ground; the owner sets their own heights on a real build.
- **(Older note) A mixed 3x3 and 5x5 track (E34 (c)) had no picture sheet, but the builder accepts it in the engine** (`setk test mixed-3x3-5x5`, no game needed). It refused the track ("rollers are not straight enough") because a Lifted Short 5x5 wheel sits 7.10 m from its block and a 3x3 wheel 3.14 m, so in the same grid cell the 3x3 wheel was 5.2 m inside the 5x5 wheel and the builder allows 4.06 m (every other wheel's width must fit inside the widest wheel's, padded by 1.4). Put the 3x3 suspensions one cell (2.5 m) further out on an armor arm and the gap is 2.7 m; two cells leaves 0.2 m. The `Height` slider does not move the wheel sideways. The wheels take a few seconds to reach their place, and a check made at once reads a smaller gap (1.6 m). Pictures of the mixed track need the game (`setk live`), not taken.
- **The builder's picker (E36) is not here.** The Track Builder is a placeable tool block that has to be picked on the toolbar and aimed at wheels; setk can only click on the screen. The order of the picker is read from the API instead: Digi's over-the-tire, Kharak Tread, Kharak Double Tread, Kharak Tread Mk II, Rubber Track (`tt-designs`, `tests/helper`).
- **`check_icons.py` fails (E40).** 32 small-grid Keen suspensions (`SmallSuspension*`, `SmallShortSuspension*` and the offroad ones) take a GVK tread in `TankTracks.ini` but have no badge, and `Wheel/SmallWheel1x1` takes one but the mod does not define it. setk reads only a block's first icon from the engine, so the badge itself can only be checked by that script and by the picture.
