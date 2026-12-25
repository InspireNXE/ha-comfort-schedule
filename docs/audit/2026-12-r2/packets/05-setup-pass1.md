# Packet 05: Reconfigure and options with windows (R1C-1, R1C-3, both Low)

Files: config_flow.py, translations/en.json, tests/test_config_flow.py, README.md if it describes this.
Another worker is editing controller.py and tools/emu_test.py: do NOT touch those, and a run_emu failure outside your
files is theirs (say so).

1. **R1C-1** (~246-253) Reconfigure rejects a new thermostat without Off when windows are set and no Off fallback is
   saved, and says to set one under Configure; Configure hides that field while the current thermostat has Off. Same
   dead end for `fallback_out_of_range` with a hidden saved fallback. Wanted: Reconfigure itself asks for the
   fallback when it is needed (new thermostat has no native Off and windows are set, or the saved one is out of the
   new range), checked against the new thermostat's range with the same rules the options form uses, and saves it to
   the options. The form must keep what the user already entered. Fallback not needed: the form is as it is today.
   Saving must not cause a double reload (see how the step avoids it now).
2. **R1C-3** (~396-402, 426-435) With windows set and the main thermostat missing from the state machine, no option can
   be saved without an unneeded Off fallback. Wanted: a main with no state means "can't tell", as for followers: don't
   require the fallback. A saved fallback must never be dropped because of it.
Pytest tests for both, in the style of the file (CI only).
