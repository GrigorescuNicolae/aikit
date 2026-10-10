# Wire the aikit PowerShell commands into $PROFILE and scaffold secrets.env. Safe to rerun.
# $PROFILE dot-sources the repo file, so `git pull` in the repo is the whole update.
$aikit   = Join-Path $PSScriptRoot 'powershell\aikit.ps1'
$secrets = Join-Path $HOME '.config\aikit\secrets.env'
$line    = ". '$aikit'"

if (-not (Test-Path $PROFILE)) { New-Item -ItemType File -Force -Path $PROFILE | Out-Null }
if (Select-String -Path $PROFILE -SimpleMatch $line -Quiet) {
  Write-Host "already in $PROFILE"
}
else {
  Add-Content $PROFILE "`n# aikit: cc, mcp`n$line"
  Write-Host "added aikit to $PROFILE -- open a new shell or: . `$PROFILE"
}

if (-not (Test-Path $secrets)) {
  New-Item -ItemType Directory -Force -Path (Split-Path $secrets) | Out-Null
  Copy-Item (Join-Path $PSScriptRoot '..\secrets.env.example') $secrets
  Write-Host "created $secrets from secrets.env.example -- fill in the values"
}
