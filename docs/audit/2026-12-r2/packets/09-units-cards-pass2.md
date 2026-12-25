# Packet 09: unit change leftovers (R2B-2, R2B-3, both Low; R2B-1 is in packet 10)

Files: controller.py, climate.py, config_flow.py, tools/emu_test.py, tests/.
1. **R2B-2** data with no recorded unit whose witnesses say "other unit" may already have been re-entered in the current
   one (unit switched and schedule re-entered on v1.6.0, then updated). Before converting, look at the numbers: a week
   that fits the current unit and can't be the old one (°F set points are 40 and up, °C ones 35 and down) isn't
   converted; the options follow the same decision. Data that carries its own unit is always trusted. A clamped week
   (all values at the limit) can't be recovered; don't try.
2. **R2B-3** until the thermostat reports after a live unit change, climate.py `current_temperature` and the ranges in
   config_flow.py (options and Reconfigure) read its old-unit state. Return None for the room temperature while stale,
   and don't range-check against a stale state (use the controller's `limits()` when the entry is loaded).
3. Test weakness: `test_unit_system_change_converts_the_options_once` asserts heat 20, also the °C default. Use a week whose
   converted value isn't a default.
4. **R2C-1 (Medium)** found by packet 08's long run (scratchpad\w08\long.py, seed 1461): in virtual Off a mode picked at the
   wall is put back on the main but copied to the followers (`_source_changed`, the wall-follow call), so a follower cools
   while the house is Off. Don't follow a wall change that virtual Off reverts.
5. **R2C-2** same run, seed 201: a follower stays off after a pause that began while the main was unavailable, the follower
   being off already. Trace it. If packet 08's change to `followers_off` (or this one) should cover it, fix it; if the
   follower was off by hand before, staying off is right: say so.
6. **R2C-3 (Low)** `_async_set_followers_off` and the follower set point write catch only HomeAssistantError: a TimeoutError
   from one follower stops the others. Catch it as `_async_set_follower_mode` does.
Then run packet 08's long.py again in all four configurations and account for every seed that still fails.
