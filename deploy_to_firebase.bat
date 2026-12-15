@echo off
title Deploy Drug Discovery Resources to Firebase
color 0b
echo =====================================================================
echo   DRUG DISCOVERY RESOURCES - FIREBASE DEPLOYMENT
echo =====================================================================
echo.
echo Folder: %~dp0
cd /d "%~dp0"
echo.
echo Step 1: Creating safety backups before deployment...
call python manage_webinars.py backup
call python manage_conferences.py backup
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ❌ ERROR: Failed to create safety backup. Deployment aborted.
    pause
    exit /b 1
)

echo.
echo Step 2: Running dataset integrity validation...
call python manage_webinars.py validate-integrity
call python manage_conferences.py deprecate-past
call python manage_conferences.py validate-integrity
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo =====================================================================
    echo   ❌ PRE-DEPLOYMENT INTEGRITY CHECK FAILED!
    echo   Deployment was automatically blocked to protect live production data.
    echo.
    echo   To inspect backups or rollback:
    echo     python manage_webinars.py rollback --list
    echo     python manage_conferences.py rollback --list
    echo =====================================================================
    pause
    exit /b 1
)

echo.
echo Step 3: Building subscribable calendar (.ics) and RSS feeds...
call python manage_webinars.py build-feeds
call python manage_conferences.py build-feeds

echo.
echo Step 4: Deploying website files to Firebase Hosting...
echo (This will publish placements, webinars, feeds, viewers, etc.)
echo.
call npx --yes firebase-tools deploy --only hosting

if %ERRORLEVEL% EQU 0 (
    echo.
    echo =====================================================================
    echo   DEPLOYMENT SUCCESSFUL!
    echo.
    echo   Your website is now LIVE at:
    echo   •Main Portal:     https://drug-discovery-resources.web.app/index.html
    echo   • Free Webinars:   https://drug-discovery-resources.web.app/medchem-webinars-viewer.html
    echo   • Conferences:     https://drug-discovery-resources.web.app/conferences.html
    echo   • Calendar Feed:   https://drug-discovery-resources.web.app/webinars.ics
    echo   • RSS / Slack:     https://drug-discovery-resources.web.app/feed.xml
    echo   • Placements:      https://drug-discovery-resources.web.app/placements.html
    echo   • Placements Curation: https://drug-discovery-resources.web.app/curate.html
    echo =====================================================================
    echo.
    echo Step 5: Checking for new webinars to notify Slack channel...
    call python manage_webinars.py notify-slack --if-configured
) else (
    echo.
    echo ---------------------------------------------------------------------
    echo   If deployment failed because you are not logged in, run:
    echo     call npx --yes firebase-tools login
    echo   Then run this deploy script again!
    echo ---------------------------------------------------------------------
)
echo.
pause
