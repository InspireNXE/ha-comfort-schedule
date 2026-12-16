# Packet 10: next_change agrees with active_period across daylight saving changes

Rating: Mechanical. Finding: P1C-3 (Low). Depends on nothing (parallel-safe). Runner: Sonnet, medium.
Files: schedule.py only, plus a NEW test file tests/test_schedule.py (do NOT edit tests/test_init.py or tools/emu_test.py; other workers are editing those). Line numbers are from commit 6eed68f plus earlier packets (re-find by function name). Verifier repro harness for many controller findings: C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\v1a\repro.py (run `python repro.py W:/ha-comfort-schedule`); read it for ready-made scenarios, but put regression checks in tools/emu_test.py.

## Why
`active_period` (schedule.py ~169-179) decides the block by local wall-clock minutes; `next_change` (~197-216) builds boundary instants separately. Spring forward (America/New_York, block at 02:30 on 2026-03-08): active_period switches at 03:00 EDT, next_change returns 03:30. Fall back (blocks 00:30 A and 01:30 B on 2026-11-01): active_period goes B at 01:30 EDT, back to A at 01:00 EST, B again at 01:30 EST; next_change misses the re-entry of A and skips B's second start as same settings. The block timer, per-block mode/fan and "until next period" hold ends use next_change.
The verifier's simulation (real schedule.py with a stubbed dt_util and a fold-aware Eastern tzinfo) is at C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p1c_sim\sim.py - use it to show the bug before and the fix after.

## Changes
1. Make next_change derive boundaries from the same rule active_period uses: e.g. candidate instants = each block start converted to UTC for today and the next days (clamping a start in a skipped hour to the transition instant) plus the UTC instants where the wall clock jumps (DST transitions), then return the earliest candidate after now where `active_period` at that instant differs in settings from the current one. Keep the "same settings -> not a change" rule and the existing behaviour for normal days (existing tests: tests/test_init.py test_next_change_when_the_clocks_go_back, tools/check.html checks for next change; run tools/emu? not needed). Keep it simple and bounded (look ahead at most 8 days, as today).
2. New tests/test_schedule.py with the spring-forward and fall-back cases (pytest, CI only; mirror the existing test style for time zones: `await hass.config.async_set_time_zone("America/New_York")` as in test_init.py). Also run sim.py before/after and paste output.
3. `python tools/run_emu.py` must still pass.
