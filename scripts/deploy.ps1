<#
.SYNOPSIS
    Cleans up old Mackinac DNS records (optional) and deploys jgibes.org to Cloudflare Workers.
#>
[CmdletBinding()]
param(
    [switch]$ApplyDnsCleanup
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Invoke-Checked {
    param(
        [string]$FilePath,
        [string[]]$Arguments
    )
    Push-Location $RepoRoot
    try {
        & $FilePath @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw "Command failed with exit code ${LASTEXITCODE}: $FilePath $($Arguments -join ' ')"
        }
    }
    finally {
        Pop-Location
    }
}

Write-Step "Checking Cloudflare Wrangler authentication"
Push-Location $RepoRoot
try {
    $whoamiOutput = & npx wrangler whoami 2>&1
    $whoamiExit = $LASTEXITCODE
}
finally {
    Pop-Location
}

if ($whoamiExit -ne 0) {
    Write-Host "Wrangler is not authenticated yet." -ForegroundColor Yellow
    $answer = Read-Host "Run 'npx wrangler login' now? [Y/n]"
    if ($answer -match "^[Nn]") {
        throw "Cloudflare authentication is required before deploying. Run 'npx wrangler login' and retry."
    }
    Invoke-Checked -FilePath "npx" -Arguments @("wrangler", "login")
}
else {
    Write-Host ($whoamiOutput | Out-String).Trim()
}

Write-Step "Checking Mackinac ChatGPT Sites DNS cleanup"
$dnsScript = Join-Path $PSScriptRoot "remove-mackinac-dns.mjs"
if ($env:CLOUDFLARE_API_TOKEN) {
    if ($ApplyDnsCleanup) {
        Invoke-Checked -FilePath "node" -Arguments @($dnsScript, "--apply")
    }
    else {
        Invoke-Checked -FilePath "node" -Arguments @($dnsScript, "--dry-run")
        Write-Host "Re-run with -ApplyDnsCleanup (or run 'npm run dns:cleanup:apply') to delete matched records." -ForegroundColor Yellow
    }
}
else {
    Write-Host "CLOUDFLARE_API_TOKEN is not set; skipping automated Mackinac DNS cleanup." -ForegroundColor Yellow
    Write-Host "Set `$env:CLOUDFLARE_API_TOKEN and run 'npm run dns:cleanup:dry' then 'npm run dns:cleanup:apply'." -ForegroundColor DarkGray
}

Write-Step "Deploying jgibes.org Worker"
Invoke-Checked -FilePath "npx" -Arguments @("wrangler", "deploy")

Write-Step "Done! Verify https://jgibes.org returns HTTP 200."
