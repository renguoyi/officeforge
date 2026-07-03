$ErrorActionPreference = "Stop"

$repoUrl = "https://github.com/renguoyi/officeforge.git"
$branch = "officeforge-redesign"

Set-Location -LiteralPath $PSScriptRoot

Write-Host "OfficeForge GitHub push helper" -ForegroundColor Cyan
Write-Host "1. Turn on your VPN before continuing."
Write-Host "2. If GitHub shows a device code, open the URL in Chrome and enter that code."
Write-Host "3. Do not paste your GitHub password into Codex or chat."
Write-Host ""
Pause

git remote remove origin 2>$null
git remote add origin $repoUrl

Write-Host ""
Write-Host "Starting GitHub device login. Use Chrome manually if the default browser cannot connect." -ForegroundColor Yellow
git credential-manager github login --username renguoyi --device --no-ui --force

Write-Host ""
Write-Host "Pushing OfficeForge to GitHub main branch..." -ForegroundColor Yellow
git push -u origin "${branch}:main"

Write-Host ""
Write-Host "Push complete. Repository:" -ForegroundColor Green
Write-Host "https://github.com/renguoyi/officeforge"
Write-Host ""
Pause
