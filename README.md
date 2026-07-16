# 🎮 PS4 Bibliothek System

Ein hochprofessionelles, lokal gehostetes Management-System für große PlayStation 4 (und PS2) Spiele-Bibliotheken. Dieses Tool automatisiert die Kategorisierung von Spielen, lädt fehlende Metadaten und Cover-Bilder herunter und bietet ein modernes, responsives Web-Dashboard zur Verwaltung der gesamten Bibliothek.

![Dashboard Preview](https://via.placeholder.com/1200x600?text=PS4+Bibliothek+Dashboard)

## ✨ Kernfunktionen

- **🚀 Auto-Organizer:** Sortiert lose `.pkg` Dateien vollautomatisch in passende Laufwerke und Container-Ordner (`Playstation 4 Spiele`, `PS2 - PS4 Ported`, `Tools`, `Themes`).
- **🖼️ Smartes Cover-Scraping:** Lädt vollautomatisch hochauflösende Cover für PS4-Spiele (via PlayStation Store API) und PS2-Klassiker (via GitHub Cover-Archiv) herunter.
- **📁 Multi-Laufwerk Support:** Erlaubt die Zuweisung von unbegrenzt vielen absoluten Verzeichnispfaden für jede Kategorie über mehrere Festplatten hinweg.
- **🌐 Modernes Web-Dashboard:** Ein wunderschönes, lokales HTML/JS/CSS Frontend mit Suchfunktion, Kategorien-Filter, Speicherplatz-Kalkulation und Batch-Copy Unterstützung.
- **📡 Remote Access:** Optionale Integration von Cloudflare Tunneln zur Fernsteuerung der Bibliothek von unterwegs (z.B. vom Smartphone).

## 🛠️ Technologie-Stack

- **Backend:** Python (Local Web Server & API Handler)
- **Scanner & Automation:** PowerShell (File-System Parsing, RegEx ID Erkennung, Web-Scraping)
- **Frontend:** Vanilla HTML, CSS (Custom Design System, Glassmorphism, Dark-Mode), JavaScript
- **Datenbank:** JSON & dynamisch generierte `.js` Dumps für maximale Performance im Browser.

## 📂 Struktur

```text
PS4 Bibliothek System/
├── backend/                # Python Server-Logik (server.py)
├── frontend/               # HTML/CSS/JS Dashboard
├── scripts/                # PowerShell Scanner (scan_sizes.ps1)
├── db/                     # Generierte JSON-Datenbanken (via .gitignore ausgeschlossen)
├── cache/                  # Gecachte Cover-Bilder
├── Start_Dashboard.bat     # Haupt-Startskript (Startet Server + Hintergrund-Scan)
└── setup_remote.bat        # Skript zur Einrichtung des Cloudflare Remote-Tunnels
```

## 🚀 Installation & Nutzung

1. **Voraussetzungen:** Python 3.x und PowerShell müssen installiert sein.
2. **Klonen:** Lade dieses Repository in dein Spiele-Stammverzeichnis herunter.
3. **Starten:** Führe die Datei `Start_Dashboard.bat` aus.
4. **Einrichten:**
   - Das Web-Dashboard öffnet sich automatisch in deinem Browser (unter `http://127.0.0.1:8000/...`).
   - Gehe im Dashboard auf das **Zahnrad-Symbol** (Einstellungen).
   - Trage dort die absoluten Pfade zu deinen Festplatten und Spiele-Kategorien ein.
   - Das System beginnt automatisch im Hintergrund mit dem Scannen, Organisieren und Herunterladen von Covern.

## 🤝 Mitwirken
Pull Requests sind willkommen! Bei größeren Änderungen öffne bitte zuerst ein Issue, um das Vorhaben zu diskutieren.

## 📝 Lizenz
Dieses Projekt ist für den privaten Gebrauch lizenziert.
