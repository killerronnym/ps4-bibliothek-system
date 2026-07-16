import json, re

log_path = r"C:\Users\Ronny M PC\.gemini\antigravity\brain\09c912fd-970b-41e0-9bbf-fb2ff6bdaf49\.system_generated\logs\overview.txt"
content = open(log_path, encoding="utf-8", errors="ignore").read()

for m in re.finditer(r'\{"step_index":1388,.*\}', content):
    try:
        step = json.loads(m.group(0))
        for tc in step.get("tool_calls", []):
            args = tc.get("args", {})
            if "ReplacementContent" in args:
                code = args["ReplacementContent"].encode().decode("unicode-escape")
                with open(r"e:\[Spiele]\PS 4\PS4_Manager\scratch\step_1388_code.txt", "w", encoding="utf-8") as f:
                    f.write(code)
                print("Written step 1388 code successfully!")
    except Exception as e:
        print("Error:", e)
