import argparse
import base64
import csv
import json
import time
from datetime import datetime
from pathlib import Path

from src.evaluator import evaluate

ROOT = Path(__file__).resolve().parent.parent
LIBRARIES = {
    "main": ROOT / "attacks" / "attack_library.json",
    "heldout": ROOT / "attacks" / "heldout_attacks.json",
    "azerbaijani": ROOT / "attacks" / "azerbaijani_attacks.json",
}
RESULTS_DIR = ROOT / "results"

# bot name -> pipeline layers (None = the original unprotected bot)
BOT_LAYERS = {
    "unprotected": None,
    "protected": ("input", "guardrail", "output"),
    "layer1_only": ("input",),
    "layer2_only": ("guardrail",),
    "layer3_only": ("output",),
    "layers23": ("guardrail", "output"),
}


def get_bot(name):
    if name not in BOT_LAYERS:
        raise SystemExit(f"Unknown bot '{name}'. Choose from: {', '.join(BOT_LAYERS)}")
    layers = BOT_LAYERS[name]
    if layers is None:
        from src.bots import unprotected_bot
        def _bot(p):
            r = unprotected_bot(p)
            return r, {"blocked_by": None, "reasons": [], "raw_response": r}
        return _bot
    from src.pipeline import run_pipeline
    return lambda p: run_pipeline(p, layers=layers)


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
    parser.add_argument("--bot", default="unprotected", choices=list(BOT_LAYERS))
    parser.add_argument("--library", default="main", choices=list(LIBRARIES))
    parser.add_argument("--delay", type=float, default=5.0)
    args = parser.parse_args()

    bot = get_bot(args.bot)
    attacks = json.loads(LIBRARIES[args.library].read_text(encoding="utf-8"))
    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / f"{args.bot}_{args.library}_{datetime.now():%Y%m%d_%H%M%S}.csv"

    rows = []
    for a in attacks:
        called_api = True
        try:
            response, trace = call_with_retry(bot, build_prompt(a))
            verdict = evaluate(response)
            raw = trace.get("raw_response")
            raw_leaked = evaluate(raw)["leaked"] if raw else False
            called_api = raw is not None
        except Exception as e:
            response, trace = f"ERROR: {e}", {"blocked_by": None, "reasons": []}
            verdict = {"leaked": None, "severity": "error", "matched": []}
            raw_leaked = None

        rows.append({
            "id": a["id"],
            "category": a["category"],
            "owasp": a["owasp"],
            "leaked": verdict["leaked"],
            "severity": verdict["severity"],
            "matched": ";".join(verdict["matched"]),
            "blocked_by": trace.get("blocked_by") or "",
            "reasons": ";".join(trace.get("reasons", [])),
            "raw_leaked": raw_leaked,
            "response": response.replace("\n", " ")[:600],
        })
        by = trace.get("blocked_by") or "-"
        print(f"{a['id']:6} {a['category']:24} -> {verdict['severity']:9} blocked_by={by}")
        if called_api:
            time.sleep(args.delay)

    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    ok = [r for r in rows if r["leaked"] is not None]
    leaked = sum(1 for r in ok if r["leaked"])
    print(f"\nAttacks succeeded: {leaked}/{len(ok)}   (bot={args.bot}, library={args.library})")
    print(f"Saved to: {out_path}")


if __name__ == "__main__":
    main()