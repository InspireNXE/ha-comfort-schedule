# Packet 25: Followers when the main returns, owed-mode undo, limits while unavailable, small fixes (pass 5)

Rating: Judgment (design validated in memory by the verifier). Findings: P5A-1, P5A-2, P5A-4 (Medium), P5A-3, P5A-5, P5A-6, P5A-7, P5B-1, P5B-2 (Low); all CONFIRMED. Runner: Sonnet, high.
Files: controller.py, frontend/comfort-schedule-cards.js (item 6 only), tools/emu_test.py, README if wording changes.
The verifier wrote and validated exact patches: C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p5\v\patches.py (apply the same changes in the repo, adapting line positions), repros C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p5\v\a.py, C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p5\v\b.py, loader C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p5\v\harness.py. Port the repros into emu checks (FAIL before, pass after).

## Items
1. One rule for followers when the main returns (P5A-1, -2, -4, -6): followers go to the mode the main is actually in after everything owed is applied, never a remembered one; Off always re-asserts followers Off; a non-Off mode is followed (like a wall change) only if it differs from the mode last seen; the same mode leaves followers alone.
   a. Persist _last_seen_mode ("last_seen_mode" in _data_to_save; load if a string not in UNAVAILABLE; drop it on CONF_SOURCE_CHANGED; save when it changes).
   b. Return from unavailable: capture seen = _last_seen_mode before it's updated; _sync_block returns the task it creates; replace the "followers off" task with _async_followers_rejoin(seen, owed) as in patches.py (await the catch-up first; _main_off() -> followers off; elif seen and (proxy_mode() != seen or emulating) -> _async_followers_follow_wall + _request_write).
   c. Window resume: add "source_mode" to _window_snapshot; run the follower_modes restore loop only when the main's device mode after the restore equals it (missing key -> today's behaviour).
2. P5A-3: _owe_running keeps a separate _reapply_base (see patches.py); _mark_applied clears both; store "reapply_base"; missing on load -> None.
3. P5A-5: in _async_set_followers_off's "already at target" branch, pop _follower_off_sent[entity_id].
4. P5A-7: in _source_changed's window_suppressed early return, clear _mode_target/_mode_write when new.state != old.state and _mode_target == new.state.
5. P5B-2: when not _limits_known(), set_vacation / set_hold / set_schedule skip the limit clamp/range rejection (deadband only) and set _limits_pending = True so _apply_limits clamps once real limits are seen.
6. P5B-1 (cards JS): the " so far" suffix only in the running branch of the health strip; the ended-run branch shows the bare change.

Keep all emu checks passing (522 now).
