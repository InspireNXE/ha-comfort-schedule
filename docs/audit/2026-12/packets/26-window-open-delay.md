# Packet 26 (feature, issue #15): Wait after a contact opens before pausing

Rating: Judgment (new behaviour in the window pause state machine). Runner: Sonnet, high.
Branch: feature/window-open-delay (already checked out). Files: const.py, config_flow.py, translations/en.json, controller.py, climate.py only if the `window` attribute needs a field, frontend/comfort-schedule-cards.js, README.md, tools/emu_test.py, tests/test_init.py + tests/test_config_flow.py (CI only).

## Behaviour (the contract; put it in README "How it behaves" > Windows and the Options table)
- New option in the Windows section: `window_open_delay` "Wait after a contact opens", 0-30 minutes in half-minute steps, default 0. 0 = today's behaviour exactly (pause immediately); existing setups don't change.
- With a delay > 0: when a contact opens while no pause is in force (phase None), start a new phase "pending" with `pause_at = now + delay`; heating/cooling carry on normally (pending is NOT window_suppressed). If every contact closes before pause_at -> back to phase None, nothing was touched. At pause_at, if a contact is still open -> enter the existing "open" phase exactly as an immediate open does today (snapshot taken at that moment, Off sent, followers, etc.).
- Opening another contact during pending does not restart the wait (the first open starts it).
- A contact that opens while the pause is already in force ("open") or during the close delay ("delay") pauses / re-pauses immediately as today: the system is already off, so there is nothing to wait for.
- Unavailable contacts: whatever the "When a contact is unavailable" option says counts as open or closed is treated the same as a real state, so "keep off" (WINDOW_OPEN) also gets the open delay.
- Restart: phase "pending" and pause_at are saved and restored (like the close delay). At start: still open and pause_at passed -> pause now; still open and not passed -> re-arm the timer; all closed -> clear pending.
- Option changes: lowering the delay while pending re-evaluates (pause now if already past); setting it to 0 while pending pauses now if a contact is open. Removing all window entities clears pending.
- The `resume_window_pause` service and the card's skip button keep acting only on the close delay; they don't affect pending.
- The climate entity's `window` attribute exposes the phase ("pending") and `pause_at` (ISO), next to the existing resume time, so dashboards and the card can show it.
- Card: while pending, show a small notice in the thermostat card, e.g. "Door open · pausing in 2:40" (reuse how the card shows the close-delay countdown; use "Contact open" if there is no good generic word). No skip/pause-now button needed.
- Logging: info line when pending starts and when it's cancelled because everything closed.

## Implementation notes
- The state machine is `_update_windows` / `_window_timer` / `_schedule_window_timer` / `_async_resume_window` in controller.py (~1640-1900), with persisted `_window_phase`, `_window_resume_at`, `_window_delay_started`. Add `_window_pause_at` alongside; keep one timer handle (`_window_timer_unsub`) serving whichever phase is active, or add a second; don't let one phase cancel the other's timer by accident.
- `window_suppressed` stays ("open", "delay") only. Check every `_window_phase ==` comparison and `window_suppressed` use still means what it should with a third value (async_set_mode's "open"/"delay" branches, early start, follower enforcement, diagnostics).
- Old saved data has no pause_at: loads as before.

## Checks
- Emu checks for every rule above (open+close inside the delay: no writes at all; still open at pause_at: paused with the right snapshot; second contact during pending; reopen during close delay pauses at once; restart in pending (passed / not passed / closed meanwhile); delay set to 0 or lowered while pending; unavailable treated as open; resume service doesn't touch pending; delay 0 identical to today). Show the new ones FAIL before (they will, the option doesn't exist) and pass after.
- pytest (CI only): options flow saves window_open_delay; a setup test with the delay: open -> no Off within the delay, still open after -> Off.
- tools/check.html all OK and tools/cards.html no console errors (localhost:8765 via tools/serve.ps1).
