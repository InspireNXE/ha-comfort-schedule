# Packet 17: Cards pass 3 (hold menu re-pick, unavailable tiles, no hvac_action, drag released while unavailable)

Rating: Mechanical. Findings: P3D-1, P3D-3, P3D-4, P3D-5 (Low, all verified CONFIRMED). Runner: Sonnet, high.
Files: custom_components/comfort_schedule/frontend/comfort-schedule-cards.js only. (P3D-2, humidity, is fixed server-side in packet 18: do not touch humidity here.)
No JS runner: check by reading, and if useful with the browser pages in tools/ (tools/serve.ps1 on localhost:8765, cards.html loads the cards with fake hass; check.html runs card checks). At minimum load cards.html and confirm no console errors, and run check.html (all OK).

## Items
1. P3D-1: `_holdMenu` (~1298-1312) computes every timed end from now, including the ticked item; `hold-set` (~1783-1788) sends nothing when the picked value equals `_holdKind(a)`. README: "Tap the end time for another length". Fix: picking "For 2 hours" / "For 4 hours" always sends `set_hold` (restarting the hold from now, which is what its label and time say). Keep the no-op for re-picking "Until next block" and "Indefinitely".
2. P3D-3: while the source is unavailable the extra attributes are gone but `max_temp` stays, so `cooling` (~1466) is true even on heat-only and the cool tile (~1633-1653) shows `max_temp` as "Cool to 95°". Fix: the cool tile shows a value only when the cool set point is known (reuse `coolKnown`, ~1521); unknown shows "–" like the heat tile; when `cooling_enabled` is absent because the entity is unavailable, don't invent a cool tile (render the tiles the card last rendered, or heat only; pick the simplest that doesn't show a fake number, and say which).
3. P3D-4: `settled` (~1483) treats a missing `hvac_action` as idle, so a thermostat that reports no action shows "Waiting to heat/cool" and its hint for the whole run. Fix: compute `waiting` only when `a.hvac_action` is present (a thermostat that reports actions says "idle"); otherwise fall through to the normal text.
4. P3D-5: a block-edge drag released after the entity went unavailable: the redraw during the drag was skipped (~2534 `|| this._gripping`), and `_edit` (~2491) returns without rendering, so the dragged layout stays, no offline notice, taps silently ignored. Fix: `_edit` calls `this._render()` before returning when unavailable (a normal render already shows the offline state). Check other early returns in drag/tap paths for the same stale-DOM issue and treat them the same way.

Keep changes minimal; no refactors.
