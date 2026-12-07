<#
Puts the pictures of a live run on picture sheets for the owner to review (hub #846).
  pwsh tests/live/Make-Sheets.ps1 -Prefix lifted-3x3 -Title "Lifted Short 3x3" -Out Docs/design/live-pictures/tracks-lifted-3x3.jpg
Pictures are out/setk/<prefix>-<row>-<column>.png, as the looks-*.txt scenarios name them. A sheet has one row per
track design and one column per view; a missing picture is left blank.
#>
param(
    [Parameter(Mandatory)][string]$Prefix,
    [Parameter(Mandatory)][string]$Title,
    [Parameter(Mandatory)][string]$Out,
    [string[]]$Rows = @('ott', 'kt', 'kd', 'mk2', 'rub'),
    [string[]]$Cols = @('side', 'bend', 'mid', 'lod1', 'lod2', 'lod3', 'lod4'),
    [string]$Source = (Join-Path $PSScriptRoot '..\..\out\setk'),
    [int]$CellWidth = 440,
    [double]$Scale = 1.0,  # the scenario's camera scale (1x1 0.7, 2x2 0.8, 3x3 1, 5x5 1.6): only the column labels use it
    [string]$Labels = ''   # column labels that replace the default ones, "bend=front end roller;mid=rear end roller"
)
Add-Type -AssemblyName System.Drawing
# pwsh -File passes -Cols 0,50,100 as one string
$Cols = @($Cols | ForEach-Object { $_ -split ',' }); $Rows = @($Rows | ForEach-Object { $_ -split ',' })

$rowNames = @{
    ott = "Digi's over-the-tire"; kt = 'Kharak Tread'; kd = 'Kharak Double Tread'; mk2 = 'Kharak Tread Mk II'; rub = 'Rubber Track'
}
$colNames = @{
    side = 'whole side'; bend = 'front bend, close'; mid = 'middle wheel, close'
    lod1 = "camera $([int](15 * $Scale)) m"; lod2 = "camera $([int](35 * $Scale)) m"
    lod3 = "camera $([int](70 * $Scale)) m"; lod4 = "camera $([int](130 * $Scale)) m"
    full = 'track whole'; back = 'wheel welded back'   # looks-ground-wheel
    '0' = 'wheel ground to 0%'; '50' = 'welded to 50%'; '100' = 'welded to 100%'; off = 'track removed'   # looks-weld-3x3
}
foreach ($pair in ($Labels -split ';' | Where-Object { $_ })) { $kv = $pair -split '=', 2; $colNames[$kv[0]] = $kv[1] }
$cellHeight = [int]($CellWidth * 0.72)
$labelWidth = 170; $head = 56; $titleHeight = 40
$width = $labelWidth + $CellWidth * $Cols.Count
$height = $titleHeight + $head + $cellHeight * $Rows.Count

$bitmap = New-Object System.Drawing.Bitmap $width, $height
$g = [System.Drawing.Graphics]::FromImage($bitmap)
$g.Clear([System.Drawing.Color]::FromArgb(24, 26, 30))
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::ClearTypeGridFit
$font = New-Object System.Drawing.Font 'Segoe UI', 14
$big = New-Object System.Drawing.Font 'Segoe UI', 18, ([System.Drawing.FontStyle]::Bold)
$white = [System.Drawing.Brushes]::White
$grey = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(170, 176, 186))
$g.DrawString($Title, $big, $white, 8, 6)

for ($c = 0; $c -lt $Cols.Count; $c++) {
    $name = if ($colNames.ContainsKey($Cols[$c])) { $colNames[$Cols[$c]] } else { $Cols[$c] }
    $g.DrawString($name, $font, $grey, ($labelWidth + $c * $CellWidth + 6), ($titleHeight + 14))
}
for ($r = 0; $r -lt $Rows.Count; $r++) {
    $top = $titleHeight + $head + $r * $cellHeight
    $name = if ($rowNames.ContainsKey($Rows[$r])) { $rowNames[$Rows[$r]] } else { $Rows[$r] }
    $rect = New-Object System.Drawing.RectangleF 8, ($top + 8), ($labelWidth - 12), 90
    $g.DrawString($name, $font, $white, $rect)
    for ($c = 0; $c -lt $Cols.Count; $c++) {
        $file = Join-Path $Source "$Prefix-$($Rows[$r])-$($Cols[$c]).png"
        if (-not (Test-Path -LiteralPath $file)) { continue }
        $image = [System.Drawing.Image]::FromFile($file)
        try {
            # keep the picture's own shape inside the cell
            $scale = [Math]::Min(($CellWidth - 4) / $image.Width, ($cellHeight - 4) / $image.Height)
            $w = [int]($image.Width * $scale); $h = [int]($image.Height * $scale)
            $g.DrawImage($image, ($labelWidth + $c * $CellWidth + 2), ($top + 2), $w, $h)
        } finally { $image.Dispose() }
    }
}
$g.Dispose()

$full = if ([IO.Path]::IsPathRooted($Out)) { $Out } else { Join-Path (Get-Location) $Out }
New-Item -ItemType Directory -Force (Split-Path $full) | Out-Null
$codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
$params = New-Object System.Drawing.Imaging.EncoderParameters 1
$params.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality), 88L
$bitmap.Save($full, $codec, $params)
$bitmap.Dispose()
"{0} ({1:N0} KB)" -f $full, ((Get-Item $full).Length / 1KB)
