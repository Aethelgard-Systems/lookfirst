# 60-second screen recording – command sequence and expected output

**Story:** an AI agent wants to move money. agent-gate (lookfirst) sits between the agent and the bank: the read passes, the
transfer stops for a human, is executed only after approval, read back, and every step lands in a signed log – edit one line
and `verify-log` catches it.

**Setup (off camera):** `pip install -e .` in `products/lookfirst/`; terminal ≈ 100×32, large font. Everything runs
offline against the fake bank in `lookfirst/demo_files/bank_server.py` (synthetic data). `--keep` leaves the working files behind so the real
CLI can be shown on the tampered log; `--yes` answers the approval question itself – for a live take leave it out and type `y`.

## Take 1 – approve (≈ 45 s)

```sh
lookfirst demo --yes --keep /tmp/tw-demo
```
Selected output (IDs and paths vary). Follow the `decision` event for the transfer (`ueberweisung`).
The total entry count and line number depend on the events logged in that run. The placeholders below stand for those values.
```text
▶ Tools behind the gate: kontostand, umsaetze, ueberweisung

▶ 1) Read-only call `kontostand` → passes through without questions
    Saldo: 1250.00 EUR | gate: allowed

▶ 2) Writing call `ueberweisung` → preview, your decision, execution, read-back

┌─ lookfirst asks ─────────────────────────────
│ lookfirst: Transfer 120.5 EUR to Demo GmbH
│ Tool: ueberweisung
│ Arguments: {"an": "Demo GmbH", "betrag": 120.5, "zweck": "Rechnung 42"}
└───────────────────────────────────────────────
Approve? [y/N] y   (scripted)
    Überwiesen: 120.50 EUR an Demo GmbH | gate: {"status": "executed", "id": "tw-…", "approved_by": "elicitation:mcp", "readback": "ok", "readback_detail": "read-back matches", "blocked": false}

▶ 3) Balance after: Saldo: 1129.50 EUR

    …
▶ 4) verify-log: OK – <count> signed, chained entries in lookfirst-audit.jsonl
    …
    #<line> decision  ueberweisung  approve  elicitation:mcp
    …
    #… readback  ueberweisung                        ok     read-back matches
    …

▶ 5) Someone rewrites entry #<line> – the decision – so it looks as if a human never approved …
    verify-log: TAMPERED – line <line>: hash mismatch (entry modified)

▶ Done. Working files are in /tmp/tw-demo – try: lookfirst verify-log --config /tmp/tw-demo/lookfirst.yaml
```

Then, on camera, the real verifier on the tampered file:
```sh
lookfirst verify-log --config /tmp/tw-demo/lookfirst.yaml
```
```text
TAMPERED: <count> entries, 1 problem(s)
  line <line>: hash mismatch (entry modified)
```
(exit code 2). Optional extra 5 s – remove the sidecar and show that the verifier no longer gives a clean verdict:
```sh
rm /tmp/tw-demo/lookfirst-audit.jsonl.head && lookfirst verify-log --config /tmp/tw-demo/lookfirst.yaml
```
```text
TAMPERED: <count> entries, 1 problem(s), 1 warning(s)
  line <line>: hash mismatch (entry modified)
  warning: head sidecar missing: truncation at the end of the log cannot be ruled out
```

## Take 2 – deny (≈ 15 s, alternative ending)

```sh
lookfirst demo --no
```
```text
Approve? [y/N] n   (scripted)
    Not approved (elicitation:mcp): Transfer 120.5 EUR to Demo GmbH | gate: {"status": "denied", "id": "tw-…", "reason": "elicitation:mcp: user rejected"}

▶ 3) Balance after: Saldo: 1250.00 EUR
```
Nothing executed, balance unchanged, and the preview + denial are still in the log (`preview`, `decision deny`).

## What to say (one line per step)

| t | Screen | Say |
|---|---|---|
| 0–5 s | `lookfirst demo …` | "An AI agent wants to use a bank. agent-gate sits in between." |
| 5–12 s | step 1 `gate: allowed` | "Reading is harmless – it passes through. Logged, not stopped." |
| 12–30 s | the boxed question, `y` | "Writing stops. Preview: what, to whom, how much. Only a human unblocks it." |
| 30–37 s | `"readback": "ok"` | "After executing, the gate reads the balance back. 'Done' only with proof." |
| 37–50 s | step 4 (`decision` for `ueberweisung`) → step 5 `TAMPERED` | "Every step is in a hash-chained, signed log. Rewrite who approved – caught." |
| 50–58 s | `lookfirst verify-log …` → `TAMPERED` | "Anyone with the public key can verify. No trust in the operator needed." |
| 58–60 s | README headline | "Preview, confirm, execute, read back, prove. Any MCP tool, any client." |

[The demo tests](../tests/test_demo.py) exercise both choices and check which decision was edited.
