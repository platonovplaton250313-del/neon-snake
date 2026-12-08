# Builds assets\ymusic.ico: a yellow rounded square with black beamed notes.
# Usage: powershell -ExecutionPolicy Bypass -File tools\make_icon.ps1

param(
    [string]$OutPath = ''
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

if (-not $OutPath) {
    $OutPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'assets\ymusic.ico'
}

function New-YmIconBitmap {
    param([int]$Size)

    $bitmap = [System.Drawing.Bitmap]::new(
        $Size,
        $Size,
        [System.Drawing.Imaging.PixelFormat]::Format32bppArgb
    )
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $graphics.Clear([System.Drawing.Color]::Transparent)

    try {
        $margin = [float]([Math]::Max(0.5, $Size * 0.025))
        $radius = [float]($Size * 0.23)
        $width = [float]($Size - 2 * $margin)

        $path = New-Object System.Drawing.Drawing2D.GraphicsPath
        $diameter = $radius * 2
        $path.AddArc($margin, $margin, $diameter, $diameter, 180, 90)
        $path.AddArc($margin + $width - $diameter, $margin, $diameter, $diameter, 270, 90)
        $path.AddArc($margin + $width - $diameter, $margin + $width - $diameter, $diameter, $diameter, 0, 90)
        $path.AddArc($margin, $margin + $width - $diameter, $diameter, $diameter, 90, 90)
        $path.CloseFigure()

        $yellow = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 204, 0))
        $graphics.FillPath($yellow, $path)
        $yellow.Dispose()
        $path.Dispose()

        $ink = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(15, 15, 20))

        # Two note heads.
        $headW = $Size * 0.20
        $headH = $Size * 0.155
        $graphics.FillEllipse($ink, $Size * 0.255, $Size * 0.625, $headW, $headH)
        $graphics.FillEllipse($ink, $Size * 0.555, $Size * 0.575, $headW, $headH)

        # Stems.
        $stemW = $Size * 0.055
        $graphics.FillRectangle($ink, $Size * 0.405, $Size * 0.275, $stemW, $Size * 0.37)
        $graphics.FillRectangle($ink, $Size * 0.705, $Size * 0.225, $stemW, $Size * 0.37)

        # Beam.
        $beam = @(
            (New-Object System.Drawing.PointF([float]($Size * 0.405), [float]($Size * 0.275))),
            (New-Object System.Drawing.PointF([float]($Size * 0.760), [float]($Size * 0.225))),
            (New-Object System.Drawing.PointF([float]($Size * 0.760), [float]($Size * 0.345))),
            (New-Object System.Drawing.PointF([float]($Size * 0.405), [float]($Size * 0.395)))
        )
        $graphics.FillPolygon($ink, $beam)

        $ink.Dispose()
    }
    finally {
        $graphics.Dispose()
    }

    return $bitmap
}

function Get-YmIconDib {
    param([System.Drawing.Bitmap]$Bitmap)

    $size = $Bitmap.Width
    $rect = [System.Drawing.Rectangle]::new(0, 0, $size, $size)
    $data = $Bitmap.LockBits(
        $rect,
        [System.Drawing.Imaging.ImageLockMode]::ReadOnly,
        [System.Drawing.Imaging.PixelFormat]::Format32bppArgb
    )

    try {
        $stride = $data.Stride
        $pixels = New-Object byte[] ($stride * $size)
        [System.Runtime.InteropServices.Marshal]::Copy($data.Scan0, $pixels, 0, $pixels.Length)
    }
    finally {
        $Bitmap.UnlockBits($data)
    }

    $stream = New-Object System.IO.MemoryStream
    $writer = New-Object System.IO.BinaryWriter($stream)

    try {
        # BITMAPINFOHEADER.
        $writer.Write([int]40)
        $writer.Write([int]$size)
        $writer.Write([int]($size * 2))
        $writer.Write([int16]1)
        $writer.Write([int16]32)
        $writer.Write([int]0)
        $writer.Write([int]($size * $size * 4))
        $writer.Write([int]0)
        $writer.Write([int]0)
        $writer.Write([int]0)
        $writer.Write([int]0)

        # XOR pixels, bottom-up.
        for ($y = $size - 1; $y -ge 0; $y--) {
            $writer.Write($pixels, $y * $stride, $size * 4)
        }

        # AND mask (opaque).
        $maskRow = [int]([Math]::Ceiling($size / 32.0) * 4)
        $mask = New-Object byte[] ($maskRow * $size)
        $writer.Write($mask, 0, $mask.Length)
        $writer.Flush()

        return $stream.ToArray()
    }
    finally {
        $writer.Dispose()
        $stream.Dispose()
    }
}

$sizes = @(16, 20, 24, 32, 40, 48, 64, 128, 256)
$images = @()

foreach ($size in $sizes) {
    $bitmap = New-YmIconBitmap -Size $size
    try {
        $bytes = Get-YmIconDib -Bitmap $bitmap
        $images += [pscustomobject]@{
            Size  = $size
            Bytes = $bytes
        }
    }
    finally {
        $bitmap.Dispose()
    }
}

$headerSize = 6 + (16 * $images.Count)
$offset = $headerSize

$outDir = Split-Path -Parent $OutPath
if (-not (Test-Path -LiteralPath $outDir)) {
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
}

$stream = New-Object System.IO.MemoryStream
$writer = New-Object System.IO.BinaryWriter($stream)

try {
    $writer.Write([int16]0)
    $writer.Write([int16]1)
    $writer.Write([int16]$images.Count)

    foreach ($image in $images) {
        $dimension = if ($image.Size -ge 256) { 0 } else { $image.Size }
        $writer.Write([byte]$dimension)
        $writer.Write([byte]$dimension)
        $writer.Write([byte]0)
        $writer.Write([byte]0)
        $writer.Write([int16]1)
        $writer.Write([int16]32)
        $writer.Write([int]$image.Bytes.Length)
        $writer.Write([int]$offset)
        $offset += $image.Bytes.Length
    }

    foreach ($image in $images) {
        $writer.Write($image.Bytes, 0, $image.Bytes.Length)
    }

    $writer.Flush()
    [System.IO.File]::WriteAllBytes($OutPath, $stream.ToArray())
}
finally {
    $writer.Dispose()
    $stream.Dispose()
}

Write-Host "Icon written: $OutPath"
