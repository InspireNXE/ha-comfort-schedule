# Packet 24: Cards pass 4 (health strip numbers, outdoor unit, other hvac actions)

Rating: Mechanical. Findings: P4D-1, P4D-2, P4D-4 (Low, CONFIRMED). Runner: Sonnet, high.
Files: custom_components/comfort_schedule/frontend/comfort-schedule-cards.js only. Check with tools/check.html (all OK) and tools/cards.html (no console errors) on localhost:8765.

## Items
1. P4D-1: health card strip (~3510-3583): while health.problem is set, use health.warn_minutes / health.warn_change for the time and change (they also hold the numbers after the run ended); when the run has ended with the problem open, still show them. Otherwise unchanged.
2. P4D-2: _outdoorPts (~3149-3158): convert each value from the entity's unit (sensor unit_of_measurement, weather temperature_unit; current state's attributes are fine) to hass.config.unit_system.temperature when the pair is °C/°F; popup and scale then follow.
3. P4D-4: thermostat card (~1477-1520, ~1989-1996): `waiting` only for action "idle" (or "off"); preheating/defrosting/drying get their own pill text ("Preheating to N°", "Defrosting", "Drying") and the subtitle doesn't say "last heated" during them.
