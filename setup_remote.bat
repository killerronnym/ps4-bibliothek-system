@echo off
chcp 65001 > nul
title PS4 Bibliothek - Remote Setup
color 0B
echo.
echo  ==============================================================
echo   PS4 BIBLIOTHEK - REMOTE ZUGRIFF INSTALLIEREN
echo  ==============================================================
echo.
echo  Lade Cloudflare Tunnel (cloudflared.exe) herunter...
powershell -Command "$wc = New-Object System.Net.WebClient; $wc.DownloadFile('https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe', '%~dp0PS4_System\cloudflared.exe')"
if exist "%~dp0PS4_System\cloudflared.exe" (
    echo.
    echo  [ERFOLG] Download erfolgreich abgeschlossen!
    echo.
    echo  Der Fernzugriff ist jetzt eingerichtet. Du kannst dieses Fenster schliessen
    echo  und ab jetzt 'Start_Dashboard.bat' verwenden.
) else (
    echo.
    echo  [FEHLER] Fehler beim Download! Bitte ueberpruefe deine Internetverbindung.
)
echo.
pause
