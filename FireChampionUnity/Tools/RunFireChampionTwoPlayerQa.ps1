[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ExePath,

    [Parameter(Mandatory = $true)]
    [string]$OutputDirectory,

    [int]$Port = 27846,
    [int]$TimeoutSeconds = 35,
    [string]$RunId = (Get-Date).ToUniversalTime().ToString('yyyyMMdd-HHmmss')
)

$ErrorActionPreference = 'Stop'

function Assert-FDrivePath {
    param([string]$Path, [string]$Label)
    $fullPath = [System.IO.Path]::GetFullPath($Path)
    $root = [System.IO.Path]::GetPathRoot($fullPath)
    if (-not [string]::Equals($root, 'F:\', [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "$Label must stay on F: drive: $fullPath"
    }
    return $fullPath
}

function Read-KeyValueReport {
    param([string]$Path)
    $values = @{}
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        return $values
    }
    foreach ($line in [System.IO.File]::ReadAllLines($Path)) {
        $separator = $line.IndexOf('=')
        if ($separator -le 0) {
            continue
        }
        $values[$line.Substring(0, $separator)] = $line.Substring($separator + 1)
    }
    return $values
}

function Has-FatalPlayerLogMarker {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        return $true
    }
    $content = [System.IO.File]::ReadAllText($Path)
    return $content -match 'NullReferenceException|Unhandled Exception|Crash!!!|Assertion failed|PlayerLoop internal function has been called recursively'
}

$resolvedExe = Assert-FDrivePath -Path $ExePath -Label 'Player executable'
$resolvedOutput = Assert-FDrivePath -Path $OutputDirectory -Label 'QA output directory'
if (-not (Test-Path -LiteralPath $resolvedExe -PathType Leaf)) {
    throw "Player executable not found: $resolvedExe"
}
if ($Port -lt 1024 -or $Port -gt 65535) {
    throw "Port must be between 1024 and 65535: $Port"
}

[System.IO.Directory]::CreateDirectory($resolvedOutput) | Out-Null
$workingDirectory = Split-Path -Parent $resolvedExe
$hostReport = Join-Path $resolvedOutput "fire_champion_two_player_host_$RunId.txt"
$clientReport = Join-Path $resolvedOutput "fire_champion_two_player_client_$RunId.txt"
$hostLog = Join-Path $resolvedOutput "fire_champion_two_player_host_$RunId.log"
$clientLog = Join-Path $resolvedOutput "fire_champion_two_player_client_$RunId.log"
$aggregateReport = Join-Path $resolvedOutput "fire_champion_two_player_aggregate_$RunId.txt"

$commonArguments = @(
    '-screen-fullscreen', '0',
    '-screen-width', '960',
    '-screen-height', '540',
    '-firechampion-qa-network-player-port', $Port.ToString(),
    '-firechampion-qa-network-player-timeout', [Math]::Max(10, $TimeoutSeconds - 5).ToString(),
    '-firechampion-qa-exit-after-network-player'
)
$hostArguments = $commonArguments + @(
    '-logFile', $hostLog,
    '-firechampion-qa-network-player-role', 'host',
    '-firechampion-qa-network-player-report', $hostReport
)
$clientArguments = $commonArguments + @(
    '-logFile', $clientLog,
    '-firechampion-qa-network-player-role', 'client',
    '-firechampion-qa-network-player-address', '127.0.0.1',
    '-firechampion-qa-network-player-report', $clientReport
)

$hostProcess = Start-Process -FilePath $resolvedExe -ArgumentList $hostArguments -WorkingDirectory $workingDirectory -WindowStyle Hidden -PassThru
Start-Sleep -Milliseconds 750
$clientProcess = Start-Process -FilePath $resolvedExe -ArgumentList $clientArguments -WorkingDirectory $workingDirectory -WindowStyle Hidden -PassThru

$deadline = [DateTime]::UtcNow.AddSeconds([Math]::Max(15, $TimeoutSeconds))
while ([DateTime]::UtcNow -lt $deadline) {
    $hostProcess.Refresh()
    $clientProcess.Refresh()
    if ($hostProcess.HasExited -and $clientProcess.HasExited) {
        break
    }
    Start-Sleep -Milliseconds 100
}

$timedOut = -not ($hostProcess.HasExited -and $clientProcess.HasExited)
if (-not $hostProcess.HasExited) {
    Stop-Process -Id $hostProcess.Id -Force
    $hostProcess.WaitForExit()
}
if (-not $clientProcess.HasExited) {
    Stop-Process -Id $clientProcess.Id -Force
    $clientProcess.WaitForExit()
}

$hostData = Read-KeyValueReport -Path $hostReport
$clientData = Read-KeyValueReport -Path $clientReport
$hostReportPassed = $hostData['passed'] -eq 'true'
$clientReportPassed = $clientData['passed'] -eq 'true'
$terminalStatesMatch = $hostData['leftScore'] -eq $clientData['leftScore'] `
    -and $hostData['rightScore'] -eq $clientData['rightScore'] `
    -and $hostData['leftGames'] -eq $clientData['leftGames'] `
    -and $hostData['rightGames'] -eq $clientData['rightGames']
$trafficCrossCheck = [int]$hostData['receivedInputs'] -gt 0 `
    -and [int]$clientData['sentInputs'] -gt 0 `
    -and [int]$hostData['sentSnapshots'] -gt 0 `
    -and [int]$clientData['receivedSnapshots'] -gt 0
$hostLogFatal = Has-FatalPlayerLogMarker -Path $hostLog
$clientLogFatal = Has-FatalPlayerLogMarker -Path $clientLog
$passed = -not $timedOut `
    -and $hostProcess.ExitCode -eq 0 `
    -and $clientProcess.ExitCode -eq 0 `
    -and $hostReportPassed `
    -and $clientReportPassed `
    -and $terminalStatesMatch `
    -and $trafficCrossCheck `
    -and -not $hostLogFatal `
    -and -not $clientLogFatal

$lines = @(
    'Fire Champion Two Player Direct-IP Aggregate QA',
    "passed=$($passed.ToString().ToLowerInvariant())",
    "timedOut=$($timedOut.ToString().ToLowerInvariant())",
    "hostExitCode=$($hostProcess.ExitCode)",
    "clientExitCode=$($clientProcess.ExitCode)",
    "hostReportPassed=$($hostReportPassed.ToString().ToLowerInvariant())",
    "clientReportPassed=$($clientReportPassed.ToString().ToLowerInvariant())",
    "terminalStatesMatch=$($terminalStatesMatch.ToString().ToLowerInvariant())",
    "trafficCrossCheck=$($trafficCrossCheck.ToString().ToLowerInvariant())",
    "hostLogFatal=$($hostLogFatal.ToString().ToLowerInvariant())",
    "clientLogFatal=$($clientLogFatal.ToString().ToLowerInvariant())",
    "port=$Port",
    "hostReceivedInputs=$($hostData['receivedInputs'])",
    "clientSentInputs=$($clientData['sentInputs'])",
    "hostSentSnapshots=$($hostData['sentSnapshots'])",
    "clientReceivedSnapshots=$($clientData['receivedSnapshots'])",
    "hostLastRoundTripMs=$($hostData['lastRoundTripMs'])",
    "clientLastRoundTripMs=$($clientData['lastRoundTripMs'])",
    "hostRemoteDisconnectDetected=$($hostData['remoteDisconnectDetected'])",
    "leftScore=$($hostData['leftScore'])",
    "rightScore=$($hostData['rightScore'])",
    "leftGames=$($hostData['leftGames'])",
    "rightGames=$($hostData['rightGames'])",
    "hostReport=$hostReport",
    "clientReport=$clientReport",
    "hostLog=$hostLog",
    "clientLog=$clientLog",
    "utc=$([DateTime]::UtcNow.ToString('O'))"
)
[System.IO.File]::WriteAllLines($aggregateReport, $lines, [System.Text.UTF8Encoding]::new($true))
Get-Content -LiteralPath $aggregateReport
if (-not $passed) {
    exit 1
}
