# YANDEX MUSIC MINI - the compact always-on-top player window.
# Uses only Windows PowerShell, WinForms and the Windows media session (SMTC).

[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$PSScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

. (Join-Path $PSScriptRoot 'common.ps1')
. (Join-Path $PSScriptRoot 'smtc.ps1')

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

[System.Windows.Forms.Application]::EnableVisualStyles()
try {
    [System.Windows.Forms.Application]::SetHighDpiMode([System.Windows.Forms.HighDpiMode]::PerMonitorV2)
}
catch {
    # Older .NET versions do not have SetHighDpiMode.
}

if (-not ('YmNative' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

public static class YmNative
{
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern IntPtr FindWindow(string lpClassName, string lpWindowName);

    [DllImport("user32.dll")]
    public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);

    [DllImport("user32.dll")]
    public static extern bool SetForegroundWindow(IntPtr hWnd);

    [DllImport("user32.dll")]
    public static extern bool ReleaseCapture();

    [DllImport("user32.dll")]
    public static extern IntPtr SendMessage(IntPtr hWnd, int msg, IntPtr wParam, IntPtr lParam);

    [DllImport("dwmapi.dll")]
    public static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    public static extern int SetCurrentProcessExplicitAppUserModelID(string appID);
}
'@
}

try {
    [YmNative]::SetCurrentProcessExplicitAppUserModelID('Platonov.YandexMusicMini') | Out-Null
}
catch {
    # Cosmetic only.
}

trap {
    Write-YmLog "UI ERROR: $($_.Exception.Message)`n$($_.ScriptStackTrace)"
    Show-YmFatalError "Не удалось запустить мини-плеер.`n$($_.Exception.Message)"
    exit 1
}

# ---------------------------------------------------------------------------
# Single instance: focus the existing window instead of opening a second one.
# ---------------------------------------------------------------------------

$createdNew = $false
$script:Mutex = New-Object System.Threading.Mutex(
    $true,
    'Local\YandexMusicMini.SingleInstance',
    [ref]$createdNew
)

if (-not $createdNew) {
    $handle = [YmNative]::FindWindow([NullString]::Value, $script:YmWindowTitle)
    if ($handle -ne [IntPtr]::Zero) {
        [YmNative]::ShowWindow($handle, 9) | Out-Null
        [YmNative]::SetForegroundWindow($handle) | Out-Null
    }
    try { $script:Mutex.Dispose() } catch { }
    exit 0
}

# ---------------------------------------------------------------------------
# Palette, fonts and drawing helpers.
# ---------------------------------------------------------------------------

$script:C_Back        = [System.Drawing.Color]::FromArgb(15, 15, 20)
$script:C_Card        = [System.Drawing.Color]::FromArgb(24, 24, 31)
$script:C_Hover       = [System.Drawing.Color]::FromArgb(33, 33, 42)
$script:C_HoverSoft   = [System.Drawing.Color]::FromArgb(27, 27, 35)
$script:C_Border      = [System.Drawing.Color]::FromArgb(43, 43, 54)
$script:C_Text        = [System.Drawing.Color]::FromArgb(245, 245, 248)
$script:C_Muted       = [System.Drawing.Color]::FromArgb(185, 185, 198)
$script:C_Dim         = [System.Drawing.Color]::FromArgb(116, 116, 132)
$script:C_Accent      = [System.Drawing.Color]::FromArgb(255, 204, 0)
$script:C_AccentHover = [System.Drawing.Color]::FromArgb(255, 214, 51)
$script:C_AccentDown  = [System.Drawing.Color]::FromArgb(228, 181, 0)
$script:C_Track       = [System.Drawing.Color]::FromArgb(44, 44, 56)
$script:C_CloseHover  = [System.Drawing.Color]::FromArgb(66, 29, 37)
$script:C_CloseFore   = [System.Drawing.Color]::FromArgb(255, 124, 140)
$script:C_Black       = [System.Drawing.Color]::FromArgb(12, 12, 14)

$script:F_Brand     = [System.Drawing.Font]::new('Segoe UI Semibold', 8.0, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Point)
$script:F_Source    = [System.Drawing.Font]::new('Segoe UI', 8.0, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)
$script:F_Title     = [System.Drawing.Font]::new('Segoe UI Semibold', 12.5, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)
$script:F_Artist    = [System.Drawing.Font]::new('Segoe UI', 9.75, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)
$script:F_Album     = [System.Drawing.Font]::new('Segoe UI', 8.25, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)
$script:F_Time      = [System.Drawing.Font]::new('Segoe UI', 7.5, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)
$script:F_Play      = [System.Drawing.Font]::new('Segoe MDL2 Assets', 13.5, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)
$script:F_Transport = [System.Drawing.Font]::new('Segoe MDL2 Assets', 11.5, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)
$script:F_Header    = [System.Drawing.Font]::new('Segoe MDL2 Assets', 8.5, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)

$script:GlyphFormat = New-Object System.Drawing.StringFormat
$script:GlyphFormat.Alignment = [System.Drawing.StringAlignment]::Center
$script:GlyphFormat.LineAlignment = [System.Drawing.StringAlignment]::Center
$script:GlyphFormat.FormatFlags = [System.Drawing.StringFormatFlags]::NoWrap

$script:BrushText    = New-Object System.Drawing.SolidBrush($script:C_Text)
$script:BrushMuted   = New-Object System.Drawing.SolidBrush($script:C_Muted)
$script:BrushDim     = New-Object System.Drawing.SolidBrush($script:C_Dim)
$script:BrushAccent  = New-Object System.Drawing.SolidBrush($script:C_Accent)
$script:BrushBlack   = New-Object System.Drawing.SolidBrush($script:C_Black)
$script:BrushTrack   = New-Object System.Drawing.SolidBrush($script:C_Track)
$script:BrushHover   = New-Object System.Drawing.SolidBrush($script:C_Hover)
$script:BrushHoverSoft = New-Object System.Drawing.SolidBrush($script:C_HoverSoft)
$script:BrushCloseHover = New-Object System.Drawing.SolidBrush($script:C_CloseHover)

function New-YmRoundPath {
    param(
        [float]$X,
        [float]$Y,
        [float]$Width,
        [float]$Height,
        [float]$Radius
    )

    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    if ($Radius -le 0 -or $Width -le 0 -or $Height -le 0) {
        $path.AddRectangle([System.Drawing.RectangleF]::new($X, $Y, $Width, $Height))
        return $path
    }

    $diameter = $Radius * 2
    if ($diameter -gt $Width) { $diameter = $Width }
    if ($diameter -gt $Height) { $diameter = $Height }
    $radius = $diameter / 2

    $path.AddArc($X, $Y, $diameter, $diameter, 180, 90)
    $path.AddArc($X + $Width - $diameter, $Y, $diameter, $diameter, 270, 90)
    $path.AddArc($X + $Width - $diameter, $Y + $Height - $diameter, $diameter, $diameter, 0, 90)
    $path.AddArc($X, $Y + $Height - $diameter, $diameter, $diameter, 90, 90)
    $path.CloseFigure()
    return $path
}

function New-YmCoverBitmap {
    param(
        [System.Drawing.Image]$Source,
        [int]$Size = 88,
        [float]$Radius = 10
    )

    if ($Size -lt 8) { $Size = 8 }

    $bitmap = [System.Drawing.Bitmap]::new(
        $Size,
        $Size,
        [System.Drawing.Imaging.PixelFormat]::Format32bppArgb
    )
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $path = New-YmRoundPath 0 0 $Size $Size $Radius
    $border = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(34, 255, 255, 255), 1)

    try {
        $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $graphics.SetClip($path)

        if ($Source -and $Source.Width -gt 0 -and $Source.Height -gt 0) {
            $side = [Math]::Min($Source.Width, $Source.Height)
            $sx = [int](($Source.Width - $side) / 2)
            $sy = [int](($Source.Height - $side) / 2)
            $sourceRect = [System.Drawing.Rectangle]::new($sx, $sy, [int]$side, [int]$side)
            $destRect = [System.Drawing.Rectangle]::new(0, 0, $Size, $Size)
            $graphics.DrawImage(
                $Source,
                $destRect,
                $sourceRect,
                [System.Drawing.GraphicsUnit]::Pixel
            )
        }
        else {
            $graphics.Clear($script:C_Card)
            $glow = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(20, 255, 204, 0))
            $glowSize = $Size * 0.78
            $graphics.FillEllipse($glow, ($Size - $glowSize) / 2, ($Size - $glowSize) / 2, $glowSize, $glowSize)
            $glow.Dispose()

            $noteFont = [System.Drawing.Font]::new('Segoe UI Symbol', [float]($Size * 0.34), [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Point)
            $noteBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(125, 255, 204, 0))
            $noteRect = [System.Drawing.RectangleF]::new(0, 0, $Size, $Size)
            $graphics.DrawString([string][char]0x266B, $noteFont, $noteBrush, $noteRect, $script:GlyphFormat)
            $noteFont.Dispose()
            $noteBrush.Dispose()
        }

        $graphics.ResetClip()
        $graphics.DrawPath($border, $path)
    }
    finally {
        $border.Dispose()
        $path.Dispose()
        $graphics.Dispose()
    }

    return $bitmap
}

function Format-YmTime {
    param([double]$Seconds)

    if ([double]::IsNaN($Seconds) -or [double]::IsInfinity($Seconds) -or $Seconds -lt 0) {
        return '0:00'
    }

    $span = [TimeSpan]::FromSeconds([Math]::Floor($Seconds))
    if ($span.TotalHours -ge 1) {
        return ('{0}:{1:00}:{2:00}' -f [int]$span.TotalHours, $span.Minutes, $span.Seconds)
    }
    return ('{0}:{1:00}' -f $span.Minutes, $span.Seconds)
}

# ---------------------------------------------------------------------------
# Player state.
# ---------------------------------------------------------------------------

$script:Settings          = Get-YmSettings
$script:CurrentSession    = $null
$script:CurrentTrackKey   = ''
$script:CurrentArtKey     = ''
$script:ArtCache          = @{}
$script:ArtOrder          = [System.Collections.Generic.List[string]]::new()
$script:DurationSeconds   = 0.0
$script:PositionSeconds   = 0.0
$script:ProgressRatio     = 0.0
$script:ProgressHover     = $false
$script:Seeking           = $false
$script:SeekRatio         = 0.0
$script:IsPlaying         = $false
$script:HasSession        = $false
$script:PlayGlyph         = [string][char]0xE768
$script:EmptyKey          = ''
$script:LastError         = ''
$script:Updating          = $false
$script:ArtRetryAt        = [DateTime]::MinValue
$script:TimelineBase      = 0.0
$script:TimelineBaseAt    = [DateTime]::UtcNow
$script:TimelineTrackKey  = ''
$script:TimelineLastSource = -1.0
$script:TimelineWasPlaying = $false
$script:PlayHover         = $false
$script:PlayPressed       = $false

$script:PlaceholderCover = New-YmCoverBitmap -Source $null -Size 88 -Radius 10

# ---------------------------------------------------------------------------
# Window and controls.
# ---------------------------------------------------------------------------

$script:Form = New-Object System.Windows.Forms.Form
$script:Form.Text = $script:YmWindowTitle
$script:Form.FormBorderStyle = [System.Windows.Forms.FormBorderStyle]::None
$script:Form.StartPosition = [System.Windows.Forms.FormStartPosition]::Manual
$script:Form.ClientSize = [System.Drawing.Size]::new(380, 210)
$script:Form.BackColor = $script:C_Back
$script:Form.ForeColor = $script:C_Text
$script:Form.Font = $script:F_Source
$script:Form.MaximizeBox = $false
$script:Form.MinimizeBox = $false
$script:Form.ShowInTaskbar = $true
$script:Form.KeyPreview = $true
$script:Form.TopMost = [bool]$script:Settings.Topmost
$script:Form.AutoScaleMode = [System.Windows.Forms.AutoScaleMode]::Dpi
$script:Form.AutoScaleDimensions = [System.Drawing.SizeF]::new(96, 96)

$iconPath = Join-Path $PSScriptRoot 'assets\ymusic.ico'
if (Test-Path -LiteralPath $iconPath -PathType Leaf) {
    try {
        $script:AppIcon = New-Object System.Drawing.Icon($iconPath)
        $script:Form.Icon = $script:AppIcon
    }
    catch {
        Write-YmLog "Could not load the application icon: $($_.Exception.Message)"
    }
}

$script:ToolTip = New-Object System.Windows.Forms.ToolTip
$script:ToolTip.InitialDelay = 350
$script:ToolTip.ReshowDelay = 80
$script:ToolTip.AutoPopDelay = 9000
$script:ToolTip.ShowAlways = $true

$script:StatusDot = New-Object System.Windows.Forms.Panel
$script:StatusDot.Location = [System.Drawing.Point]::new(16, 15)
$script:StatusDot.Size = [System.Drawing.Size]::new(10, 10)
$script:StatusDot.BackColor = $script:C_Back
$script:StatusDot.Add_Paint({
    param($sender, $eventArgs)

    $graphics = $eventArgs.Graphics
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias

    $glowColor = $script:C_Dim
    if ($script:HasSession) {
        if ($script:IsPlaying) { $glowColor = $script:C_Accent }
        else { $glowColor = $script:C_Muted }
    }

    $glow = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(36, $glowColor))
    $graphics.FillEllipse($glow, 0, 0, $sender.Width, $sender.Height)
    $glow.Dispose()

    $dot = New-Object System.Drawing.SolidBrush($glowColor)
    $graphics.FillEllipse($dot, 2, 2, $sender.Width - 4, $sender.Height - 4)
    $dot.Dispose()
})

$script:BrandLabel = New-Object System.Windows.Forms.Label
$script:BrandLabel.Text = 'ЯНДЕКС МУЗЫКА'
$script:BrandLabel.Location = [System.Drawing.Point]::new(32, 10)
$script:BrandLabel.Size = [System.Drawing.Size]::new(124, 18)
$script:BrandLabel.Font = $script:F_Brand
$script:BrandLabel.ForeColor = $script:C_Accent
$script:BrandLabel.BackColor = $script:C_Back
$script:BrandLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleLeft
$script:BrandLabel.UseMnemonic = $false

$script:SourceLabel = New-Object System.Windows.Forms.Label
$script:SourceLabel.Text = 'мини-плеер'
$script:SourceLabel.Location = [System.Drawing.Point]::new(156, 10)
$script:SourceLabel.Size = [System.Drawing.Size]::new(102, 18)
$script:SourceLabel.Font = $script:F_Source
$script:SourceLabel.ForeColor = $script:C_Dim
$script:SourceLabel.BackColor = $script:C_Back
$script:SourceLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleLeft
$script:SourceLabel.AutoEllipsis = $true
$script:SourceLabel.UseMnemonic = $false

function Invoke-YmUiAction {
    param([string]$Action)

    switch ($Action) {
        'Pin' {
            Set-YmTopmost -On (-not $script:Form.TopMost)
        }
        'Open' {
            try {
                $script:ArtistLabel.Text = 'Открываю Яндекс Музыку…'
                [void](Show-YmSource)
            }
            catch {
                Write-YmLog "Could not open Yandex Music: $($_.Exception.Message)"
                $script:ArtistLabel.Text = 'Не удалось открыть Яндекс Музыку'
            }
            Update-YmPlayer
        }
        'Web' {
            try {
                $script:ArtistLabel.Text = 'Открываю веб-плеер…'
                [void](Show-YmSource -ForceWeb)
            }
            catch {
                Write-YmLog "Could not open the web player: $($_.Exception.Message)"
            }
            Update-YmPlayer
        }
        'Minimize' {
            $script:Form.WindowState = [System.Windows.Forms.FormWindowState]::Minimized
        }
        'Close' {
            $script:Form.Close()
        }
        'PlayPause' {
            if ($script:CurrentSession) {
                Send-YmMediaCommand -Command 'PlayPause'
            }
            else {
                Invoke-YmUiAction 'Open'
            }
        }
        'Next' {
            if ($script:CurrentSession) { Send-YmMediaCommand -Command 'Next' }
        }
        'Previous' {
            if ($script:CurrentSession) { Send-YmMediaCommand -Command 'Previous' }
        }
        'Refresh' {
            Update-YmPlayer
        }
    }
}

function New-YmGlyphPanel {
    param(
        [string]$Glyph,
        [int]$X,
        [int]$Y,
        [int]$Width,
        [int]$Height,
        [double]$FontSize,
        [string]$Tip,
        [string]$Action,
        [object]$HoverBack = $null,
        [object]$HoverFore = $null,
        [int]$Radius = 7
    )

    $panel = New-Object System.Windows.Forms.Panel
    $panel.Location = [System.Drawing.Point]::new($X, $Y)
    $panel.Size = [System.Drawing.Size]::new($Width, $Height)
    $panel.BackColor = $script:C_Back
    $panel.Cursor = [System.Windows.Forms.Cursors]::Hand

    if ($null -eq $HoverBack) { $HoverBack = $script:C_Hover }
    if ($null -eq $HoverFore) { $HoverFore = [System.Drawing.Color]::Empty }

    $font = [System.Drawing.Font]::new(
        'Segoe MDL2 Assets',
        [float]$FontSize,
        [System.Drawing.FontStyle]::Regular,
        [System.Drawing.GraphicsUnit]::Point
    )

    $panel.Tag = @{
        Glyph     = $Glyph
        Hover     = $false
        Active    = $false
        Action    = $Action
        HoverBack = [System.Drawing.Color]$HoverBack
        HoverFore = [System.Drawing.Color]$HoverFore
        Radius    = $Radius
        Font      = $font
    }

    $panel.Add_Paint({
        param($sender, $eventArgs)

        $graphics = $eventArgs.Graphics
        $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $tag = $sender.Tag

        if ($tag.Hover) {
            $path = New-YmRoundPath 0.5 0.5 ($sender.Width - 1) ($sender.Height - 1) $tag.Radius
            $brush = New-Object System.Drawing.SolidBrush($tag.HoverBack)
            $graphics.FillPath($brush, $path)
            $brush.Dispose()
            $path.Dispose()
        }

        $color = $script:C_Muted
        if ($tag.Hover -and $tag.HoverFore -ne [System.Drawing.Color]::Empty) {
            $color = $tag.HoverFore
        }
        if ($tag.Active) {
            $color = $script:C_Accent
        }

        $brush = New-Object System.Drawing.SolidBrush($color)
        $rect = [System.Drawing.RectangleF]::new(0, 0, $sender.Width, $sender.Height)
        $graphics.DrawString($tag.Glyph, $tag.Font, $brush, $rect, $script:GlyphFormat)
        $brush.Dispose()
    })

    $panel.Add_MouseEnter({
        param($sender, $eventArgs)
        $sender.Tag.Hover = $true
        $sender.Invalidate()
    })

    $panel.Add_MouseLeave({
        param($sender, $eventArgs)
        $sender.Tag.Hover = $false
        $sender.Invalidate()
    })

    $panel.Add_MouseUp({
        param($sender, $eventArgs)
        if ($eventArgs.Button -eq [System.Windows.Forms.MouseButtons]::Left) {
            Invoke-YmUiAction $sender.Tag.Action
        }
    })

    $script:ToolTip.SetToolTip($panel, $Tip)
    return $panel
}

$script:PinPanel = New-YmGlyphPanel `
    -Glyph ([string][char]0xE718) `
    -X 264 -Y 6 -Width 24 -Height 24 `
    -FontSize 8.5 -Tip 'Поверх всех окон' -Action 'Pin'

$script:OpenPanel = New-YmGlyphPanel `
    -Glyph ([string][char]0xE8A7) `
    -X 290 -Y 6 -Width 24 -Height 24 `
    -FontSize 8.5 -Tip 'Открыть Яндекс Музыку' -Action 'Open'

$script:MinimizePanel = New-YmGlyphPanel `
    -Glyph ([string][char]0xE921) `
    -X 316 -Y 6 -Width 24 -Height 24 `
    -FontSize 8.5 -Tip 'Свернуть' -Action 'Minimize'

$script:ClosePanel = New-YmGlyphPanel `
    -Glyph ([string][char]0xE8BB) `
    -X 342 -Y 6 -Width 24 -Height 24 `
    -FontSize 8.5 -Tip 'Закрыть' -Action 'Close' `
    -HoverBack $script:C_CloseHover -HoverFore $script:C_CloseFore

$script:Picture = New-Object System.Windows.Forms.PictureBox
$script:Picture.Location = [System.Drawing.Point]::new(16, 38)
$script:Picture.Size = [System.Drawing.Size]::new(88, 88)
$script:Picture.SizeMode = [System.Windows.Forms.PictureBoxSizeMode]::StretchImage
$script:Picture.BackColor = $script:C_Back
$script:Picture.Cursor = [System.Windows.Forms.Cursors]::Hand
$script:Picture.Image = $script:PlaceholderCover
$script:Picture.Add_Click({ Invoke-YmUiAction 'Open' })
$script:ToolTip.SetToolTip($script:Picture, 'Открыть Яндекс Музыку')

$script:TitleLabel = New-Object System.Windows.Forms.Label
$script:TitleLabel.Text = 'Подключение…'
$script:TitleLabel.Location = [System.Drawing.Point]::new(116, 40)
$script:TitleLabel.Size = [System.Drawing.Size]::new(248, 26)
$script:TitleLabel.Font = $script:F_Title
$script:TitleLabel.ForeColor = $script:C_Text
$script:TitleLabel.BackColor = $script:C_Back
$script:TitleLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleLeft
$script:TitleLabel.AutoEllipsis = $true
$script:TitleLabel.UseMnemonic = $false
$script:TitleLabel.Cursor = [System.Windows.Forms.Cursors]::Hand
$script:TitleLabel.Add_DoubleClick({ Invoke-YmUiAction 'Open' })

$script:ArtistLabel = New-Object System.Windows.Forms.Label
$script:ArtistLabel.Text = 'Ищу активную медиасессию'
$script:ArtistLabel.Location = [System.Drawing.Point]::new(116, 69)
$script:ArtistLabel.Size = [System.Drawing.Size]::new(248, 20)
$script:ArtistLabel.Font = $script:F_Artist
$script:ArtistLabel.ForeColor = $script:C_Muted
$script:ArtistLabel.BackColor = $script:C_Back
$script:ArtistLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleLeft
$script:ArtistLabel.AutoEllipsis = $true
$script:ArtistLabel.UseMnemonic = $false

$script:AlbumLabel = New-Object System.Windows.Forms.Label
$script:AlbumLabel.Text = ''
$script:AlbumLabel.Location = [System.Drawing.Point]::new(116, 91)
$script:AlbumLabel.Size = [System.Drawing.Size]::new(248, 18)
$script:AlbumLabel.Font = $script:F_Album
$script:AlbumLabel.ForeColor = $script:C_Dim
$script:AlbumLabel.BackColor = $script:C_Back
$script:AlbumLabel.TextAlign = [System.Drawing.ContentAlignment]::MiddleLeft
$script:AlbumLabel.AutoEllipsis = $true
$script:AlbumLabel.UseMnemonic = $false

$script:Progress = New-Object System.Windows.Forms.Panel
$script:Progress.Location = [System.Drawing.Point]::new(16, 134)
$script:Progress.Size = [System.Drawing.Size]::new(348, 14)
$script:Progress.BackColor = $script:C_Back
$script:Progress.Cursor = [System.Windows.Forms.Cursors]::Hand

function Get-YmProgressRatio {
    param([int]$X)

    $width = $script:Progress.Width
    if ($width -le 0) { return 0.0 }
    $ratio = [double]$X / [double]$width
    if ($ratio -lt 0) { return 0.0 }
    if ($ratio -gt 1) { return 1.0 }
    return $ratio
}

function Update-YmTimeLabels {
    if ($script:Seeking) {
        $left = Format-YmTime ($script:SeekRatio * $script:DurationSeconds)
    }
    elseif ($script:HasSession) {
        $left = Format-YmTime $script:PositionSeconds
    }
    else {
        $left = '--:--'
    }

    if ($script:HasSession -and $script:DurationSeconds -gt 0) {
        $right = Format-YmTime $script:DurationSeconds
    }
    elseif ($script:HasSession) {
        $right = '—'
    }
    else {
        $right = '--:--'
    }

    $script:TimeLeft.Text = $left
    $script:TimeRight.Text = $right
}

$script:Progress.Add_Paint({
    param($sender, $eventArgs)

    $graphics = $eventArgs.Graphics
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias

    $width = $sender.Width
    $barY = 5
    $barHeight = 4
    $radius = 2

    $trackPath = New-YmRoundPath 0 $barY $width $barHeight $radius
    $graphics.FillPath($script:BrushTrack, $trackPath)
    $trackPath.Dispose()

    $ratio = $script:ProgressRatio
    if ($script:Seeking) { $ratio = $script:SeekRatio }
    if ($ratio -lt 0) { $ratio = 0 }
    if ($ratio -gt 1) { $ratio = 1 }

    $fillWidth = $width * $ratio
    if ($fillWidth -gt 0.5) {
        $fillPath = New-YmRoundPath 0 $barY $fillWidth $barHeight $radius
        $graphics.FillPath($script:BrushAccent, $fillPath)
        $fillPath.Dispose()
    }

    if (($script:ProgressHover -or $script:Seeking) -and $script:HasSession -and $script:DurationSeconds -gt 0) {
        $knobSize = 10
        $knobX = ($width * $ratio) - ($knobSize / 2)
        if ($knobX -lt 0) { $knobX = 0 }
        if ($knobX -gt ($width - $knobSize)) { $knobX = $width - $knobSize }
        $graphics.FillEllipse($script:BrushAccent, $knobX, ($barY + ($barHeight - $knobSize) / 2), $knobSize, $knobSize)
    }
})

$script:Progress.Add_MouseEnter({
    param($sender, $eventArgs)
    $script:ProgressHover = $true
    $sender.Invalidate()
})

$script:Progress.Add_MouseLeave({
    param($sender, $eventArgs)
    if (-not $script:Seeking) {
        $script:ProgressHover = $false
        $sender.Invalidate()
    }
})

$script:Progress.Add_MouseDown({
    param($sender, $eventArgs)

    if ($eventArgs.Button -ne [System.Windows.Forms.MouseButtons]::Left) { return }
    if (-not $script:HasSession -or $script:DurationSeconds -le 0) { return }

    $script:Seeking = $true
    $script:SeekRatio = Get-YmProgressRatio -X $eventArgs.X
    Update-YmTimeLabels
    $sender.Invalidate()
})

$script:Progress.Add_MouseMove({
    param($sender, $eventArgs)

    if (-not $script:Seeking) { return }
    if (($eventArgs.Button -band [System.Windows.Forms.MouseButtons]::Left) -eq 0) { return }

    $script:SeekRatio = Get-YmProgressRatio -X $eventArgs.X
    Update-YmTimeLabels
    $sender.Invalidate()
})

$script:Progress.Add_MouseUp({
    param($sender, $eventArgs)

    if ($eventArgs.Button -ne [System.Windows.Forms.MouseButtons]::Left) { return }
    if (-not $script:Seeking) { return }

    $ratio = Get-YmProgressRatio -X $eventArgs.X
    $target = $ratio * $script:DurationSeconds
    $script:Seeking = $false
    $script:SeekRatio = 0
    Seek-YmTo -Seconds $target
    $sender.Invalidate()
})

$script:TimeLeft = New-Object System.Windows.Forms.Label
$script:TimeLeft.Text = '--:--'
$script:TimeLeft.Location = [System.Drawing.Point]::new(16, 147)
$script:TimeLeft.Size = [System.Drawing.Size]::new(100, 14)
$script:TimeLeft.Font = $script:F_Time
$script:TimeLeft.ForeColor = $script:C_Dim
$script:TimeLeft.BackColor = $script:C_Back
$script:TimeLeft.TextAlign = [System.Drawing.ContentAlignment]::MiddleLeft
$script:TimeLeft.UseMnemonic = $false

$script:TimeRight = New-Object System.Windows.Forms.Label
$script:TimeRight.Text = '--:--'
$script:TimeRight.Location = [System.Drawing.Point]::new(264, 147)
$script:TimeRight.Size = [System.Drawing.Size]::new(100, 14)
$script:TimeRight.Font = $script:F_Time
$script:TimeRight.ForeColor = $script:C_Dim
$script:TimeRight.BackColor = $script:C_Back
$script:TimeRight.TextAlign = [System.Drawing.ContentAlignment]::MiddleRight
$script:TimeRight.UseMnemonic = $false

$script:PrevPanel = New-YmGlyphPanel `
    -Glyph ([string][char]0xE892) `
    -X 124 -Y 166 -Width 34 -Height 34 `
    -FontSize 11.5 -Tip 'Предыдущий трек' -Action 'Previous' `
    -HoverFore $script:C_Text -Radius 9

$script:NextPanel = New-YmGlyphPanel `
    -Glyph ([string][char]0xE893) `
    -X 222 -Y 166 -Width 34 -Height 34 `
    -FontSize 11.5 -Tip 'Следующий трек' -Action 'Next' `
    -HoverFore $script:C_Text -Radius 9

$script:PlayPanel = New-Object System.Windows.Forms.Panel
$script:PlayPanel.Location = [System.Drawing.Point]::new(169, 162)
$script:PlayPanel.Size = [System.Drawing.Size]::new(42, 42)
$script:PlayPanel.BackColor = $script:C_Back
$script:PlayPanel.Cursor = [System.Windows.Forms.Cursors]::Hand
$script:PlayPanel.Tag = @{}
$script:PlayPanel.Add_Paint({
    param($sender, $eventArgs)

    $graphics = $eventArgs.Graphics
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias

    $color = $script:C_Accent
    if ($script:PlayPressed) { $color = $script:C_AccentDown }
    elseif ($script:PlayHover) { $color = $script:C_AccentHover }

    $brush = New-Object System.Drawing.SolidBrush($color)
    $graphics.FillEllipse($brush, 0, 0, $sender.Width - 1, $sender.Height - 1)
    $brush.Dispose()

    $rect = [System.Drawing.RectangleF]::new(0, 0, $sender.Width, $sender.Height)
    $graphics.DrawString($script:PlayGlyph, $script:F_Play, $script:BrushBlack, $rect, $script:GlyphFormat)
})

$script:PlayPanel.Add_MouseEnter({
    param($sender, $eventArgs)
    $script:PlayHover = $true
    $sender.Invalidate()
})

$script:PlayPanel.Add_MouseLeave({
    param($sender, $eventArgs)
    $script:PlayHover = $false
    $script:PlayPressed = $false
    $sender.Invalidate()
})

$script:PlayPanel.Add_MouseDown({
    param($sender, $eventArgs)
    if ($eventArgs.Button -eq [System.Windows.Forms.MouseButtons]::Left) {
        $script:PlayPressed = $true
        $sender.Invalidate()
    }
})

$script:PlayPanel.Add_MouseUp({
    param($sender, $eventArgs)
    if ($eventArgs.Button -ne [System.Windows.Forms.MouseButtons]::Left) { return }
    $script:PlayPressed = $false
    $sender.Invalidate()
    Invoke-YmUiAction 'PlayPause'
})

$script:ToolTip.SetToolTip($script:PlayPanel, 'Воспроизвести')

# ---------------------------------------------------------------------------
# Context menu.
# ---------------------------------------------------------------------------

$script:Menu = New-Object System.Windows.Forms.ContextMenuStrip
$script:Menu.ShowImageMargin = $false
$script:Menu.BackColor = $script:C_Card
$script:Menu.ForeColor = $script:C_Text

$openItem = New-Object System.Windows.Forms.ToolStripMenuItem('Открыть Яндекс Музыку')
$openItem.Add_Click({ Invoke-YmUiAction 'Open' })
[void]$script:Menu.Items.Add($openItem)

$webItem = New-Object System.Windows.Forms.ToolStripMenuItem('Открыть веб-плеер')
$webItem.Add_Click({ Invoke-YmUiAction 'Web' })
[void]$script:Menu.Items.Add($webItem)

[void]$script:Menu.Items.Add((New-Object System.Windows.Forms.ToolStripSeparator))

$script:TopmostItem = New-Object System.Windows.Forms.ToolStripMenuItem('Поверх всех окон')
$script:TopmostItem.Checked = $script:Form.TopMost
$script:TopmostItem.Add_Click({ Invoke-YmUiAction 'Pin' })
[void]$script:Menu.Items.Add($script:TopmostItem)

$refreshItem = New-Object System.Windows.Forms.ToolStripMenuItem('Обновить')
$refreshItem.Add_Click({ Invoke-YmUiAction 'Refresh' })
[void]$script:Menu.Items.Add($refreshItem)

[void]$script:Menu.Items.Add((New-Object System.Windows.Forms.ToolStripSeparator))

$exitItem = New-Object System.Windows.Forms.ToolStripMenuItem('Выход')
$exitItem.Add_Click({ Invoke-YmUiAction 'Close' })
[void]$script:Menu.Items.Add($exitItem)

$script:Menu.Add_Opening({
    $script:TopmostItem.Checked = $script:Form.TopMost
})

$script:Form.ContextMenuStrip = $script:Menu
$script:Picture.ContextMenuStrip = $script:Menu
$script:TitleLabel.ContextMenuStrip = $script:Menu
$script:ArtistLabel.ContextMenuStrip = $script:Menu
$script:AlbumLabel.ContextMenuStrip = $script:Menu
$script:Progress.ContextMenuStrip = $script:Menu

# ---------------------------------------------------------------------------
# Layout.
# ---------------------------------------------------------------------------

$script:Form.Controls.AddRange(@(
    $script:StatusDot,
    $script:BrandLabel,
    $script:SourceLabel,
    $script:PinPanel,
    $script:OpenPanel,
    $script:MinimizePanel,
    $script:ClosePanel,
    $script:Picture,
    $script:TitleLabel,
    $script:ArtistLabel,
    $script:AlbumLabel,
    $script:Progress,
    $script:TimeLeft,
    $script:TimeRight,
    $script:PrevPanel,
    $script:PlayPanel,
    $script:NextPanel
))

# ---------------------------------------------------------------------------
# Behaviour helpers.
# ---------------------------------------------------------------------------

function Add-YmDrag {
    param($Control)

    $Control.Add_MouseDown({
        param($sender, $eventArgs)

        if ($eventArgs.Button -ne [System.Windows.Forms.MouseButtons]::Left) { return }
        [YmNative]::ReleaseCapture() | Out-Null
        [YmNative]::SendMessage($script:Form.Handle, 0xA1, [IntPtr]0x2, [IntPtr]::Zero) | Out-Null
    })
}

Add-YmDrag -Control $script:Form
Add-YmDrag -Control $script:BrandLabel
Add-YmDrag -Control $script:SourceLabel

$script:BrandLabel.Add_DoubleClick({ Invoke-YmUiAction 'Open' })
$script:SourceLabel.Add_DoubleClick({ Invoke-YmUiAction 'Open' })

function Set-YmTopmost {
    param([bool]$On)

    $script:Form.TopMost = $On
    $script:PinPanel.Tag.Active = $On
    $script:PinPanel.Invalidate()
    $script:Settings.Topmost = $On
    Save-YmSettings -Settings $script:Settings
}

function Update-YmPlayButton {
    if (-not $script:HasSession) {
        $script:PlayGlyph = [string][char]0xE768
        $script:ToolTip.SetToolTip($script:PlayPanel, 'Открыть Яндекс Музыку')
    }
    elseif ($script:IsPlaying) {
        $script:PlayGlyph = [string][char]0xE769
        $script:ToolTip.SetToolTip($script:PlayPanel, 'Пауза')
    }
    else {
        $script:PlayGlyph = [string][char]0xE768
        $script:ToolTip.SetToolTip($script:PlayPanel, 'Воспроизвести')
    }

    $script:PlayPanel.Invalidate()
    $script:StatusDot.Invalidate()
}

function Set-YmEmptyState {
    param(
        [string]$Title,
        [string]$Hint
    )

    $script:HasSession = $false
    $script:CurrentSession = $null
    $script:TitleLabel.Text = $Title
    $script:ArtistLabel.Text = $Hint
    $script:AlbumLabel.Text = ''
    $script:SourceLabel.Text = 'мини-плеер'
    $script:Picture.Image = $script:PlaceholderCover
    $script:CurrentTrackKey = ''
    $script:CurrentArtKey = ''
    $script:DurationSeconds = 0
    $script:PositionSeconds = 0
    $script:ProgressRatio = 0
    $script:IsPlaying = $false
    $script:TimelineBase = 0
    $script:TimelineBaseAt = [DateTime]::UtcNow
    $script:TimelineTrackKey = ''
    $script:TimelineLastSource = -1
    $script:TimelineWasPlaying = $false
    $script:ToolTip.SetToolTip($script:Picture, 'Открыть Яндекс Музыку')
    $script:ToolTip.SetToolTip($script:TitleLabel, '')
    Update-YmTimeLabels
    Update-YmPlayButton
    $script:Progress.Invalidate()
}

function Set-YmArt {
    param(
        $Thumbnail,
        [string]$Key
    )

    if ($script:ArtCache.ContainsKey($Key)) {
        $script:Picture.Image = $script:ArtCache[$Key]
        $script:CurrentArtKey = $Key
        return $true
    }

    if (-not $Thumbnail) {
        $script:Picture.Image = $script:PlaceholderCover
        $script:CurrentArtKey = ''
        return $false
    }

    $raw = Get-YmThumbnailBitmap -Thumbnail $Thumbnail
    if (-not $raw) {
        $script:Picture.Image = $script:PlaceholderCover
        $script:CurrentArtKey = ''
        return $false
    }

    $rounded = $null
    try {
        $rounded = New-YmCoverBitmap -Source $raw -Size $script:Picture.Width -Radius 10
    }
    finally {
        $raw.Dispose()
    }

    if (-not $rounded) { return $false }

    $script:ArtCache[$Key] = $rounded
    $script:ArtOrder.Add($Key)

    while ($script:ArtCache.Count -gt 24 -and $script:ArtOrder.Count -gt 0) {
        $oldKey = $script:ArtOrder[0]
        if ($oldKey -eq $script:CurrentArtKey -or -not $script:ArtCache.ContainsKey($oldKey)) {
            break
        }
        $script:ArtOrder.RemoveAt(0)
        $script:ArtCache[$oldKey].Dispose()
        $script:ArtCache.Remove($oldKey)
    }

    $script:Picture.Image = $rounded
    $script:CurrentArtKey = $Key
    return $true
}

function Send-YmMediaCommand {
    param([ValidateSet('PlayPause', 'Next', 'Previous')][string]$Command)

    if (-not $script:CurrentSession) { return }

    try {
        $null = Invoke-YmMediaCommand -Session $script:CurrentSession -Command $Command

        if ($Command -eq 'PlayPause') {
            $script:IsPlaying = -not $script:IsPlaying
            Update-YmPlayButton
        }
    }
    catch {
        Write-YmLog "Media command failed ($Command): $($_.Exception.Message)"
        Reset-YmSmtcManager
    }

    Update-YmPlayer
}

function Seek-YmTo {
    param([double]$Seconds)

    if (-not $script:CurrentSession -or $script:DurationSeconds -le 0) { return }

    if ($Seconds -lt 0) { $Seconds = 0 }
    if ($Seconds -gt $script:DurationSeconds) { $Seconds = $script:DurationSeconds }

    try {
        $null = Set-YmMediaPosition -Session $script:CurrentSession -Seconds $Seconds
        $script:PositionSeconds = $Seconds
        $script:ProgressRatio = $Seconds / $script:DurationSeconds
    }
    catch {
        Write-YmLog "Could not seek: $($_.Exception.Message)"
    }

    Update-YmTimeLabels
    $script:Progress.Invalidate()
}

function Update-YmPlayer {
    if ($script:Updating) { return }
    if (-not $script:Form -or $script:Form.IsDisposed) { return }

    $script:Updating = $true
    try {
        $sessions = @(Get-YmSessions)
        $session = Select-YmSession -Sessions $sessions

        if (-not $session) {
            if ($script:EmptyKey -ne 'none') {
                Set-YmEmptyState `
                    -Title 'Яндекс Музыка не запущена' `
                    -Hint 'Нажмите ▶, чтобы открыть плеер'
                $script:EmptyKey = 'none'
            }
            return
        }

        $script:EmptyKey = ''

        $snapshot = Get-YmMediaSnapshot -Session $session
        if (-not $snapshot) {
            throw 'The media session returned no data.'
        }

        $script:LastError = ''
        $script:CurrentSession = $session
        $script:HasSession = $true
        $script:IsPlaying = $snapshot.IsPlaying
        $script:SourceLabel.Text = '· ' + $snapshot.Source

        if ($script:TitleLabel.Text -ne $snapshot.Title) {
            $script:TitleLabel.Text = $snapshot.Title
        }
        if ($script:ArtistLabel.Text -ne $snapshot.Artist) {
            $script:ArtistLabel.Text = $snapshot.Artist
        }
        if ($script:AlbumLabel.Text -ne $snapshot.Album) {
            $script:AlbumLabel.Text = $snapshot.Album
        }

        $tooltipText = $snapshot.Title
        if ($snapshot.Artist) { $tooltipText = "$($snapshot.Artist) — $($snapshot.Title)" }
        $script:ToolTip.SetToolTip($script:Picture, $tooltipText)
        $script:ToolTip.SetToolTip($script:TitleLabel, $tooltipText)

        $trackKey = '{0}|{1}|{2}|{3}' -f $snapshot.SourceId, $snapshot.Title, $snapshot.Artist, $snapshot.Album
        $isNewTrack = ($trackKey -ne $script:CurrentTrackKey)

        if ($isNewTrack) {
            $script:CurrentTrackKey = $trackKey
            $script:CurrentArtKey = ''
            [void](Set-YmArt -Thumbnail $snapshot.Thumbnail -Key $trackKey)
            $script:ArtRetryAt = [DateTime]::UtcNow.AddSeconds(3)
        }
        elseif (-not $script:CurrentArtKey -and $snapshot.Thumbnail) {
            if ([DateTime]::UtcNow -ge $script:ArtRetryAt) {
                [void](Set-YmArt -Thumbnail $snapshot.Thumbnail -Key $trackKey)
                $script:ArtRetryAt = [DateTime]::UtcNow.AddSeconds(3)
            }
        }

        $script:DurationSeconds = [double]$snapshot.Duration

        if (-not $script:Seeking) {
            $now = [DateTime]::UtcNow
            $playing = [bool]$snapshot.IsPlaying
            $sourcePosition = [double]$snapshot.Position
            $resetTimeline = $false

            if ($isNewTrack -or $script:TimelineTrackKey -ne $trackKey) { $resetTimeline = $true }
            if ($playing -and -not $script:TimelineWasPlaying) { $resetTimeline = $true }
            if (-not $playing) { $resetTimeline = $true }

            if ($resetTimeline) {
                $script:TimelineBase = $sourcePosition
                $script:TimelineBaseAt = $now
                $script:TimelineTrackKey = $trackKey
            }
            else {
                # Some players (including Yandex Music) refresh the SMTC timeline
                # only occasionally. Keep a local clock and resync only when the
                # source actually reports a different position.
                $sourceMoved = ([Math]::Abs($sourcePosition - $script:TimelineLastSource) -gt 0.05)
                $predicted = $script:TimelineBase + ($now - $script:TimelineBaseAt).TotalSeconds
                if ($sourceMoved -and ([Math]::Abs($sourcePosition - $predicted) -gt 2.5)) {
                    $script:TimelineBase = $sourcePosition
                    $script:TimelineBaseAt = $now
                }
            }

            $script:TimelineLastSource = $sourcePosition
            $script:TimelineWasPlaying = $playing

            if ($playing) {
                $script:PositionSeconds = $script:TimelineBase + ($now - $script:TimelineBaseAt).TotalSeconds
            }
            else {
                $script:PositionSeconds = $sourcePosition
            }

            if ($script:PositionSeconds -lt 0) { $script:PositionSeconds = 0 }
            if ($script:DurationSeconds -gt 0 -and $script:PositionSeconds -gt $script:DurationSeconds) {
                $script:PositionSeconds = $script:DurationSeconds
            }

            if ($script:DurationSeconds -gt 0) {
                $script:ProgressRatio = $script:PositionSeconds / $script:DurationSeconds
                if ($script:ProgressRatio -lt 0) { $script:ProgressRatio = 0 }
                if ($script:ProgressRatio -gt 1) { $script:ProgressRatio = 1 }
            }
            else {
                $script:ProgressRatio = 0
            }

            Update-YmTimeLabels
        }

        Update-YmPlayButton
        $script:Progress.Invalidate()
    }
    catch {
        $message = $_.Exception.Message
        if ($message -ne $script:LastError) {
            Write-YmLog "Media update failed: $message"
            $script:LastError = $message
        }
        Reset-YmSmtcManager
        if ($script:EmptyKey -ne 'error') {
            Set-YmEmptyState `
                -Title 'Нет доступа к медиасессии' `
                -Hint 'Запустите Яндекс Музыку и нажмите обновить'
            $script:EmptyKey = 'error'
        }
    }
    finally {
        $script:Updating = $false
    }
}

# ---------------------------------------------------------------------------
# Window position, rounded corners, painting, keyboard and timer.
# ---------------------------------------------------------------------------

$workingArea = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
$defaultX = $workingArea.Right - $script:Form.Width - 22
$defaultY = $workingArea.Bottom - $script:Form.Height - 22

$startX = $defaultX
$startY = $defaultY
if ($script:Settings.X -ne $null -and $script:Settings.Y -ne $null) {
    $candidate = [System.Drawing.Rectangle]::new(
        [int]$script:Settings.X,
        [int]$script:Settings.Y,
        $script:Form.Width,
        $script:Form.Height
    )
    $visible = $false
    foreach ($screen in [System.Windows.Forms.Screen]::AllScreens) {
        if ($screen.WorkingArea.IntersectsWith($candidate)) {
            $visible = $true
            break
        }
    }
    if ($visible) {
        $startX = [int]$script:Settings.X
        $startY = [int]$script:Settings.Y
    }
}

$script:Form.Location = [System.Drawing.Point]::new($startX, $startY)
$script:PinPanel.Tag.Active = $script:Form.TopMost
$script:PinPanel.Invalidate()

$script:Form.Add_Paint({
    param($sender, $eventArgs)

    $graphics = $eventArgs.Graphics
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $path = New-YmRoundPath 0.5 0.5 ($sender.Width - 1) ($sender.Height - 1) 12
    $pen = New-Object System.Drawing.Pen($script:C_Border, 1)
    $graphics.DrawPath($pen, $path)
    $pen.Dispose()
    $path.Dispose()
})

$script:Form.Add_Shown({
    $script:Form.Activate()

    if ([Environment]::OSVersion.Version.Build -ge 22000) {
        try {
            $preference = 2
            [YmNative]::DwmSetWindowAttribute($script:Form.Handle, 33, [ref]$preference, 4) | Out-Null
        }
        catch {
            # Windows 10 or an older build.
        }
    }
    else {
        $path = New-YmRoundPath 0 0 $script:Form.Width $script:Form.Height 12
        $script:Form.Region = New-Object System.Drawing.Region($path)
        $path.Dispose()
    }

    Update-YmPlayer
    $script:PollTimer.Start()
})

$script:Form.Add_KeyDown({
    param($sender, $eventArgs)

    switch ($eventArgs.KeyCode) {
        ([System.Windows.Forms.Keys]::Space) {
            Invoke-YmUiAction 'PlayPause'
            $eventArgs.SuppressKeyPress = $true
        }
        ([System.Windows.Forms.Keys]::Escape) {
            $script:Form.WindowState = [System.Windows.Forms.FormWindowState]::Minimized
            $eventArgs.SuppressKeyPress = $true
        }
        ([System.Windows.Forms.Keys]::Left) {
            if ($script:CurrentSession) {
                if ($eventArgs.Control) {
                    Invoke-YmUiAction 'Previous'
                }
                else {
                    Seek-YmTo -Seconds ($script:PositionSeconds - 5)
                }
            }
            $eventArgs.SuppressKeyPress = $true
        }
        ([System.Windows.Forms.Keys]::Right) {
            if ($script:CurrentSession) {
                if ($eventArgs.Control) {
                    Invoke-YmUiAction 'Next'
                }
                else {
                    Seek-YmTo -Seconds ($script:PositionSeconds + 5)
                }
            }
            $eventArgs.SuppressKeyPress = $true
        }
    }
})

$script:Form.Add_FormClosing({
    try {
        if ($script:PollTimer) { $script:PollTimer.Stop() }
        if ($script:Form.WindowState -eq [System.Windows.Forms.FormWindowState]::Normal) {
            $script:Settings.X = $script:Form.Location.X
            $script:Settings.Y = $script:Form.Location.Y
        }
        $script:Settings.Topmost = $script:Form.TopMost
        Save-YmSettings -Settings $script:Settings
    }
    catch {
        Write-YmLog "Could not save the window state: $($_.Exception.Message)"
    }
})

$script:PollTimer = New-Object System.Windows.Forms.Timer
$script:PollTimer.Interval = 1000
$script:PollTimer.Add_Tick({ Update-YmPlayer })

Write-YmLog 'Mini player window created.'
[System.Windows.Forms.Application]::Run($script:Form)

try { $script:Mutex.ReleaseMutex() } catch { }
try { $script:Mutex.Dispose() } catch { }
exit 0
