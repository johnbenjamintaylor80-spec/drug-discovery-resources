# PowerShell script for running daily scan and updating placements.json
$ErrorActionPreference = "Continue"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir

Set-Location $projectRoot
Write-Host "Running Chemistry Placements 27/28 Daily Scan..." -ForegroundColor Cyan

python manage_placements.py update-status
python manage_placements.py scan
python manage_placements.py check-duplicates

Write-Host "Daily Scan Completed successfully." -ForegroundColor Green
