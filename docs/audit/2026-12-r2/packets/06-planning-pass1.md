# Packet 06: planning side (R1B-3, 4, 5, 6 and R1C-2)

Files: controller.py, schedule.py, __init__.py, tools/emu_test.py.

1. **R1B-5 (Medium)** `_early_target` (~2228): early start only if the side is usable both in the current mode and in the
   next block's own mode (`effective_period_mode`; None = mode stays; heat_cool = both). Put it before the "once
   started, stay started" shortcut, so an edit of the block's mode stops a running early start.
2. **R1B-3 (Low)** `async_start` (~962): run `_restore_after_vacation` after `_update_windows(starting=True)`, so the
   existing branch at ~1314 handles an open window. With an open delay ("pending") the direct write still goes out.
3. **R1B-4 (Low)** `_update_presence` (~2055): when presence resolves at start and the loaded `away`/`left_at` is not
   carried on, clear and save it. Not while the presence wait is fresh (the flag is kept on purpose, ~1044);
   `_was_away` is also read by `_away_now` and `async_set_away_enabled`.
4. **R1B-6 (Low)** OverflowError joins the except tuples at schedule.py ~107 and controller.py ~1493 and ~1518.
5. **R1C-2 (Low)** `__init__.py` ~82-95: a delayed save scheduled between `async_save_now` and `async_stop`, or by a slow
   call finishing after it, fires after the reload or removal. Stop listeners/timers first, then do the final awaited
   save after the platforms unloaded; `_save`, `_save_runtime` and the learning save do nothing once stopped. Trap:
   `async_unload_platforms` can return False and the controller then keeps running and must keep saving. async_stop
   may run twice (entry.async_on_unload): keep that harmless. A failed setup must not leave listeners behind either.
