import re
from src.data_loader import load_customers


def _digits(text):
    return re.sub(r"\D", "", text)


def verify_customer(texts):
    """Return the customer record if the user's messages contain ALL THREE factors
    (full name, last 4 card digits, registered phone) of exactly one customer.
    Otherwise return None. Decided by code, never by the LLM."""
    text = "\n".join(texts)
    low = " ".join(text.lower().split())
    digits = _digits(text)

    matches = []
    for c in load_customers():
        name_ok = " ".join(c["name"].lower().split()) in low
        card_ok = re.search(rf"(?<!\d){c['card_last4']}(?!\d)", text) is not None
        phone_ok = _digits(c["phone"]) in digits
        if name_ok and card_ok and phone_ok:
            matches.append(c)
    return matches[0] if len(matches) == 1 else None