<#
Writes the track picture scenarios (hub #846): tests/live/scenarios/looks-*.txt. Run it with pwsh from anywhere, then
  setk live test looks-lifted-3x3        one scenario, its pictures land in out/setk/
and Make-Sheets.ps1 puts the pictures on sheets for Docs/design/live-pictures/.
Each scenario builds a flat armor platform and a rover with wheels on both sides, then puts each track design on it in
turn with the `track` command of tests/helper (the Tank Tracks API, as the builder tool calls it), taking the same
pictures for each: the whole side, the front bend close up, the middle wheel close up and four camera distances for the
levels of detail (the cutoffs of each design are in Docs/design/gvk-treads.md).
#>
param([string]$Out = (Join-Path $PSScriptRoot 'scenarios'))

$large = [ordered]@{
    ott = 'VanillaOTT_Large'; kt = 'KharakTread_Large'; kd = 'KharakDoubleTread_Large'
    mk2 = 'KharakTreadMk2_Large'; rub = 'GVK_RubberTrack_Large'
}
$small = [ordered]@{
    ott = 'VanillaOTT_Small'; kt = 'KharakTread_Small'; kd = 'KharakDoubleTread_Small'
    mk2 = 'KharakTreadMk2_Small'; rub = 'GVK_RubberTrack_Small'
}

function Write-Scenario($file, $lines) {
    $text = ($lines | ForEach-Object { $_ }) -join "`r`n"
    [IO.File]::WriteAllText((Join-Path $Out $file), $text + "`r`n", (New-Object Text.UTF8Encoding($false)))
}

# The mirrored block's name: the 2x2 ones capitalise it
function Mirror($sub) { if ($sub -match '2x2$') { "${sub}Mirrored" } else { "${sub}mirrored" } }

# A rover on a platform. $wheels: @{ sub; z (cell along the rover, 0 at the front); big (5x5: a 2x2x2 block) }.
# $extra: more blocks (names with cells) for the Wheel 1x1 rollers. $unit: 1 large grid, 0.2 small grid.
function RoverLines($title, $wheels, $height, $unit, $extra) {
    $isSmall = $unit -lt 1
    $armor = if ($isSmall) { 'SmallHeavyBlockArmorBlock' } else { 'LargeHeavyBlockArmorBlock' }
    $battery = if ($isSmall) { 'SmallBlockBatteryBlock' } else { 'LargeBlockBatteryBlock' }
    $anyBig = @($wheels | Where-Object { $_.big }).Count -gt 0
    $last = ($wheels | ForEach-Object { $_.z } | Measure-Object -Maximum).Maximum + $(if ($anyBig) { 4 } else { 2 })
    $rollers = @($extra | Where-Object { $_ -match 'Wheel1x1' }).Count -gt 0     # end rollers need the hull to reach them
    $first = if ($rollers) { -4 } else { 0 }; $end = if ($rollers) { $last + 4 } else { $last }
    $hull = @()
    foreach ($z in $first..$end) {
        if ($anyBig) { $hull += "$armor@0,0,$z"; $hull += "$armor@0,-1,$z" }
        else { foreach ($x in -1..1) { $hull += "$armor@$x,0,$z" } }
    }
    $susp = @()
    foreach ($w in $wheels) {
        if ($w.big) { $susp += "$($w.sub)@1,-2,$($w.z):Forward,Right"; $susp += "$(Mirror $w.sub)@-2,-2,$($w.z):Forward,Left" }
        else {
            $y = if ($w.y) { $w.y } else { -1 }
            $xr = if ($w.x) { $w.x } else { 1 }                                    # cells out from the hull's middle
            $other = if ($w.mir) { $w.mir } else { Mirror $w.sub }                 # the left block's name (Zantulo: _Left / _Right)
            $susp += "$($w.sub)@$xr,$y,$($w.z):Forward,Right"; $susp += "$other@-$xr,$y,$($w.z):Forward,Left"
        }
    }
    $platform = (0..27 | ForEach-Object { "LargeBlockArmorBlock*24@0,0,$_" }) -join ' '
    @("# $title",
      "# needs the game: pictures",
      "set world EnableSunRotation=false",
      "set world time=day",
      "clear",
      "build plat $platform station at=ground+0,-1,0 noplate",
      "build r $($hull -join ' ') $battery@0,1,0 $($susp -join ' ') $($extra -join ' ') ship at=plat+30,$height,35 noplate",
      "until r/Suspension attached=true within=20",
      "set r/Suspension EnableParking=true",
      "until r speed<0.05 within=30",
      "wait 2",
      "pin r")
}

# Marks at the front and the middle wheel, in the frame of the battery on the front cell (right, up, back in metres).
# $firstZ is the front wheel's cell, $midZ the middle wheel's.
function Marks($unit, $anyBig, $firstZ, $midZ) {
    $mx = $(if ($anyBig) { 6 } else { 4 }) * $unit; $my = $(if ($anyBig) { -8 } else { -5 }) * $unit
    $f = ($firstZ * 2.5 + 2.5) * $unit; $m = ($midZ * 2.5 + 2.5) * $unit
    $marks = @("mark mf r/Battery+$mx,$my,$f", "mark mm r/Battery+$mx,$my,$m")
    # $script:endCells: the cells of an end roller at each end (the Wheel 1x1 scenarios); marks me and mr look at them
    if ($script:endCells) {
        $a = ($script:endCells[0] * 2.5 + 2.5) * $unit; $b = ($script:endCells[1] * 2.5 + 2.5) * $unit
        $marks += @("mark me r/Battery+$mx,$my,$a", "mark mr r/Battery+$mx,$my,$b")
    }
    $marks
}

# One design's pictures. $s: camera scale (distances for 3x3 on the large grid = 1).
function DesignShots($key, $design, $name, $s) {
    $full = '360,0,1200,1080'; $far = '560,290,800,500'
    $d = [Math]::Round(40 * $s, 1); $bend = [Math]::Round(14 * $s, 1); $mid = [Math]::Round(11 * $s, 1)
    $l = @(15, 35, 70, 130 | ForEach-Object { [Math]::Round($_ * $s, 1) })
    # $script:tight (the night pass of 2026-12-07): the whole side is framed on the middle wheel's line, closer, so the wheels and links fill the picture
    $sideDist = if ($script:sideDist) { $script:sideDist } else { 26 }
    $side = if ($script:tight) { "view mm from=Right dist=$([Math]::Round($sideDist * $s, 1))" } else { "view r from=Right dist=$d" }
    # with end rollers the close views are the two ends (bend: the front roller, mid: the rear roller)
    $markA = if ($script:endCells) { 'me' } else { 'mf' }; $markB = if ($script:endCells) { 'mr' } else { 'mm' }
    @("track r $design", "wait 3",
      $side, "wait 1", "shot $name-$key-side $full",
      "view $markA from=Right dist=$bend", "wait 1", "shot $name-$key-bend $full",
      "view $markB from=Right dist=$mid", "wait 1", "shot $name-$key-mid $full",
      "view r from=Right dist=$($l[0])", "wait 1", "shot $name-$key-lod1 $full",
      "view r from=Right dist=$($l[1])", "wait 1", "shot $name-$key-lod2 $far",
      "view r from=Right dist=$($l[2])", "wait 1", "shot $name-$key-lod3 $far",
      "view r from=Right dist=$($l[3])", "wait 1", "shot $name-$key-lod4 $far",
      "untrack r", "wait 1")
}

function Full-Scenario($file, $title, $wheels, $height, $scale, $unit, $keys, $extra) {
    $designs = if ($unit -lt 1) { $small } else { $large }
    $anyBig = @($wheels | Where-Object { $_.big }).Count -gt 0
    $lines = @(RoverLines $title $wheels $height $unit $extra)
    $lines += Marks $unit $anyBig 0 $wheels[1].z
    $name = $file -replace '^looks-|\.txt$', ''
    foreach ($k in $keys) { $lines += DesignShots $k $designs[$k] $name $scale }
    Write-Scenario $file $lines
}

New-Item -ItemType Directory -Force $Out | Out-Null
$all = 'ott', 'kt', 'kd', 'mk2', 'rub'
# size, cells between wheels, drop height (m, large grid), camera scale
$sizes = @(
    @{ n = '1x1'; sp = 2; h = 7; scale = 0.7 }, @{ n = '2x2'; sp = 3; h = 9; scale = 0.8 },
    @{ n = '3x3'; sp = 4; h = 12; scale = 1.0 }, @{ n = '5x5'; sp = 6; h = 19; scale = 1.6; big = $true }
)

# Lifted Short, one size a rover (E23, E24 (d), E34, E35)
foreach ($s in $sizes) {
    $wheels = 0..2 | ForEach-Object { @{ sub = "LiftedShortSuspension$($s.n)"; z = $_ * $s.sp; big = [bool]$s.big } }
    Full-Scenario "looks-lifted-$($s.n).txt" "Lifted Short $($s.n): every track design, straight, at the front bend, close up and at four camera distances (hub #846; E23, E24, E34, E35)" $wheels $s.h $s.scale 1 $all $null
}

# Mixed track: 1x1, 2x2 and 3x3 in one row, then 3x3, 5x5 and 3x3 (E23 (e), E34 (c)): one tread width, every groove on one line
$mix = @(@{ sub = 'LiftedShortSuspension1x1'; z = 0 }, @{ sub = 'LiftedShortSuspension2x2'; z = 3 }, @{ sub = 'LiftedShortSuspension3x3'; z = 7 })
Full-Scenario 'looks-mixed-small.txt' 'Lifted Short 1x1, 2x2 and 3x3 in one track (hub #846; E23 (e), E34 (c))' $mix 12 0.9 1 $all $null
# A 3x3, 5x5 and 3x3 mix was tried and the track builder refuses it ("rollers are not straight enough"): the axle heights of the two sizes need the owner's own offsets, so it stays a hand test (E34 (c))

# Keen's own suspensions and the Short Track ones (E24 (c), E36 order of designs)
foreach ($pair in @(@('keen-1x1', 'Suspension1x1', 0.7, 7), @('keen-3x3', 'Suspension3x3', 1.0, 12), @('shorttrack-3x3', 'ShortTrackSuspension3x3', 1.0, 12))) {
    $wheels = 0..2 | ForEach-Object { @{ sub = $pair[1]; z = $_ * $(if ($pair[1] -match '1x1') { 2 } else { 4 }) } }
    Full-Scenario "looks-$($pair[0]).txt" "$($pair[1]): every track design (hub #846; E24 (c), E36)" $wheels $pair[3] $pair[2] 1 $all $null
}

# Keen's Wheel 1x1 as a roller at each end of a Lifted Short 3x3 track (E37)
$ends = @('Wheel1x1@2,-1,-4:Forward,Right', 'Wheel1x1@-2,-1,-4:Forward,Left', 'Wheel1x1@2,-1,14:Forward,Right', 'Wheel1x1@-2,-1,14:Forward,Left')
foreach ($z in -4, 14) { $ends += "LargeHeavyBlockArmorBlock@1,-1,$z"; $ends += "LargeHeavyBlockArmorBlock@-1,-1,$z" }
$wheels = 0..2 | ForEach-Object { @{ sub = 'LiftedShortSuspension3x3'; z = $_ * 4 } }
Full-Scenario 'looks-wheel1x1-ends.txt' 'Lifted Short 3x3 with a Wheel 1x1 at each end, every track design (hub #846; E37)' $wheels 12 1.0 1 $all $ends

# Grind and weld one wheel under each design, and the tires coming back when the track goes (E23 (d), E34 (e), E35 (d), E37)
$wheels = 0..2 | ForEach-Object { @{ sub = 'LiftedShortSuspension3x3'; z = $_ * 4 } }
$lines = @(RoverLines 'Lifted Short 3x3: the middle right wheel ground to 0, 50 and 100 percent under each track design, then the track removed (hub #846; E23 (d), E34 (e), E35 (d), E37)' $wheels 12 1 $null)
$lines += Marks 1 $false 0 4
foreach ($k in $all) {
    $lines += @("track r $($large[$k])", "wait 3")
    foreach ($p in 0, 50, 100) {
        $lines += @("wheel-build r right 1 $p", "wait 2", "view mm from=Right dist=11", "wait 1", "shot weld-$k-$p 360,0,1200,1080")
    }
    $lines += @("untrack r", "wait 2", "view mm from=Right dist=11", "wait 1", "shot weld-$k-off 360,0,1200,1080")
}
Write-Scenario 'looks-weld-3x3.txt' $lines

# Small grid (E39): the four sizes of small Lifted Short, Keen's small suspensions and one small Zantulo
$smallSizes = @(
    @{ n = '1x1'; sp = 2; h = 2.6; scale = 0.15 }, @{ n = '2x2'; sp = 3; h = 3.2; scale = 0.17 },
    @{ n = '3x3'; sp = 4; h = 4.2; scale = 0.2 }, @{ n = '5x5'; sp = 6; h = 6.2; scale = 0.32; big = $true }
)
foreach ($s in $smallSizes) {
    $wheels = 0..2 | ForEach-Object { @{ sub = "SmallLiftedShortSuspension$($s.n)"; z = $_ * $s.sp; big = [bool]$s.big } }
    Full-Scenario "looks-small-lifted-$($s.n).txt" "Small grid Lifted Short $($s.n): every track design (hub #846; E39)" $wheels $s.h $s.scale 0.2 $all $null
}
foreach ($s in $smallSizes | Where-Object { -not $_.big }) {
    $wheels = 0..2 | ForEach-Object { @{ sub = "SmallSuspension$($s.n)"; z = $_ * $s.sp } }
    Full-Scenario "looks-small-keen-$($s.n).txt" "Small grid Keen's Suspension $($s.n): every track design (hub #846; E39)" $wheels $s.h $s.scale 0.2 $all $null
}

# Night pass 2026-12-07 (hub #846): the four sheets the first pass lacked.

$script:tight = $true
# Small Zantulo Lifted 1x1, 2x2 and 3x3 in one track (E39). The blocks come as _Left and _Right; _Left goes at +x, as Keen's unmirrored ones do.
$wheels = foreach ($p in @(@('1x1', 0), @('2x2', 3), @('3x3', 7))) {
    @{ sub = "SG_$($p[0])_Lifted_Suspension_Left"; mir = "SG_$($p[0])_Lifted_Suspension_Right"; z = $p[1] }
}
Full-Scenario 'looks-small-zantulo.txt' 'Small grid Zantulo Lifted 1x1, 2x2 and 3x3 in one track, every track design (hub #846; E39)' $wheels 4.2 0.2 0.2 $all $null

# Keen's small Wheel 1x1 as a roller at each end of a small Lifted Short 3x3 track (E39 step 4)
$ends = @('SmallWheel1x1@2,-1,-4:Forward,Right', 'SmallWheel1x1@-2,-1,-4:Forward,Left', 'SmallWheel1x1@2,-1,14:Forward,Right', 'SmallWheel1x1@-2,-1,14:Forward,Left')
foreach ($z in -4, 14) { $ends += "SmallHeavyBlockArmorBlock@1,-1,$z"; $ends += "SmallHeavyBlockArmorBlock@-1,-1,$z" }
$wheels = 0..2 | ForEach-Object { @{ sub = 'SmallLiftedShortSuspension3x3'; z = $_ * 4 } }
$script:endCells = -4, 14; $script:sideDist = 42
Full-Scenario 'looks-small-wheel1x1-ends.txt' 'Small grid Lifted Short 3x3 with a small Wheel 1x1 at each end, every track design: bend = the front end roller, mid = the rear one (hub #846; E39)' $wheels 4.2 0.2 0.2 $all $ends
$script:endCells = $null; $script:sideDist = $null

# A 3x3, a 5x5 and a 3x3 Lifted Short in one track, the 3x3 ones one cell (2.5 m) further out on an armor arm: the builder refuses them in the same
# cell (mixed-3x3-5x5.txt, E34 (c); owner, 2026-12-06)
# The 5x5 wheel is 2.2 m bigger in radius and its axle 1.25 m lower, so its bottom hangs 3.5 m below a 3x3's in the same row: the 3x3 arms drop one more cell
# (y -2) so the 3x3 wheels reach the ground with the 5x5 (the first try, at y -1, left them hanging in the air).
$wheels = @(@{ sub = 'LiftedShortSuspension3x3'; z = 0; x = 2; y = -2 }, @{ sub = 'LiftedShortSuspension5x5'; z = 6; big = $true }, @{ sub = 'LiftedShortSuspension3x3'; z = 12; x = 2; y = -2 })
$arms = foreach ($z in 0, 12) { foreach ($y in -1, -2) { "LargeHeavyBlockArmorBlock@1,$y,$z"; "LargeHeavyBlockArmorBlock@-1,$y,$z" } }
Full-Scenario 'looks-mixed-3x3-5x5.txt' 'Lifted Short 3x3, 5x5 and 3x3 in one track, the 3x3 ones one cell further out, every track design (hub #846; E34 (c))' $wheels 19 1.4 1 $all @($arms)

# One wheel ground below full and welded back, every link in view (E23 (g), E34 (e), E35 (d)): per design, the whole side, the front bend (far from the
# ground wheel) and the ground wheel, with the track whole, the middle right wheel ground to 0 percent, and welded back. The first pass's
# looks-weld-3x3 framed the wheel only. Sheets: Prefix ground-wheel-<view>, rows the designs, columns full, 0, back. No 50 percent column: wheel-build
# cannot hold a middle level (the first weld step after 0 jumps to 97-99 percent, in the engine), and "back" stops there too.
$wheels = 0..2 | ForEach-Object { @{ sub = 'LiftedShortSuspension3x3'; z = $_ * 4 } }
$lines = @(RoverLines 'Lifted Short 3x3: the middle right wheel ground below full and welded back, every link in view, each track design (hub #846; E23 (g), E34 (e), E35 (d))' $wheels 12 1 $null)
$lines += Marks 1 $false 0 4
foreach ($k in $all) {
    $lines += @("track r $($large[$k])", "wait 3")
    foreach ($p in 'full', 0, 'back') {
        if ($p -ne 'full') { $lines += @("wheel-build r right 1 $(if ($p -eq 'back') { 100 } else { $p })", "wait 2") }
        $lines += @("view mm from=Right dist=28", "wait 1", "shot ground-wheel-side-$k-$p 360,0,1200,1080",
                    "view mf from=Right dist=14", "wait 1", "shot ground-wheel-bend-$k-$p 360,0,1200,1080",
                    "view mm from=Right dist=11", "wait 1", "shot ground-wheel-mid-$k-$p 360,0,1200,1080")
    }
    $lines += @("untrack r", "wait 1")
}
Write-Scenario 'looks-ground-wheel.txt' $lines
