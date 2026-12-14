<# Create a new public personal repository using an existing Git Credential
   Manager login. Tokens stay in process memory and are never written or echoed.
   Run only after choosing the account and reviewing the committed files.
#>
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9-]+$')][string]$Account,
    [ValidatePattern('^[A-Za-z0-9._-]+$')][string]$RepoName = 'e1-cortex-m3-2026'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$oldPrompt = $env:GIT_TERMINAL_PROMPT
$oldInteractive = $env:GCM_INTERACTIVE
Push-Location $projectRoot
try {
    if (git status --porcelain) { throw 'Commit reviewed changes before publishing.' }
    if (git remote) { throw 'An existing remote is configured; review it manually before publishing.' }
    $env:GIT_TERMINAL_PROMPT = '0'
    $env:GCM_INTERACTIVE = 'never'
    $credentialText = "protocol=https`nhost=github.com`nusername=$Account`n`n"
    $credentialLines = $credentialText | git -c credential.helper=manager credential fill 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'No cached GitHub login for that account.' }
    $tokenLine = $credentialLines | Where-Object { $_.StartsWith('password=') } | Select-Object -First 1
    if (-not $tokenLine) { throw 'Credential Manager did not provide a credential.' }
    $token = $tokenLine.Substring(9)
    $headers = @{Authorization="Bearer $token"; Accept='application/vnd.github+json'; 'X-GitHub-Api-Version'='2022-11-28'}
    $identity = Invoke-RestMethod -Uri 'https://api.github.com/user' -Headers $headers
    if ($identity.login -ine $Account) { throw 'Cached identity does not match the requested account.' }
    # POST will fail safely if this repository already exists; never overwrite it.
    $body = @{name=$RepoName; description='Cortex-M3 bare-metal firmware and measured QEMU evidence for E1'; private=$false; auto_init=$false} | ConvertTo-Json
    $repository = Invoke-RestMethod -Method Post -Uri 'https://api.github.com/user/repos' -Headers $headers -ContentType 'application/json' -Body $body
    git remote add origin $repository.clone_url
    if ($LASTEXITCODE -ne 0) { throw 'Repository created, but remote setup failed.' }
    git -c credential.helper=manager -c "credential.https://github.com.username=$Account" push -u origin main
    if ($LASTEXITCODE -ne 0) { throw 'Repository created, but push failed; review origin and retry.' }
    $public = Invoke-RestMethod -Uri "https://api.github.com/repos/$Account/$RepoName"
    if ($public.private) { throw 'Repository visibility check failed.' }
    Write-Output "Public repository: $($public.html_url)"
    Write-Output 'Review the AI screenshot requirement before the final submission.'
} finally {
    $token = $null
    $tokenLine = $null
    $credentialLines = $null
    $headers = $null
    $env:GIT_TERMINAL_PROMPT = $oldPrompt
    $env:GCM_INTERACTIVE = $oldInteractive
    Pop-Location
}
