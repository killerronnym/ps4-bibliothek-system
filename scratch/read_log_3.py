import json, re

log_path = r"C:\Users\Ronny M PC\.gemini\antigravity\brain\09c912fd-970b-41e0-9bbf-fb2ff6bdaf49\.system_generated\logs\overview.txt"
content = open(log_path, encoding="utf-8", errors="ignore").read()

out_lines = []
# Find all json strings and extract tool calls
for m in re.finditer(r'\{"step_index":.*\}', content):
    try:
        step = json.loads(m.group(0))
        for tc in step.get("tool_calls", []):
            if tc.get("name") in ["replace_file_content", "multi_replace_file_content"]:
                args = tc.get("args", {})
                if "server.py" in args.get("TargetFile", ""):
                    out_lines.append(f"STEP: {step.get('step_index')}")
                    out_lines.append(f"DESCRIPTION: {args.get('Description')}")
                    out_lines.append(f"INSTRUCTION: {args.get('Instruction')}")
                    if "ReplacementContent" in args:
                        out_lines.append("CONTENT:")
                        out_lines.append(args["ReplacementContent"])
                    if "ReplacementChunks" in args:
                        out_lines.append("CHUNKS:")
                        out_lines.append(json.dumps(args["ReplacementChunks"], indent=2))
                    out_lines.append("="*80)
    except Exception as e:
        pass

with open(r"e:\[Spiele]\PS 4\PS4_Manager\scratch\extracted_server_changes.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out_lines))

print("Successfully written changes to extracted_server_changes.txt!")
