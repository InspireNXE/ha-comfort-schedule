# Packet 04: Followers follow the main thermostat into Off, out of restores, and back after direct changes

Rating: Mechanical. Findings: P1A-8, P1A-10 (Medium), P1A-12 (Low). Depends on 03. Runner: Sonnet, medium.
Files: controller.py (follower helpers, `_async_write_once`, `_async_write_followers`, wall mode branch of `_source_changed`), tools/emu_test.py. Line numbers are from commit 6eed68f plus earlier packets (re-find by function name). Verifier repro harness for many controller findings: C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\v1a\repro.py (run `python repro.py W:/ha-comfort-schedule`); read it for ready-made scenarios, but put regression checks in tools/emu_test.py.

## Why
1. P1A-8: main turned Off at the wall: `_source_changed` (~2431-2433) only calls `_async_set_follower_modes(new.state)`, which skips followers without native Off (~1982-1983). `_async_write_followers` (~2245-2250) then skips such a follower assuming it is parked at the Off fallback. Result: follower keeps heating at a frozen set point. The card path (`async_set_mode(OFF)`) correctly calls `_async_set_followers_off` (~1832).
2. P1A-10: with the schedule paused (`desired()` None), one-off restores (`_async_write_once`, ~2321-2330: vacation end, window end, leaving virtual Off) write only the main; followers stay at the vacation / frost-fallback values forever. Also: paused, main with native Off, card Off then Heat never calls `_async_write_once` and a heat-only follower stays at the fallback.
3. P1A-12: `_async_write_followers` repeat limit (~2260-2268): `repeats` grows while the wanted data equals the last sent data and resets only on an exact match (`_same`, 0.05). A follower that rounds (step 1, target 68.5, reports 69) uses up the limit, and a later direct change on it (to 80) is never put back until the plan value changes. README: "Changes made on them directly are put back within 10 minutes."

## Changes
1. Wall Off: when the external mode change puts the main in Off, run the same follower-off path as `async_set_mode(OFF)` (with the Off fallback); when it leaves Off, the same path the card uses to bring followers back.
2. Restores while paused: make the restore that writes the main also write followers (with their offsets, respecting each follower's modes and the existing skip rules). Cover vacation end, window end and leaving Off while paused. Reuse the existing follower-write helper rather than a new copy.
3. Repeat limit: treat a follower within one of its own steps of the wanted value (the `_rounded` idea used for the main) as in place, and reset the repeat count when the follower's reported value changes (store it with the count).
4. emu_test.py scenarios for each sequence (FAIL before, pass after).

## Do not touch
Window snapshot/resume logic (packet 06), mode-change suppression (packet 03).
