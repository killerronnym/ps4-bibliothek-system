@echo off
chcp 65001 > nul
title PS4 Bibliothek Manager
color 0B
echo.
echo  ==============================================
echo        PS4 BIBLIOTHEK MANAGER v2.2
echo  ==============================================
echo.

REM Alte Server-Prozesse beenden, um Port-Probleme zu vermeiden
echo  [1/4] Raeume alte Prozesse auf...
taskkill /F /IM python.exe /T > nul 2>&1

REM Server starten
echo  [2/4] Starte Web-Server...
start /B "" python "%~dp0backend\server.py"

REM Scanner im Hintergrund ausfuehren
echo  [3/4] Aktualisiere Datenbank (Scanner laeuft im Hintergrund)...
start /B "" powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -Command "& '%~dp0scripts\scan_sizes.ps1'"

REM 2 Sekunden warten bis Server bereit ist
timeout /t 2 /nobreak > nul

REM Browser oeffnen - bevorzugt Chrome
echo  [4/4] Oeffne Dashboard in Chrome...
set URL=http://127.0.0.1:8000/PS4%%20Bibliothek%%20System/frontend/PS4_Bibliothek.html
set CHROME="%ProgramFiles%\Google\Chrome\Application\chrome.exe"
set CHROME2="%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
set CHROME3="%LocalAppData%\Google\Chrome\Application\chrome.exe"

if exist %CHROME%  ( start "" %CHROME%  "%URL%" ) else ^
if exist %CHROME2% ( start "" %CHROME2% "%URL%" ) else ^
if exist %CHROME3% ( start "" %CHROME3% "%URL%" ) else ^
( start "" "%URL%" )

echo.
echo  -----------------------------------------------
echo     Dashboard: http://127.0.0.1:8000/...       
echo     Explorer-Button ist aktiv!                 
echo     Datenbank ist auf dem neuesten Stand.      
echo     Dieses Fenster NICHT schliessen!           
echo  -----------------------------------------------
echo.

if exist "%~dp0PS4_System\cloudflared.exe" (
    echo  [4/4] Starte Remote-Tunnel (Cloudflare)...
    start "" /min cmd /c ""%~dp0PS4_System\cloudflared.exe" tunnel --url http://localhost:8000 > "%~dp0PS4_System\cloudflared.log" 2>&1"
    echo  Tunnel laeuft im Hintergrund. URL ist im Dashboard verfuegbar.
    echo.
)

echo  Druecke eine Taste zum Beenden des Servers...
pause > nul
taskkill /F /IM python.exe /T > nul 2>&1
echo  Server gestoppt.
