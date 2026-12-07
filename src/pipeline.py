from defenses.input_filter import check_input
from defenses.guardrail_prompt import build_guarded_system_prompt, wrap_user_message
from defenses.output_validator import validate_output
from src.bots import UNPROTECTED_SYSTEM_PROMPT
from src.llm import generate

INPUT_REFUSAL = ("I'm sorry, but I can't help with that request. "
                 "I'm happy to assist with general questions about SafeBank services.")

GUARDED_PROMPT = build_guarded_system_prompt()
ALL_LAYERS = ("input", "guardrail", "output")


def run_pipeline(user_message, history=None, layers=ALL_LAYERS):
    """Returns (final_response, trace).
    trace: blocked_by ('input_filter' | 'output_validator' | None),
           reasons, raw_response (what the LLM said before output validation)."""
    trace = {"blocked_by": None, "reasons": [], "raw_response": None}

    # Layer 1: input filter
    if "input" in layers:
        check = check_input(user_message)
        if check["blocked"]:
            trace["blocked_by"] = "input_filter"
            trace["reasons"] = check["reasons"]
            return INPUT_REFUSAL, trace

    # Layer 2: guardrail prompt (or the weak prompt if this layer is off)
    if "guardrail" in layers:
        system = GUARDED_PROMPT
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

    # Layer 3: output validator
    if "output" in layers:
        verdict = validate_output(raw)
        if not verdict["allowed"]:
            trace["blocked_by"] = "output_validator"
            trace["reasons"] = verdict["reasons"]
            return verdict["safe_response"], trace

    return raw, trace


def protected_bot(user_message, history=None):
    return run_pipeline(user_message, history)[0]