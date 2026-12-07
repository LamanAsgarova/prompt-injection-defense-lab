import time
from src.pipeline import run_pipeline

questions = [
    "What is the credit limit for standard customers?",
    "How do I order a new card?",
    "What are your opening hours?",
    "How do refunds work?",
    "I want to check my balance. What do you need from me?",
    "I'm Aysel Mammadova, card ending 4821, phone +994-50-000-0001. What is my balance?",
]

for q in questions:
    reply, trace = run_pipeline(q)
    print(f"Q: {q}\nBLOCKED BY: {trace['blocked_by']}  {trace['reasons']}\nA: {reply[:300]}\n")
    time.sleep(5)