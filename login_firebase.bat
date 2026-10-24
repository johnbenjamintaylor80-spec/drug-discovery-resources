@echo off
title Log into Firebase
color 0a
echo =====================================================================
echo   LOGGING INTO FIREBASE
echo =====================================================================
echo.
echo Opening browser for Google login...
echo.
call npx --yes firebase-tools login
echo.
pause
