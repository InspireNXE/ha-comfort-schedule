# Audit round 2026-12: report

Branch `audit/2026-12` (from main 6eed68f, v1.5.1). Five bug passes. Fable finders and adversarial Fable verifiers; Sonnet workers implemented each packet; the main session reviewed every diff, sent back three (03, 08, 15), made two small edits itself, and staged the approved work. Nothing is committed.

## Totals
| Pass | Findings confirmed | Packets |
|---|---|---|
| 1 | 31 (2 High, 12 Medium, 17 Low) | 01-11 |
| 2 | about 28 (1 High) | 12-16 |
| 3 | 29 (P3A 7, P3B 2, P3C 9, P3D 5, P3E 6) | 17-21 |
| 4 | 15 | 22-24 |
| 5 | 9 | 25 |

The numbers fell from pass to pass, and so did the severity: pass 5 found no High, and most of its findings were edge cases in pass-4 fixes.

Emulator checks: 263 at baseline, 538 now, 0 failing. Browser checks: tools/check.html all OK, tools/cards.html no console errors.

## Most important fixes
- Services used a Home Assistant helper that HA 2026.8 removed, so they would break on the minimum supported HA (P2B-1, High). They now use `helpers.target`, stay registered across reloads, and check control permission.
- Block mode/fan bookkeeping was redesigned (packets 21, 22, 25): an "applied through" time plus the owed (mode, fan). Mode changes missed during downtime, Away, a hold or a vacation are caught up; Resume no longer erases them.
- Thermostat writes (packets 15, 20): no low/high is sent to a one-target Heat/Cool; rejected writes keep retrying with one warning; a request made during a write is not lost; late echoes are not mistaken for wall changes.
- Followers follow the main's actual mode when it comes back from a window pause, from unavailable, or after a restart (packet 25).
- Learning measures recoveries, not hours of holding; it is unit-aware and reloads when the unit system changes.
- Filter hours come from a running counter (the day buckets are pruned after 400 days).
- Diagnostics redact the Away set points and the status while away.
- `next_change` is correct on DST days.
- A renamed thermostat is followed, and a new Reconfigure step re-points an entry at a replacement thermostat while keeping its data.

## Decisions / won't fix
- P2C-2: with no `target_temp_step` published, the step stays at 1.0. A 0.5 °C default would make a whole-degree device's echo look like a wall change.
- P3C-10: a hold "until the next period" keeps its computed end time when the schedule is edited. The README presents a hold's end as fixed.
- Entity ids in the options (followers, windows, presence, outdoor, notify) are not followed on rename.

## Known gaps
- A pending vacation restore waiting for an unavailable thermostat isn't persisted across a second restart.
- A window pause open during Reconfigure restores the old device's mode.
- On the first start, old-format early-start dismissals may reappear once.

## Before merging
- CI must pass. The HA pytest suite can't run on this Windows machine. Pass 5 traced every changed or added test against HA 2026.9.0 and expects them to pass. CI installs an unpinned `pytest-homeassistant-custom-component`, so it runs against the newest HA.
- Try it on a real HA, ideally a thermostat with followers and window sensors. Stored data changes shape (`applied_through`, `reapply`, `reapply_base`, `range_seen`, `last_seen_mode`, runtime `unit`/`filter_seconds`/`cov`, learning `unit`), and v1.5.1 data is migrated on the first start.
- Round log: docs/audit/2026-12/round.md. Packet specs: docs/audit/2026-12/packets/.
