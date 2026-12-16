# Packet 21: One "applied through" bookkeeping for block mode/fan; presence-wait exit; vacation postponed

Rating: Judgment (design given). Findings: P3C-1, P3C-2, P3C-5, P3C-6, P3C-9 (Medium), P3C-3, P3C-4, P3C-7 (Low), all verified CONFIRMED. P3C-10 is NOT in scope (won't fix: README presents a hold's end as fixed; logged). Runner: Sonnet, high.
Files: controller.py, tools/emu_test.py, README.md (line ~208 wording). Verifier sequences (port each into emu checks, FAIL before / pass after): C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p3\vc\vc.py; finder repros ...\scratchpad\p3c\r1-r4.py.

## Problem (shared root cause)
"What has been applied" is a weekly slot (_applied_key = (day, index, start)) compared by settings equality (_applied_block_running has no adjacency check: P3C-6); "what to apply" is only the running block (a mode set by an earlier block skipped during downtime/unavailable/Away is lost: P3C-1); _on_timer uses a second, separately kept _period_key that goes stale across same-settings midnight continuations (P3C-5); a schedule edit to the running block's mode/fan while entry is deferred is never applied (P3C-4); the v1.5.1 upgrade start marks the block applied even while deferred (P3C-3).

## Design (implement this; deviate only with a stated reason)
1. Replace _applied_key and _period_key with two persisted fields:
   - `_applied_through: datetime` (UTC): every block start at or before this instant has had its mode and fan dealt with.
   - `_reapply: bool`: the running block's mode/fan must be applied although no boundary passed (set by a schedule edit that can't apply now; by the legacy upgrade while deferred).
2. `_pending()`: walk `schedule.next_change(self.week, t)` from `max(_applied_through, now - 7 days)` until past now. next_change already skips same-settings continuations, so a midnight continuation stays "the same block" and a non-adjacent identical block counts as a start. Return the last named mode and last named fan over the boundaries crossed (each independently), plus the running block's if `_reapply`; None if no boundary and no flag. Mind DST (next_change is DST-safe since packet 10) and a week with no changes (next_change None -> no boundaries).
3. `_sync_block()` replaces `_enter_unless_applied`, `_catch_up_block` and the direct `_enter_period` in `_on_timer`:
   - nothing pending, or schedule not in charge (paused, hold, active vacation, _away_now()): `_apply()` only, pending state kept;
   - window pause: fold the pending mode/fan into `_window_restore` and mark through now (as today);
   - thermostat unavailable: leave pending;
   - otherwise set `_applied_through = now`, clear `_reapply`, set the mode and fan (reuse the existing mode/fan application code from _async_enter_period).
   Early start: "block started" for clearing `_early` becomes "the walk found a boundary".
4. Callers of `_sync_block()`: `_on_timer` (always), Away end, the presence-wait lapse and the Away switch off (items 6/7), vacation cancel and postpone (item 8), thermostat back, window resume, async_start, async_set_schedule.
5. `async_resume` stays an unconditional enter of the running block, and marks through now.
6. `async_set_schedule`: compute "was pending" against the OLD week; if it was not, set `_applied_through = now` after the swap (a moved boundary must not appear as a phantom start). If the running block's (mode, fan) changed, set `_reapply`. Then `_sync_block()`.
7. Migration (stored data): old `applied_block` matching the running block (old rule) -> through = now; old `applied_block` not matching -> through = the latest occurrence of that weekday+start before now; no key at all (v1.5.1 or older) -> through = now, with `_reapply = True` only if the start is deferred (hold, active vacation, _away_now(), window pause). The existing emu check "stored data without the applied block (older version): no catch-up" must keep passing.
8. P3C-2 + P3C-7 (presence wait): arm a one-shot timer at `_presence_pending_since + PRESENCE_WAIT` that ends the pending state and runs the "not Away after all" branch (sync_block, write, save, notify); compute `held_away` from `_was_away and _presence_pending`, not freshness. `_away_now()`'s carried-Away term requires `away_enabled` (and configured Away set points); in `_update_presence` handle "switch off while held Away" before the pending early return. Switching Away mode back on inside the wait still resumes carried Away (README: Away carries over restarts). Cancel the timer on unload.
9. P3C-9: in `async_set_vacation`, when an active vacation is replaced by one that starts later, first run the same end-of-vacation path as cancel (restore `before` if paused, else `_sync_block()`), then store the new one.
10. README ~208: block mode/fan wording -> "the latest mode and fan the schedule set meanwhile are applied once both are back".

Delete code made dead by this; keep everything else as is. Keep all existing emu checks passing; if one encodes the old slot semantics on purpose, adjust only its setup and say which. Report every changed existing check.
