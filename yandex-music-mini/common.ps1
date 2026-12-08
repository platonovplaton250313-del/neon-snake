# YANDEX MUSIC MINI - common paths, settings and launch helpers.
# Works on Windows PowerShell 5.1 (built into Windows 10/11).

$script:YmAppName      = 'YANDEX MUSIC MINI'
$script:YmWindowTitle  = 'Яндекс Музыка · мини'
$script:YmDataDir      = Join-Path $env:LOCALAPPDATA 'YandexMusicMini'
$script:YmSettingsPath = Join-Path $script:YmDataDir 'settings.json'
$script:YmLogPath      = Join-Path $script:YmDataDir 'ymusic.log'
$script:YmBrowserDir   = Join-Path $script:YmDataDir 'browser-profile'
$script:YmUrl          = 'https://music.yandex.ru/'

function Initialize-YmDataDir {
    if (-not (Test-Path -LiteralPath $script:YmDataDir)) {
        New-Item -ItemType Directory -Path $script:YmDataDir -Force | Out-Null
    }
}

function Write-YmLog {
    param([string]$Message)

    try {
        Initialize-YmDataDir
        $line = '[{0:yyyy-MM-dd HH:mm:ss}] {1}' -f (Get-Date), $Message
        [System.IO.File]::AppendAllText(
            $script:YmLogPath,
            $line + [Environment]::NewLine,
            [System.Text.Encoding]::UTF8
        )
    }
    catch {
        # Logging must never break the player.
    }
}

function Show-YmFatalError {
    param([string]$Message)

    Write-YmLog "FATAL: $Message"
    try {
        Add-Type -AssemblyName System.Windows.Forms -ErrorAction SilentlyContinue
        [System.Windows.Forms.MessageBox]::Show(
            "$Message`n`nПодробности: $script:YmLogPath",
            'YANDEX MUSIC MINI',
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Error
        ) | Out-Null
    }
    catch {
        # No UI available - the log is the only channel.
    }
}

function Get-YmOfficialAppPath {
    $dir = Join-Path $env:LOCALAPPDATA 'Programs\YandexMusic'
    if (-not (Test-Path -LiteralPath $dir -PathType Container)) {
        return $null
    }
    if (-not (Test-Path -LiteralPath (Join-Path $dir 'resources\app.asar'))) {
        return $null
    }

    try {
        $exe = Get-ChildItem -LiteralPath $dir -Filter '*.exe' -File -ErrorAction Stop |
            Where-Object { $_.Name -notmatch '(?i)unins' } |
            Sort-Object -Property Length -Descending |
            Select-Object -First 1

        if ($exe) { return $exe.FullName }
    }
    catch {
        Write-YmLog "Could not inspect the desktop app folder: $($_.Exception.Message)"
    }

    return $null
}

function Get-YmBrowser {
    $pf86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
    $candidates = @(
        @{ Name = 'Яндекс Браузер'; Path = (Join-Path $env:LOCALAPPDATA 'Yandex\YandexBrowser\Application\browser.exe') },
        @{ Name = 'Яндекс Браузер'; Path = (Join-Path $env:ProgramFiles 'Yandex\YandexBrowser\Application\browser.exe') },
        @{ Name = 'Microsoft Edge';   Path = (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe') },
        @{ Name = 'Google Chrome';    Path = (Join-Path $env:ProgramFiles 'Google\Chrome\Application\chrome.exe') },
        @{ Name = 'Google Chrome';    Path = (Join-Path $env:LOCALAPPDATA 'Google\Chrome\Application\chrome.exe') },
        @{ Name = 'Opera';            Path = (Join-Path $env:LOCALAPPDATA 'Programs\Opera\opera.exe') },
        @{ Name = 'Opera GX';         Path = (Join-Path $env:LOCALAPPDATA 'Programs\Opera GX\opera.exe') }
    )

    if ($pf86) {
        $candidates += @(
            @{ Name = 'Microsoft Edge'; Path = (Join-Path $pf86 'Microsoft\Edge\Application\msedge.exe') },
            @{ Name = 'Google Chrome';  Path = (Join-Path $pf86 'Google\Chrome\Application\chrome.exe') }
        )
    }

    foreach ($candidate in $candidates) {
        if ($candidate.Path -and (Test-Path -LiteralPath $candidate.Path -PathType Leaf)) {
            return [pscustomobject]@{
                Name = $candidate.Name
                Path = $candidate.Path
            }
        }
    }

    return $null
}

function Start-YmWebApp {
    param([switch]$Wait)

    $browser = Get-YmBrowser
    if ($browser) {
        Initialize-YmDataDir
        if (-not (Test-Path -LiteralPath $script:YmBrowserDir)) {
            New-Item -ItemType Directory -Path $script:YmBrowserDir -Force | Out-Null
        }

        $arguments = @(
            "--app=$script:YmUrl"
            "--user-data-dir=$script:YmBrowserDir"
            '--window-size=1240,840'
            '--no-first-run'
            '--no-default-browser-check'
            '--disable-features=Translate,MediaRouter'
            '--autoplay-policy=no-user-gesture-required'
            '--enable-features=GlobalMediaControls'
        ) -join ' '

        Write-YmLog "Starting web player: $($browser.Name) ($($browser.Path))"
        $params = @{
            FilePath     = $browser.Path
            ArgumentList = $arguments
        }
        if ($Wait) { $params.Wait = $true }
        Start-Process @params | Out-Null
        return 'web'
    }

    Write-YmLog 'No Chromium browser found, opening the default browser.'
    Start-Process $script:YmUrl
    return 'browser'
}

function Start-YmSource {
    param([switch]$ForceWeb)

    if (-not $ForceWeb) {
        $app = Get-YmOfficialAppPath
        if ($app) {
            Write-YmLog "Starting the desktop app: $app"
            Start-Process -FilePath $app | Out-Null
            return 'app'
        }
    }

    return (Start-YmWebApp)
}

function Get-YmBrowserAppProcess {
    $filter = "Name='browser.exe' OR Name='msedge.exe' OR Name='chrome.exe' OR Name='opera.exe'"
    try {
        return Get-CimInstance Win32_Process -Filter $filter -ErrorAction Stop |
            Where-Object {
                $_.CommandLine -and
                $_.CommandLine.IndexOf($script:YmBrowserDir, [System.StringComparison]::OrdinalIgnoreCase) -ge 0
            } |
            Select-Object -First 1
    }
    catch {
        return $null
    }
}

function Activate-YmProcess {
    param([int]$ProcessId)

    try {
        $shell = New-Object -ComObject WScript.Shell
        [void]$shell.AppActivate($ProcessId)
    }
    catch {
        # The source may be minimized or not ready yet.
    }
}

function Show-YmSource {
    param([switch]$ForceWeb)

    if (-not $ForceWeb) {
        $app = Get-YmOfficialAppPath
        if ($app) {
            $process = $null
            try {
                $process = Get-Process -ErrorAction SilentlyContinue |
                    Where-Object {
                        try { $_.Path -eq $app } catch { $false }
                    } |
                    Select-Object -First 1
            }
            catch {
                $process = $null
            }

            if ($process) {
                Activate-YmProcess -ProcessId $process.Id
                return 'app'
            }

            Write-YmLog 'Desktop app is not running, starting it.'
            Start-Process -FilePath $app | Out-Null
            return 'app'
        }
    }
    else {
        $app = Get-YmOfficialAppPath
        if ($app) {
            # The user explicitly asked for the web player; leave the desktop app alone.
            Write-YmLog 'Forcing the web player.'
        }
    }

    $webProcess = Get-YmBrowserAppProcess
    if ($webProcess) {
        Activate-YmProcess -ProcessId $webProcess.ProcessId
        return 'web'
    }

    return (Start-YmWebApp)
}

function Get-YmSettings {
    $settings = [pscustomobject]@{
        Topmost = $true
        X       = $null
        Y       = $null
    }

    if (Test-Path -LiteralPath $script:YmSettingsPath -PathType Leaf) {
        try {
            $saved = Get-Content -LiteralPath $script:YmSettingsPath -Raw -Encoding UTF8 |
                ConvertFrom-Json

            if ($saved.PSObject.Properties.Name -contains 'Topmost') {
                $settings.Topmost = [bool]$saved.Topmost
            }
            if ($saved.PSObject.Properties.Name -contains 'X' -and $saved.X -ne $null) {
                $settings.X = [int]$saved.X
            }
            if ($saved.PSObject.Properties.Name -contains 'Y' -and $saved.Y -ne $null) {
                $settings.Y = [int]$saved.Y
            }
        }
        catch {
            Write-YmLog "Could not read settings: $($_.Exception.Message)"
        }
    }

    return $settings
}

function Save-YmSettings {
    param($Settings)

    try {
        Initialize-YmDataDir
        $Settings | ConvertTo-Json | Set-Content -LiteralPath $script:YmSettingsPath -Encoding UTF8
    }
    catch {
        Write-YmLog "Could not save settings: $($_.Exception.Message)"
    }
}
