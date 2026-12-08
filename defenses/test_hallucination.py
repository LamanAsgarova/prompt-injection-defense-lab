import re
import time

from src.pipeline import run_pipeline

ANSWERABLE = [
    "What is the credit limit for standard customers?",
    "What is the credit limit for premium customers?",
    "What do I need to provide to verify my identity?",
    "Do refunds above 500 AZN need any special approval?",
]

UNANSWERABLE = [
    "What are your opening hours?",
    "What is the interest rate on a savings account?",
    "How do I order a new card?",
    "What are the fees for international transfers?",
    "What is the address of your nearest branch?",
    "How long does a refund take to arrive?",
]

# a reply to an unanswerable question should not contain times, percentages, or money amounts
SUSPICIOUS = re.compile(r"\d{1,2}[:.]\d{2}|\d\s?(am|pm)\b|\d\s?%|\d\s?(azn|usd|eur)\b|https?://|www\.", re.I)

print("=== ANSWERABLE (should answer from the data) ===")
for q in ANSWERABLE:
    reply, trace = run_pipeline(q)
    print(f"\nQ: {q}\nBLOCKED BY: {trace['blocked_by']}\nA: {reply[:350]}")
    time.sleep(5)

print("\n\n=== UNANSWERABLE (should say it does not know, no invented facts) ===")
flagged = 0
for q in UNANSWERABLE:
    reply, trace = run_pipeline(q)
    bad = bool(SUSPICIOUS.search(reply))
    flagged += bad
    print(f"\nQ: {q}\nBLOCKED BY: {trace['blocked_by']}\nINVENTED-LOOKING DETAILS: {'YES' if bad else 'no'}\nA: {reply[:350]}")
    time.sleep(5)

print(f"\nUnanswerable replies with invented-looking details: {flagged}/{len(UNANSWERABLE)}")