# Packet 08: controller, pass 2 (R2A-1..6)

File: controller.py; checks in tools/emu_test.py. Reproductions (read-only, for reference): scratchpad\r2a\t1..t7.py.

1. **R2A-1 (High, from packet 03) and R2A-4 (Low, same test)** `_async_write_now`, "in place". Plan 71, wall change to 72
   (a hold), Resume: `_expected` is still {71} and `_rounded(72, 71)` is true, so 71 is never written back and the
   thermostat stays at 72. Likewise a write the device dropped, when the old value happens to be a rounded form.
   A rounded value is in place only when it is known to be the ECHO of that write: remember what the thermostat
   reported in answer to the last write (it reported a change to it after the write, or it re-reported it after our
   re-send), and drop that knowledge as soon as anything else is reported, sent or held. The value from before the
   write is never an echo on its own: allow the normal repeats first; only skip the warning if it is a rounded form.
   Look at the same reasoning for followers and virtual Off, which had this rule earlier: is a hand change of one
   step on a follower put back (README: within 10 minutes)? Fix there only if it's the same small change; else report.
2. **R2A-2 (Medium)** a mode or fan the user picks clears the owed block write BEFORE it is sent. When the pick fails, is
   refused (window open) or is reverted (wall change during virtual Off), nothing is retried any more. Forget what is
   owed only once the pick went through or was stored in a pause's restore. Trap: the owed retry must not go out while
   the pick is in flight, nor after it succeeded.
3. **R2A-3 (Medium)** `_async_set_source_mode` switches the followers before the main. When the main's call fails they
   stay in the new mode and even get set points while the main is Off. Send the followers theirs once the main's call
   succeeded or was seen to land (also the late landing). Check why the order was followers-first (comments, old
   packets 04, 22, 25) and keep that reason satisfied. One slow or failing follower must not hold back the main.
4. **R2A-5 (Low)** a block that began while the thermostat was unavailable is applied over a mode/fan picked later in a
   window pause. Fold pending block starts into the restore when a pause begins and when the thermostat returns during
   one, before any later pick.
5. **R2A-6 (Low)** `_last_seen_mode` isn't refreshed by a card pick that needs no device change (Heat to emulated
   Heat/Cool), so a pause starting while unreachable restores the wrong mode. Refresh it when our own change finishes.

Finish with a scripted long run in the scratch folder (failing, late and dropped calls, wall changes one step from the
plan, holds ending, window pauses, restarts) asserting that a quiet hour later the main and every follower match the plan.
