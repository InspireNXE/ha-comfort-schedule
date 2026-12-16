# Bug findings, pass 1 (2026-12-14)

Finders and verifiers: Fable. 31 findings after merging 3 duplicates; 0 rejected. Severity is the verifier's. Packet in brackets.

| ID | Sev | Verdict | Claim | Packet |
|---|---|---|---|---|
| P1E-1 | High | CONFIRMED | First schedule seeds a Cool-mode single target as heat | 02 |
| P1A-1 | High | CONFIRMED | Wall change back to our last written value ignored forever | 03 |
| P1A-2 | Medium | CONFIRMED | Window resume while thermostat unavailable leaves it Off | 06 |
| P1A-3 | Medium | CONFIRMED | Block starting during window pause lost when snapshot was Off | 06 |
| P1A-4 | Medium | CONFIRMED | Window snapshot stores "unavailable" as the mode to restore | 06 |
| P1A-7 | Medium | CONFIRMED | Wall set point changes within 120 s of a mode change discarded | 03 |
| P1A-8 | Medium | CONFIRMED | Wall Off leaves heat-only follower heating at a frozen set point | 04 |
| P1A-10 | Medium | CONFIRMED | Restores while paused never reach followers | 04 |
| P1B-1 | Medium | CONFIRMED | Block starting during downtime/unavailability never gets its mode/fan | 05 |
| P1C-1 | Medium | CONFIRMED | All actions silently dropped while the thermostat is unavailable | 09 |
| P1D-1 | Medium | CONFIRMED | Raising the set point after a long holding run raises a false health warning | 08 |
| P1D-2 | Medium | CONFIRMED | Applying an earlier-start suggestion moves other same-label blocks | 07 |
| P1D-3 | Medium | CONFIRMED | Changes during early start recorded against the wrong block | 07 |
| P1F-1 | Medium | CONFIRMED | Vacation form uses browser zone while card shows server zone | 01 |
| P1A-5 | Low | CONFIRMED | Reopen during window resume snapshots Off | 06 |
| P1A-9 | Low | CONFIRMED | Window resume overrides a user-chosen mode with the block's | 06 |
| P1A-12 | Low | CONFIRMED | Rounding follower stops being corrected after the repeat limit | 04 |
| P1B-2 | Low | CONFIRMED | Vacation ended during downtime with schedule paused never restored | 05 |
| P1B-4 | Low | CONFIRMED | Earlier-start suggestion fails on heat-only entry with stored cooling mode | 07 |
| P1C-2 | Low | CONFIRMED | Lone temperature while shown Off taken as heat | 09 |
| P1C-3 | Low | CONFIRMED | next_change disagrees with active_period across DST | 10 |
| P1C-4 | Low | CONFIRMED | Diagnostics still reveal when the house is empty | 11 |
| P1D-4 | Low | CONFIRMED | Early-start detection has no direction | 07 |
| P1D-5 | Low | CONFIRMED | Stale early-start suggestions stay open; Apply silently no-ops | 07 |
| P1D-6 | Low | CONFIRMED | Dismissed early-start suggestion returns when the median drifts | 07 |
| P1D-7 | Low | CONFIRMED | Only the first step of a manual adjustment is logged | 07 |
| P1D-8 | Low | CONFIRMED | Removed thermostat state keeps runtime and health running | 08 |
| P1E-2/3 | Low | PLAUSIBLE | Reload/removal races un-awaited runtime/learning saves | 02 |
| P1F-2 | Low | CONFIRMED | Card says "Switching" when the controller won't switch yet | 01 |
| P1F-3 | Low | CONFIRMED | Pending set point sent to a new thermostat after entity swap | 01 |

Full claims and verifier reasons: packets/*.md (Why sections).
