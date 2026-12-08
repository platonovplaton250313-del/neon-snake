# Windows System Media Transport Controls (SMTC) helpers.
# Reads the same media session that Windows shows when you press the media keys.

Add-Type -AssemblyName System.Runtime.WindowsRuntime
Add-Type -AssemblyName System.Drawing -ErrorAction SilentlyContinue

[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.IRandomAccessStreamWithContentType, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null

$script:YmAsTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() |
    Where-Object {
        $_.Name -eq 'AsTask' -and
        $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    } |
    Select-Object -First 1)

if (-not $script:YmAsTaskGeneric) {
    throw 'Windows media session support is not available on this system.'
}

$script:YmAsStreamForRead = [System.IO.WindowsRuntimeStreamExtensions].GetMethod(
    'AsStreamForRead',
    [type[]]@([Windows.Storage.Streams.IInputStream], [int])
)

function Wait-YmAsync {
    param(
        $Operation,
        [Type]$ResultType,
        [int]$TimeoutMs = 8000
    )

    $method = $script:YmAsTaskGeneric.MakeGenericMethod($ResultType)
    $task = $method.Invoke($null, @($Operation))

    if (-not $task.Wait($TimeoutMs)) {
        throw 'The Windows media operation timed out.'
    }

    return $task.Result
}

function Get-YmSmtcManager {
    if (-not $script:YmSmtcManager) {
        $operation = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()
        $script:YmSmtcManager = Wait-YmAsync `
            -Operation $operation `
            -ResultType ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]) `
            -TimeoutMs 8000
    }

    return $script:YmSmtcManager
}

function Reset-YmSmtcManager {
    $script:YmSmtcManager = $null
}

function Get-YmSessions {
    try {
        $manager = Get-YmSmtcManager
        return @($manager.GetSessions())
    }
    catch {
        Reset-YmSmtcManager
        return @()
    }
}

function Test-YmOfficialSource {
    param([string]$SourceId)

    if (-not $SourceId) { return $false }
    return [bool]($SourceId -match '(?i)музык|yandexmusic')
}

function Get-YmSessionScore {
    param($Session)

    $score = 0
    $sourceId = ''
    $status = ''

    try { $sourceId = [string]$Session.SourceAppUserModelId } catch { }
    try { $status = [string]$Session.GetPlaybackInfo().PlaybackStatus } catch { }

    if (Test-YmOfficialSource $sourceId) { $score += 200 }

    if ($status -eq 'Playing') { $score += 300 }
    elseif ($status -in @('Paused', 'Opened', 'Changing')) { $score += 50 }

    return $score
}

function Select-YmSession {
    param($Sessions)

    $best = $null
    $bestScore = -1

    foreach ($session in @($Sessions)) {
        if (-not $session) { continue }
        $score = Get-YmSessionScore -Session $session
        if ($score -gt $bestScore) {
            $best = $session
            $bestScore = $score
        }
    }

    return $best
}

function Get-YmSourceName {
    param([string]$SourceId)

    if (-not $SourceId) { return 'медиа' }
    if (Test-YmOfficialSource $SourceId) { return 'приложение' }
    if ($SourceId -match '(?i)yandexbrowser|yandex browser') { return 'Яндекс Браузер' }
    if ($SourceId -match '(?i)msedge') { return 'Edge' }
    if ($SourceId -match '(?i)chrome') { return 'Chrome' }
    if ($SourceId -match '(?i)opera') { return 'Opera' }
    if ($SourceId -match '(?i)firefox') { return 'Firefox' }

    try {
        $name = [System.IO.Path]::GetFileNameWithoutExtension(($SourceId -split '\\')[-1])
        if ($name) { return $name }
    }
    catch {
        # Fall through to the generic label.
    }

    return 'медиа'
}

function Get-YmMediaSnapshot {
    param($Session)

    if (-not $Session) { return $null }

    $properties = Wait-YmAsync `
        -Operation $Session.TryGetMediaPropertiesAsync() `
        -ResultType ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties]) `
        -TimeoutMs 6000

    $playback = $Session.GetPlaybackInfo()
    $timeline = $Session.GetTimelineProperties()

    $status = [string]$playback.PlaybackStatus
    $sourceId = [string]$Session.SourceAppUserModelId

    $duration = 0.0
    $position = 0.0
    try {
        $duration = ($timeline.EndTime - $timeline.StartTime).TotalSeconds
        $position = $timeline.Position.TotalSeconds
    }
    catch {
        # Some sources do not expose a timeline.
    }

    if ($duration -lt 0) { $duration = 0 }
    if ($position -lt 0) { $position = 0 }
    if ($duration -gt 0 -and $position -gt $duration) { $position = $duration }

    $title = ([string]$properties.Title).Trim()
    $artist = ([string]$properties.Artist).Trim()
    $album = ([string]$properties.AlbumTitle).Trim()

    if (-not $title) { $title = 'Без названия' }

    return [pscustomobject]@{
        Title     = $title
        Artist    = $artist
        Album     = $album
        Thumbnail = $properties.Thumbnail
        Status    = $status
        IsPlaying = ($status -eq 'Playing')
        Position  = $position
        Duration  = $duration
        SourceId  = $sourceId
        Source    = (Get-YmSourceName $sourceId)
        IsYandex  = (Test-YmOfficialSource $sourceId)
        Session   = $Session
    }
}

function Invoke-YmMediaCommand {
    param(
        $Session,
        [ValidateSet('PlayPause', 'Next', 'Previous')]
        [string]$Command
    )

    if (-not $Session) { return $false }

    $operation = switch ($Command) {
        'PlayPause' { $Session.TryTogglePlayPauseAsync() }
        'Next'      { $Session.TrySkipNextAsync() }
        'Previous'  { $Session.TrySkipPreviousAsync() }
    }

    return [bool](Wait-YmAsync -Operation $operation -ResultType ([bool]) -TimeoutMs 5000)
}

function Set-YmMediaPosition {
    param(
        $Session,
        [double]$Seconds
    )

    if (-not $Session) { return $false }
    if ($Seconds -lt 0) { $Seconds = 0 }

    $ticks = [long]($Seconds * [TimeSpan]::TicksPerSecond)
    return [bool](Wait-YmAsync `
        -Operation $Session.TryChangePlaybackPositionAsync($ticks) `
        -ResultType ([bool]) `
        -TimeoutMs 5000)
}

function Get-YmThumbnailBitmap {
    param($Thumbnail)

    if (-not $Thumbnail) { return $null }

    try {
        $operation = $Thumbnail.OpenReadAsync()
        $stream = Wait-YmAsync `
            -Operation $operation `
            -ResultType ([Windows.Storage.Streams.IRandomAccessStreamWithContentType]) `
            -TimeoutMs 6000

        $netStream = $script:YmAsStreamForRead.Invoke($null, @($stream, 81920))
        try {
            $image = [System.Drawing.Image]::FromStream($netStream)
            try {
                $bitmap = [System.Drawing.Bitmap]::new($image)
                return $bitmap
            }
            finally {
                $image.Dispose()
            }
        }
        finally {
            $netStream.Dispose()
        }
    }
    catch {
        Write-YmLog "Could not load cover art: $($_.Exception.Message)"
        return $null
    }
}
