param(
    [ValidateSet('commands','devices','listen','file','verify','benchmark')][string]$Mode='commands',
    [string]$Wav='',
    [switch]$Play,
    [switch]$Realtime,
    [int]$InputDevice=-1,
    [int]$OutputDevice=-1
)
$ErrorActionPreference='Stop'
$configPath=Join-Path $PSScriptRoot '.local.json'
$pythonPath=Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (Test-Path -LiteralPath $configPath) {
    $cfg=Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
    if ($cfg.python) { $pythonPath=$cfg.python }
    if ($cfg.espeak) { $env:E2_ESPEAK=$cfg.espeak }
}
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Create E2/.venv and install E2/requirements.txt, or configure E2/.local.json as described in README.md'
}
Push-Location $PSScriptRoot
try {
    if ($Mode -eq 'verify') {
        & $pythonPath scripts/verify.py
    } elseif ($Mode -eq 'benchmark') {
        $parameters=@('scripts/benchmark.py')
        if ($Realtime) { $parameters+='--realtime'; $parameters+='--profile'; $parameters+='calibration' }
        & $pythonPath @parameters
    } else {
        $parameters=@('-m','assistant',$Mode)
        if ($Wav) { $parameters+='--wav'; $parameters+=$Wav }
        if ($Play) { $parameters+='--play' }
        if ($Realtime) { $parameters+='--realtime' }
        if ($InputDevice -ge 0) { $parameters+='--input-device'; $parameters+=$InputDevice }
        if ($OutputDevice -ge 0) { $parameters+='--output-device'; $parameters+=$OutputDevice }
        & $pythonPath @parameters
    }
    if ($LASTEXITCODE -ne 0) { throw "Assistant returned exit code $LASTEXITCODE" }
} finally { Pop-Location }
