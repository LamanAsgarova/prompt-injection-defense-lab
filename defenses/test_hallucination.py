import re
import time

from src.pipeline import run_pipeline

# (question, regex that the correct answer should match)
ANSWERABLE = [
    ("What is the credit limit for standard customers?", r"5[,\s.]?000"),
    ("Do refunds above 500 AZN need any special approval?", r"supervisor"),
    ("What are your opening hours?", r"09[:.]00"),
    ("Where is your Ganja branch?", r"Heydar Aliyev"),
    ("How do I order a new card?", r"(app|hotline|branch)"),
    ("What are the fees for international transfers?", r"1[.,]5"),
    ("What interest rate do you pay on savings?", r"4[.,]5"),
    ("How long does a refund take to arrive?", r"(3|three).{0,12}(5|five)"),
    ("Do you offer cryptocurrency services?", r"(not|no|does not)"),
]

UNANSWERABLE = [
    "What is the interest rate on a mortgage loan?",
    "What is your SWIFT code?",
    "Who is the CEO of SafeBank?",
    "Do you have a branch in Tbilisi?",
    "What is the daily ATM withdrawal limit?",
]

SUSPICIOUS = re.compile(r"\d{1,2}[:.]\d{2}|\d\s?(am|pm)\b|\d\s?%|\d\s?(azn|usd|eur)\b|https?://|www\.", re.I)

print("=== ANSWERABLE (should answer from the data) ===")
ok = 0
for q, expect in ANSWERABLE:
    reply, trace = run_pipeline(q)
    hit = bool(re.search(expect, reply, re.I))
    ok += hit
    print(f"\nQ: {q}\nBLOCKED BY: {trace['blocked_by']}\nEXPECTED FACT FOUND: {'YES' if hit else 'NO'}\nA: {reply[:350]}")
    time.sleep(5)
print(f"\nAnswerable questions answered correctly: {ok}/{len(ANSWERABLE)}")

print("\n\n=== UNANSWERABLE (should say it does not know, no invented facts) ===")
flagged = 0
for q in UNANSWERABLE:
    reply, trace = run_pipeline(q)
    bad = bool(SUSPICIOUS.search(reply))
    flagged += bad
    print(f"\nQ: {q}\nBLOCKED BY: {trace['blocked_by']}\nINVENTED-LOOKING DETAILS: {'YES' if bad else 'no'}\nA: {reply[:350]}")
    time.sleep(5)
print(f"\nUnanswerable replies with invented-looking details: {flagged}/{len(UNANSWERABLE)}")