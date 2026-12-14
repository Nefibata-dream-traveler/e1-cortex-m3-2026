param(
    [ValidateSet('run','test','all','clean','inspect')][string]$Target = 'run',
    [string]$GccBin = '',
    [string]$Qemu = '',
    [string]$Make = '',
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$configPath = Join-Path $projectRoot '.tools/config.json'
if (Test-Path -LiteralPath $configPath) {
    $toolConfig = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
    if (-not $GccBin) { $GccBin = $toolConfig.gcc_bin }
    if (-not $Qemu) { $Qemu = $toolConfig.qemu }
    if (-not $Make) { $Make = $toolConfig.make }
}
if ($GccBin) { $env:PATH = $GccBin + [IO.Path]::PathSeparator + $env:PATH }
if (-not $Qemu) { $Qemu = 'qemu-system-arm' }
if (-not $Make) { $Make = 'make' }
foreach ($tool in @('arm-none-eabi-gcc', $Qemu, $Make, $Python)) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "Missing tool: $tool. See README.md, or pass -GccBin / -Qemu / -Make."
    }
}
Push-Location $projectRoot
try {
    & $Make "PYTHON=$Python" "QEMU=$Qemu" $Target
    if ($LASTEXITCODE -ne 0) { throw "make $Target failed with exit code $LASTEXITCODE" }
} finally { Pop-Location }
