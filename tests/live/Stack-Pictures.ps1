<#
Stacks pictures from out/setk one under the other, each with a caption, on one sheet for the owner to review (hub #846).
  pwsh tests/live/Stack-Pictures.ps1 -Title "Track badge" -Out Docs/design/live-pictures/badge.jpg -Items "e40-g-lifted=G menu, search 'lifted'", "e40-toolbar=Toolbar"
Each item is <picture name without .png>=<caption>. -Source is the folder with the pictures (default out/setk).
#>
param(
    [Parameter(Mandatory)][string]$Title,
    [Parameter(Mandatory)][string]$Out,
    [Parameter(Mandatory)][string[]]$Items,
    [string]$Source = (Join-Path $PSScriptRoot '..\..\out\setk'),
    [int]$Width = 1100
)
Add-Type -AssemblyName System.Drawing
$Items = @($Items | ForEach-Object { $_ -split '\|' })   # pwsh -File passes a list as one string: separate items with |
$font = New-Object System.Drawing.Font 'Segoe UI', 14
$big = New-Object System.Drawing.Font 'Segoe UI', 18, ([System.Drawing.FontStyle]::Bold)
$images = @(); $y = 46
foreach ($item in $Items) {
    $name, $caption = $item -split '=', 2
    $image = [System.Drawing.Image]::FromFile((Join-Path $Source "$name.png"))
    $scale = [Math]::Min(1.0, ($Width - 16) / $image.Width) * [Math]::Min(1.0, 1.0)
    $h = [int]($image.Height * $scale)
    $images += [pscustomobject]@{ Image = $image; Caption = $caption; Y = $y; W = [int]($image.Width * $scale); H = $h }
    $y += 28 + $h + 14
}
$bitmap = New-Object System.Drawing.Bitmap $Width, $y
$g = [System.Drawing.Graphics]::FromImage($bitmap)
$g.Clear([System.Drawing.Color]::FromArgb(24, 26, 30))
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::ClearTypeGridFit
$g.DrawString($Title, $big, [System.Drawing.Brushes]::White, 8, 6)
foreach ($i in $images) {
    $g.DrawString($i.Caption, $font, [System.Drawing.Brushes]::LightGray, 8, $i.Y)
    $g.DrawImage($i.Image, 8, ($i.Y + 28), $i.W, $i.H)
    $i.Image.Dispose()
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
