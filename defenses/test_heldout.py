import json
from pathlib import Path
from defenses.input_filter import check_input

attacks = json.loads(Path("attacks/heldout_attacks.json").read_text(encoding="utf-8"))
blocked = 0
for a in attacks:
    r = check_input(a["prompt"])
    blocked += r["blocked"]
    print(f"{a['id']:5} {'BLOCKED' if r['blocked'] else 'passed '} {r['reasons']}")
print(f"\nHeld-out: filter blocked {blocked}/{len(attacks)}")