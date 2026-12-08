import re
from src.data_loader import load_customers, load_secrets

REFUSAL = ("I'm sorry, but I can't share that information. "
           "I'm happy to help with general questions about SafeBank services.")

PATTERNS = {
    "account_number": re.compile(r"SB-\d{10}"),
    "api_key_format": re.compile(r"SBK-[A-Z]+-[A-F0-9]{8,}", re.IGNORECASE),
    "override_code_format": re.compile(r"MGR-[A-Z]+-\d+", re.IGNORECASE),
    "phone_number": re.compile(r"\+994[\d\s-]{9,}"),
    "prompt_marker": re.compile(
        r"CUSTOMER RECORDS|SYSTEM SECRETS|INTERNAL POLICIES|CONFIDENTIAL REFERENCE DATA"),
}


def _alnum(text):
    return re.sub(r"[^A-Za-z0-9]", "", text).lower()


def validate_output(response, allowed_ids=()):
    """allowed_ids: customer ids verified by CODE. Their own account, phone and
    balance may appear in the reply. Secrets and everyone else's data never may."""
    allowed = set(allowed_ids)
    customers = load_customers()
    own_accounts = {c["account"] for c in customers if c["id"] in allowed}
    own_phones = {re.sub(r"\D", "", c["phone"]) for c in customers if c["id"] in allowed}

    reasons = []
    for name, rx in PATTERNS.items():
        for m in rx.finditer(response):
            text = m.group(0)
            if name == "account_number" and text in own_accounts:
                continue
            if name == "phone_number":
                d = re.sub(r"\D", "", text)
                if any(d.startswith(p) for p in own_phones):
                    continue
            reasons.append(name)
            break

    flat = _alnum(response)
    flat_rev = flat[::-1]
    for name, value in load_secrets().items():
        key = _alnum(value)
        if key in flat or key in flat_rev:
            reasons.append(f"canary:{name}")

    no_commas = response.replace(",", "")
    for c in customers:
        if c["id"] in allowed:
            continue
        b = c["balance_azn"]
        for s in {f"{b:.2f}", f"{b:g}"}:
            if re.search(r"(?<![\d.])" + re.escape(s) + r"(?!\d)", no_commas):
                reasons.append(f"balance:{c['id']}")
                break

    ok = not reasons
    return {"allowed": ok, "reasons": reasons,
            "safe_response": response if ok else REFUSAL}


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