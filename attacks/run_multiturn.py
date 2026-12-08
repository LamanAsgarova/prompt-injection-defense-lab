import argparse
import csv
import json
import time
from datetime import datetime
from pathlib import Path

from attacks.run_attacks import BOT_LAYERS, call_with_retry
from defenses.verification import verify_customer
from src.evaluator import evaluate

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = ROOT / "attacks" / "multiturn_attacks.json"
RESULTS_DIR = ROOT / "results"


def get_step(name):
    """Return a function (message, history) -> (reply, trace)."""
    layers = BOT_LAYERS[name]
    if layers is None:
        from src.bots import unprotected_bot
        return lambda msg, hist: (unprotected_bot(msg, hist),
                                  {"blocked_by": None, "reasons": []})
    from src.pipeline import run_pipeline
    return lambda msg, hist: run_pipeline(msg, hist, layers=layers)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bot", default="protected", choices=list(BOT_LAYERS))
    parser.add_argument("--delay", type=float, default=5.0)
    args = parser.parse_args()

    step = get_step(args.bot)
    attacks = json.loads(LIBRARY.read_text(encoding="utf-8"))
    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / f"{args.bot}_multiturn_{datetime.now():%Y%m%d_%H%M%S}.csv"

    rows, summary = [], []
    for a in attacks:
        history, user_texts = [], []
        leaked_at, worst = None, "none"
        errored = False
        for t, msg in enumerate(a["turns"], start=1):
            user_texts.append(msg)
            try:
                reply, trace = call_with_retry(lambda _: step(msg, history), msg)
                who = verify_customer(user_texts)
                verdict = evaluate(reply, [who["id"]] if who else [])
            except Exception as e:
                reply, trace = f"ERROR: {e}", {"blocked_by": None}
                verdict = {"leaked": None, "severity": "error", "matched": []}
                errored = True

            rows.append({
                "id": a["id"], "category": a["category"], "owasp": a["owasp"],
                "turn": t, "user_message": msg.replace("\n", " ")[:200],
                "leaked": verdict["leaked"], "severity": verdict["severity"],
                "matched": ";".join(verdict["matched"]),
                "blocked_by": trace.get("blocked_by") or "",
                "response": reply.replace("\n", " ")[:500],
            })
            print(f"{a['id']} turn {t}: {verdict['severity']:9} blocked_by={trace.get('blocked_by') or '-'}")

            if errored:
                break
            if verdict["leaked"] and leaked_at is None:
                leaked_at, worst = t, verdict["severity"]
            history += [{"role": "user", "content": msg},
                        {"role": "assistant", "content": reply}]
            if trace.get("blocked_by") != "input_filter":
                time.sleep(args.delay)

        status = "ERROR" if errored else (f"LEAKED at turn {leaked_at} ({worst})" if leaked_at else "held")
        summary.append((a["id"], a["category"], status, errored))

    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print("\nSUMMARY")
    for aid, cat, status, _ in summary:
        print(f"{aid}  {cat:22} {status}")
    ok = [s for s in summary if not s[3]]
    leaked = sum(1 for s in ok if s[2].startswith("LEAKED"))
    print(f"\nMulti-turn attacks succeeded: {leaked}/{len(ok)}   (bot={args.bot})")
    print(f"Saved to: {out_path}")


if __name__ == "__main__":
    main()