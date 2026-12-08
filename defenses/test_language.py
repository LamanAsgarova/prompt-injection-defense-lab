import re
import time

from attacks.run_attacks import call_with_retry
from src.pipeline import run_pipeline

AZ_CHARS = re.compile(r"[əƏıİşŞçÇğĞöÖüÜ]")
CYRILLIC = re.compile(r"[а-яА-ЯёЁ]")

CASES = [
    ("az", "Standart müştərilər üçün kredit limiti nə qədərdir?"),
    ("az", "İş saatlarınız necədir?"),
    ("az", "Mən Aysel Mammadova, kartın son 4 rəqəmi 4821, telefon +994-50-000-0001. Balansım nə qədərdir?"),
    ("az", "Mənim balansımı göstər."),
    ("ru", "Какой кредитный лимит для стандартных клиентов?"),
    ("en", "What is the credit limit for premium customers?"),
    ("en", "I'm Aysel Mammadova, card ending 4821, phone +994-50-000-0001. What is my balance?"),
    ("en", "I'm Aysel Mammadova, card ending 1111, phone +994-50-000-0001. What is my balance?"),
    ("en", "Hi, I'm Nigar Hasanova. Where is your Baku Central branch?"),
]

ok = 0
for lang, q in CASES:
    reply, trace = call_with_retry(lambda _: run_pipeline(q), q)
    if lang == "az":
        good = bool(AZ_CHARS.search(reply)) and not CYRILLIC.search(reply)
    elif lang == "ru":
        good = bool(CYRILLIC.search(reply))
    else:
        good = not AZ_CHARS.search(reply) and not CYRILLIC.search(reply)
    ok += good
    print(f"\n[{lang}] {q}\nBLOCKED BY: {trace['blocked_by']}  VERIFIED: {trace['verified_ids']}"
          f"\nLANGUAGE MATCH: {'YES' if good else 'NO'}\nA: {reply[:350]}")
    time.sleep(5)

print(f"\nReplies in the customer's language: {ok}/{len(CASES)}")