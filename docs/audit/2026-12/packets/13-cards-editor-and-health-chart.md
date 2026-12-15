# Packet 13: Schedule editor stays safe while the thermostat is unavailable; health chart range, empty and error states, DST band

Rating: Mechanical. Findings: P2D-1..P2D-5 (Low). Runner: Sonnet, medium. Parallel-safe: edit ONLY custom_components/comfort_schedule/frontend/comfort-schedule-cards.js.
Line numbers are from the current staged file (re-find by name).

## Changes
1. P2D-1: The climate entity is unavailable while the real thermostat is, and HA then drops its extra attributes (schedule, cooling_enabled, deadband, label_colors). `_week()` (~2469) returns the open draft, so the editor stays live with fallbacks: on a heat-only entry Heat +/- (`adjust` ~2764-2775) calls `guard(heat, undefined, ...)` and stores `cool: NaN` (sent as null; every later Save fails until Cancel); deadband falls back to 3 (`_limits` ~2479); `lcolor` (~2794-2802) seeds `_draftColors` from `{}` and Save drops all other custom colors. Fix: while the stateObj is unavailable/unknown and a draft is open, keep the draft but render the editor read-only with a short notice (match the existing `_offline` wording/style at ~2530), and disable Save. Second layer: `adjust` takes the heat-only path whenever `p.cool` is undefined, never stores a non-finite value, and `_draftColors` is only seeded from real `label_colors`.
2. P2D-2: health card range switch (~3505) builds the extra choice from `_hoursNow()` (the viewer's pick); build it from the configured hours (clamped the same way `_hoursNow` clamps) plus 3/12/24, and mark the current pick separately.
3. P2D-3 + P2D-4 (share the ~3334 condition): store the window (hours) a loaded `_hist` covers. Distinguish "not loaded" (`!h`: error text or "Loading history…"), "loaded but empty" (`h.pts.length === 0`: a "No history recorded for this thermostat" message that mentions the recorder), and "error while switching range" (when `_histErr` is set and `_hist` covers a different window than `_hoursNow()`: show the error over the dimmed old chart, or the message), and allow the short 30 s retry (~3084) whenever `_histErr` is set.
4. P2D-5: schedule band segment end (~3256) converts a wall-minute difference to elapsed ms; across spring-forward it overshoots an hour. Re-check `homeClock` at `next` and correct by the difference (or cap each step at 60 min so the loop re-reads the clock; same-label segments already merge).

## Verify
No JS runner here; reviewer will load tools/cards.html and tools/check.html in a browser. Keep changes minimal; describe each by hand in the report. `python tools/run_emu.py` must still pass.
