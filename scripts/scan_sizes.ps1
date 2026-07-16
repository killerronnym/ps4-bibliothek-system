# ============================================================
# PS4 Bibliothek Scanner & Auto-Organizer
# Platzierung: E:\[Spiele]\PS 4\PS4_System\scan_sizes.ps1
# ============================================================
$scriptPath = $PSScriptRoot
if (-not $scriptPath) { $scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path }
if (-not $scriptPath) { $scriptPath = "E:\[Spiele]\PS 4\PS4_System" }
$root = Split-Path -Parent (Split-Path -Parent $scriptPath)

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  PS4 Bibliothek Scanner & Auto-Organizer" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "PS4 System Root: $root"
Write-Host ""

# ============================================================
# Hilfsfunktion: PS2 Cover aus Internet herunterladen
# ============================================================
function Download-PS2-Cover {
    param([string]$titleId, [string]$destinationPath)
    if (-not $titleId) { return }
    if (Test-Path -LiteralPath $destinationPath) { return }
    $cleanId = $titleId -replace "[-_ ]", ""
    if ($cleanId -match "^([A-Z]{4})(\d{5})$") {
        $serial = "$($Matches[1])-$($Matches[2])"
        $urls = @(
            "https://raw.githubusercontent.com/xlenore/ps2-covers/main/covers/default/$serial.jpg",
            "https://raw.githubusercontent.com/xlenore/ps2-covers/main/covers/3d/$serial.jpg"
        )
        foreach ($url in $urls) {
            try {
                Write-Host "      Lade PS2-Cover: $serial ..." -ForegroundColor DarkCyan
                $webClient = New-Object System.Net.WebClient
                $webClient.DownloadFile($url, $destinationPath)
                if ((Get-Item -LiteralPath $destinationPath -ErrorAction SilentlyContinue).Length -gt 1000) {
                    Write-Host "      Cover gespeichert: $destinationPath" -ForegroundColor Green
                    return
                } else {
                    Remove-Item -LiteralPath $destinationPath -Force -ErrorAction SilentlyContinue
                }
            } catch { }
        }
        Write-Host "      PS2-Cover nicht gefunden: $serial" -ForegroundColor DarkGray
    }
}

# ============================================================
# Hilfsfunktion: PS4 Cover aus PlayStation Store herunterladen
# ============================================================
function Download-PS4-Cover {
    param([string]$gameName, [string]$cusaId, [string]$destinationPath)
    if (Test-Path -LiteralPath $destinationPath) { return }
    if (-not $gameName) { return }
    try {
        Write-Host "      Suche PS4-Cover fuer: $gameName ..." -ForegroundColor DarkCyan
        $encoded = [uri]::EscapeDataString($gameName)
        $url = "https://store.playstation.com/store/api/chihiro/00_09_000/tumbler/DE/de/999/$encoded/1/5"
        $wc = New-Object System.Net.WebClient
        $wc.Headers.Add("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)")
        $json = $wc.DownloadString($url)
        $data = $json | ConvertFrom-Json
        foreach ($link in $data.links) {
            $matchesCusa = ($link.id -match $cusaId) -or ($link.url -match $cusaId)
            if (-not $matchesCusa -and $data.links.Count -eq 1) { $matchesCusa = $true }
            if ($matchesCusa -and $link.images -and $link.images.Count -gt 0) {
                $imgUrl = $link.images[0].url
                if ($imgUrl) {
                    $wc.DownloadFile($imgUrl, $destinationPath)
                    if ((Get-Item -LiteralPath $destinationPath -ErrorAction SilentlyContinue).Length -gt 1000) {
                        Write-Host "      PS4-Cover gespeichert: $destinationPath" -ForegroundColor Green
                        return
                    } else {
                        Remove-Item -LiteralPath $destinationPath -Force -ErrorAction SilentlyContinue
                    }
                }
            }
        }
    } catch { }
    Write-Host "      PS4-Cover nicht gefunden fuer: $gameName" -ForegroundColor DarkGray
}

# ============================================================
# Hilfsfunktion: Namen saeubern
# ============================================================
function Get-CleanName {
    param([string]$raw, [string]$removeId)
    $n = $raw
    if ($removeId) { $n = $n -ireplace [regex]::Escape($removeId), "" }
    $n = $n -ireplace "[-_+]", " "
    $n = $n -ireplace "\b(fix|update|patch|dlc|backport|retail|fake|flesch|duplex|kamalo|EUR|PAL|NTSC)\b", ""
    $n = $n -ireplace "v\d+(\.\d+)+" , ""
    $n = $n -replace "\s+", " "
    return $n.Trim()
}

# ============================================================
# Lose PKGs in Containern (PS4, PS2, Themes) in eigene Unterordner legen
# ============================================================
function Reorganize-Loose-SubPkgs {
    param([string]$targetPath)
    if (-not (Test-Path -LiteralPath $targetPath)) { return }
    $loosePkgs = Get-ChildItem -LiteralPath $targetPath -File -Filter "*.pkg" -ErrorAction SilentlyContinue
    if ($loosePkgs.Count -eq 0) { return }
    Write-Host "  Sortiere lose PKGs in Unterordner in $($targetPath)..." -ForegroundColor Yellow
    foreach ($pkg in $loosePkgs) {
        if (-not (Test-Path -LiteralPath $pkg.FullName)) { continue }
        
        $idMatch = [regex]::Match($pkg.BaseName, "(CUSA|SLES|SLUS|SCUS|SLPM|NPEB|NPUB)[-_]?\d{5}", "IgnoreCase")
        $titleId = if ($idMatch.Success) { $idMatch.Value.ToUpper() -replace "[-_]", "" } else { "" }
        $removeId = if ($idMatch.Success) { $idMatch.Value } else { "" }
        $cleanName = Get-CleanName -raw $pkg.BaseName -removeId $removeId
        if (-not $cleanName) { $cleanName = "Unbekannt" }
        $folderName = if ($titleId) { "$cleanName ($titleId)" } else { $cleanName }
        $folderName = $folderName -replace '[\\/:*?"<>|]', ""
        $folderName = $folderName.Trim()
        
        $targetDir = Join-Path $targetPath $folderName
        if (-not (Test-Path -LiteralPath $targetDir)) {
            New-Item -ItemType Directory -Path $targetDir -Force | Out-Null
        }
        
        # PKG verschieben
        $targetPkg = Join-Path $targetDir $pkg.Name
        Move-Item -LiteralPath $pkg.FullName -Destination $targetPkg -Force
        Write-Host "    PKG -> $folderName/" -ForegroundColor Cyan
        
        # Alle anderen zugehörigen Dateien (Cover, DLCs, TXT, URL) mit gleichem BaseName mitverschieben
        $baseSearch = [regex]::Escape($pkg.BaseName)
        $siblings = Get-ChildItem -LiteralPath $targetPath -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^$baseSearch" }
        foreach ($sibling in $siblings) {
            # Wenn es eine Bilddatei ist, benennen wir sie direkt in cover.jpg/.png um
            if ($sibling.Extension -match "\.(jpg|jpeg|png|webp)$") {
                Move-Item -LiteralPath $sibling.FullName -Destination (Join-Path $targetDir ("cover" + $sibling.Extension)) -Force
            } else {
                Move-Item -LiteralPath $sibling.FullName -Destination (Join-Path $targetDir $sibling.Name) -Force
            }
        }
        
        # Cover herunterladen wenn noch keines vorhanden (nur für PS2)
        if ($titleId -match "^(SLES|SLUS|SCUS|SLPM)") {
            $coverDest = Join-Path $targetDir "cover.jpg"
            $hasCover = $false
            foreach ($ext in @(".jpg", ".jpeg", ".png", ".webp")) {
                if (Get-ChildItem -LiteralPath $targetDir -Filter "*$ext" -ErrorAction SilentlyContinue) {
                    $hasCover = $true; break
                }
            }
            if (-not $hasCover) {
                Download-PS2-Cover -titleId $titleId -destinationPath $coverDest
            }
        }
    }
}

# ============================================================
# Auto-Sortierung: Hauptverzeichnis aufraumen
# ============================================================
function Get-Target-Path {
    param([string]$rootDir, [array]$list)
    $match = $list | Where-Object { $_.StartsWith($rootDir, [StringComparison]::OrdinalIgnoreCase) } | Select-Object -First 1
    if ($match) { return $match }
    if ($list.Count -gt 0) { return $list[0] }
    return Join-Path $rootDir "Unbekannt"
}

function Auto-Organize-Pkgs {
    param([string]$rootDir)

    $ps2Path      = Get-Target-Path -rootDir $rootDir -list $global:cfg_dir_ps2_list
    $ps4Path      = Get-Target-Path -rootDir $rootDir -list $global:cfg_dir_ps4_list
    $toolsPath    = Get-Target-Path -rootDir $rootDir -list $global:cfg_dir_tools_list
    $pkgToolsPath = Get-Target-Path -rootDir $rootDir -list $global:cfg_dir_pkgtools_list
    $themesPath   = Get-Target-Path -rootDir $rootDir -list $global:cfg_dir_themes_list

    # Ordner erstellen falls nicht vorhanden
    foreach ($p in @($ps2Path, $ps4Path, $toolsPath, $pkgToolsPath, $themesPath)) {
        if (-not (Test-Path -LiteralPath $p)) { New-Item -ItemType Directory -Path $p -Force | Out-Null }
    }

    $systemDirs = @('PS4_System', 'PS4 Bibliothek System', 'Savegame_Backups')
    $systemDirs += @($ps2Path, $ps4Path, $toolsPath, $pkgToolsPath, $themesPath) | ForEach-Object { Split-Path $_ -Leaf }

    # --- Lose PKG-Dateien im Root sortieren ---
    $loosePkgs = Get-ChildItem -LiteralPath $rootDir -File -Filter "*.pkg" -ErrorAction SilentlyContinue
    if ($loosePkgs.Count -gt 0) {
        Write-Host "Lose PKG-Dateien gefunden - sortiere automatisch..." -ForegroundColor Yellow
        foreach ($pkg in $loosePkgs) {
            $idMatch = [regex]::Match($pkg.BaseName, "(CUSA|SLES|SLUS|SCUS|SLPM|NPEB|NPUB)[-_]?\d{5}", "IgnoreCase")
            $titleId = if ($idMatch.Success) { $idMatch.Value.ToUpper() -replace "[-_]", "" } else { "" }
            $removeId2 = if ($idMatch.Success) { $idMatch.Value } else { "" }
            $cleanName = Get-CleanName -raw $pkg.BaseName -removeId $removeId2
            if (-not $cleanName) { $cleanName = "Unbekannt" }

            $isPs2    = $titleId -match "^(SLES|SLUS|SCUS|SLPM)"
            $isTheme  = $pkg.BaseName -match "(theme|design|hintergrund)"
            $isPkgTool = $pkg.BaseName -match "(pkg.?tool|pkg.?edit|fpkg|fake.?pkg|orbis)"
            $isTool   = (-not $titleId) -or ($pkg.BaseName -match "(tool|app|homebrew|hen|goldhen|ftp|explorer|backup|emulator|payload|installer|multiman|retroarch)")

            if ($isPs2) {
                $targetCont = $ps2Path
                $lbl = "PS2"
                $col = "Cyan"
            } elseif ($isTheme) {
                $targetCont = $themesPath
                $lbl = "Theme"
                $col = "Magenta"
            } elseif ($isPkgTool) {
                $targetCont = $pkgToolsPath
                $lbl = "PKGTl"
                $col = "Yellow"
            } elseif ($isTool -and -not $isPs2) {
                $targetCont = $toolsPath
                $lbl = "Tool"
                $col = "Yellow"
            } else {
                $targetCont = $ps4Path
                $lbl = "PS4"
                $col = "Green"
            }

            Write-Host "  $lbl -> $($targetCont | Split-Path -Leaf)/$($pkg.Name)" -ForegroundColor $col
            $baseSearch = [regex]::Escape($pkg.BaseName)
            $siblings = Get-ChildItem -LiteralPath $rootDir -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^$baseSearch" }
            foreach ($sibling in $siblings) {
                Move-Item -LiteralPath $sibling.FullName -Destination (Join-Path $targetCont $sibling.Name) -Force
            }
        }
    }

    # --- Lose Ordner im Root in korrekte Container verschieben ---
    $looseDirs = Get-ChildItem -LiteralPath $rootDir -Directory -Force -ErrorAction SilentlyContinue |
                 Where-Object { $systemDirs -notcontains $_.Name }
    foreach ($d in $looseDirs) {
        $nm = $d.Name.ToLower()
        # Sicherheits-Check: Systemordner auf keinen Fall verschieben
        $isSystem = $false
        foreach ($sysDir in $systemDirs) { if ($d.Name -ieq $sysDir) { $isSystem = $true; break } }
        if ($isSystem) { continue }
        
        if ($d.Name -match "PS2") {
            $dest = $ps2Path
            Write-Host "  PS2-Ordner -> $(Split-Path $ps2Path -Leaf)/$($d.Name)" -ForegroundColor Cyan
        } elseif ($nm -match "(theme|design|hintergrund|teams)") {
            $dest = $themesPath
            Write-Host "  Theme-Ordner -> $(Split-Path $themesPath -Leaf)/$($d.Name)" -ForegroundColor Magenta
        } elseif ($nm -match "(pkg.?tool|pkg.?edit|orbis)") {
            $dest = $pkgToolsPath
            Write-Host "  PKGTool-Ordner -> $(Split-Path $pkgToolsPath -Leaf)/$($d.Name)" -ForegroundColor Yellow
        } elseif ($nm -match "(tool|app|homebrew|emulator|payload)") {
            $dest = $toolsPath
            Write-Host "  Tool-Ordner -> $(Split-Path $toolsPath -Leaf)/$($d.Name)" -ForegroundColor Yellow
        } else {
            $dest = $ps4Path
            Write-Host "  PS4-Ordner -> $(Split-Path $ps4Path -Leaf)/$($d.Name)" -ForegroundColor Green
        }
        $target = Join-Path $dest $d.Name
        if (-not (Test-Path -LiteralPath $target)) {
            Move-Item -LiteralPath $d.FullName -Destination $dest -Force
        }
    }

    # --- Lose PKGs in Containern in eigene Unterordner legen ---
    Reorganize-Loose-SubPkgs -targetPath $ps4Path
    Reorganize-Loose-SubPkgs -targetPath $themesPath
    Reorganize-Loose-SubPkgs -targetPath $ps2Path
    Reorganize-Loose-SubPkgs -targetPath $toolsPath
    Reorganize-Loose-SubPkgs -targetPath $pkgToolsPath
}

# ============================================================
# Start (Konfiguration einlesen & Ordnerstrukturen initialisieren)
# ============================================================
$configPath = Join-Path (Split-Path -Parent $scriptPath) "config\config.json"
$scanRoots = @()

function Parse-Category-Paths {
    param([string]$rawStr, [string]$defaultName, [array]$roots)
    $lines = $rawStr -split "`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne "" }
    $outList = @()
    foreach ($L in $lines) {
        if ($L -notmatch "^[a-zA-Z]:") {
            foreach ($r in $roots) { $outList += Join-Path $r $L }
        } else {
            $outList += $L
        }
    }
    if ($outList.Count -eq 0) {
        foreach ($r in $roots) { $outList += Join-Path $r $defaultName }
    }
    return $outList | Select-Object -Unique
}

$global:cfg_dir_ps4_list = @()
$global:cfg_dir_ps2_list = @()
$global:cfg_dir_tools_list = @()
$global:cfg_dir_pkgtools_list = @()
$global:cfg_dir_themes_list = @()
$global:cfg_dir_saves_list = @()

if (Test-Path -LiteralPath $configPath) {
    try {
        $configRaw = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8
        $config = ConvertFrom-Json $configRaw
        if ($config.PSObject.Properties['ps4_scan_dirs'] -and $config.ps4_scan_dirs -ne $null) {
            $rawDirs = $config.ps4_scan_dirs
            if ($rawDirs -is [string] -and $rawDirs -match "^\[") {
                $scanRoots = ConvertFrom-Json $rawDirs
            } else {
                if ($rawDirs -is [array]) { $scanRoots = $rawDirs } else { $scanRoots = @($rawDirs) }
            }
        } elseif ($config.PSObject.Properties['scan_dirs'] -and $config.scan_dirs -ne $null) {
            if ($config.scan_dirs -is [array]) { $scanRoots = $config.scan_dirs } else { $scanRoots = @($config.scan_dirs) }
        }
        $scanRoots = @($scanRoots | Where-Object { [string]::IsNullOrWhiteSpace($_) -eq $false })
        
        $global:cfg_dir_ps4_list = Parse-Category-Paths -rawStr ($config.ps4_dir_ps4) -defaultName "Playstation 4 Spiele" -roots $scanRoots
        $global:cfg_dir_ps2_list = Parse-Category-Paths -rawStr ($config.ps4_dir_ps2) -defaultName ("PS2 " + [char]0x2013 + " PS4 Ported") -roots $scanRoots
        $global:cfg_dir_tools_list = Parse-Category-Paths -rawStr ($config.ps4_dir_tools) -defaultName "Tools" -roots $scanRoots
        $global:cfg_dir_pkgtools_list = Parse-Category-Paths -rawStr ($config.ps4_dir_pkgtools) -defaultName "PKG Tools" -roots $scanRoots
        $global:cfg_dir_themes_list = Parse-Category-Paths -rawStr ($config.ps4_dir_themes) -defaultName "Themes" -roots $scanRoots
        $global:cfg_dir_saves_list = Parse-Category-Paths -rawStr ($config.ps4_dir_saves) -defaultName "Savegame_Backups" -roots $scanRoots
    } catch {
        Write-Host "Warnung: Fehler beim Lesen der config.json. Standardpfade werden genutzt." -ForegroundColor Yellow
    }
}

# Fallback & Standardpfade initialisieren
if ($scanRoots.Count -eq 0) {
    $scanRoots = @($root)
    if (Test-Path -LiteralPath "D:\ps4") { $scanRoots += "D:\ps4" }
    
    # In config.json speichern, damit der User sie sieht und anpassen kann
    if (Test-Path -LiteralPath $configPath) {
        try {
            $configRaw = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8
            $config = ConvertFrom-Json $configRaw
            $config | Add-Member -MemberType NoteProperty -Name "ps4_scan_dirs" -Value (ConvertTo-Json $scanRoots -Compress) -Force
            $jsonOut = ConvertTo-Json $config -Depth 5
            [System.IO.File]::WriteAllText($configPath, $jsonOut, [System.Text.Encoding]::UTF8)
        } catch {}
    } else {
        $newConfig = @{
            ps4_scan_dirs = (ConvertTo-Json $scanRoots -Compress)
            ps4_ip = "10.0.0.171"
        }
        $jsonOut = ConvertTo-Json $newConfig -Depth 5
        $parentDir = Split-Path -Parent $configPath
        if (-not (Test-Path -LiteralPath $parentDir)) { New-Item -ItemType Directory -Path $parentDir -Force | Out-Null }
        [System.IO.File]::WriteAllText($configPath, $jsonOut, [System.Text.Encoding]::UTF8)
    }
}

Write-Host "Initialisiere Ordnerstrukturen und organisiere lose PKGs..."
foreach ($sr in $scanRoots) {
    if (-not (Test-Path -LiteralPath $sr)) {
        try {
            New-Item -ItemType Directory -Path $sr -Force | Out-Null
            Write-Host "  [+] Hauptverzeichnis erstellt: $sr" -ForegroundColor Green
        } catch {
            Write-Host "  [-] Fehler beim Erstellen von $($sr) - $_" -ForegroundColor Red
            continue
        }
    }
    
    $ps2DirName = $global:cfg_dir_ps2
    $subfolders = @(
        $global:cfg_dir_ps4,
        $global:cfg_dir_ps2,
        $global:cfg_dir_themes,
        $global:cfg_dir_pkgtools,
        $global:cfg_dir_tools,
        $global:cfg_dir_saves
    )
    
    foreach ($sub in $subfolders) {
        $subPath = Join-Path $sr $sub
        if (-not (Test-Path -LiteralPath $subPath)) {
            try {
                New-Item -ItemType Directory -Path $subPath -Force | Out-Null
                Write-Host "  [+] Unterordner erstellt: $sub in $sr" -ForegroundColor Green
            } catch {
                Write-Host "  [-] Fehler beim Erstellen von $($subPath) - $_" -ForegroundColor Red
            }
        }
    }
    
    # Auto-Organizer für dieses Verzeichnis ausführen
    Auto-Organize-Pkgs -rootDir $sr
}

Write-Host ""
Write-Host "Scanne Spiele-Ordner..."

$dirs = @()
foreach ($sr in $scanRoots) {
    if (Test-Path -LiteralPath $sr) {
        $dirs += Get-ChildItem -LiteralPath $sr -Directory -Force -ErrorAction SilentlyContinue |
                 Where-Object { $_.Name -notin @('PS4_System', 'PS4 Bibliothek System') }
    }
}

# Add any custom container paths that are not already found
$allContainers = $global:cfg_dir_ps4_list + $global:cfg_dir_ps2_list + $global:cfg_dir_tools_list + $global:cfg_dir_pkgtools_list + $global:cfg_dir_themes_list + $global:cfg_dir_saves_list
foreach ($c in $allContainers) {
    if (Test-Path -LiteralPath $c) {
        $existing = $dirs | Where-Object { $_.FullName -ieq $c }
        if (-not $existing) {
            $dirs += Get-Item -LiteralPath $c -ErrorAction SilentlyContinue
        }
    }
}

$results         = @()
$totalBytes      = [long]0
$totalFilesCount = 0
$totalPkgsCount  = 0

# ============================================================
# Container-Erkennung & Scan
# ============================================================
foreach ($dir in $dirs) {
    $isContainer = $false

    # Explizit als Container markierte Ordner
    if ($global:cfg_dir_ps4_list -contains $dir.FullName -or
        $global:cfg_dir_ps2_list -contains $dir.FullName -or
        $global:cfg_dir_tools_list -contains $dir.FullName -or
        $global:cfg_dir_pkgtools_list -contains $dir.FullName -or
        $global:cfg_dir_themes_list -contains $dir.FullName -or
        $global:cfg_dir_saves_list -contains $dir.FullName -or
        $dir.Name -match "PS2.*Ported" -or
        $dir.Name -match "^(Designs|Themes|Teams)$" -or
        $dir.Name -match "^(Playstation 4 Spiele|Tools|Apps|Homebrew|PKG Tools|Savegame_Backups)$") {
        $isContainer = $true
    } else {
        # Auto-Erkennung: Hat Unterordner, aber keine direkten PKGs -> Container
        $directPkgs = Get-ChildItem -LiteralPath $dir.FullName -File -Filter "*.pkg" -ErrorAction SilentlyContinue
        $subDirs    = Get-ChildItem -LiteralPath $dir.FullName -Directory -ErrorAction SilentlyContinue
        if ($subDirs.Count -gt 0 -and $directPkgs.Count -eq 0) { $isContainer = $true }
    }

    if ($isContainer) {
        Write-Host "  Container-Ordner: $($dir.Name)"

        # 1. Unterordner als einzelne Eintraege
        $subDirs = Get-ChildItem -LiteralPath $dir.FullName -Directory -Force -ErrorAction SilentlyContinue
        foreach ($subDir in $subDirs) {
            Write-Host "    Scanne Unterordner: $($subDir.Name) ..."
            $files = Get-ChildItem -LiteralPath $subDir.FullName -Recurse -File -Force -ErrorAction SilentlyContinue

            # Cover pruefen / herunterladen
            $hasImg = $files | Where-Object { $_.Extension -match "\.(jpg|jpeg|png|webp|gif|bmp|jfif)$" }
            if (-not $hasImg) {
                $idMatch = [regex]::Match($subDir.Name, "(SLES|SLUS|SCUS|SLPM|CUSA)[-_]?\d{5}", "IgnoreCase")
                $tId = $null
                $removeId = ""
                
                if ($idMatch.Success) {
                    $tId = $idMatch.Value.ToUpper() -replace "[-_]", ""
                    $removeId = $idMatch.Value
                } else {
                    # For Save Games, try to find CUSA inside subdirectories
                    $cusaDir = Get-ChildItem -LiteralPath $subDir.FullName -Directory -Recurse -Depth 3 -Filter "CUSA*" -ErrorAction SilentlyContinue | Select-Object -First 1
                    if ($cusaDir -and $cusaDir.Name -match "^CUSA\d{5}") {
                        $tId = $cusaDir.Name
                    }
                }

                if ($tId) {
                    $coverDest = Join-Path $subDir.FullName "cover.jpg"
                    if ($tId -match "^(SLES|SLUS|SCUS|SLPM)") {
                        Download-PS2-Cover -titleId $tId -destinationPath $coverDest
                    } else {
                        $cleanN = Get-CleanName -raw $subDir.Name -removeId $removeId
                        Download-PS4-Cover -gameName $cleanN -cusaId $tId -destinationPath $coverDest
                    }
                    $files = Get-ChildItem -LiteralPath $subDir.FullName -Recurse -File -Force -ErrorAction SilentlyContinue
                }
            }

            $sizeBytes = [long]0; $pkgCount = 0; $fileList = @()
            foreach ($file in $files) {
                $sizeBytes += $file.Length
                $isPkg = $file.Extension.ToLower() -eq '.pkg'
                if ($isPkg) { $pkgCount++ }
                $fileList += [PSCustomObject]@{
                    name      = $file.Name
                    relPath   = $file.FullName.Substring($subDir.FullName.Length + 1)
                    sizeBytes = $file.Length
                    isPkg     = $isPkg
                }
            }
            $totalBytes      += $sizeBytes
            $totalFilesCount += $files.Count
            $totalPkgsCount  += $pkgCount
            $sorted = $fileList | Sort-Object @{E={$_.isPkg};D=$true}, @{E={$_.sizeBytes};D=$true}
            $results += [PSCustomObject]@{
                folder    = $subDir.FullName
                parent    = $dir.Name
                sizeBytes = $sizeBytes
                fileCount = $files.Count
                pkgCount  = $pkgCount
                files     = $sorted
            }
        }

        # 2. Themes-Ordner: .rar Dateien als einzelne Eintraege (jede .rar = 1 Theme)
        $isThemesDir = $dir.Name -match "^(Designs|Themes|Teams)$"
        if ($isThemesDir) {
            Write-Host "    Themes-Modus: Scanne .rar Dateien..."
            $rarFiles = Get-ChildItem -LiteralPath $dir.FullName -File | Where-Object { $_.Extension -eq '.rar' }
            Write-Host "    Gefundene RAR-Dateien: $($rarFiles.Count)"
            foreach ($rar in $rarFiles) {
                # Passendes Cover suchen (.jpg/.jpeg/.png mit gleichem Basisnamen)
                $coverRelPath = $null
                foreach ($ext in @(".jpg", ".jpeg", ".png", ".webp")) {
                    $sib = Join-Path $dir.FullName ($rar.BaseName + $ext)
                    if (Test-Path -LiteralPath $sib) { $coverRelPath = $rar.BaseName + $ext; break }
                }
                $fileList = @([PSCustomObject]@{
                    name      = $rar.Name
                    relPath   = $rar.Name
                    sizeBytes = $rar.Length
                    isPkg     = $false
                })
                $entrySize = $rar.Length
                if ($coverRelPath) {
                    $cf = Get-Item -LiteralPath (Join-Path $dir.FullName $coverRelPath) -ErrorAction SilentlyContinue
                    if ($cf) {
                        $fileList += [PSCustomObject]@{ name=$cf.Name; relPath=$coverRelPath; sizeBytes=$cf.Length; isPkg=$false }
                        $entrySize += $cf.Length
                        $totalFilesCount++
                    }
                }
                $totalBytes      += $rar.Length
                $totalFilesCount++
                $results += [PSCustomObject]@{
                    folder    = $rar.FullName
                    parent    = $dir.Name
                    sizeBytes = $entrySize
                    fileCount = $fileList.Count
                    pkgCount  = 0
                    files     = $fileList
                }
            }
        } else {
            # 3. Direkte PKG-Dateien im Container (Fallback fuer andere Container)
            $directPkgs = Get-ChildItem -LiteralPath $dir.FullName -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -eq '.pkg' }
            foreach ($pkg in $directPkgs) {
                Write-Host "    Scanne PKG: $($pkg.Name) ..."
                $idMatch = [regex]::Match($pkg.Name, "(SLES|SLUS|SCUS|SLPM|CUSA)[-_]?\d{5}", "IgnoreCase")
                $tId = if ($idMatch.Success) { $idMatch.Value.ToUpper() -replace "[-_]", "" } else { "" }
                $coverRelPath = $null
                foreach ($ext in @(".jpg",".jpeg",".png",".webp",".gif",".bmp",".jfif")) {
                    $sib = Join-Path $dir.FullName ($pkg.BaseName + $ext)
                    if (Test-Path -LiteralPath $sib) { $coverRelPath = $pkg.BaseName + $ext; break }
                }
                if (-not $coverRelPath) {
                    # Versuche ein beliebiges Bild zu finden, falls keins den genauen Namen hat
                    $anyImg = Get-ChildItem -LiteralPath $dir.FullName -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -match "\.(jpg|jpeg|png|webp|gif|bmp|jfif)$" } | Select-Object -First 1
                    if ($anyImg) { $coverRelPath = $anyImg.Name }
                }
                if (-not $coverRelPath -and $tId) {
                    $coverDest = Join-Path $dir.FullName ($pkg.BaseName + ".jpg")
                    if ($tId -match "^(SLES|SLUS|SCUS|SLPM)") {
                        Download-PS2-Cover -titleId $tId -destinationPath $coverDest
                    } else {
                        $removeId3 = if ($idMatch.Success) { $idMatch.Value } else { "" }
                        $cleanN = Get-CleanName -raw $pkg.BaseName -removeId $removeId3
                        Download-PS4-Cover -gameName $cleanN -cusaId $tId -destinationPath $coverDest
                    }
                    if (Test-Path -LiteralPath $coverDest) { $coverRelPath = $pkg.BaseName + ".jpg" }
                }
                $totalBytes      += $pkg.Length
                $totalFilesCount++
                $totalPkgsCount++
                $fileList = @([PSCustomObject]@{ name=$pkg.Name; relPath=$pkg.Name; sizeBytes=$pkg.Length; isPkg=$true })
                if ($coverRelPath) {
                    $cf = Get-Item -LiteralPath (Join-Path $dir.FullName $coverRelPath) -ErrorAction SilentlyContinue
                    if ($cf) {
                        $fileList += [PSCustomObject]@{ name=$cf.Name; relPath=$coverRelPath; sizeBytes=$cf.Length; isPkg=$false }
                        $totalFilesCount++
                    }
                }
                $results += [PSCustomObject]@{
                    folder    = $pkg.FullName
                    parent    = $dir.Name
                    sizeBytes = $pkg.Length
                    fileCount = $fileList.Count
                    pkgCount  = 1
                    files     = $fileList
                }
            }
        }
    } else {
        # Normaler Spieleordner (kein Container)
        Write-Host "  Scanne: $($dir.Name) ..."
        $files = Get-ChildItem -LiteralPath $dir.FullName -Recurse -File -Force -ErrorAction SilentlyContinue

        # Cover pruefen / herunterladen
        $hasImg = $files | Where-Object { $_.Extension -match "\.(jpg|jpeg|png|webp|gif|bmp|jfif)$" }
        if (-not $hasImg) {
            $idMatch = [regex]::Match($dir.Name, "(CUSA|SLES|SLUS|SCUS|SLPM)[-_]?\d{5}", "IgnoreCase")
            if (-not $idMatch.Success) {
                # Auch PKG-Dateinamen pruefen
                $pkgFile = $files | Where-Object { $_.Extension -eq ".pkg" } | Select-Object -First 1
                if ($pkgFile) { $idMatch = [regex]::Match($pkgFile.Name, "(CUSA|SLES|SLUS|SCUS|SLPM)[-_]?\d{5}", "IgnoreCase") }
            }
            if ($idMatch.Success) {
                $tId = $idMatch.Value.ToUpper() -replace "[-_]", ""
                $coverDest = Join-Path $dir.FullName "cover.jpg"
                if ($tId -match "^(SLES|SLUS|SCUS|SLPM)") {
                    Download-PS2-Cover -titleId $tId -destinationPath $coverDest
                } else {
                    $cleanN = Get-CleanName -raw $dir.Name -removeId $idMatch.Value
                    Download-PS4-Cover -gameName $cleanN -cusaId $tId -destinationPath $coverDest
                }
                $files = Get-ChildItem -LiteralPath $dir.FullName -Recurse -File -Force -ErrorAction SilentlyContinue
            }
        }

        $sizeBytes = [long]0; $pkgCount = 0; $fileList = @()
        foreach ($file in $files) {
            $sizeBytes += $file.Length
            $isPkg = $file.Extension.ToLower() -eq '.pkg'
            if ($isPkg) { $pkgCount++ }
            $fileList += [PSCustomObject]@{
                name      = $file.Name
                relPath   = $file.FullName.Substring($dir.FullName.Length + 1)
                sizeBytes = $file.Length
                isPkg     = $isPkg
            }
        }
        $totalBytes      += $sizeBytes
        $totalFilesCount += $files.Count
        $totalPkgsCount  += $pkgCount
        $sorted = $fileList | Sort-Object @{E={$_.isPkg};D=$true}, @{E={$_.sizeBytes};D=$true}
        $results += [PSCustomObject]@{
            folder    = $dir.FullName
            parent    = $null
            sizeBytes = $sizeBytes
            fileCount = $files.Count
            pkgCount  = $pkgCount
            files     = $sorted
        }
    }
}

# ============================================================
# Ergebnisse speichern
# ============================================================
$output = [PSCustomObject]@{
    generated       = (Get-Date -Format 'dd.MM.yyyy HH:mm:ss')
    totalBytes      = $totalBytes
    totalFilesCount = $totalFilesCount
    totalPkgsCount  = $totalPkgsCount
    foldersCount    = $results.Count
    folders         = $results
}

$outPathJson = Join-Path $scriptPath '..\db\ps4_sizes.json'
$json = $output | ConvertTo-Json -Depth 5
[System.IO.File]::WriteAllText($outPathJson, $json, [System.Text.Encoding]::UTF8)

$outPathJs = Join-Path $scriptPath '..\db\ps4_sizes.js'
$jsContent = "const DATABASE = $json;"
[System.IO.File]::WriteAllText($outPathJs, $jsContent, [System.Text.Encoding]::UTF8)

$ps4Count = @($results | Where-Object { $_.parent -eq 'Playstation 4 Spiele' -or ($_.parent -eq $null -and $_.folder -match 'Playstation 4 Spiele') }).Count
$ps2Count = @($results | Where-Object { $_.parent -match 'PS2' -or ($_.parent -eq $null -and $_.folder -match 'PS2') }).Count
$themeCount = @($results | Where-Object { $_.parent -match '^(Designs|Themes|Teams)$' -or ($_.parent -eq $null -and $_.folder -match 'Themes') }).Count
$toolCount = @($results | Where-Object { $_.parent -match '^(Tools|Apps|Homebrew|PKG Tools)$' -or ($_.parent -eq $null -and ($_.folder -match 'Tools' -or $_.folder -match 'Apps')) }).Count
$otherCount = $results.Count - ($ps4Count + $ps2Count + $themeCount + $toolCount)

Write-Host ""
Write-Host "============================================="
Write-Host "Scan erfolgreich beendet!"
Write-Host "Einträge gesamt:       $($results.Count)"
Write-Host "  -> PS4 Spiele:       $ps4Count"
Write-Host "  -> PS2 Spiele:       $ps2Count"
Write-Host "  -> Themes/Designs:   $themeCount"
Write-Host "  -> Tools & Apps:     $toolCount"
if ($otherCount -gt 0) {
Write-Host "  -> Sonstige:         $otherCount"
}
Write-Host "Gesamtgröße:          $([math]::Round($totalBytes / 1GB, 2)) GB"
Write-Host "Dateien gesamt:       $totalFilesCount"
Write-Host "PKGs gesamt:          $totalPkgsCount"
Write-Host "Gespeichert:"
Write-Host "  -> $outPathJson"
Write-Host "  -> $outPathJs"
Write-Host "============================================="
