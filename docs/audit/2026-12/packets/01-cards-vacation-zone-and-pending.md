# Packet 01: Cards: vacation form in the displayed time zone, honest changeover wording, no pending send after an entity swap

Rating: Mechanical. Findings: B-P1F-1, B-P1F-2, B-P1F-3. Depends on: nothing.
Runner: Sonnet, medium effort.

## Rules
- Only file: custom_components/comfort_schedule/frontend/comfort-schedule-cards.js (and README.md only if a sentence there describes the changed wording).
- No JS runner on this machine. Keep each change minimal and local; explain in the report how you checked it (re-read, and a `python -c` brace/paren sanity check is not enough on its own: describe the before/after values by hand for one example).
- Line numbers are from commit 6eed68f.

## Why and changes
1. P1F-1 (Medium). `localInput` (72-75) fills the vacation form's datetime-local inputs in the browser's zone, and `_vacSave` (1322) parses them with `new Date(...)`, also browser zone. Everywhere else the card displays times through `zone(hass)` (line 26), which is the server zone when the user profile's time zone is "server". Result: browser in LA, server in New York, profile = server: the user types 17:00 meaning the card's (ET) time and the vacation is saved as 17:00 PT.
   Fix: when `zone(hass)` gives a `timeZone`, format the form values in that zone and parse typed values back as wall time in that zone (Intl.DateTimeFormat parts to format; to parse, compute the zone's offset for that wall time, e.g. guess UTC, read the zone's wall time via Intl, correct by the difference, and repeat once for DST). Keep the existing browser-zone behaviour when `zone(hass)` is empty. Use the same converter wherever the form is built (`_vacForm` ~1293-1307) and parsed/compared (`_vacSave` ~1322-1341, including the `val("start") === this._pop?.start` comparison at ~1338).
2. P1F-2 (Low). In the thermostat card around 1437-1448 the card says "Switching to heat" / "Switching the thermostat to Heat…" (and the cool equivalents) whenever, under Heat/Cool emulation, the device is on the other side and the room is past the set point by any amount. The controller only switches on drift after a changeover margin and a minimum time (controller.py:2064-2067), and the card can't see either. Change the drift wording to the neutral form the card already uses elsewhere for waiting (read the nearby code; e.g. "Waiting to heat" / "Waiting to cool" with a hint that the thermostat switches once the room passes the changeover margin). Keep "Switching…" only where the card knows a switch is immediate, if any such branch exists; don't invent new attributes.
3. P1F-3 (Low). `setConfig` (520-533) calls an optional `_configEntityChanged` hook; `ComfortThermostatCard` (class at ~1038) doesn't define one, so `_pending` / `_sendTimer` (set in `_bump` ~2063-2067) and a drag in progress (`_drag`, timer ~1126-1127) survive an entity swap and `_send` (~2070-2095) writes thermostat A's set points to thermostat B. Add `_configEntityChanged()` to the thermostat card that clears `_sendTimer` (clearTimeout) and any drag timer, and nulls `_pending`, `_drag`, `_holdNow`, `_refocus` (check each exists before deciding). Also store the entity in `_pending` when it is created and have `_send` drop the send if it differs from `this._config.entity`.

## Verify
- Report a worked example for item 1: server zone America/New_York, browser America/Los_Angeles, vacation end 2026-12-20T20:00Z: what the form shows before and after, and what a typed "2026-12-20T17:00" saves as.
- `python tools/run_emu.py` still ends with 0 failed (it doesn't load the JS, but confirms nothing else moved).

## Do not touch
Other cards, service payloads, styling.
