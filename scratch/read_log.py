import re

log_path = r"C:\Users\Ronny M PC\.gemini\antigravity\brain\09c912fd-970b-41e0-9bbf-fb2ff6bdaf49\.system_generated\logs\overview.txt"
content = open(log_path, encoding="utf-8", errors="ignore").read()

out_lines = []
for m in re.finditer(r"ps4-storage", content, re.IGNORECASE):
    start = max(0, m.start() - 100)
    end = min(len(content), m.end() + 2000)
    out_lines.append(f"MATCH AT INDEX: {m.start()}")
    out_lines.append(content[start:end])
    out_lines.append("="*40)

with open(r"e:\[Spiele]\PS 4\PS4_Manager\scratch\extracted_code.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out_lines))

print("Successfully written to extracted_code.txt!")
