# Packet 11: Diagnostics don't reveal whether anyone is home

Rating: Mechanical (owner-level choice made by the reviewer: redact consistently, keep the debugging data that doesn't reveal presence). Finding: P1C-4 (Low). Depends on nothing (parallel-safe). Runner: Sonnet, low.
Files: diagnostics.py, README.md (Troubleshooting sentence only). Do NOT edit tests/test_init.py or tools/emu_test.py (other workers are on them); if you add a test, put it in a NEW file tests/test_diagnostics.py. Line numbers are from commit 6eed68f plus earlier packets (re-find by function name). Verifier repro harness for many controller findings: C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\v1a\repro.py (run `python repro.py W:/ha-comfort-schedule`); read it for ready-made scenarios, but put regression checks in tools/emu_test.py.

## Why
README Troubleshooting says "Who is home, and whether anyone is, is left out." diagnostics.py redacts `status`/`desired` only when the status is "away" (~22-25), so the redaction marker itself appears exactly when the house is empty; `options` keeps away_heat/away_cool (TO_REDACT ~14 has only presence, notify, windows); `source.attributes` and `recent_writes` (timestamped set point writes) show the away set points being applied.

## Changes
1. When presence entities are configured, always redact `status` and `desired` (not only when away), and add away_heat/away_cool (CONF_AWAY_HEAT/CONF_AWAY_COOL) to the redacted options.
2. Keep `recent_writes` and `source.attributes` (they are the main debugging data), and change the README sentence to say exactly what is left out: the presence trackers and whether the house is in Away, with a short note that the thermostat's recent set points are included and can show a setback. Keep README voice: plain, short.
3. Optional new tests/test_diagnostics.py only if an existing diagnostics test pattern exists to copy (check tests/); else skip and say so.
