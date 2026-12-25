# Packet 03: rounded echoes, cooling-only devices, returning followers (R1A-3, 6, 4, 5)

File: controller.py; checks in tools/emu_test.py.

1. **R1A-3 (Medium)** `_rounded` (~159-174). °F house, device storing WHOLE °C: 71 °F -> 21.67 -> stored 22 °C ->
   shown 72, read as a wall change -> hold. (HA sends unrounded °C; the state shows whole °F by default; the step
   attribute is not converted.) Accept the value `sent` becomes after a round trip through whole °C, next to the
   half-degree case PR 14 added. Traps: only that exact round trip (round, not "within 1-2 °F"), or a real 1 °F wall
   change inside the 120 s grace is swallowed; the default step stays 1.0 (P2C-2, won't fix). °C houses: unchanged.
2. **R1A-6 (Low)** `_async_write_now` (~2911-2935): `_needed` compares with `_same` only, so a rounded echo on the main
   is re-sent twice and then warned about at every plan change. In place = data equals what we last sent
   (`_expected`) AND every key is `_rounded` of the reported value, as the follower path does (~2857). Traps: a device
   that ignores the write still gets its retries and warning; a value near the plan that we never sent is written.
3. **R1A-4 (Medium)** devices with neither Off nor Heat (cooling only). `_async_apply_window_off` (~1977) warns and then
   still sends the Off fallback, in Cool, so the AC runs flat out: return after the warning. `async_set_mode(off)`
   (~2290) sets `virtual_off` before it raises: check first. `off_available` (~419) is False without Off or Heat. A
   `virtual_off = True` already stored for such a device clears itself. `_async_apply_virtual_off` is also called from
   the heat-only safety path (~3040): keep that right.
4. **R1A-5 (Medium)** `_async_set_follower_modes` / `_async_set_followers_off` skip an unavailable follower, and nothing
   delivers the mode when it returns (it can heat while the main is Off). Remember the followers that missed a mode or
   Off and deliver the main's CURRENT mode once when that follower reports again (the follower listener at ~940 only
   acts in a window pause today). Traps: a follower put in another mode by hand is left alone, so only owed ones; the
   owed value follows the main if it changes again; skip during a window pause and while the main is unavailable;
   keep the Heat/Cool-to-Heat mapping; survives a restart if a stored field is cheap, otherwise say so.
