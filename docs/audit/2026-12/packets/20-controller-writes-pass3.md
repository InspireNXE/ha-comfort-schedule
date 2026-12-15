# Packet 20: Heat/Cool range writes, dropped write requests, late echoes, virtual Off exits, follower fallback resends, _range_seen persisted

Rating: Judgment. Findings: P3A-1..P3A-5 (Medium), P3A-6, P3A-7 (Low), all verified CONFIRMED. Runner: Sonnet, high.
Files: controller.py, tools/emu_test.py, README.md only if behaviour it describes changes. Verifier repros (setup ideas): C:\Users\steven.downer\AppData\Local\Temp\claude\s\062833366150\scratchpad\p3\va\v.py; HA sources it read: ...\p3\va\dl\ (debounce.py, climate_services.py, venstar_climate.py). Finder repros: ...\scratchpad\p3a\r1-r5.py.

## Items
1. P3A-1: a device in heat_cool that takes no range gets low/high (rejected forever).
   - `_needed` (staticmethod, also used for followers): in heat_cool, return low/high only if THAT state takes a range (`supported_features & ClimateEntityFeature.TARGET_TEMPERATURE_RANGE`, or target_temp_low is not None); otherwise return {} (nothing correct to write to a one-target Auto). Do not gate on uses_native_heat_cool() (it folds in the force option and is source-only).
   - Move the start-time takeover block (async_start ~798-826: native hand-back and the emulation takeover) into a helper and also call it from `_source_changed` when the thermostat becomes available (~2741-2746), before `_request_write()`.
   - Do NOT take over on a wall pick of Heat/Cool (README: a wall mode change hands control back); the {} from _needed is enough there.
2. P3A-2: HA's Debouncer drops a request that arrives while `_async_write` runs (job lock held when the cooldown timer fires). Fix: count requests in `_request_write`; in `_async_write` note the count on entry and in a `finally` call `self._request_write()` again if it moved. Don't re-read desired() mid-function. Emu: give the harness a Debouncer stub that reproduces the abort-while-locked behaviour (based on the real debounce.py in p3\va\dl) for this check, without changing how the existing checks run.
3. P3A-3 + P3A-4 (one change, both end in the virtual-Off exit):
   - `_source_changed` (~2771-2774): a wall set point change while `virtual_off` always goes through async_set_hold (`if self.virtual_off or not (_same(...) and _same(...))`), as climate.py ~340 does.
   - `async_set_hold` virtual-Off exit (~1254-1261): drop the `self.proxy_mode() != mode` condition so async_set_mode runs and brings followers back (it leaves the source alone when it's already in that mode). If mode_behind_off() is None, use the source's current mode for the followers. Note in the report that followers that were off before virtual Off get turned on too (same as the card's mode path today).
4. P3A-5: keep a short list of recent writes (sent values and values-before, with times) for WRITE_GRACE in `_async_send`; `_external_change` skips a report matching any of them (same trade the `_before_write` rule makes). Keep `_expected` semantics for everything else that uses it (repeat limiter, _write_echoed).
5. P3A-6: `_async_set_followers_off` (~2170): treat a follower within a step of the target (`_same or _rounded`, as at ~2127) as in place, and skip an identical resend to a follower already sent that fallback (remember per follower, like `_follower_sent`).
6. P3A-7: persist `_range_seen` in `_data_to_save` / restore in async_load; only ever store True; clear it when heat_cool is no longer in hvac_modes. Old data without it -> False (today's behaviour).

Keep all existing emu checks passing.
