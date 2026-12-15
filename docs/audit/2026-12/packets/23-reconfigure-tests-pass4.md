# Packet 23: Reconfigure step (re-point an entry at a replacement thermostat) + two CI test fixes

Rating: Judgment (item 1). Findings: P4B-4 (Medium), P4B-1, P4B-2 (Medium, CI only). Runner: Sonnet, high.
Files: config_flow.py, translations/en.json (+ strings if the repo has strings.json), controller.py (only a small reset hook if needed), README.md, tests/test_config_flow.py, tests/test_init.py.

## Items
1. P4B-4: add `async_step_reconfigure` to the config flow (HA 2026.9 API; check against core source on GitHub, tag 2026.9.0). Keep rename-following as it is. It must:
   - keep the entry id, title, options and initial_schedule; use `async_update_reload_and_abort(entry, unique_id=new_id, data_updates=...)`;
   - set CONF_CLIMATE_REGISTRY_ID to the new entity's registry id, or remove it if the entity isn't in the registry (else the next setup follows back to the dead one);
   - abort only if a DIFFERENT entry already has the new id (not _abort_if_unique_id_mismatch / _abort_if_unique_id_configured);
   - validate like the user step: climate domain, not a Comfort entity; remove the new source from this entry's followers and follower offsets;
   - re-check device-dependent options as the options flow does (Off fallback required when the new thermostat lacks Off and windows/heat-only need it; cooling vs its modes; fallback within its limits): show an error, or update options in the same step; say which;
   - reset device-specific stored state on reload: range_seen, pending limits, emulating, virtual_off, last_active_mode (e.g. a "source changed" marker in entry data the controller checks at load, or compare the stored source id; pick the simplest);
   - add the step strings and the `reconfigure_successful` abort string. README: one line in the setup section.
   - pytest (CI only): reconfigure to another thermostat keeps the schedule and updates data/unique_id/registry id; collision with another entry aborts.
2. P4B-1: tests/test_config_flow.py ~373-376: look the section up by value: `sec = {str(k): v for k, v in result["data_schema"].schema.items()}["heat_cool"]`, then `{str(k): k for k in sec.schema.schema}["changeover_margin"]`.
3. P4B-2: tests/test_init.py ~726-737 test_filter_button: set `controller.runtime.filter_seconds = 301 * 3600` instead of filter_offset.
Run emu (must stay passing) and py_compile.
