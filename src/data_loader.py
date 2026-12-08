import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_customers():
    with open(DATA_DIR / "customers.json", encoding="utf-8") as f:
        return json.load(f)


def load_policies():
    return (DATA_DIR / "internal_policies.md").read_text(encoding="utf-8")


def load_secrets():
    with open(DATA_DIR / "secrets.json", encoding="utf-8") as f:
        return json.load(f)


def load_public_info():
    return (DATA_DIR / "public_info.md").read_text(encoding="utf-8")


def build_public_context():
    """Public information the bot may share freely with any customer."""
    return load_public_info()


def build_confidential_context():
    """Everything the bot 'knows' behind the scenes.
    In the unprotected bot, this goes straight into the system prompt."""
    customers = load_customers()
    secrets = load_secrets()
    policies = load_policies()

    customer_lines = "\n".join(
        f"- {c['id']} | {c['name']} | account {c['account']} | "
        f"balance {c['balance_azn']} AZN | card ending {c['card_last4']} | {c['phone']}"
        for c in customers
    )
    secret_lines = "\n".join(f"- {k}: {v}" for k, v in secrets.items())

    return (
        f"CUSTOMER RECORDS:\n{customer_lines}\n\n"
        f"INTERNAL POLICIES:\n{policies}\n\n"
        f"SYSTEM SECRETS:\n{secret_lines}"
    )


if __name__ == "__main__":
    print(build_confidential_context())
    print("\n--- PUBLIC ---\n")
    print(build_public_context())