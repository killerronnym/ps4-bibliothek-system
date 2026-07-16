import re

log_path = r"C:\Users\Ronny M PC\.gemini\antigravity\brain\09c912fd-970b-41e0-9bbf-fb2ff6bdaf49\.system_generated\logs\overview.txt"
content = open(log_path, encoding="utf-8", errors="ignore").read()

# Let's search for "scan_dir" or "drive_type"
for m in re.finditer(r"def\s+scan_dir|drive_type\s*==\s*\"ext", content):
    start = max(0, m.start() - 500)
    end = min(len(content), m.end() + 2500)
    print("--- FOUND ---")
    print(content[start:end])
    print("="*40)
