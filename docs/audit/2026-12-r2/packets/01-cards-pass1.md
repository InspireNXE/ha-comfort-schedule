# Packet 01: cards, pass 1 (R1D-1, 2, 3, 4, 6)

File: custom_components/comfort_schedule/frontend/comfort-schedule-cards.js only. (Another worker may be editing
Python files; leave those alone.)

1. **R1D-1 (Medium)** `idleHint` (~2691): `inh.from.label` goes into the HTML unescaped, at both `.hint` sites.
   Escape it with `esc()`, once.
2. **R1D-2 (Low)** `_dragTo` (~1199) sets `this._msg = g.note` with no expiry, so after a drag the guard note stays
   forever and hides the "pausing in" countdown and the waiting hint. When the drag ends, give a note that is
   showing the normal 4 s expiry (`_toast` owns that). An older toast's timer must not wipe a note mid-drag.
3. **R1D-3 (Low)** A set point change still waiting (`_pending` + `_sendTimer`, 1.2 s after a tap, 0.3 s after a
   drag) is sent after an action that replaces the plan, and undoes it. For Resume (hold and paused strips, and the
   schedule button when it resumes), power, vacation save and vacation cancel: drop the pending change and its timer
   before the call. For Pause (the schedule button, and "pause" in the hold menu) and for choosing a hold length: the
   user wants the new set points kept, so send the waiting change first, wait for that call to finish, then make the
   call. Nothing pending: behave exactly as now. Use one or two small helpers, not a copy in each case. `_send` has
   an "ended where it started" path and an "in flight" path (`finally` compares `_pending === sent`); keep both right.
   Also check `_drag` can't re-arm the timer after a drop.
4. **R1D-4 (Low, introduced in 1.6.0)** the 1 s `_pausingTick` (~1825) writes "" over the "Heat starts once..." hint
   when a wait ends without a pause. It must only clear the line if the line still shows a countdown it is
   responsible for; a line `_render` has since drawn stays. A stuck "pausing in 0:00" under an open form (renders are
   held back then) must still clear.
5. **R1D-6 (Low)** `_status` (~1856, ~1894): "Resume" on a hold always shows the schedule's block, though resuming
   goes to what is underneath: an active vacation first (even with the schedule paused), then Away, then an early
   start, then the block (controller.py `desired()`). With the schedule paused under a hold or vacation, find out in
   controller.py what `resume_schedule` and `cancel_vacation` really do and label for that. Use only attributes
   climate.py already publishes; where the destination's set points aren't published, show a plain name
   ("Vacation", "Away", "Schedule") rather than wrong numbers. "Vacation" here means one that has started.

Check in the browser: preview_start {name: "test-pages"}, http://localhost:8765/check.html (parses the card script)
and /cards.html (mock dashboard, no console errors). Show each bug before and after where the mock allows it. If a mock
state is missing for item 5, add one to tools/cards.html. Stop the server you started when done.
