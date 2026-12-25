# Packet 19: Learning baseline (tiny samples, mid-run recoveries), unit change while running, upgrade-day coverage, filter reset save, open-warning numbers

Rating: Mechanical. Findings: P3E-1, P3E-2 (Medium), P3E-3, P3E-4, P3E-5, P3E-6 (Low), all verified CONFIRMED (regressions or missed cases of packet 16). Runner: Sonnet, high.
Files: health.py, runtime.py, controller.py (small hooks named below only), tools/emu_test.py. Verifier sequences (read for setup ideas): scratchpad\p3\ve\v.py. Stored data is real users' data: old data must still load.

## Items
1. P3E-1 + P3E-2 (one change, same lines in health.py update/_run_ended):
   - Give learning its own re-basable origin (e.g. `learn_start` / `learn_temp`), set when a run starts (where start_temp is set now).
   - When the target moves away from the room during a run and the room is outside the new band, re-base it: origin = now and last_temp; clear reach_at, reach_temp and started_at_target. Do this whether or not a problem is open (today `moved` is gated on self.problem and only re-bases the warning clock; leave the warning behaviour exactly as it is).
   - In `_run_ended`, the reach-based branch measures from the learning origin; it passes `gained = None` when `round(gained, 2) < self._c.min_progress` (use >=, rounded: 69.0 - 68.9 is 0.0999 in floats). Do NOT add the threshold to Learning.add or to the whole-run (never reached) branch: small-gain whole runs are the failing-system samples the slowdown check needs.
   - Checks: start 68.9 -> 69.0 in 12 min (target 70, min_progress 1) leaves no sample; 66 -> 69 leaves a sample at the recovery rate; furnace holding a 66 setback when the target is raised to 70, room reaches 69 in 60 min -> one sample ~3/h measured from the raise; start 64.5, reach 65 band, then raise to 70 -> only the recovery after the raise is learned.
2. P3E-3: the unit is captured at construction (controller.py ~220 RuntimeTracker(unit), ~238 Learning(unit, ...)) but HA's unit system can change live (EVENT_CORE_CONFIG_UPDATE "core_config_updated", no entry reload). Fix: in the controller's start, listen for EVENT_CORE_CONFIG_UPDATE; when `hass.config.units.temperature_unit != self.learning.unit`, `hass.config_entries.async_schedule_reload(entry.entry_id)` (unload saves with the old label; load converts once). Unsubscribe on unload with the other listeners. Emu: event with unchanged unit -> no reload; with a changed unit -> reload scheduled (stub it if the harness lacks it).
3. P3E-4: runtime.py add_degree_minutes: when the bucket already has hdd or cdd but no cov (saved by v1.5.1), seed cov with the minutes since local midnight before adding. Check: upgrade at 18:00 with a day's hdd -> week figure about unchanged an hour later.
4. P3E-5: controller.async_filter_changed: save the runtime store immediately (`await self._runtime_store.async_save(self._runtime_data())`) after zeroing filter_seconds, instead of the delayed _save_runtime() the reviewer added. Leave _check_filter's first-time branch as is (None on disk recomputes).
5. P3E-6: health.py: store the warning's minutes and change in problem_detail when the problem is raised (they're the numbers in the message) and have as_dict report those once warn_start is None (run ended, problem still open). While a run is going keep today's live values.

Keep all existing emu checks passing.
