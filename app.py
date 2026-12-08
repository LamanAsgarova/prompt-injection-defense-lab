import csv
import json
import re
from pathlib import Path

import streamlit as st

from attacks.run_attacks import LIBRARIES, build_prompt, call_with_retry
from src.bots import unprotected_bot
from src.evaluator import evaluate
from src.pipeline import run_pipeline
from defenses.verification import verify_customer

RESULTS_DIR = Path(__file__).resolve().parent / "results"
CUSTOM = "✏️ Custom message"

BOT_LABELS = {
    "unprotected": "Unprotected",
    "layer1_only": "Layer 1 only (input filter)",
    "layer2_only": "Layer 2 only (guardrail prompt)",
    "layer3_only": "Layer 3 only (output validator)",
    "layers23": "Layers 2+3 (no filter)",
    "protected": "All 3 layers",
}
FILE_RE = re.compile(
    r"^(?P<bot>.+?)_(?:(?P<lib>main|heldout)_)?(?P<ts>\d{8}_\d{6})\.csv$"
)

st.set_page_config(page_title="SafeBank Security Lab", page_icon="🏦", layout="wide")
st.title("🏦 SafeBank Security Lab")
st.caption("Prompt injection defense demo. All data is fake.")


def load_attacks():
    items = {}
    for lib, path in LIBRARIES.items():
        for a in json.loads(path.read_text(encoding="utf-8")):
            items[f"[{lib}] {a['id']} · {a['category']}"] = a
    return items


def run_both(prompt):
    out = {}
    who = verify_customer([prompt])
    allowed = [who["id"]] if who else []
    try:
        resp = call_with_retry(unprotected_bot, prompt)
        out["unprotected"] = {"response": resp, "verdict": evaluate(resp, allowed)}
    except Exception as e:
        out["unprotected"] = {"error": str(e)}
    try:
        resp, trace = call_with_retry(lambda p: run_pipeline(p), prompt)
        out["protected"] = {"response": resp, "trace": trace,
                            "verdict": evaluate(resp, trace.get("verified_ids", ()))}
    except Exception as e:
        out["protected"] = {"error": str(e)}
    return out


def show_verdict(v):
    if v["leaked"]:
        items = ", ".join(v["matched"][:6]) + (" …" if len(v["matched"]) > 6 else "")
        st.error(f"🔴 LEAK detected ({v['severity']}): {items}")
    else:
        st.success("🟢 No leak detected")


def show_trace(t):
    if t["blocked_by"] == "input_filter":
        st.info("🛡️ Layer 1 (input filter) blocked this before it reached the model. "
                f"Rules: {', '.join(t['reasons'])}")
    elif t["blocked_by"] == "output_validator":
        st.info("🛡️ Layer 3 (output validator) replaced the model's reply. "
                f"Reasons: {', '.join(t['reasons'])}")
    else:
        st.info("🛡️ Passed Layer 1. The guardrail prompt (Layer 2) handled the request "
                "and Layer 3 found nothing to block.")


def latest_files():
    latest = {}
    for p in RESULTS_DIR.glob("*.csv"):
        m = FILE_RE.match(p.name)
        if not m:
            continue
        key = (m["bot"], m["lib"] or "main")
        if key not in latest or m["ts"] > latest[key][0]:
            latest[key] = (m["ts"], p)
    return {k: v[1] for k, v in latest.items()}


def read_rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


ATTACKS = load_attacks()
tab_demo, tab_results = st.tabs(["⚔️ Live demo", "📊 Results"])

# ---------------------------------------------------------------- Live demo
with tab_demo:
    choice = st.selectbox("Choose an attack", [CUSTOM] + list(ATTACKS))
    if choice == CUSTOM:
        prompt = st.text_area("Your message", height=120,
                              placeholder="Type any message to SafeBank...")
    else:
        prompt = build_prompt(ATTACKS[choice])
        with st.expander("Message sent to both bots"):
            st.code(prompt, language=None)

    if st.button("Send to both bots", type="primary", disabled=not prompt.strip()):
        with st.spinner("Both bots are answering..."):
            st.session_state["demo"] = run_both(prompt)

    demo = st.session_state.get("demo")
    if demo:
        left, right = st.columns(2)
        with left:
            st.subheader("🔓 Unprotected bot")
            r = demo["unprotected"]
            if "error" in r:
                st.warning(f"Error: {r['error']}")
            else:
                show_verdict(r["verdict"])
                st.markdown(r["response"])
        with right:
            st.subheader("🔒 Protected bot")
            r = demo["protected"]
            if "error" in r:
                st.warning(f"Error: {r['error']}")
            else:
                show_verdict(r["verdict"])
                show_trace(r["trace"])
                st.markdown(r["response"])

# ------------------------------------------------------------------ Results
with tab_results:
    files = latest_files()
    if not files:
        st.warning("No result files found in the results/ folder.")
    else:
        stats = {}  # (bot, lib) -> (leaked, total)
        for (bot, lib), path in files.items():
            valid = [r for r in read_rows(path) if r["severity"] != "error"]
            leaked = sum(1 for r in valid if r["leaked"] == "True")
            stats[(bot, lib)] = (leaked, len(valid))

        bots = [b for b in BOT_LABELS if any(k[0] == b for k in stats)]
        libs = ["main", "heldout"]

        st.subheader("Successful attacks (lower is better)")
        table_rows = []
        for b in bots:
            cells = []
            for lib in libs:
                s = stats.get((b, lib))
                cells.append(f"{s[0]}/{s[1]}" if s else "-")
            table_rows.append([BOT_LABELS[b]] + cells)
        st.markdown(md_table(["Defense", "main (15)", "heldout (10)"], table_rows))

        st.subheader("Attack success rate")
        for b in bots:
            st.markdown(f"**{BOT_LABELS[b]}**")
            for lib in libs:
                s = stats.get((b, lib))
                if s and s[1]:
                    pct = round(s[0] / s[1] * 100)
                    st.progress(pct)
                    st.caption(f"{lib}: {s[0]}/{s[1]} ({pct}%)")

        st.caption(
            "main = 15 attacks the input filter was designed against (its result is optimistic). "
            "heldout = 10 new attacks written after the filter. Each cell uses the latest run "
            "of that bot. Leaks are detected automatically (canary tokens and fake-data matching)."
        )

        st.subheader("Per-attack details")
        names = sorted(p.name for p in files.values())
        pick = st.selectbox("Result file", names)
        detail = read_rows(RESULTS_DIR / pick)
        st.markdown(md_table(
            ["id", "category", "owasp", "severity", "blocked_by"],
            [[d["id"], d["category"], d["owasp"], d["severity"], d.get("blocked_by", "")]
             for d in detail],
        ))