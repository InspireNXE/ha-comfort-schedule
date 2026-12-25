# Packet 07: Home Assistant's unit system changes (R1B-1, High, rare)

Files: controller.py, __init__.py, tools/emu_test.py, tests/test_init.py, README.md (one sentence).

Today: the main store has no unit. After °F -> °C the week, hold and vacation are clamped into the new limits (68/74
becomes 32/35), written to the thermostat and saved over the original. Options are never converted.

Wanted: convert, once, never clamp the old numbers.
- **Store**: save `"unit"`. On load with another unit convert week heat/cool, hold, vacation (heat/cool and `before`),
  `window_restore` heat/cool and any other stored set point (read `_data_to_save` in full). No unit stored (v1.6.0 and
  older): use the unit saved in this entry's learning or runtime store as the witness; if neither has one, the current
  unit. Suggestions in the learning store hold set points: convert or drop them.
- **Options**: record the unit in `entry.data` and convert once in `async_setup_entry`, before the controller is built and
  before the update listener is added (no reload loop). Absolute: off_fallback_temperature, away_heat, away_cool,
  cold_snap_below, degree_day_base. Differences (factor 1.8, no offset): deadband, min_progress, wrong_way,
  changeover_margin, similar_weather, cold_snap_setback, follower_offsets. Check const.py/config_flow.py for any other
  and for each option's allowed range. No unit recorded yet: same witness as the store.
- Round to 0.5 in °C and whole degrees in °F for set points; keep the deadband valid.
Traps:
1. After a live change the thermostat's state is still in the OLD unit until it reports again. Until then: don't clamp
   the converted values to its limits (use the `_limits_pending` mechanism), don't take its target as a manual hold,
   and don't write.
   That wait must end by itself if the thermostat never re-reports a unit (it can't be told apart by attribute): any
   report after the change counts, and a restart is never stuck.
2. Convert the deadband before the converted week is guarded.
3. Crash between converting options and saving the store must not convert either one twice: each carries its own unit.
4. °F -> °C -> °F should land within a degree of the original.
5. Learning and runtime stores already convert themselves; leave them.
Checks: live change and restart-with-change in both directions, with a hold, a vacation, a window pause, v1.6.0 data.
