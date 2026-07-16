@echo off
title PS4 Spiele-Scanner
cd /d "%~dp0"
echo ===================================================
echo   PS4 Spiele-Scanner - Aktualisiere Datenbank...
echo ===================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File .\scan_sizes.ps1
echo.
echo ===================================================
echo   Scan abgeschlossen.
echo ===================================================
pause
