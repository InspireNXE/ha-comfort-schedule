# Packet 10: cards, UI pass and R2B-1

Files: frontend/comfort-schedule-cards.js, tools/cards.html. (Another worker is editing controller.py: leave Python alone.)
Small improvements only: same layout, same controls, same words unless stated. Must work with any Home Assistant theme
(use the file's existing --cs-* variables and color-mix, no fixed colours), light and dark, 320 to 500 px cards and the
wide schedule card, long labels, °C and °F, heating only. No jumps while the card redraws.

Behaviour
1. **R2B-1 (Low)** `_send`: tap + (sent, still in flight), then − before it returns: `_send` compares with attributes that
   haven't updated yet, takes it as "ended where it started" and drops it. While a send is in flight compare with what
   was sent, and use the shortcut only when nothing is in flight. The two calls must reach Home Assistant in order.
2. **R1D-5** range bar and dial: a drag can't leave the 60-80 °F / 16-28 °C scale. When a set point sits at the end of the
   scale and the thermostat allows more (min_temp / max_temp), show one more tick there, so the next drag can go on. Not
   during a drag. Never past the thermostat's limits. Default view (set points inside the scale) is unchanged.

Phone width (card 344 px wide, viewport 360)
3. Schedule editor: the heat/cool number touches the − and + buttons. Give it room (smaller number or buttons when narrow).
4. Schedule editor heading "Thu · 4:00 PM ..." and save bar "No change..." are cut off: let them wrap or fit.
5. Plan menu: "Pause the sche..." is cut off by its hint. The name must show in full; the hint may wrap or go below.
6. Thermostat status strip: the next block's name is cut to "Sleep (...". Give the names more room: e.g. leave out the
   weekday when the change is less than 12 hours away ("until 12:47 AM"), and let a long name take two lines. Check what
   else uses the same time formatter; change only this strip.
7. Runtime strip: "3h 20m" and the cooling icon collide. Keep a gap; let the comparison text wrap first.
8. Header subtitle wraps with a lone "1h": balance the lines.

Contrast (WCAG AA, 4.5:1 for text; measured on the mock themes)
9. Light: secondary text on the grey inset panels is 3.8:1 (mode and fan labels, captions, weekday and hour labels,
   comparisons, segmented tabs), "HOLD" caption 2.8:1, "45 min limit" 4.2:1.
10. Dark: white on the accent (today pill, now label, Apply / Save buttons) is 2.6:1; block names in the schedule 3.8 to
   4.3:1; "Normal" 4.4:1. The light theme already darkens its accent for this: do the same in dark.

Tap targets
11. The "until ..." button (22 px high), the 3h/12h/24h and Day/Week/Month tabs (20), humidity stat (18), small buttons (28)
   and the drag handles (24-26): enlarge the area that takes the tap to 40 px or more high (handles 40x40) without
   changing the look or overlapping a neighbour's area. A tap on the bar near two handles must still pick the nearer.

Check on /cards.html (preview_start {name: "test-pages"}, port 8765; the cards are inside #t #td #tc #h #hm #r #r2 #r3 #s) at
360 and 1280 px, both themes, every state button, the menus, the vacation form and the schedule editor; for R2B-1
use a delayed callService. Measure contrast and hit areas by script, before and after. /check.html must stay all OK and
the console clean. Stop the server when done. Report each item with its before and after numbers, and anything you
decided not to do.
