# Packet 03: Wall changes are not swallowed by stale echo or mode-change suppression

Rating: Mechanical. Findings: P1A-1 (High), P1A-7 (Medium). Runner: Sonnet, medium.
Files: controller.py (`_external_change`, `_source_changed`, `_async_send` area), tools/emu_test.py. Line numbers are from commit 6eed68f plus earlier packets (re-find by function name). Verifier repro harness for many controller findings: C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\v1a\repro.py (run `python repro.py W:/ha-comfort-schedule`); read it for ready-made scenarios, but put regression checks in tools/emu_test.py.

## Why
1. P1A-1: `_expected` (the values we last sent) is set only in `_async_send` (~2336) and never cleared. In `_external_change` (~2468-2469) `if key in self._expected and _same(after, self._expected[key]): continue` has no `in_grace` condition, unlike the two neighbouring exemptions. Sequence: we write heat 68; user sets 72 at the wall (hold 72, no write needed); user sets 68 back -> ignored, hold stays 72, resync writes 72 back. README: "Holds start from any manual change, including at the wall."
2. P1A-7: `_mode_seen` is set on every mode change (~2434) and `_external_change` (~2449-2452) returns None for ANY set point report for the whole WRITE_GRACE (120 s). User switches Heat->Cool at the wall and sets 77 within 2 minutes -> no hold, resync writes 74 back.

## Changes
1. Gate the expected-echo exemption on `in_grace` like its neighbours (a late echo of our own value outside grace is already harmless: `_source_changed` skips changes equal to the current `setpoints()`; confirm this before relying on it).
2. Narrow the mode-change suppression: it exists so the thermostat's report of its *stored* set point for the new mode isn't taken as a manual change. Suppress only reports that arrive before our post-mode-change write has been sent/echoed, or only the first set point report after the mode change, or only values equal to what the device had stored for that mode; pick the narrowest option the existing code and tests support, and explain the choice. Existing emu scenarios about mode changes must still pass.
3. emu_test.py: add scenarios for both sequences above (show FAIL before, pass after).

## Do not touch
Followers, window, presence code.
