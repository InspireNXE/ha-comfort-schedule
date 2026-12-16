# Packet 02: Seed the first schedule from the thermostat's actual mode; flush every store before a reload or removal

Rating: Mechanical. Findings: B-P1E-1 (High), B-P1E-2, B-P1E-3 (Low). Depends on: nothing.
Runner: Sonnet, medium effort.

## Rules
- Files: custom_components/comfort_schedule/config_flow.py, __init__.py, controller.py (only `async_save_now` and `async_stop`), tests/test_config_flow.py, tests/test_init.py, tools/emu_test.py if useful.
- Line numbers are from commit 6eed68f.

## Why
1. P1E-1 (High). `_create` in config_flow.py (~264-280) seeds the first week's heat from `target_temp_low`, else from the single `temperature`, and cool from `target_temp_high`, else the unit default; it never looks at `state.state`. A thermostat in Cool at 74°F with a single target gets heat 74 / cool 77 (guard pushes cool up from the 76 default), and the controller writes 77 to the AC right after setup (`async_start` ends in `_request_write()`). README: "The schedule starts as one period a day at the current set points."
2. P1E-2 / P1E-3 (Low, one cause). `async_unload_entry` (__init__.py ~50-58) awaits only `async_save_now()` (controller.py ~800-802, main store). `async_stop` (controller.py ~776-781) then *schedules* zero-delay saves of the runtime and learning stores (`async_delay_save(..., 0)`) on the old Store objects. On reload the new controller reads `.runtime` / `.learning` before those land and later overwrites them with stale data (up to 5 min of runtime, 60 s of learning). On removal, the pending writes can recreate files after `async_remove_entry` deletes them through new Store objects.

## Changes
1. config_flow.py `_create`: when there is no `target_temp_low`/`target_temp_high` and the thermostat's state is `cool`, seed cool from `temperature` and heat from the unit default, and call the guard with `changed="cool"` so heat is pushed down instead of cool up. Otherwise keep today's behaviour. Read schedule.py `guard` to confirm the argument.
2. controller.py: make `async_save_now` also call `self.runtime.accrue()` and await `async_save` on the runtime and learning stores (same data objects `async_stop` uses today). Remove the `async_delay_save(..., 0)` calls for those stores (and the main store if present) from `async_stop`, so nothing is left pending after unload. Make sure nothing else relies on `async_stop` saving: if `async_stop` can run without `async_save_now` having run first (check every caller and the unload path in __init__.py), keep a save there but make it awaited/synchronous-safe rather than delayed. In `async_remove_entry` (__init__.py ~68-73) remove the redundant duplicate removal of the main file only if it is clearly a duplicate.
3. Tests: in tests/test_config_flow.py add a test that a thermostat in `cool` with a single `temperature` of 74 (°F system, or the °C equivalent the file uses) seeds cool 74 and a heat below it. If tests/test_init.py has a reload test, add an assertion that runtime/learning data saved before a reload is what the new controller loads (only if it fits the existing fixtures; otherwise note it). These run in CI only.

## Verify
- `python tools/run_emu.py` ends 0 failed; py_compile on changed files.
- Report the new tests' names; say they were not run locally.

## Do not touch
Anything else in controller.py (other packets are editing it after you).
