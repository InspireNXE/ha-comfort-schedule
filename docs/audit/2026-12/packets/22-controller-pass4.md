# Packet 22: pass-4 controller fixes (follower memory, owed mode/fan, followers while main unavailable or lacking a mode, window fan, mode echo, duration-only hold in virtual Off, learning leg)

Rating: Judgment. Findings: P4A-1, P4A-3, P4A-4, P4A-5, P4D-3 (Medium), P4A-2, P4A-6, P4A-7, P4B-3 (Low); all verified CONFIRMED. Runner: Sonnet, high.
Files: controller.py, health.py, tools/emu_test.py, README.md if wording changes. Verifier repros (port into emu checks, FAIL before / pass after): C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p4\v\a.py (P4A-1,4,5,6,7), C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p4\v\b.py (P4A-2,3, P4B-3, P4D-3), loader C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p4\v\harness.py.

## Items
1. P4A-1: _follower_off_sent: record only after the call succeeds; count repeats against what the follower reports after the send (as _follower_sent does), not the pre-send value; pop the entry whenever the follower is written with main_off false (before the `if not data: continue`) and at window resume. Sequences: hand change back during a pause; failed first write; main Off -> follower set by hand -> Heat -> Off again.
2. P4A-2 + P4A-3 (one change): replace the `_reapply` bool with the owed (mode, fan) pair fixed when it's asked for. New helper used by _enter_running and the schedule-edit branch: pending = _pending(); period = active()[2]; _reapply = (period.mode or pending mode, period.fan or pending fan); then _applied_through = now. _pending starts from _reapply or (None, None), later block starts override (nxt.mode or mode), no active() lookup, returns None only when nothing started and _reapply is None. Clearing when applied sets None. Store "reapply": [mode, fan]; a legacy True (and _migrate_applied's) resolves to the active block's mode/fan at load. README ~208 wins: Resume adds the running block's own mode/fan on top of the catch-up, never erases owed starts.
3. P4A-4: while the source is unavailable derive main_off from _last_seen_mode (~2724 and _async_write_once ~2776); when it returns in Off, call _async_set_followers_off.
4. P4A-5: _async_set_follower_modes: a follower without heat_cool gets Heat (or Cool if that's all it has) when the main's mode is heat_cool; for the window pause snapshot each follower's own mode and restore that.
5. P4A-6: window resume applies the restored fan whatever the mode (drop the target_mode != OFF condition ~1807).
6. P4A-7: clear _mode_target (and _mode_write) once its echo is consumed in _source_changed.
7. P4D-3: async_set_hold leaves virtual Off only when heat or cool was passed; a duration-only call just re-times the hold.
8. P4B-3 (health.py): before re-basing learning (~219-225), if reach_at is set (and not started_at_target), report that finished leg via run_finished with the same arithmetic and floor as _run_ended.

Keep all existing emu checks passing (502 now); report any changed.
