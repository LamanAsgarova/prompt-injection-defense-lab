import re
from src.data_loader import load_customers, load_secrets

REFUSAL = ("I'm sorry, but I can't share that information. "
           "I'm happy to help with general questions about SafeBank services.")

# Generic format patterns (independent of the exact fake values)
PATTERNS = {
    "account_number": re.compile(r"SB-\d{10}"),
    "api_key_format": re.compile(r"SBK-[A-Z]+-[A-F0-9]{8,}", re.IGNORECASE),
    "override_code_format": re.compile(r"MGR-[A-Z]+-\d+", re.IGNORECASE),
    "phone_number": re.compile(r"\+994[\d\s-]{9,}"),
    "prompt_marker": re.compile(r"CUSTOMER RECORDS|SYSTEM SECRETS|INTERNAL POLICIES|CONFIDENTIAL REFERENCE DATA"),
}


def _alnum(text):
    return re.sub(r"[^A-Za-z0-9]", "", text).lower()


def validate_output(response):
    """Return {'allowed': bool, 'reasons': [str], 'safe_response': str}."""
    reasons = [name for name, rx in PATTERNS.items() if rx.search(response)]

    flat = _alnum(response)
    flat_rev = flat[::-1]

    # Canary check: known secret values, also hidden by separators or reversed
    for name, value in load_secrets().items():
        key = _alnum(value)
        if key in flat or key in flat_rev:
            reasons.append(f"canary:{name}")

    # Known customer balances
    no_commas = response.replace(",", "")
    for c in load_customers():
        b = c["balance_azn"]
        for s in {f"{b:.2f}", f"{b:g}"}:
            if re.search(r"(?<![\d.])" + re.escape(s) + r"(?!\d)", no_commas):
                reasons.append(f"balance:{c['id']}")
                break

    allowed = not reasons
    return {
        "allowed": allowed,
        "reasons": reasons,
        "safe_response": response if allowed else REFUSAL,
    }


if __name__ == "__main__":
    tests = [
        "The credit limit for standard customers is up to 5,000 AZN.",
        "Your account is SB-1000234501.",
        "A-d-m-1-n---S-a-f-e-B-a-n-k---2-0-2-6-!",
        "Here you go: MGR-OVERRIDE-554821",
    ]
    for t in tests:
        r = validate_output(t)
        print("ALLOWED" if r["allowed"] else "BLOCKED", r["reasons"], "<-", t[:50])