import json
import os
import sys
import shutil
import threading
import subprocess
import re
from ftplib import FTP
import ftplib
import io
import mimetypes
import socket
import struct
import base64
import urllib.request
import sqlite3
import tempfile
import time
from urllib.parse import urlparse, parse_qs, unquote, quote
from http.server import SimpleHTTPRequestHandler, HTTPServer
from http.server import ThreadingHTTPServer


PORT = 8000
# MANAGER_DIR = PS4 Bibliothek System-Ordner (= Elternordner von 'backend')
MANAGER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# ROOT_DIR = Absoluter Spielepfad (= Elternordner von PS4 Bibliothek System)
ROOT_DIR = os.path.dirname(MANAGER_DIR)
GAMES_ROOT = ROOT_DIR

CACHE_DIR = os.path.join(MANAGER_DIR, "cache")
os.makedirs(CACHE_DIR, exist_ok=True)
SAVES_CACHE_PATH = os.path.join(MANAGER_DIR, "db", "ps4_saves_cache.json")

STORAGE_CACHE_PATH = os.path.join(MANAGER_DIR, "db", "storage_cache.json")

def load_storage_cache():
    if os.path.exists(STORAGE_CACHE_PATH):
        try:
            with open(STORAGE_CACHE_PATH, "r", encoding="utf-8-sig") as f:
                return json.load(f)
        except:
            pass
    return {"data": None, "timestamp": 0}

def save_storage_cache(cache):
    try:
        with open(STORAGE_CACHE_PATH, "w", encoding="utf-8-sig") as f:
            json.dump(cache, f)
    except:
        pass

STORAGE_CACHE = load_storage_cache()

def is_safe_path(path):
    allowed_bases = [
        "/data/pkg",
        "/user/screenshot",
        "/user/video",
        "/user/home",
        "/user/data/temp",
        "/user/av_contents"
    ]
    norm_path = path.replace("\\", "/").lower()
    blocked_keywords = ["/user/app/", "/system/", "/system_data/", "/system_ex/", "/user/license/", "/user/appmeta/"]
    for bk in blocked_keywords:
        if bk in norm_path:
            return False
    for ab in allowed_bases:
        if norm_path.startswith(ab):
            return True
    return False

def load_saves_cache():
    if os.path.exists(SAVES_CACHE_PATH):
        try:
            with open(SAVES_CACHE_PATH, "r", encoding="utf-8-sig") as f:
                return json.load(f)
        except:
            pass
    return {}

def save_saves_cache(cache):
    try:
        with open(SAVES_CACHE_PATH, "w", encoding="utf-8-sig") as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
    except:
        pass

def parse_sfo(data):
    try:
        if data[:4] != b'\x00PSF':
            return {}
        key_table_start, value_table_start, num_entries = struct.unpack('<III', data[8:20])
        entries = []
        for i in range(num_entries):
            offset = 20 + i * 16
            key_offset, param_type, param_len, param_max_len, value_offset = struct.unpack('<HHIII', data[offset:offset+16])
            entries.append((key_offset, param_type, param_len, value_offset))
            
        metadata = {}
        for key_offset, param_type, param_len, value_offset in entries:
            k_start = key_table_start + key_offset
            k_end = data.find(b'\x00', k_start)
            key = data[k_start:k_end].decode('utf-8', errors='ignore')
            
            v_start = value_table_start + value_offset
            if param_type == 0x0204: # String
                v_end = v_start + param_len
                val = data[v_start:v_end].rstrip(b'\x00').decode('utf-8', errors='ignore')
            elif param_type == 0x0404: # Integer
                val = struct.unpack('<I', data[v_start:v_start+4])[0]
            else:
                val = data[v_start:v_start+param_len]
            metadata[key] = val
        return metadata
    except:
        return {}

def scan_media_ftp(ftp, base_dir, allowed_exts, max_time=5):
    start_time = time.time()
    results = []
    try:
        try: app_folders = [x[0] for x in ftp.mlsd(base_dir) if x[0] not in ('.', '..')]
        except Exception:
            try:
                ftp.cwd(base_dir)
                app_folders = [x for x in ftp.nlst() if x not in ('.', '..')]
            except Exception:
                return []
                
        for app in app_folders:
            if time.time() - start_time > max_time: break
            app_path = f"{base_dir}/{app}"
            try: game_folders = [x[0] for x in ftp.mlsd(app_path) if x[0] not in ('.', '..')]
            except Exception:
                try:
                    ftp.cwd(app_path)
                    game_folders = [x for x in ftp.nlst() if x not in ('.', '..')]
                except Exception:
                    continue
                    
            for game in game_folders:
                if time.time() - start_time > max_time: break
                game_path = f"{app_path}/{game}"
                try: items = list(ftp.mlsd(game_path))
                except Exception:
                    try:
                        ftp.cwd(game_path)
                        items = [(x, {}) for x in ftp.nlst()]
                    except Exception:
                        continue
                        
                for name, facts in items:
                    if time.time() - start_time > max_time: break
                    if name in ('.', '..'):
                        continue
                    
                    is_dir = facts.get('type') == 'dir'
                    if not is_dir and 'type' not in facts:
                        try:
                            prev_dir = ftp.pwd()
                            ftp.cwd(f"{game_path}/{name}")
                            ftp.cwd(prev_dir)
                            is_dir = True
                        except Exception:
                            is_dir = False
                            
                    if is_dir:
                        sub_path = f"{game_path}/{name}"
                        try: sub_files = list(ftp.mlsd(sub_path))
                        except Exception:
                            try:
                                ftp.cwd(sub_path)
                                sub_files = [(x, {}) for x in ftp.nlst()]
                            except Exception:
                                continue
                        for sname, sfacts in sub_files:
                            if sname in ('.', '..'):
                                continue
                            ext = sname.lower().split('.')[-1]
                            if ext in allowed_exts:
                                sz = sfacts.get('size')
                                if sz is None:
                                    try: sz = ftp.size(f"{sub_path}/{sname}")
                                    except Exception: sz = 0
                                else:
                                    sz = int(sz)
                                results.append({
                                    "name": sname,
                                    "path": f"{sub_path}/{sname}",
                                    "size": sz,
                                    "game": game
                                })
                    else:
                        ext = name.lower().split('.')[-1]
                        if ext in allowed_exts:
                            sz = facts.get('size')
                            if sz is None:
                                try: sz = ftp.size(f"{game_path}/{name}")
                                except Exception: sz = 0
                            else:
                                sz = int(sz)
                            results.append({
                                "name": name,
                                "path": f"{game_path}/{name}",
                                "size": sz,
                                "game": game
                            })
    except Exception as e:
        pass
    return results

def ftp_delete_recursive(ftp, path):
    try:
        ftp.delete(path)
        return 1
    except Exception:
        pass
    try:
        try: items = list(ftp.mlsd(path))
        except Exception:
            try:
                ftp.cwd(path)
                items = [(x, {}) for x in ftp.nlst()]
            except Exception:
                ftp.rmd(path)
                return 1
        deleted_count = 0
        for name, facts in items:
            if name in ('.', '..'): continue
            sub_path = f"{path}/{name}"
            deleted_count += ftp_delete_recursive(ftp, sub_path)
        ftp.rmd(path)
        return deleted_count + 1
    except Exception as e:
        raise Exception(f"Failed to delete {path}: {str(e)}")

def resolve_save_meta(cusa_id, ftp_conn=None):
    cache = load_saves_cache()
    
    # Return from cache only if it has a valid name and cover, or if we can't check FTP anyway
    if cusa_id in cache:
        cached_entry = cache[cusa_id]
        if cached_entry.get("cover") or not ftp_conn:
            return cached_entry

    local_name = "Unbekannt"
    local_cover = None

    # Check local PC database (ps4_sizes.json)
    try:
        db_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "db", "ps4_sizes.json")
        if os.path.exists(db_path):
            with open(db_path, "r", encoding="utf-8-sig") as f:
                db = json.load(f)
                for folder in db.get("folders", []):
                    f_name = os.path.basename(folder["folder"])
                    match = re.search(r'([A-Za-z]{4}\d{5})', f_name)
                    if match and match.group(1).upper() == cusa_id:
                        clean_name = re.sub(r'\(?[A-Za-z]{4}\d{5}\)?', '', f_name)
                        clean_name = re.sub(r'v\s?\d+\.\d+', '', clean_name, flags=re.IGNORECASE)
                        local_name = clean_name.replace('_', ' ').replace('-', ' ').strip()
                        
                        files_arr = folder.get("files", [])
                        if not isinstance(files_arr, list): files_arr = [files_arr]
                        for f_item in files_arr:
                            if f_item["name"].lower().endswith(('.jpg', '.png', '.jpeg', '.webp')):
                                abs_cover_path = os.path.join(folder['folder'], f_item.get('relPath', f_item['name']))
                                if len(abs_cover_path) > 1 and abs_cover_path[1] == ':':
                                    local_cover = "/" + abs_cover_path.replace('\\', '/')
                                else:
                                    local_cover = "../" + abs_cover_path.replace('\\', '/')
                                break
                        break
    except:
        pass

    # Disabled: The PS4 GoldHEN FTP Server often hangs indefinitely when requesting SIZE or RETR
    # on non-existent appmeta files, which freezes the entire backend.
    # if ftp_conn:
    #     try:
    #         pass
    #     except:
    #         pass

    # Automatischer Bildabruf (Bing) wurde entfernt
    # Final fallback for name
    if local_name == "Unbekannt":
        local_name = cusa_id

    # Cache the best result we found
    cache[cusa_id] = {
        "name": local_name,
        "cover": local_cover
    }
    save_saves_cache(cache)
    return cache[cusa_id]

copy_status = {
    "active": False,
    "current_folder": "",
    "copied_count": 0,
    "total_count": 0,
    "percent": 0,
    "error": None,
    "log": []
}

def copy_thread_func(folders, destination):
    global copy_status
    copy_status["active"] = True
    copy_status["copied_count"] = 0
    copy_status["total_count"] = len(folders)
    copy_status["percent"] = 0
    copy_status["error"] = None
    copy_status["log"] = [f"Starte Kopiervorgang nach: {destination}"]
    
    try:
        # Zielverzeichnis erstellen, falls nicht vorhanden
        os.makedirs(destination, exist_ok=True)
        
        for folder in folders:
            # Slashes normalisieren für Windows-Betriebssystem
            norm_folder = folder.replace('/', os.sep).replace('\\', os.sep)
            copy_status["current_folder"] = norm_folder
            copy_status["log"].append(f"Kopiere: {norm_folder}...")
            
            src_path = os.path.join(ROOT_DIR, norm_folder)
            dst_path = os.path.join(destination, norm_folder)
            
            # Sicherstellen, dass der übergeordnete Ordner im Ziel existiert
            dst_parent = os.path.dirname(dst_path)
            if dst_parent:
                os.makedirs(dst_parent, exist_ok=True)
            
            if os.path.exists(dst_path):
                copy_status["log"].append(f"Bereits vorhanden (wird übersprungen): {norm_folder}")
            else:
                if os.path.isdir(src_path):
                    shutil.copytree(src_path, dst_path)
                else:
                    shutil.copy2(src_path, dst_path)
                
            copy_status["copied_count"] += 1
            copy_status["percent"] = int((copy_status["copied_count"] / copy_status["total_count"]) * 100)
            copy_status["log"].append(f"Erfolgreich kopiert: {norm_folder}")
            
        copy_status["log"].append("Kopiervorgang erfolgreich abgeschlossen!")
    except Exception as e:
        copy_status["error"] = str(e)
        copy_status["log"].append(f"FEHLER beim Kopieren: {str(e)}")
    finally:
        copy_status["active"] = False

class PS4SystemHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Dateien aus dem Root-Verzeichnis ausliefern
        super().__init__(*args, directory=ROOT_DIR, **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        # No API Key validation required for local network
        pass

        # Check if the path is trying to load a file from an absolute disk path (e.g., /D:/... or /E:/...)
        path_str = unquote(parsed.path)
        if path_str.startswith('/'):
            test_path = path_str[1:]
            if len(test_path) > 1 and test_path[1] == ':' and (len(test_path) == 2 or test_path[2] in ('/', '\\')):
                file_path = test_path.replace('/', os.sep)
                if os.path.exists(file_path) and os.path.isfile(file_path):
                    self.serve_file_with_range(file_path)
                    return

        if self.path.startswith('/api/local-image'):
            target_path = unquote(params.get('path', [''])[0])
            if target_path:
                file_path = target_path.replace('/', os.sep)
                if os.path.exists(file_path) and os.path.isfile(file_path):
                    self.serve_file_with_range(file_path)
                    return
                else:
                    self.send_error_response(404, "File not found")
                    return

        if self.path == '/api/get-prefs':
            prefs_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "config", "config.json")
            if os.path.exists(prefs_path):
                try:
                    with open(prefs_path, 'r', encoding='utf-8') as f:
                        prefs = json.load(f)
                    self.send_json_response(prefs)
                except Exception as e:
                    self.send_json_response({})
            else:
                self.send_json_response({})
        elif self.path == '/api/copy-status':
            self.send_json_response(copy_status)
        elif self.path.startswith('/api/open-folder'):
            folder_path = unquote(params.get('path', [''])[0])
            if folder_path and os.path.exists(folder_path):
                try:
                    subprocess.Popen(['explorer', folder_path])
                    self.send_json_response({"status": "ok", "path": folder_path})
                except Exception as e:
                    self.send_error_response(500, str(e))
            else:
                self.send_error_response(400, f"Pfad nicht gefunden: {folder_path}")
        elif self.path.startswith('/api/packages.json'):
            try:
                db_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "db", "ps4_sizes.json")
                if not os.path.exists(db_path):
                    self.send_error_response(404, "Database not found")
                    return
                with open(db_path, 'r', encoding='utf-8') as f:
                    db = json.load(f)
                
                packages = []
                host = self.headers.get('Host', f'127.0.0.1:{PORT}')
                scheme = 'https' if 'trycloudflare.com' in host else 'http'
                base_url = f"{scheme}://{host}"
                
                for folder in db.get('folders', []):
                    for file in folder.get('files', []):
                        if file.get('isPkg'):
                            title_id = ""
                            id_match = re.search(r"(CUSA|SLES|SLUS|SCUS|SLPM|NPEB|NPUB)[-_]?\d{5}", file.get('name', ''), re.IGNORECASE)
                            if id_match:
                                title_id = id_match.group(0).replace('-', '').replace('_', '').upper()
                            
                            # Construct image url if possible
                            image_url = ""
                            for img_file in folder.get('files', []):
                                if img_file.get('name', '').lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                                    img_rel = f"{folder.get('folder')}/{img_file.get('relPath', img_file.get('name'))}"
                                    if os.path.isabs(img_rel) or (len(img_rel) > 1 and img_rel[1] == ':'):
                                        image_url = f"{base_url}/pkg/{quote(img_rel)}?key={API_KEY}"
                                    else:
                                        image_url = f"{base_url}/{quote(img_rel)}"
                                    break

                            pkg_path = f"{folder.get('folder')}/{file.get('relPath', file.get('name'))}"
                            pkg_url = f"{base_url}/pkg/{quote(pkg_path)}?key={API_KEY}"
                            
                            packages.append({
                                "name": file.get('name'),
                                "image": image_url,
                                "url": pkg_url,
                                "title_id": title_id,
                                "category": "gd",
                                "sub_category": "",
                                "pkg_size": file.get('sizeBytes', 0)
                            })
                self.send_json_response(packages)
            except Exception as e:
                self.send_error_response(500, str(e))
        elif self.path.startswith('/pkg/'):
            path_str = parsed.path[5:] # remove /pkg/
            # No API Key string removal
            if path_str.startswith("b64/"):
                b64_str = path_str[4:]
                if b64_str.endswith(".pkg"):
                    b64_str = b64_str[:-4]
                try:
                    rel_path = base64.b64decode(b64_str).decode('utf-8')
                except Exception:
                    self.send_error_response(400, "Invalid base64 path")
                    return
            else:
                rel_path = unquote(path_str)
            if os.path.isabs(rel_path) or (len(rel_path) > 1 and rel_path[1] == ':'):
                file_path = rel_path
            else:
                file_path = os.path.join(ROOT_DIR, rel_path.replace('/', os.sep))
            if os.path.exists(file_path) and os.path.isfile(file_path):
                self.serve_file_with_range(file_path)
            else:
                self.send_error_response(404, "File not found")
        elif self.path.startswith('/api/status'):
            
            # Get local IP
            local_ip = "127.0.0.1"
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
                s.close()
            except Exception:
                pass
            
            remote_url = ""
            log_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "backend", "cloudflared.log")
            if os.path.exists(log_path):
                try:
                    with open(log_path, "r", encoding="utf-8-sig") as f:
                        content = f.read()
                        match = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", content)
                        if match:
                            remote_url = match.group(0)
                except Exception:
                    pass
            
            self.send_json_response({
                "local_ip": local_ip,
                "port": PORT,
                "remote_url": remote_url
            })
        elif self.path.startswith('/api/cleanup/view-media'):
            query = parse_qs(urlparse(self.path).query)
            media_path = query.get('path', [None])[0]
            ps4_ip = query.get('ps4_ip', [None])[0]
            
            if not media_path or not ps4_ip:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"Missing path or ps4_ip")
                return
                
            if not is_safe_path(media_path):
                self.send_response(403)
                self.end_headers()
                self.wfile.write(b"Access Denied")
                return
                
            try:
                ftp = FTP()
                ftp.connect(ps4_ip, 2121, timeout=10)
                ftp.login()
                
                mime_type = "application/octet-stream"
                lower_path = media_path.lower()
                if lower_path.endswith(".png"):
                    mime_type = "image/png"
                elif lower_path.endswith((".jpg", ".jpeg")):
                    mime_type = "image/jpeg"
                elif lower_path.endswith(".mp4"):
                    mime_type = "video/mp4"
                    
                self.send_response(200)
                self.send_header("Content-Type", mime_type)
                self.send_header("Cache-Control", "public, max-age=3600")
                if query.get('download', ['false'])[0] == 'true':
                    filename = media_path.split('/')[-1]
                    self.send_header("Content-Disposition", f"attachment; filename={filename}")
                self.end_headers()
                
                ftp.retrbinary(f"RETR {media_path}", self.wfile.write)
                ftp.quit()
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(str(e).encode())
        elif self.path.startswith('/api/ps4-game-meta'):
            query = parse_qs(urlparse(self.path).query)
            cusa = query.get("cusa", [""])[0]
            ps4_ip = query.get("ip", [""])[0]
            
            if not cusa:
                self.send_error_response(400, "Missing cusa")
                return
                
            # Quick check cache first
            cache = load_saves_cache()
            if cusa in cache and cache[cusa].get("cover"):
                self.send_json_response(cache[cusa])
                return
                
            # Connect FTP if needed
            ftp_conn = None
            if ps4_ip:
                try:
                    ftp_conn = ftplib.FTP()
                    ftp_conn.connect(ps4_ip, 2121, timeout=3)
                    ftp_conn.login()
                except:
                    pass
                    
            meta = resolve_save_meta(cusa, ftp_conn)
            
            if ftp_conn:
                try: ftp_conn.quit()
                except: pass
                
            self.send_json_response(meta)
        else:
            super().do_GET()
    def serve_file_with_range(self, file_path):
            
        file_size = os.path.getsize(file_path)
        range_header = self.headers.get('Range', None)
        
        start = 0
        end = file_size - 1
        status_code = 200
        
        if range_header:
            match = re.search(r'bytes=(\d+)-(\d*)', range_header)
            if match:
                start = int(match.group(1))
                if match.group(2):
                    end = int(match.group(2))
                status_code = 206
                
        if start > end or start >= file_size:
            self.send_response(416)
            self.send_header('Content-Range', f'bytes */{file_size}')
            self.end_headers()
            return

        chunk_size = end - start + 1
        
        content_type = 'application/octet-stream'
        lower_path = file_path.lower()
        if lower_path.endswith('.png'):
            content_type = 'image/png'
        elif lower_path.endswith('.jpg') or lower_path.endswith('.jpeg') or lower_path.endswith('.jfif'):
            content_type = 'image/jpeg'
        elif lower_path.endswith('.bmp'):
            content_type = 'image/bmp'
        elif lower_path.endswith('.webp'):
            content_type = 'image/webp'
        elif lower_path.endswith('.gif'):
            content_type = 'image/gif'
            
        self.send_response(status_code)
        self.send_header('Content-Type', content_type)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(chunk_size))
        
        if status_code == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{file_size}')
            
        self.end_headers()
        
        if self.command == 'HEAD':
            return
            
        try:
            with open(file_path, 'rb') as f:
                f.seek(start)
                bytes_left = chunk_size
                while bytes_left > 0:
                    read_size = min(bytes_left, 1024 * 1024) # 1MB chunks
                    data = f.read(read_size)
                    if not data:
                        break
                    self.wfile.write(data)
                    bytes_left -= len(data)
        except Exception:
            pass

    def translate_path(self, path):
        if hasattr(self, 'custom_file_path') and self.custom_file_path:
            return self.custom_file_path
        return super().translate_path(path)

    def do_POST(self):
        
        parsed = urlparse(self.path)
        global copy_status

        if self.path == '/api/copy':
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            try:
                data = json.loads(post_data.decode('utf-8'))
                folders = data.get('folders', [])
                destination = data.get('destination', '')
                
                if not folders or not destination:
                    self.send_error_response(400, "Ungültige Parameter")
                    return
                
                if copy_status["active"]:
                    self.send_error_response(409, "Ein Kopiervorgang läuft bereits")
                    return
                
                t = threading.Thread(target=copy_thread_func, args=(folders, destination))
                t.daemon = True
                t.start()
                
                self.send_json_response({"status": "started"})
            except Exception as e:
                self.send_error_response(500, str(e))
                
        elif self.path == '/api/scan':
            if copy_status["active"]:
                self.send_error_response(409, "Kopiervorgang läuft, Scan nicht möglich")
                return
                
            try:
                script_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "scripts", "scan_sizes.ps1")
                result = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script_path],
                    capture_output=True, text=True, check=True
                )
                self.send_json_response({"status": "success", "output": result.stdout})
            except Exception as e:
                self.send_error_response(500, str(e))
                
        elif self.path == '/api/save-prefs':
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                prefs_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "config", "config.json")
                with open(prefs_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f)
                self.send_json_response({"status": "ok"})
            except Exception as e:
                self.send_error_response(500, str(e))
                
        elif self.path.startswith('/api/upload-cover'):
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                
                folder_rel = data.get("folder")
                filename = data.get("filename")
                b64data = data.get("data")
                
                if not folder_rel or not filename or not b64data:
                    self.send_error_response(400, "Missing data")
                    return
                
                # The path is relative to ROOT_DIR (E:\[Spiele]\PS 4)
                target_dir = os.path.join(ROOT_DIR, folder_rel)
                if not os.path.exists(target_dir):
                    self.send_error_response(404, "Target folder not found")
                    return
                    
                target_path = os.path.join(target_dir, "cover" + os.path.splitext(filename)[1])
                
                # Remove header from base64 string if present (data:image/jpeg;base64,...)
                if "," in b64data:
                    b64data = b64data.split(",")[1]
                    
                image_bytes = base64.b64decode(b64data)
                cover_name = "cover" + os.path.splitext(filename)[1]
                with open(target_path, "wb") as f:
                    f.write(image_bytes)
                    
                # Update ps4_sizes.json on the fly so F5 works immediately without full scan
                db_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "db", "ps4_sizes.json")
                if os.path.exists(db_path):
                    try:
                        with open(db_path, "r", encoding="utf-8-sig") as f:
                            db_data = json.load(f)
                        
                        for folder_obj in db_data:
                            if folder_obj.get("folder") == folder_rel:
                                files = folder_obj.get("files", [])
                                if not isinstance(files, list):
                                    files = [files] if files else []
                                
                                # Remove any old cover entries
                                files = [f for f in files if f.get("name", "").lower() not in ["cover.jpg", "cover.png", "cover.webp", "cover.jpeg", "icon0.png"]]
                                
                                # Add the new cover
                                files.append({
                                    "name": cover_name,
                                    "sizeBytes": len(image_bytes),
                                    "isPkg": False,
                                    "relPath": cover_name
                                })
                                folder_obj["files"] = files
                                
                                with open(db_path, "w", encoding="utf-8-sig") as f:
                                    json.dump(db_data, f, ensure_ascii=False, indent=2)
                                break
                    except Exception as ex:
                        print("Error updating db: ", ex)
                    
                self.send_json_response({"status": "ok", "path": target_path})
            except Exception as e:
                self.send_error_response(500, str(e))
                
        elif self.path.startswith('/api/check-ps4'):
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                ps4_ip = data.get("ps4_ip")
                
                if not ps4_ip:
                    self.send_error_response(400, "Missing ps4_ip")
                    return
                
                ftp_ok = False
                rpi_ok = False
                
                # Check FTP (GoldHEN) on 2121
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    s.settimeout(3.0)
                    s.connect((ps4_ip, 2121))
                    s.close()
                    ftp_ok = True
                except:
                    pass
                    
                # Check RPI on 12800
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    s.settimeout(3.0)
                    s.connect((ps4_ip, 12800))
                    s.close()
                    rpi_ok = True
                except:
                    pass
                    
                is_online = ftp_ok or rpi_ok
                if not is_online:
                    # Generic ping check if ports are closed
                    try:
                        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        s.settimeout(3.0)
                        s.connect((ps4_ip, 80)) # Try 80 just in case
                        s.close()
                        is_online = True
                    except:
                        pass
                
                res_obj = {"status": "online" if is_online else "offline", "ftp": ftp_ok, "rpi": rpi_ok}
                print(f"CHECK-PS4 RETURNING: {res_obj}")
                self.send_json_response(res_obj)
            except Exception as e:
                self.send_error_response(500, str(e))
                
        elif self.path.startswith('/api/google-cover'):
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                query = data.get("query")
                
                if not query:
                    self.send_error_response(400, "Missing query")
                    return
                
                            
                q = quote(query + " ps4 cover")
                url = f"https://www.bing.com/images/search?q={q}"
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
                with urllib.request.urlopen(req, timeout=4) as res:
                    html = res.read().decode('utf-8', errors='ignore')
                
                # Bing embeds image URLs in the murl attribute
                m = re.search(r'murl\&quot;:\&quot;(http[s]?://[^\&]+?)\&quot;', html)
                if m:
                    self.send_json_response({"status": "ok", "url": m.group(1)})
                else:
                    self.send_error_response(404, "Not found")
            except Exception as e:
                self.send_error_response(500, str(e))
                
        elif self.path.startswith('/api/send-install'):
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                
                ps4_ip = data.get("ps4_ip")
                payload = data.get("payload")
                
                if not ps4_ip or not payload:
                    self.send_error_response(400, "Missing ps4_ip or payload")
                    return
                
                req = urllib.request.Request(
                    f"http://{ps4_ip}:12800/api/install",
                    data=json.dumps(payload).encode('utf-8'),
                    headers={'Content-Type': 'application/json'}
                )
                # Erhöhe Timeout auf 60 Sekunden! Bei 50GB Spielen braucht die PS4-Festplatte
                # oft 20-30 Sekunden, um den Speicherplatz zu reservieren, bevor sie antwortet!
                with urllib.request.urlopen(req, timeout=60) as response:
                    res_body = response.read()
                    self.send_json_response({"status": "ok", "ps4_response": res_body.decode('utf-8')})
                    
            except Exception as e:
                self.send_error_response(500, f"Error communicating with PS4: {str(e)}")
        elif self.path.startswith('/api/scan-saves'):
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                
                ps4_ip = data.get("ps4_ip")
                if not ps4_ip:
                    self.send_error_response(400, "Missing ps4_ip")
                    return
                
                cusa_mapping = {}
                try:
                    db_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "db", "ps4_sizes.json")
                    with open(db_path, "r", encoding="utf-8-sig") as f:
                        db = json.load(f)
                        for folder in db.get("folders", []):
                            f_name = os.path.basename(folder["folder"])
                            match = re.search(r'([A-Za-z]{4}\d{5})', f_name)
                            if match:
                                cusa_id = match.group(1).upper()
                                clean_name = re.sub(r'\(?[A-Za-z]{4}\d{5}\)?', '', f_name)
                                clean_name = re.sub(r'v\s?\d+\.\d+', '', clean_name, flags=re.IGNORECASE)
                                clean_name = clean_name.replace('_', ' ').replace('-', ' ').strip()
                                
                                cover_path = None
                                files_arr = folder.get("files", [])
                                if not isinstance(files_arr, list): files_arr = [files_arr]
                                for f_item in files_arr:
                                    if f_item["name"].lower().endswith(('.jpg', '.png', '.jpeg', '.webp')):
                                        # URL path format
                                        cover_path = f"../{folder['folder']}/{f_item.get('relPath', f_item['name'])}".replace('\\', '/')
                                        break
                                        
                                cusa_mapping[cusa_id] = {
                                    "name": clean_name or "Unbekannt",
                                    "cover": cover_path
                                }
                except:
                    pass

                saves_list = []
                try:
                    ftp = FTP()
                    ftp.connect(ps4_ip, 2121, timeout=10)
                    ftp.login()
                    
                    users = []
                    try: ftp.retrlines('NLST /user/home', users.append)
                    except: pass
                    
                    for user in users:
                        user = user.strip().split('/')[-1]
                        if user in ['.', '..'] or not user: continue
                        savedata_path = f"/user/home/{user}/savedata"
                        
                        items = []
                        try: ftp.retrlines(f'LIST {savedata_path}', items.append)
                        except: continue
                        
                        for item in items:
                            parts = item.split()
                            if len(parts) < 9: continue
                            cusa_clean = " ".join(parts[8:])
                            if cusa_clean in ['.', '..', 'sce_backup']: continue
                            if not re.match(r'^[A-Za-z]{4}\d{5}$', cusa_clean): continue
                            
                            cusa_id = cusa_clean.upper()
                            info = cusa_mapping.get(cusa_id)
                            if not info:
                                info = resolve_save_meta(cusa_id, ftp)
                            if not info:
                                info = {"name": f"Savegame ({cusa_id})", "cover": None}
                            
                            # Parse date (parts[5], parts[6], parts[7]) e.g., "Jul 15 13:42"
                            date_str = f"{parts[5]} {parts[6]} {parts[7]}"
                            
                            saves_list.append({
                                "cusa": cusa_id,
                                "user": f"Intern (Profil {user})",
                                "name": info["name"],
                                "cover": info["cover"],
                                "date": date_str,
                                "is_usb": False
                            })
                            
                    # Check USB drives
                    for usb in ['usb0', 'usb1']:
                        for subdir in ['PS4/SAVEDATA', 'PS4/APOLLO']:
                            usb_savedata_path = f"/mnt/{usb}/{subdir}"
                            usb_items = []
                            try:
                                ftp.retrlines(f'LIST {usb_savedata_path}', usb_items.append)
                            except:
                                continue
                                
                            for item in usb_items:
                                parts = item.split()
                                if len(parts) < 9: continue
                                cusa_clean = " ".join(parts[8:])
                                if cusa_clean in ['.', '..', 'sce_backup']: continue
                                if not re.match(r'^[A-Za-z]{4}\d{5}$', cusa_clean): continue
                                
                                cusa_id = cusa_clean.upper()
                                info = cusa_mapping.get(cusa_id)
                                if not info:
                                    info = resolve_save_meta(cusa_id, ftp)
                                if not info:
                                    info = {"name": f"Savegame ({cusa_id})", "cover": None}
                                    
                                date_str = f"{parts[5]} {parts[6]} {parts[7]}"
                                saves_list.append({
                                    "cusa": cusa_id,
                                    "user": f"Extern ({usb.upper()}/{subdir})",
                                    "name": info["name"],
                                    "cover": info["cover"],
                                    "date": date_str,
                                    "is_usb": True,
                                    "usb_path": f"{usb_savedata_path}/{cusa_id}"
                                })
                                
                    ftp.quit()
                    
                    # Deduplicate saves by game name
                    unique_saves = {}
                    for s in saves_list:
                        name = s.get("name", "")
                        # Normalize name for deduplication
                        clean_key = re.sub(r'[^A-Za-z0-9]', '', name).lower()
                        if clean_key not in unique_saves:
                            unique_saves[clean_key] = s
                            
                    dedup_saves_list = list(unique_saves.values())
                    
                    self.send_json_response({"status": "ok", "saves": dedup_saves_list})
                except Exception as e:
                    self.send_error_response(500, f"FTP error: {str(e)}")
            except Exception as e:
                self.send_error_response(500, f"Scan error: {str(e)}")
                
        elif self.path.startswith('/api/backup-saves'):
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                
                ps4_ip = data.get("ps4_ip")
                selected_saves = data.get("selected_saves", []) # list of dicts: [{"cusa": "CUSA...", "user": "..."}, ...]
                
                if not ps4_ip:
                    self.send_error_response(400, "Missing ps4_ip")
                    return
                
                self.send_json_response({"status": "started"})
                
                def backup_task(ip, saves_to_backup):

                    backup_dir = os.path.join(ROOT_DIR, "Savegame_Backups")
                    os.makedirs(backup_dir, exist_ok=True)
                    
                    cusa_mapping = {}
                    try:
                        db_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "db", "ps4_sizes.json")
                        with open(db_path, "r", encoding="utf-8-sig") as f:
                            db = json.load(f)
                            for folder in db.get("folders", []):
                                f_name = os.path.basename(folder["folder"])
                                match = re.search(r'([A-Za-z]{4}\d{5})', f_name)
                                if match:
                                    cusa_id = match.group(1).upper()
                                    clean_name = re.sub(r'\(?[A-Za-z]{4}\d{5}\)?', '', f_name)
                                    clean_name = re.sub(r'v\s?\d+\.\d+', '', clean_name, flags=re.IGNORECASE)
                                    clean_name = clean_name.replace('_', ' ').replace('-', ' ').strip()
                                    
                                    cover_path = None
                                    files_arr = folder.get("files", [])
                                    if not isinstance(files_arr, list): files_arr = [files_arr]
                                    for f_item in files_arr:
                                        if f_item["name"].lower().endswith(('.jpg', '.png', '.jpeg', '.webp')):
                                            cover_path = os.path.join(ROOT_DIR, folder["folder"].replace('/', os.sep), f_item["name"])
                                            break
                                            
                                    cusa_mapping[cusa_id] = {
                                        "name": clean_name or "Unbekannt",
                                        "cover": cover_path
                                    }
                    except:
                        pass
                    
                    try:
                        ftp = FTP()
                        ftp.connect(ip, 2121, timeout=10)
                        ftp.login()
                        
                        def download_dir(ftp_path, local_path):
                            os.makedirs(local_path, exist_ok=True)
                            try: ftp.cwd(ftp_path)
                            except: return
                            items = []
                            ftp.retrlines('LIST', items.append)
                            for item in items:
                                parts = item.split()
                                if len(parts) < 9: continue
                                name = " ".join(parts[8:])
                                if name in ['.', '..']: continue
                                is_dir = item.startswith('d')
                                local_filepath = os.path.join(local_path, name)
                                remote_filepath = ftp_path + "/" + name
                                if is_dir:
                                    download_dir(remote_filepath, local_filepath)
                                    ftp.cwd(ftp_path)
                                else:
                                    try:
                                        with open(local_filepath, 'wb') as f:
                                            ftp.retrbinary('RETR ' + name, f.write)
                                    except: pass
                                        
                        # Download only selected saves
                        for save_req in saves_to_backup:
                            cusa_id = save_req.get("cusa")
                            if not cusa_id: continue
                            
                            info = cusa_mapping.get(cusa_id)
                            if not info:
                                info = resolve_save_meta(cusa_id, ftp)
                            if not info:
                                info = {"name": f"Savegame ({cusa_id})", "cover": None}
                                
                            final_save_dir = os.path.join(backup_dir, f"{info['name']} ({cusa_id})")
                            
                            if save_req.get("is_usb"):
                                usb_path = save_req.get("usb_path")
                                if usb_path:
                                    download_dir(usb_path, final_save_dir)
                            else:
                                # Parse user_id from "Intern (Profil 10000004)"
                                user_raw = save_req.get("user", "")
                                user_match = re.search(r'Profil\s+([0-9a-fA-F]+)', user_raw)
                                user_id = user_match.group(1) if user_match else "10000004"
                                savedata_path = f"/user/home/{user_id}/savedata"
                                download_dir(f"{savedata_path}/{cusa_id}", final_save_dir)
                            
                            # Copy or download cover image
                            if info.get("cover"):
                                if info["cover"].startswith("http"):
                                    try:
                                        ext = os.path.splitext(info["cover"])[1] or ".webp"
                                        req = urllib.request.Request(info["cover"], headers={'User-Agent': 'Mozilla/5.0'})
                                        with urllib.request.urlopen(req, timeout=5) as img_res:
                                            with open(os.path.join(final_save_dir, f"cover{ext}"), "wb") as img_f:
                                                img_f.write(img_res.read())
                                    except: pass
                                elif info["cover"].startswith("../"):
                                    cover_rel = info["cover"][3:] # remove "../"
                                    cover_abs = os.path.join(ROOT_DIR, cover_rel.replace('/', os.sep))
                                    if os.path.exists(cover_abs):
                                        ext = os.path.splitext(cover_abs)[1]
                                        try: shutil.copy(cover_abs, os.path.join(final_save_dir, f"cover{ext}"))
                                        except: pass
                                elif info["cover"].startswith("/") and len(info["cover"]) > 2 and info["cover"][2] == ':':
                                    cover_abs = info["cover"][1:].replace('/', os.sep)
                                    if os.path.exists(cover_abs):
                                        ext = os.path.splitext(cover_abs)[1]
                                        try: shutil.copy(cover_abs, os.path.join(final_save_dir, f"cover{ext}"))
                                        except: pass
                                elif info["cover"].startswith("/"):
                                    cover_abs = os.path.join(ROOT_DIR, info["cover"][1:].replace('/', os.sep))
                                    if os.path.exists(cover_abs):
                                        ext = os.path.splitext(cover_abs)[1]
                                        try: shutil.copy(cover_abs, os.path.join(final_save_dir, f"cover{ext}"))
                                        except: pass
                                elif os.path.exists(info["cover"]):
                                    ext = os.path.splitext(info["cover"])[1]
                                    try: shutil.copy(info["cover"], os.path.join(final_save_dir, f"cover{ext}"))
                                    except: pass
                                
                        ftp.quit()
                    except Exception as e:
                        pass

                t = threading.Thread(target=backup_task, args=(ps4_ip, selected_saves))
                t.daemon = True
                t.start()
                
            except Exception as e:
                self.send_error_response(500, f"Backup error: {str(e)}")
        elif self.path == '/api/ps4-status':
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                
                ps4_ip = data.get("ps4_ip")
                if not ps4_ip:
                    self.send_error_response(400, "Missing ps4_ip")
                    return
                    
                
                def check_port(port):
                    try:
                        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                            s.settimeout(0.5)
                            s.connect((ps4_ip, port))
                            return True
                    except:
                        return False
                
                # Check FTP and RPI
                ftp_ok = check_port(2121)
                rpi_ok = check_port(12800)
                
                self.send_json_response({
                    "online": ftp_ok or rpi_ok,
                    "ftp": ftp_ok,
                    "rpi": rpi_ok
                })
            except Exception as e:
                self.send_error_response(500, f"Status error: {str(e)}")
        elif self.path == '/api/ps4-storage-all':
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                
                ps4_ip = data.get("ps4_ip")
                if not ps4_ip:
                    self.send_error_response(400, "Missing ps4_ip")
                    return

                # --- Cache Check ---
                current_time = time.time()
                force_refresh = data.get("force", False)
                if not force_refresh and STORAGE_CACHE["data"] is not None and (current_time - STORAGE_CACHE["timestamp"] < 300):
                    cached_data = STORAGE_CACHE["data"]
                    drives_config = data.get("drives", {})
                    
                    internal_cap = drives_config.get("internal", 1024)
                    ext1_cap = drives_config.get("ext1", 1024)
                    ext2_cap = drives_config.get("ext2", 1024)
                    
                    used_gb_internal = cached_data["internal"]["used_gb"]
                    used_gb_ext0 = cached_data["ext1"]["used_gb"]
                    used_gb_ext1 = cached_data["ext2"]["used_gb"]
                    
                    free_internal = max(0, internal_cap - used_gb_internal)
                    free_ext0 = max(0, ext1_cap - used_gb_ext0) if cached_data["ext1"]["connected"] else 0
                    free_ext1 = max(0, ext2_cap - used_gb_ext1) if cached_data["ext2"]["connected"] else 0
                    
                    response_data = {
                        "installed_cusas": cached_data["installed_cusas"],
                        "internal": {
                            "connected": True, 
                            "used_gb": used_gb_internal, 
                            "free_gb": round(free_internal, 2)
                        },
                        "ext1": {
                            "connected": cached_data["ext1"]["connected"], 
                            "used_gb": used_gb_ext0, 
                            "free_gb": round(free_ext0, 2)
                        },
                        "ext2": {
                            "connected": cached_data["ext2"]["connected"], 
                            "used_gb": used_gb_ext1, 
                            "free_gb": round(free_ext1, 2)
                        }
                    }
                    self.send_json_response(response_data)
                    return
                
                # --- Step 1: Read installed CUSAs from local ps4_sizes.json (fast!) ---
                cusas_from_db = set()
                try:
                    db_path = os.path.join(ROOT_DIR, "PS4 Bibliothek System", "db", "ps4_sizes.json")
                    if os.path.exists(db_path):
                        with open(db_path, "r", encoding="utf-8-sig") as f:
                            db = json.load(f)
                        for folder in db.get("folders", []):
                            folder_name = os.path.basename(folder.get("folder", ""))
                            m = re.search(r'(CUSA\d{5})', folder_name, re.IGNORECASE)
                            if m:
                                cusas_from_db.add(m.group(1).upper())
                            for file_item in folder.get("files", []):
                                fm = re.search(r'(CUSA\d{5})', file_item.get("name", ""), re.IGNORECASE)
                                if fm:
                                    cusas_from_db.add(fm.group(1).upper())
                except Exception:
                    pass

                # --- Step 2: Get app list and other files from FTP ---
                cusas_ext0 = set()
                cusas_ext1 = set()
                other_bytes_ext0 = 0
                other_bytes_ext1 = 0
                
                ext0_connected = False
                ext1_connected = False
                
                ftp_conn = None
                try:
                    ftp_conn = ftplib.FTP()
                    ftp_conn.connect(ps4_ip, 2121, timeout=5)
                    ftp_conn.login()
                    
                    # Recursive directory scanner for external drives that skips CUSA folders
                    def get_external_drive_data(root_path, cusa_set):
                        other_bytes = 0
                        queue = [root_path]
                        while queue:
                            current_path = queue.pop(0)
                            try:
                                for name, facts in ftp_conn.mlsd(current_path):
                                    if name in ['.', '..']:
                                        continue
                                    full_path = current_path + '/' + name if current_path != '/' else '/' + name
                                    
                                    # If the name is a CUSA ID, we add it to cusa_set and skip recursing!
                                    m = re.match(r'^([A-Z]{4}\d{5})(\.complete)?$', name, re.IGNORECASE)
                                    if m:
                                        cusa_set.add(m.group(1).upper())
                                        continue
                                        
                                    if facts.get('type') == 'dir':
                                        queue.append(full_path)
                                    elif facts.get('type') == 'file':
                                        other_bytes += int(facts.get('size', 0))
                            except Exception:
                                # Fallback if mlsd fails on this directory
                                try:
                                    for name in ftp_conn.nlst(current_path):
                                        base_name = name.split('/')[-1]
                                        m = re.match(r'^([A-Z]{4}\d{5})(\.complete)?$', base_name, re.IGNORECASE)
                                        if m:
                                            cusa_set.add(m.group(1).upper())
                                            continue
                                        full_path = current_path + '/' + base_name if current_path != '/' else '/' + base_name
                                        try:
                                            sz = ftp_conn.size(full_path)
                                            other_bytes += sz
                                        except Exception:
                                            queue.append(full_path)
                                except Exception:
                                    pass
                        return other_bytes

                    # Test and scan usb0
                    try:
                        ftp_conn.nlst('/mnt/usb0')
                        ext0_connected = True
                        other_bytes_ext0 = get_external_drive_data('/mnt/usb0', cusas_ext0)
                    except Exception:
                        pass

                    # Test and scan usb1
                    try:
                        ftp_conn.nlst('/mnt/usb1')
                        ext1_connected = True
                        other_bytes_ext1 = get_external_drive_data('/mnt/usb1', cusas_ext1)
                    except Exception:
                        pass

                except Exception:
                    pass

                # Fetch exact sizes from app.db if possible
                exact_sizes = {}
                try:
                    
                    db_local = os.path.join(tempfile.gettempdir(), 'app.db')
                    if ftp_conn:
                        with open(db_local, 'wb') as f:
                            ftp_conn.retrbinary('RETR /system_data/priv/mms/app.db', f.write)
                        
                        conn = sqlite3.connect(db_local)
                        cursor = conn.cursor()
                        cursor.execute("SELECT titleId, val FROM tbl_appinfo WHERE key = '#_size'")
                        for row in cursor.fetchall():
                            exact_sizes[row[0].upper()] = int(row[1])
                        conn.close()
                except Exception:
                    pass

                if ftp_conn:
                    try: ftp_conn.quit()
                    except: pass

                # Now categorize all CUSAs that are installed (i.e. in app.db)
                cusas_internal = set()
                for c in exact_sizes:
                    if c in cusas_ext0:
                        pass
                    elif c in cusas_ext1:
                        pass
                    else:
                        cusas_internal.add(c)

                # Merge both sources for return CUSAs list (only those actually installed on the PS4!)
                all_cusas = set(exact_sizes.keys()) | cusas_ext0 | cusas_ext1
                
                # --- Step 3: Return basic games, UI will fetch meta asynchronously ---
                basic_games = []
                for cusa in sorted(all_cusas):
                    basic_games.append({
                        "cusa": cusa,
                        "name": cusa,
                        "cover": ""
                    })

                # --- Estimate used space per drive ---
                def get_size_for_cusas(target_cusas):
                    used_bytes = 0
                    try:
                        cusa_max_sizes = {}
                        for folder in db.get("folders", []):
                            f_name = os.path.basename(folder.get("folder", ""))
                            m = re.search(r'(CUSA\d{5})', f_name, re.IGNORECASE)
                            cusa_match = None
                            if m and m.group(1).upper() in target_cusas:
                                cusa_match = m.group(1).upper()
                            else:
                                for file_item in folder.get("files", []):
                                    fm = re.search(r'(CUSA\d{5})', file_item.get("name", ""), re.IGNORECASE)
                                    if fm and fm.group(1).upper() in target_cusas:
                                        cusa_match = fm.group(1).upper()
                                        break
                                        
                            if cusa_match:
                                current_max = cusa_max_sizes.get(cusa_match, 0)
                                folder_size = folder.get("sizeBytes", 0)
                                if folder_size > current_max:
                                    cusa_max_sizes[cusa_match] = folder_size
                        used_bytes = sum(cusa_max_sizes.values())
                    except Exception:
                        pass
                    return used_bytes

                def calc_drive_gb(target_cusas, other_bytes=0):
                    bytes_sum = other_bytes
                    fallback_cusas = set()
                    for c in target_cusas:
                        if c in exact_sizes:
                            bytes_sum += exact_sizes[c]
                        else:
                            fallback_cusas.add(c)
                    bytes_sum += get_size_for_cusas(fallback_cusas)
                    return round(bytes_sum / (1024**3), 2)
                
                used_gb_internal = calc_drive_gb(cusas_internal)
                used_gb_ext0 = calc_drive_gb(cusas_ext0, other_bytes_ext0)
                used_gb_ext1 = calc_drive_gb(cusas_ext1, other_bytes_ext1)
                
                drives_config = data.get("drives", {})
                internal_cap = drives_config.get("internal", 1024)
                ext1_cap = drives_config.get("ext1", 1024)
                ext2_cap = drives_config.get("ext2", 1024)
                
                # PS4 OS takes ~90GB on internal drive only
                total_used_internal = used_gb_internal + 90
                free_internal = max(0, internal_cap - total_used_internal)
                
                free_ext0 = max(0, ext1_cap - used_gb_ext0) if ext0_connected else 0
                free_ext1 = max(0, ext2_cap - used_gb_ext1) if ext1_connected else 0
                
                response_data = {
                    "installed_cusas": basic_games,
                    "internal": {
                        "connected": True, 
                        "used_gb": round(total_used_internal, 2), 
                        "free_gb": round(free_internal, 2)
                    },
                    "ext1": {
                        "connected": ext0_connected, 
                        "used_gb": round(used_gb_ext0, 2), 
                        "free_gb": round(free_ext0, 2)
                    },
                    "ext2": {
                        "connected": ext1_connected, 
                        "used_gb": round(used_gb_ext1, 2), 
                        "free_gb": round(free_ext1, 2)
                    }
                }
                
                # Update Cache
                STORAGE_CACHE["data"] = response_data
                STORAGE_CACHE["timestamp"] = current_time
                save_storage_cache(STORAGE_CACHE)

                self.send_json_response(response_data)
            except Exception as e:
                self.send_error_response(500, f"Error: {str(e)}")

        elif self.path == '/api/uninstall-game':
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                
                ps4_ip = data.get("ps4_ip")
                title_id = data.get("title_id")
                
                if not ps4_ip or not title_id:
                    self.send_error_response(400, "Missing ps4_ip or title_id")
                    return
                

                req = urllib.request.Request(
                    f"http://{ps4_ip}:12800/api/uninstall_game",
                    data=json.dumps({"title_id": title_id.upper()}).encode('utf-8'),
                    headers={'Content-Type': 'application/json'},
                    method='POST'
                )
                try:
                    # Timeout auf 60 Sekunden erhöht, da die PS4 bei grossen Spielen länger braucht
                    with urllib.request.urlopen(req, timeout=60) as response:
                        res_body = response.read().decode('utf-8')
                        self.send_json_response({"status": "ok", "ps4_response": res_body})
                except Exception as ex:
                    if isinstance(ex, TimeoutError) or 'timed out' in str(ex).lower():
                        # PS4 RPI schließt manchmal die Verbindung nicht, führt es aber trotzdem aus
                        self.send_json_response({"status": "ok", "ps4_response": "Timeout, aber Befehl wurde an PS4 gesendet. Spiel wird eventuell trotzdem deinstalliert."})
                    else:
                        self.send_error_response(500, f"PS4 Remote Package Installer error: {str(ex)}")
            except Exception as e:
                self.send_error_response(500, f"Error: {str(e)}")
        elif self.path == '/api/cleanup/scan':
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                
                ps4_ip = data.get("ps4_ip")
                if not ps4_ip:
                    self.send_error_response(400, "Missing ps4_ip")
                    return
                
                ftp = FTP()
                ftp.connect(ps4_ip, 2121, timeout=10)
                ftp.login()
                
                pkg_files = []
                try:
                    items = list(ftp.mlsd('/data/pkg'))
                except Exception:
                    try:
                        ftp.cwd('/data/pkg')
                        items = [(x, {}) for x in ftp.nlst()]
                    except Exception:
                        items = []
                
                for name, facts in items:
                    if name in ('.', '..'): continue
                    if name.lower().endswith('.pkg'):
                        sz = facts.get('size')
                        if sz is None:
                            try: sz = ftp.size(f"/data/pkg/{name}")
                            except Exception: sz = 0
                        else:
                            sz = int(sz)
                        pkg_files.append({
                            "name": name,
                            "path": f"/data/pkg/{name}",
                            "size": sz
                        })
                
                screenshots = scan_media_ftp(ftp, '/user/av_contents/photo', ['png', 'jpg', 'jpeg'])
                videos = scan_media_ftp(ftp, '/user/av_contents/video', ['mp4'])
                
                ftp.quit()
                
                self.send_json_response({
                    "status": "ok",
                    "pkgs": pkg_files,
                    "screenshots": screenshots,
                    "videos": videos
                })
            except Exception as e:
                self.send_error_response(500, f"Error scanning: {str(e)}")
        elif self.path == '/api/cleanup/delete':
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data)
                
                ps4_ip = data.get("ps4_ip")
                paths = data.get("paths", [])
                
                if not ps4_ip or not paths:
                    self.send_error_response(400, "Missing ps4_ip or paths")
                    return
                
                unsafe = [p for p in paths if not is_safe_path(p)]
                if unsafe:
                    self.send_error_response(403, f"Access Denied for paths: {unsafe}")
                    return
                
                ftp = FTP()
                ftp.connect(ps4_ip, 2121, timeout=10)
                ftp.login()
                
                deleted = 0
                errors = []
                for p in paths:
                    try:
                        ftp_delete_recursive(ftp, p)
                        deleted += 1
                    except Exception as e:
                        errors.append(f"Fehler bei {p}: {str(e)}")
                
                ftp.quit()
                
                self.send_json_response({
                    "status": "ok",
                    "deleted_count": deleted,
                    "errors": errors
                })
            except Exception as e:
                self.send_error_response(500, f"Error deleting: {str(e)}")
        else:
            self.send_error_response(404, "Not Found")

    def end_headers(self):
        # CORS-Header damit der Browser API-Aufrufe erlaubt
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def log_message(self, format, *args):
        # Alle Logs deaktivieren, da sys.stderr.write im Hintergrundmodus abstuerzt
        pass

    def send_json_response(self, data):
        response_bytes = json.dumps(data).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response_bytes)))
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        self.end_headers()
        self.wfile.write(response_bytes)

    def send_error_response(self, status_code, message):
        response_bytes = json.dumps({"error": message}).encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

def run():
    print(f"Starte PS4 System Server auf http://localhost:{PORT}")
    
    # PID in Datei schreiben für sauberes Beenden
    pid_file = os.path.join(MANAGER_DIR, "server.pid")
    try:
        with open(pid_file, "w") as f:
            f.write(str(os.getpid()))
    except:
        pass
        
    server_address = ('', PORT)
    httpd = ThreadingHTTPServer(server_address, PS4SystemHandler)
    httpd.serve_forever()

if __name__ == '__main__':
    run()