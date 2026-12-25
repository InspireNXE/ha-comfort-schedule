# Audit round 2 (December 2026)

- From main 359f694 (v1.6.0), branch audit/2026-12-r2. Two bug passes, then a UI pass over the cards.
- Fable finds and verifies, Sonnet implements, the main session reviews every diff and stages it.
- Baseline: emulator 589 passed, 0 failed. HA pytest runs in CI only.

## Pass 1
21 findings (2 High, 7 Medium, 12 Low), none rejected. R1A-2 and part of R1B-2 are the same bug.
R1D-5 (drag range) moved to the UI pass.
- 01 cards (R1D-1,2,3,4,6): approved.
- 02 failed mode/fan writes (R1A-1,2, R1B-2b): sent back once (a call that raises although it landed). emu 646/0.
- 03 rounding, cooling-only, followers (R1A-3,4,5,6): approved. emu 667/0. Accepted trade-off: in °F, a 1° wall change
  within the 2 min write grace can equal a whole-°C round trip and is then read as our echo.
- 05 Reconfigure and options with windows (R1C-1,3): approved; reviewer made an unavailable thermostat's listed modes count.
- 06 planning and unload (R1B-3,4,5,6, R1C-2): approved. emu 690/0.
- 07 unit system change (R1B-1): approved. emu 719/0. Known: a silent thermostat gets its first write up to about
  10 min after the change; a unit change while the entry is disabled can still meet the old limits.

## Pass 2
9 findings from two finders (1 High, 2 Medium, 6 Low), 3 more from the long random run. The six controller ones were
reproduced by the main session before the fix; the others were confirmed by reading.
- 08 controller (R2A-1..6): approved. emu 744/0. R2A-1 (High) was a regression from packet 03, approved in pass 1 and
  never released: after a hold one step off the plan, the plan was not written back.
- 09 unit change leftovers, followers (R2B-2,3, R2C-1..3): approved. emu 760/0.
- 10 cards: R2B-1, R1D-5 and the UI pass (phone-width truncation, contrast, tap areas): approved, checked in the browser at
  360 and 1280 px, light and dark.

Long random run (1,500 seeds in each of 4 configurations): 43 failing runs before packet 08, 2 after packet 09, both
seed 1406: a cloud call for an earlier change lands after a later pick of Off, and looks like a wall change.

## Known, not fixed
- In °F, a 1° wall change within 2 min of our write can equal the rounded form of it and is read as our echo.
- A follower's Off fallback accepts a rounded form, so a few 1° hand changes to it stick.
- A mode report more than 2 min after its call failed is treated as a wall change.
- A hold or vacation still in the old unit next to a week re-entered in the new one (v1.6.0 data) isn't converted.
- Phone width: the schedule card's "Next change" line and the runtime card's "vs the 7 days before" are still cut off.

## Before merging
CI must pass: the new pytest tests can't run on this machine.
