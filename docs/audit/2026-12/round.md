# Audit round 2026-12

- Date: 2026-12-14
- Commit: 6eed68f (main, v1.5.1). No tag created.
- Scope: bug passes only (owner asked for 5 bug passes, fixes by Sonnet workers, Fable as finder and verifier, main session as final reviewer).

## Baseline
- `python tools/run_emu.py`: 263 passed, 0 failed.
- CI on main (hassfest, scenarios, HA pytest, HACS): green, run 49432717801.
- HA pytest suite can't run on this machine (Windows, no WSL/Docker); it runs in CI only.
- ruff / node / jscpd not installed: not run.

## Pass log
- Pass 1 packets 01 (cards) and 02 (seed + store flush): reviewed, approved, staged. emu 266/0.
- Pass 1: 6 finders, 5 verifier batches (Fable). 31 findings (2 High, 12 Medium, 17 Low), 0 rejected. Packets 01-11.
- Packet 11 (diagnostics): reviewed; reviewer fixed tests/test_init.py test_diagnostics (expected status 'schedule' with presence set). Staged.
- Packet 10 (DST next_change): reviewed, staged. Verified with scratchpad sim (3 FAIL before, PASS after); pytest CI only.
- Packet 03 (wall changes): reviewed; sent back once (suppression now ends on our write's echo, not on send). emu 276/0. Staged.
- Packet 04 (followers): reviewed, staged. emu 289/0. Note: _rounded defaults step 1.0 when a follower has no target_temp_step (a 0.5 C hand change on such a follower isn't put back).
- Packet 05 (downtime catch-up): reviewed, staged. emu 299/0. Known gap: a pending vacation restore waiting for an unavailable thermostat isn't persisted across a second restart.
- Packet 06 (window resume): reviewed, staged. emu 315/0. 4 new pytest window tests (CI only).
- Packet 07 (suggestions): reviewed, staged. emu 324/0. Old-format early-start dismissals may reappear once.
- Packet 08 (health): reviewed; sent back once (re-baseline only for a run that was holding at the old target, never with an open problem). emu 339/0. Staged.
- Packet 09 (actions as domain services; lone temperature while shown Off): reviewed, staged. emu 343/0. Relies on HA helpers not runnable locally (service.async_extract_referenced_entity_ids, cv.make_entity_service_schema): MUST pass CI pytest before release.
- Pass 1 complete: 11 packets staged.
- Pass 2 packet 12 (services on helpers.target, kept registered, POLICY_CONTROL): reviewed, staged. CI only.
- Packet 13 (cards: editor read-only while unavailable, health range/empty/error, DST band): reviewed, cards.html loads with no console errors, staged.
- Packet 14 (pass-2 controller regressions P2A-1..8): reviewed, staged. emu 356/0.
- Packet 15 (native Heat/Cool needs a range, forced emulation at start, device-widened gap, block mode not re-applied over a later choice, virtual Off left on a set point): reviewed; sent back once (P2C-2 reverted: a 0.5 C default step makes a whole-degree device's echo of our 20.5 look like a wall change and resends a 7.5 fallback forever, so P2C-2 is won't fix; rejected writes keep retrying every apply, warning once per run of identical failures). emu 375/0. Staged.
- Packet 16 (learning rate up to reaching target, cumulative filter counter, degree-day coverage, strict complete, unit-aware learning/runtime data, forecast staleness by fetch time, warn_minutes/warn_change, old early dismissal ids): reviewed; reviewer added _save_runtime() on both filter resets (the counter lives in the runtime store, saved on a 5 min delay). emu 411/0. tests/test_forecast.py asserts CI only. Staged.
- Pass 3: 5 finders (P3A controller writes, P3B setup/flow, P3C controller plan, P3D cards, P3E stats). P3B+P3D: 7 findings, verifier 7 CONFIRMED (P3B-1 Medium, rest Low). P3E: 6 findings (verification running).
- Packet 17 (cards: re-pick 2h/4h restarts the hold, no fake cool tile while unavailable, no "waiting" without hvac_action, drag released while unavailable redraws): reviewed; check.html all OK, cards.html no console errors. Staged.
- Packet 19 (learning origin re-based on a raised target + min_progress floor on reach samples; reload on a live unit change; upgrade-day cov seed; Filter changed saves the runtime store now; open-warning numbers kept): reviewed, emu 427/0. Staged.
- Pass 3 verification: P3A 7/7 CONFIRMED (P3A-1..5 Medium, 6-7 Low) -> packet 20. P3C 9/9 CONFIRMED (P3C-1,2,5,6,9 Medium; 3,4,7,10 Low); P3C-8 = P3E-5 (dup, fixed in 19). P3C-10 won't fix (README presents a hold's end time as fixed; would need a product decision). Group A/B -> packet 21 (one applied-through bookkeeping design).
- Packet 18 (follow a renamed source thermostat via registry event + stored registry id; options form keeps hidden-but-kept values after an error, fallback judged by the rendered form; detected humidity sensor used and tracked): reviewed, emu 445/0; pytest for flow and rename CI only. Staged.
- Packet 20 (no low/high to a one-target Heat/Cool, takeover also when the thermostat returns; write requests during a write re-requested; virtual-Off wall change always holds and brings followers back; recent writes list for late echoes; follower fallback not resent; range_seen persisted): reviewed, emu 464/0. Two p15d checks rewritten (they asserted the removed low/high retries). Staged.
- Packet 21 (applied_through + reapply replace the slot bookkeeping; catch-up applies the latest mode/fan set meanwhile; presence-wait lapse timer; Away switch off during the wait; vacation postponed ends it first; migration of applied_block and v1.5.1 data): reviewed, emu 502/0. Staged. Pass 3 complete (packets 17-21).
- Pass 4: 3 finders (P4A controller 7, P4B backend+tests 4, P4D cards 4) -> verifier 15/15 CONFIRMED. Packets 22 (controller), 23 (reconfigure + CI test fixes), 24 (cards).
- Packet 24 (health strip uses warn numbers incl. after run end; outdoor line converted C/F; preheating/defrosting/drying pills, waiting only on idle/off): reviewed; worker ran check.html all OK and cards.html no new errors. Staged.
- Packet 22 (follower off-fallback memory after success; owed (mode, fan) pair for Resume/edits; followers while main unavailable use last seen mode; heat_cool followers without it get Heat, window restores each follower's mode; window fan restored with Off; mode echo cleared; duration-only hold keeps virtual Off; learning reports a reached leg before re-base): reviewed, emu 518/0. P3A-6 check setup changed. Staged.
- Packet 23 (reconfigure step: re-point at a replacement thermostat, keeps stores/options, registry id replaced, collision abort, source_changed marker resets device state at load; CI test fixes P4B-1/P4B-2): reviewed, emu 522/0, pytest CI only. Known: an open window pause across reconfigure keeps the old device's restore. Staged. Pass 4 complete (packets 22-24).
- Pass 5: 2 finders (P5A 7, P5B 2) -> verifier 9/9 CONFIRMED (P5A-1,2,4 Medium; rest Low). Packet 25.
- Packet 25 (one rule for followers when the main returns; _reapply_base; follower off memory dropped once taken; window echo clears mode target; no default-limit clamp while unavailable, clamped once seen; card 'so far' only while running): reviewed, emu 538/0. Staged. Pass 5 complete.
