# Packet 02: a mode or fan write that fails (R1A-1 High, R1A-2 Medium, R1B-2b Medium)

File: custom_components/comfort_schedule/controller.py; checks in tools/emu_test.py.
Theme: state is marked done before the service call, the error is only logged, and nothing retries.

1. **R1A-1** `_async_resume_window` (~1880-1960). Contact opens (thermostat Off), closes, the one set_hvac_mode back
   to Heat raises: phase and `_window_restore` are cleared and the thermostat stays Off for good. Reopening a window
   then records "off" as what to restore. Wanted: the restore stays owed, as the branch for an unavailable
   thermostat already does (~1893-1915), and is retried on the existing resync / next thermostat report until it goes
   through. Traps:
   - Off (or another mode) picked by the user meanwhile wins over the retry.
   - A window reopening meanwhile keeps the same restore, never a snapshot of our own Off.
   - No retry started while `_window_resuming` is set; no tight loop on the echo of a failing write.
   - Permanent refusals (cooling disabled, mode no longer offered; see `_restorable_mode`) must not retry forever.
   - Failures that aren't HomeAssistantError (e.g. TimeoutError) end the same way today; handle them too.
   - Survives a restart (the stored phase/restore already covers the unavailable case).
2. **R1A-2** `_sync_block` (~2694-2704), `_async_apply_block` (~2759), `async_set_fan` (~2789). A block's mode or fan
   write fails once: `_mark_applied()` already ran, so it is never retried. Wanted: the pair that failed stays owed
   through the existing `_reapply` mechanism and is retried by the resync / next report. Only the part that failed.
   Record what is owed before the write, so a restart in between doesn't lose the block. Traps:
   - A mode or fan the user picks after the block started (card, service or wall) wins and clears what is owed.
   - A hold, vacation, Away or window pause starting meanwhile defers it, as for any owed block.
   - A later block that names a mode replaces it.
   - Permanent refusals (window open, cooling disabled, no such mode) must not retry forever.
   - One warning per run of identical failures, not one per retry (see how `_failed_write` does it).
   A fan or mode change the USER asked for that fails must still raise to the caller, as now, and is not retried.
3. **R1B-2b** `async_set_mode` (~2283-2316) sets `emulating`, `virtual_off` and `last_active_mode` before the service
   call. When the call fails, e.g. a block's Off during emulated Heat/Cool, the thermostat keeps running and Heat/Cool
   switching silently ends. Wanted: on failure these are what they were before. Trap: the thermostat's own echo can
   arrive during the call and reads these fields, so keep them set early if the echo logic needs that, and put them
   back on failure unless something else changed them meanwhile.

Checks: each scenario above and each trap that can be scripted, failing before the fix where it is a bug today.
