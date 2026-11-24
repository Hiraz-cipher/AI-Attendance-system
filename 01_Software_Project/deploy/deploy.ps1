param(
    [Parameter(Mandatory=$true)][string]$ProjectId,
    [Parameter(Mandatory=$true)][string]$ServiceAccount,
    [string]$Region = "asia-south1",
    [string]$StationUrl = "http://127.0.0.1:5000",
    [string]$SessionSecret = "attend-session-key"
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if ($ProjectId -notmatch '^[a-z][a-z0-9-]{4,28}[a-z0-9]$') { throw "Use the actual Firebase project ID." }
if ($StationUrl.Contains(',')) { throw "StationUrl cannot contain a comma." }
function Run-Checked([string]$Tool, [string[]]$Arguments) {
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed. Fix the reported error before continuing." }
}
# Billing, APIs, IAM and the session secret must already be configured as documented.
Run-Checked "gcloud" @("run", "deploy", "attend-portal", "--project", $ProjectId, "--source", ".", "--region", $Region,
    "--service-account", $ServiceAccount, "--allow-unauthenticated", "--max-instances", "1", "--min-instances", "0",
    "--memory", "512Mi", "--concurrency", "40", "--timeout", "60",
    "--set-secrets", "FLASK_SECRET_KEY=${SessionSecret}:latest",
    "--set-env-vars", "FIREBASE_PROJECT_ID=$ProjectId,ATTENDANCE_STATION_URL=$StationUrl")
$config = Get-Content firebase.json -Raw | ConvertFrom-Json
$config.hosting.rewrites[0].run.region = $Region
$config | ConvertTo-Json -Depth 10 | Set-Content firebase.json -Encoding utf8
Run-Checked "firebase" @("deploy", "--only", "hosting,firestore:rules", "--project", $ProjectId)
Write-Host "Deployment commands completed. Follow docs/DEPLOYMENT_CHECKS.md on the real site."
