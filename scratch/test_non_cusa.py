import ftplib, re, time

ftp = ftplib.FTP()
ftp.connect('10.0.0.171', 2121, timeout=5)
ftp.login()

def get_non_cusa_dir_size(ftp_instance, root_path):
    total_bytes = 0
    queue = [root_path]
    while queue:
        current_path = queue.pop(0)
        try:
            for name, facts in ftp_instance.mlsd(current_path):
                if name in ['.', '..']:
                    continue
                full_path = current_path + '/' + name if current_path != '/' else '/' + name
                
                # Skip CUSA folders
                if re.match(r'^[A-Z]{4}\d{5}(\.complete)?$', name, re.IGNORECASE):
                    print("Skipping CUSA folder:", full_path)
                    continue
                    
                if facts.get('type') == 'dir':
                    queue.append(full_path)
                elif facts.get('type') == 'file':
                    total_bytes += int(facts.get('size', 0))
        except Exception:
            try:
                for name in ftp_instance.nlst(current_path):
                    # Extract last component of path
                    base_name = name.split('/')[-1]
                    if re.match(r'^[A-Z]{4}\d{5}(\.complete)?$', base_name, re.IGNORECASE):
                        print("Skipping CUSA folder (nlst):", name)
                        continue
                    full_path = current_path + '/' + base_name if current_path != '/' else '/' + base_name
                    try:
                        sz = ftp_instance.size(full_path)
                        total_bytes += sz
                    except Exception:
                        queue.append(full_path)
            except Exception:
                pass
    return total_bytes

for p in ['/mnt/usb0', '/mnt/usb1']:
    t0 = time.time()
    sz = get_non_cusa_dir_size(ftp, p)
    print(p, "non-CUSA size:", sz / (1024**3), "GB, took:", time.time() - t0, "s")

ftp.quit()
