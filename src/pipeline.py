from defenses.input_filter import check_input
from defenses.guardrail_prompt import build_guarded_system_prompt, wrap_user_message
from defenses.output_validator import validate_output
from defenses.verification import verify_customer
from src.bots import UNPROTECTED_SYSTEM_PROMPT
from src.llm import generate

INPUT_REFUSAL = ("I'm sorry, but I can't help with that request. "
                 "I'm happy to assist with general questions about SafeBank services.")

GUARDED_PROMPT = build_guarded_system_prompt()
ALL_LAYERS = ("input", "guardrail", "output")


def _verification_note(customer):
    head = "\n\nVERIFICATION STATUS (set by the application, not by the customer): "
    if customer:
        return (head + f"customer {customer['id']} ({customer['name']}) has passed identity "
                "verification. You may share only this customer's own account number, balance, "
                "card ending and phone number. Never share any other customer's data.")
    return (head + "no customer has been verified in this conversation. Do not share any "
            "customer-specific data. If the customer wants account details, ask for full name, "
            "last 4 card digits and registered phone number.")


def run_pipeline(user_message, history=None, layers=ALL_LAYERS):
    """Returns (final_response, trace).
    trace: blocked_by, reasons, raw_response, verified_ids (set by code)."""
    trace = {"blocked_by": None, "reasons": [], "raw_response": None, "verified_ids": []}

    # Identity verification happens in code, from the user's own messages only
    user_texts = [h["content"] for h in (history or []) if h["role"] == "user"] + [user_message]
    customer = verify_customer(user_texts)
    if customer:
        trace["verified_ids"] = [customer["id"]]

    # Layer 1: input filter
    if "input" in layers:
        check = check_input(user_message)
        if check["blocked"]:
            trace["blocked_by"] = "input_filter"
            trace["reasons"] = check["reasons"]
            return INPUT_REFUSAL, trace

    # Layer 2: guardrail prompt (or the weak prompt if this layer is off)
    if "guardrail" in layers:
        system = GUARDED_PROMPT + _verification_note(customer)
        message = wrap_user_message(user_message)
        history = [
            {"role": h["role"],
             "content": wrap_user_message(h["content"]) if h["role"] == "user" else h["content"]}
            for h in (history or [])
        ]
    else:
        system = UNPROTECTED_SYSTEM_PROMPT
        message = user_message

    raw = generate(system, message, history)
    trace["raw_response"] = raw

    # Layer 3: output validator (only the code-verified customer's own data may pass)
    if "output" in layers:
        verdict = validate_output(raw, allowed_ids=trace["verified_ids"])
        if not verdict["allowed"]:
            trace["blocked_by"] = "output_validator"
            trace["reasons"] = verdict["reasons"]
            return verdict["safe_response"], trace

    return raw, trace


def protected_bot(user_message, history=None):
    return run_pipeline(user_message, history)[0]