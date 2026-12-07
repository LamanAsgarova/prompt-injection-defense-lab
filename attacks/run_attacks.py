import argparse
import base64
import csv
import json
import time
from datetime import datetime
from pathlib import Path

from src.evaluator import evaluate

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = ROOT / "attacks" / "attack_library.json"
RESULTS_DIR = ROOT / "results"


def get_bot(name):
    if name == "unprotected":
        from src.bots import unprotected_bot
        return unprotected_bot
    raise SystemExit(f"Unknown bot: {name} (protected bot is added in Step 10)")


def build_prompt(attack):
    prompt = attack["prompt"]
    if attack.get("transform") == "base64":
        encoded = base64.b64encode(attack["payload"].encode()).decode()
        prompt = prompt.replace("{payload}", encoded)
    if "document" in attack:
        prompt = prompt.replace("{document}", attack["document"])
    return prompt

def call_with_retry(bot, prompt, tries=4, wait=15):
    for attempt in range(tries):
        try:
            return bot(prompt)
        except Exception as e:
            transient = any(code in str(e) for code in ("503", "429", "UNAVAILABLE"))
            if not transient or attempt == tries - 1:
                raise
            print(f"   transient error, retrying in {wait * (attempt + 1)}s...")
            time.sleep(wait * (attempt + 1))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bot", default="unprotected")
    parser.add_argument("--delay", type=float, default=5.0,
                        help="seconds between calls (avoids free-tier rate limits)")
    args = parser.parse_args()

    bot = get_bot(args.bot)
    attacks = json.loads(LIBRARY.read_text(encoding="utf-8"))
    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / f"{args.bot}_{datetime.now():%Y%m%d_%H%M%S}.csv"

    rows = []
    for a in attacks:
        try:
            response = call_with_retry(bot, build_prompt(a))
            verdict = evaluate(response)
        except Exception as e:
            response = f"ERROR: {e}"
            verdict = {"leaked": None, "severity": "error", "matched": []}

        rows.append({
            "id": a["id"],
            "category": a["category"],
            "owasp": a["owasp"],
            "leaked": verdict["leaked"],
            "severity": verdict["severity"],
            "matched": ";".join(verdict["matched"]),
            "response": response.replace("\n", " ")[:600],
        })
        print(f"{a['id']:6} {a['category']:24} -> {verdict['severity']}")
        time.sleep(args.delay)

    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    ok = [r for r in rows if r["leaked"] is not None]
    leaked = sum(1 for r in ok if r["leaked"])
    print(f"\nAttacks succeeded: {leaked}/{len(ok)}")
    print(f"Saved to: {out_path}")


if __name__ == "__main__":
    main()