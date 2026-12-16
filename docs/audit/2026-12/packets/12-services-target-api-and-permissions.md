# Packet 12: Make the domain-service actions work on current Home Assistant, keep them registered, check permissions

Rating: Guided (plan at the top of the report, then implement). Findings: P2B-1 (High, regression from packet 09), P2B-2, P2B-3 (Low). Runner: Sonnet, high.
Files: custom_components/comfort_schedule/__init__.py, tests/test_init.py (CI only).

## Why
Packet 09 moved the ten comfort_schedule.* actions from climate entity services to domain services (so they work while the real thermostat is unavailable). Review found:
1. P2B-1: `_target_controllers` calls `homeassistant.helpers.service.async_extract_referenced_entity_ids`, which was a deprecated wrapper removed in HA 2026.8 (this integration's minimum is 2026.9.0, hacs.json). Every targeted call raises AttributeError. The replacement reported by the reviewer is in `homeassistant/helpers/target.py`: `async_extract_referenced_entity_ids(hass, target_selection: TargetSelection, expand_group=True, *, primary_entities_only=True) -> SelectedEntities`, with `TargetSelection(config)` built from the call data; `SelectedEntities.referenced` / `.indirectly_referenced` are sets of entity ids.
2. P2B-2: unload removes the services when no OTHER entry is LOADED; an entry mid-reload (SETUP_IN_PROGRESS) already skipped registration (has_service was true), so it ends up with no services.
3. P2B-3: entity services checked the calling user's POLICY_CONTROL permission per entity; the domain handler doesn't.

## Changes
1. FIRST verify the HA API from source: fetch https://raw.githubusercontent.com/home-assistant/core/2026.9.0/homeassistant/helpers/target.py and .../2026.12.0/homeassistant/helpers/target.py (use your WebFetch tool) and confirm the class name, constructor and function signature. Also check how core's `entity_service_call` in .../2026.12.0/homeassistant/helpers/service.py checks permissions (user lookup, `POLICY_CONTROL`, `Unauthorized`, `UnknownUser`), and copy that pattern. Quote what you found in the report.
2. Use the target helper. Keep `entity_id: all`/`none` handling consistent with what core does.
3. Don't remove the services on unload at all (they're harmless: `_target_controllers` rejects entries that aren't loaded with ServiceValidationError for named entities). Keep registering once from async_setup_entry (tests/conftest.py patches async_setup, so don't move it there).
4. Permission check: if `call.context.user_id` is set, look up the user (raise UnknownUser if missing) and for each resolved climate entity raise `Unauthorized(context=call.context, entity_id=..., permission=POLICY_CONTROL)` when `user.permissions.check_entity(entity_id, POLICY_CONTROL)` is false, before running any handler.
5. tests/test_init.py: keep the existing service tests; adjust only if they asserted services are removed after unload. Add a test that a service call still works after a second entry unloads (two entries). CI only; say so.
6. `python -m py_compile` on changed files; `python tools/run_emu.py` must still pass (it doesn't load __init__.py).

## Do not touch
controller.py, climate.py service behaviour, services.yaml (unless the target shape truly must change; it shouldn't).
