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

## What the pictures do not show

- **The links do not change when a wheel is ground.** The wheel goes to the bare construction model at 0%, but every link keeps its full model, in all five designs, with one wheel ground, with all of them ground, and with a track built after the grind. E34 (e), E35 (d) and E23 (g) expect the bare link while any wheel is not fully built (Tank Tracks `Track.AllBuilt`). setk grinds with `DecreaseMountLevel`, as the grinder does, so this may be the test and not the mod: check it once with a real grinder.
- **A mixed 3x3 and 5x5 track (E34 (c)) is not here.** The Tank Tracks builder refuses it ("rollers are not straight enough") at every offset tried, so it stays a hand test.
- **The builder's picker (E36) is not here.** The Track Builder is a placeable tool block that has to be picked on the toolbar and aimed at wheels; setk can only click on the screen. The order of the picker is read from the API instead: Digi's over-the-tire, Kharak Tread, Kharak Double Tread, Kharak Tread Mk II, Rubber Track (`tt-designs`, `tests/helper`).
- **`check_icons.py` fails (E40).** 32 small-grid Keen suspensions (`SmallSuspension*`, `SmallShortSuspension*` and the offroad ones) take a GVK tread in `TankTracks.ini` but have no badge, and `Wheel/SmallWheel1x1` takes one but the mod does not define it. setk reads only a block's first icon from the engine, so the badge itself can only be checked by that script and by the picture.
