import ftplib, re, time, sqlite3, tempfile, os, json

ps4_ip = '10.0.0.171'

# 1. Read db file to map sizes
ROOT_DIR = r"e:\[Spiele]\PS 4"
db_path_sizes = os.path.join(ROOT_DIR, "PS4_Manager", "db", "ps4_sizes.json")
db = {}
if os.path.exists(db_path_sizes):
    with open(db_path_sizes, "r", encoding="utf-8-sig") as f:
        db = json.load(f)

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
    except Exception as e:
        print("get_size_for_cusas error:", e)
    return used_bytes

# Connect to FTP
ftp = ftplib.FTP()
ftp.connect(ps4_ip, 2121, timeout=5)
ftp.login()

# Scan ext0 and ext1
cusas_ext0 = set()
cusas_ext1 = set()
other_bytes_ext0 = 0
other_bytes_ext1 = 0

ext0_connected = False
ext1_connected = False

def scan_external_drive(root_path, cusa_set):
    other_bytes = 0
    queue = [root_path]
    while queue:
        current_path = queue.pop(0)
        try:
            for name, facts in ftp.mlsd(current_path):
                if name in ['.', '..']:
                    continue
                full_path = current_path + '/' + name if current_path != '/' else '/' + name
                
                # Check for CUSA folder
                m = re.match(r'^([A-Z]{4}\d{5})(\.complete)?$', name, re.IGNORECASE)
                if m:
                    cusa_id = m.group(1).upper()
                    cusa_set.add(cusa_id)
                    continue
                    
                if facts.get('type') == 'dir':
                    queue.append(full_path)
                elif facts.get('type') == 'file':
                    other_bytes += int(facts.get('size', 0))
        except Exception:
            try:
                for name in ftp.nlst(current_path):
                    base_name = name.split('/')[-1]
                    m = re.match(r'^([A-Z]{4}\d{5})(\.complete)?$', base_name, re.IGNORECASE)
                    if m:
                        cusa_id = m.group(1).upper()
                        cusa_set.add(cusa_id)
                        continue
                    full_path = current_path + '/' + base_name if current_path != '/' else '/' + base_name
                    try:
                        sz = ftp.size(full_path)
                        other_bytes += sz
                    except Exception:
                        queue.append(full_path)
            except Exception:
                pass
    return other_bytes

# Test usb0
try:
    ftp.nlst('/mnt/usb0')
    ext0_connected = True
    print("USB0 is connected, scanning...")
    other_bytes_ext0 = scan_external_drive('/mnt/usb0', cusas_ext0)
except Exception as e:
    print("USB0 not connected or error:", e)

# Test usb1
try:
    ftp.nlst('/mnt/usb1')
    ext1_connected = True
    print("USB1 is connected, scanning...")
    other_bytes_ext1 = scan_external_drive('/mnt/usb1', cusas_ext1)
except Exception as e:
    print("USB1 not connected or error:", e)

# Download app.db
exact_sizes = {}
try:
    db_local = os.path.join(tempfile.gettempdir(), 'app.db')
    with open(db_local, 'wb') as f:
        ftp.retrbinary('RETR /system_data/priv/mms/app.db', f.write)
    
    conn = sqlite3.connect(db_local)
    cursor = conn.cursor()
    cursor.execute("SELECT titleId, val FROM tbl_appinfo WHERE key = '#_size'")
    for row in cursor.fetchall():
        exact_sizes[row[0].upper()] = int(row[1])
    conn.close()
    print("Successfully read app.db! Total app.db sizes:", len(exact_sizes))
except Exception as e:
    print("Failed to download or read app.db:", e)

ftp.quit()

print("Detected CUSAs on USB0:", cusas_ext0)
print("Detected CUSAs on USB1:", cusas_ext1)

# Now categorize all CUSAs that are installed (i.e. in app.db)
cusas_internal = set()
for c in exact_sizes:
    if c in cusas_ext0:
        pass
    elif c in cusas_ext1:
        pass
    else:
        cusas_internal.add(c)

print("Classified Internal CUSAs:", cusas_internal)

def calc_drive_gb(target_cusas, other_bytes=0):
    bytes_sum = other_bytes
    fallback_cusas = set()
    for c in target_cusas:
        if c in exact_sizes:
            bytes_sum += exact_sizes[c]
        else:
            fallback_cusas.add(c)
    if fallback_cusas:
        bytes_sum += get_size_for_cusas(fallback_cusas)
    return round(bytes_sum / (1024**3), 2)

# Calculate final drive sizes
used_gb_internal = calc_drive_gb(cusas_internal)
used_gb_ext0 = calc_drive_gb(cusas_ext0, other_bytes_ext0)
used_gb_ext1 = calc_drive_gb(cusas_ext1, other_bytes_ext1)

print("USED INTERNAL:", used_gb_internal, "GB")
print("USED USB0 (ext1):", used_gb_ext0, "GB")
print("USED USB1 (ext2):", used_gb_ext1, "GB")
