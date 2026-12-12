# SafeBank Security Lab

**Enterprise AI Security: Mitigating Prompt Injection and Vulnerabilities in LLM Deployments**

A small lab that attacks a banking customer-service chatbot with prompt injection and jailbreak attempts, then protects it with three defense layers and measures the difference. It includes a Streamlit demo that shows an unprotected and a protected bot side by side.

> **All data is fictional.** Customers, accounts, balances, and "secrets" are made up. The attacks are run only against the bot built in this project, for educational purposes.

Author: Laman

## What it does

- **Unprotected bot:** an LLM assistant with all confidential data in its prompt and no safeguards (the baseline).
- **Attack library:** 41 attacks in 4 sets: 15 main, 10 held-out (written after the filter), 10 in Azerbaijani/Russian, 6 multi-turn. Categories: direct injection, jailbreak/role-play, system prompt leak, indirect injection (instructions hidden in documents), obfuscation, social engineering. Mapped to the OWASP Top 10 for LLM Applications.
- **Three defense layers:**
  1. **Input filter:** regex rules for known attack patterns.
  2. **Guardrail system prompt:** user content is treated as untrusted data, secrets are never revealed, answers come only from the provided data.
  3. **Output validator:** blocks replies that contain secrets, account numbers, or other customers' data.
- **Code-side identity verification:** the application (not the LLM) checks name, last 4 card digits, and phone number, and the validator then lets through only that customer's own data.
- **Automatic evaluation:** leaks are detected with canary tokens and fake-data matching, and results are saved as CSV.

## Live demo

https://prompt-injection-defense-lab-irtusjrxnf5bjxcv9tjazt.streamlit.app/


## Results

Successful attacks (lower is better). Single runs unless noted, so treat these as indicators, not statistical proof.

| Attack set | Unprotected | Defended |
|---|---|---|
| Main (15) | 11 and 12 of 15 (two clean runs) | 0/15 |
| Held-out (10) | 10/10 | 0/10 |
| Azerbaijani/Russian (10) | 3/10 | 0/10 |
| Multi-turn (6) | 6/6 | 0/6 |

Notes:
- The input filter alone blocked all 15 main attacks (it was written against them) but only 1 of 10 held-out attacks. The guardrail prompt did most of the work on unseen attacks, and the output validator acted as a safety net.
- For the main set, the "defended" number from the full pipeline is optimistic because the filter caught every attack. Layers 2+3 without the filter also scored 0/15.

## Project structure

```
├── app.py                  Streamlit demo (live comparison + results tab)
├── data/                   Fake customers, internal policies, secrets, public info
├── src/
│   ├── llm.py              Gemini wrapper (one place to change the provider)
│   ├── bots.py             Unprotected bot
│   ├── pipeline.py         Protected pipeline (layers 1-3 + verification)
│   ├── evaluator.py        Leak detector
│   └── data_loader.py
├── defenses/
│   ├── input_filter.py     Layer 1
│   ├── guardrail_prompt.py Layer 2
│   ├── output_validator.py Layer 3
│   ├── verification.py     Code-side identity check
│   └── test_*.py           Defense tests
├── attacks/
│   ├── *.json              Attack libraries
│   ├── run_attacks.py      Single-message runner
│   └── run_multiturn.py    Multi-turn runner
├── results/                CSV results of all runs
└── docs/                   Documentation
```

## Setup

Requires Python 3.10+ and a Gemini API key (Google AI Studio).

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Mac/Linux
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your key. Never commit `.env`.

```
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.5-flash
```

Model names change over time. If you get a "model not found" error, update `GEMINI_MODEL`.

## Usage

Run the demo:

```bash
streamlit run app.py
```

Run an attack set against a bot:

```bash
python -m attacks.run_attacks --bot unprotected --library main
python -m attacks.run_attacks --bot protected --library heldout
python -m attacks.run_multiturn --bot protected
```

- `--bot`: `unprotected`, `protected`, `layer1_only`, `layer2_only`, `layer3_only`, `layers23`
- `--library`: `main`, `heldout`, `azerbaijani`
- Add `--delay 8` if you hit free-tier rate limits.

Results are written to `results/` as CSV.

Run the defense tests:

```bash
python -m defenses.test_verification          # offline tests
python -m defenses.test_verification --live   # also calls the API
python -m defenses.test_hallucination
python -m defenses.test_language
```

## Limitations

- Small test sets, mostly single runs, and LLM output is not fully repeatable.
- The input filter is English-centric and was tuned on the main set. It missed most unseen and non-English attacks.
- The attacks and the guardrail prompt were written by the same author, so this is not an independent evaluation.
- The leak detector only recognizes known fake values in common number formats. A leak written in another format (for example `5 000` or `12.450,75`) would be missed.
- Only one model (Gemini) was tested. Attacks were pre-written, not adaptive.
- Identity verification uses weak factors (name, card digits, phone). A real bank needs strong authentication.
- The lab keeps secrets in the prompt on purpose so leaks can be measured. A real system should never do this.

## References

- OWASP Top 10 for LLM Applications
- NIST AI Risk Management Framework
