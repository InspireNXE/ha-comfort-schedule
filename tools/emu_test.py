# Scenario test for Heat/Cool emulation, run under Pyodide with Home Assistant stubbed.
import asyncio, sys, types
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from enum import IntFlag, StrEnum

def mod(name, **kw):
    m = types.ModuleType(name); m.__dict__.update(kw); sys.modules[name] = m; return m

TZ = timezone(timedelta(hours=-5))
CLOCK = {"now": datetime(2026, 9, 23, 12, 0, tzinfo=TZ).astimezone(timezone.utc)}

class HVACMode(StrEnum):
    OFF = "off"; HEAT = "heat"; COOL = "cool"; HEAT_COOL = "heat_cool"
class HVACAction(StrEnum):
    HEATING = "heating"; COOLING = "cooling"; IDLE = "idle"
class ClimateEntityFeature(IntFlag):
    TARGET_TEMPERATURE = 1; TARGET_TEMPERATURE_RANGE = 2

mod("homeassistant"); mod("homeassistant.components"); mod("homeassistant.helpers"); mod("homeassistant.util")
mod("homeassistant.components.climate",
    ATTR_CURRENT_TEMPERATURE="current_temperature", ATTR_HVAC_MODE="hvac_mode", ATTR_HVAC_MODES="hvac_modes",
    ATTR_HVAC_ACTION="hvac_action", ATTR_MAX_TEMP="max_temp", ATTR_MIN_TEMP="min_temp",
    ATTR_FAN_MODE="fan_mode", ATTR_FAN_MODES="fan_modes", SERVICE_SET_FAN_MODE="set_fan_mode",
    ATTR_TARGET_TEMP_HIGH="target_temp_high", ATTR_TARGET_TEMP_LOW="target_temp_low", ATTR_TARGET_TEMP_STEP="target_temp_step", DOMAIN="climate",
    SERVICE_SET_HVAC_MODE="set_hvac_mode", SERVICE_SET_TEMPERATURE="set_temperature",
    HVACMode=HVACMode, HVACAction=HVACAction, ClimateEntityFeature=ClimateEntityFeature)
mod("homeassistant.config_entries", ConfigEntry=object)
mod("homeassistant.components.sensor", SensorDeviceClass=type("SDC", (), {"BATTERY": "battery", "HUMIDITY": "humidity"}))
class _Reg:
    def async_get(self, entity_id): return None
mod("homeassistant.helpers.entity_registry", async_get=lambda hass: _Reg(), async_entries_for_device=lambda reg, dev: [])
class U: CELSIUS = "°C"; FAHRENHEIT = "°F"
mod("homeassistant.const", ATTR_ENTITY_ID="entity_id", ATTR_TEMPERATURE="temperature",
    STATE_UNAVAILABLE="unavailable", STATE_UNKNOWN="unknown", UnitOfTemperature=U, EVENT_CORE_CONFIG_UPDATE="core_config_updated",
    Platform=type("P", (), {"BINARY_SENSOR": 1, "BUTTON": 5, "CLIMATE": 2, "SENSOR": 3, "SWITCH": 4}))
class State:
    def __init__(self, state, attributes): self.state = state; self.attributes = dict(attributes); self.last_reported = CLOCK["now"]
class Event:
    def __init__(self, data): self.data = data; self.time_fired = CLOCK["now"]
    def __class_getitem__(cls, item): return cls
mod("homeassistant.core", CALLBACK_TYPE=object, Event=Event, EventStateChangedData=dict, HomeAssistant=object,
    State=State, callback=lambda f: f)
class HomeAssistantError(Exception): pass
mod("homeassistant.exceptions", HomeAssistantError=HomeAssistantError)
class Debouncer:
    def __init__(self, hass, logger, *, cooldown, immediate, function): self.function = function
    async def async_call(self): await self.function()
    def async_shutdown(self): pass
mod("homeassistant.helpers.debounce", Debouncer=Debouncer)
# What the controller subscribed to: (entity ids, callback) for state changes and entity registry updates.
TRACKS = []; REG_TRACKS = []
def _track(store):
    def track(hass, ids, cb):
        entry = (list(ids) if not isinstance(ids, str) else [ids], cb); store.append(entry)
        return lambda: store.remove(entry) if entry in store else None
    return track
mod("homeassistant.helpers.event", async_track_point_in_time=lambda *a: (lambda: None),
    async_track_state_change_event=_track(TRACKS), async_track_time_interval=lambda *a: (lambda: None),
    async_track_time_change=lambda *a, **k: (lambda: None),
    async_track_entity_registry_updated_event=_track(REG_TRACKS))
SAVES = []; DELAYED = []; STORED = {}  # what a Store loads, by key
class Store:
    def __init__(self, *a): self.key = a[2] if len(a) > 2 else None
    async def async_load(self): return STORED.get(self.key)
    async def async_save(self, data): SAVES.append((self.key, data))
    def async_delay_save(self, data_func, delay=0): DELAYED.append((self.key, delay))
    async def async_remove(self): pass
mod("homeassistant.helpers.storage", Store=Store)
ISSUES = {}
mod("homeassistant.helpers.issue_registry", async_create_issue=lambda hass, dom, iid, **k: ISSUES.__setitem__(iid, k),
    async_delete_issue=lambda hass, dom, iid: ISSUES.pop(iid, None),
    IssueSeverity=type("S", (), {"WARNING": "warning"}))
dt = mod("homeassistant.util.dt", utcnow=lambda: CLOCK["now"], now=lambda: CLOCK["now"].astimezone(TZ), as_local=lambda d: d.astimezone(TZ),
    as_utc=lambda d: d.astimezone(timezone.utc), parse_datetime=datetime.fromisoformat,
    start_of_local_day=lambda day: datetime.combine(day, datetime.min.time(), tzinfo=TZ),
    get_default_time_zone=lambda: TZ)
sys.modules["homeassistant.util"].dt = dt
sys.modules["homeassistant.helpers"].issue_registry = sys.modules["homeassistant.helpers.issue_registry"]
sys.modules["homeassistant.helpers"].entity_registry = sys.modules["homeassistant.helpers.entity_registry"]

pkg = mod("cs"); pkg.__path__ = []
for name in ("const", "schedule", "health", "runtime", "learning", "suggestions", "forecast", "controller"):
    m = mod("cs." + name, __package__="cs"); exec(SOURCES[name], m.__dict__)
controller_mod = sys.modules["cs.controller"]

SRC = "climate.plain"
results = []
def check(name, cond, extra=""):
    results.append(("ok   " if cond else "FAIL ") + name + (f"  [{extra}]" if extra and not cond else ""))

class Hass:
    def __init__(self, modes):
        # A thermostat that offers heat_cool supports a target range, as real ones do.
        features = ClimateEntityFeature.TARGET_TEMPERATURE | (ClimateEntityFeature.TARGET_TEMPERATURE_RANGE if "heat_cool" in modes else 0)
        self.states_map = {SRC: State("heat", {"hvac_modes": modes, "current_temperature": 70, "temperature": 60,
                                             "min_temp": 40, "max_temp": 95, "hvac_action": "idle", "supported_features": int(features)})}
        self.calls = []
        self.tasks = []
        self.config = types.SimpleNamespace(units=types.SimpleNamespace(temperature_unit="°F"),
                                            path=lambda n: "/" + n, currency="USD")
        self.states = types.SimpleNamespace(get=lambda e: self.states_map.get(e))
        self.services = types.SimpleNamespace(async_call=self._call)
        self.reloads = []
        self.data = {}
        self.entries = {}  # other config entries by unique id
        self.apply_updates = False
        self.updates = []
        self.config_entries = types.SimpleNamespace(async_update_entry=self._update_entry,
                                                    async_entry_for_domain_unique_id=lambda domain, uid: self.entries.get(uid),
                                                    async_schedule_reload=lambda entry_id: self.reloads.append(entry_id))
        self.listeners = []
        self.bus = types.SimpleNamespace(async_fire=lambda *a, **k: None, async_listen=self._listen)
        self.controller = None
    def async_create_task(self, coro, name=None):
        t = asyncio.ensure_future(coro); self.tasks.append(t); return t
    def _update_entry(self, entry, *, data=None, unique_id=None, **kw):
        self.updates.append((data, unique_id))
        if not self.apply_updates: return  # most scenarios share one entry object across several controllers
        if data is not None: entry.data = dict(data)
        if unique_id is not None: entry.unique_id = unique_id
        if "options" in kw: entry.options = dict(kw["options"])
    def _listen(self, event_type, callback):
        entry = (event_type, callback); self.listeners.append(entry)
        return lambda: self.listeners.remove(entry)
    def set_source(self, state=None, **attrs):
        old = self.states_map[SRC]
        new = State(state or old.state, {**old.attributes, **attrs})
        self.states_map[SRC] = new
        self.controller._source_changed(Event({"old_state": old, "new_state": new}))
    async def _call(self, domain, service, data, blocking=False, return_response=False):
        if domain == "weather":
            # weather.get_forecasts: no forecast unless a test sets one.
            self.calls.append((service, dict(data)))
            if getattr(self, "forecast_error", False):
                raise HomeAssistantError("weather entity not loaded yet")
            return getattr(self, "forecasts", None)
        if data.get("entity_id", SRC) != SRC:
            # Another thermostat (a follower): record it and update its state, nothing listens.
            eid = data["entity_id"]
            self.calls.append((service, {k: v for k, v in data.items()}))
            old = self.states_map[eid]
            if service == "set_hvac_mode":
                self.states_map[eid] = State(data["hvac_mode"], old.attributes)
            elif service == "set_temperature":
                self.states_map[eid] = State(old.state, {**old.attributes, **{k: v for k, v in data.items() if k != "entity_id"}})
            return
        self.calls.append((service, {k: v for k, v in data.items() if k != "entity_id"}))
        if service == "set_hvac_mode":
            self.set_source(data["hvac_mode"])
        elif service == "set_fan_mode":
            self.set_source(fan_mode=data["fan_mode"])
        elif service == "set_temperature":
            self.set_source(**{k: v for k, v in data.items() if k != "entity_id"})

async def settle(hass):
    for _ in range(5):
        pending = [t for t in hass.tasks if not t.done()]
        if not pending: break
        await asyncio.gather(*pending)

def advance(minutes):
    CLOCK["now"] = CLOCK["now"] + timedelta(minutes=minutes)

async def run():
    hass = Hass(["off", "heat", "cool"])
    entry = types.SimpleNamespace(entry_id="e1", title="Plain", options={"deadband": 3},
                                  data={"climate_entity": SRC, "initial_schedule": [[{"start": 0, "heat": 68, "cool": 74, "label": "Home"}] for _ in range(7)]})
    c = controller_mod.ComfortController(hass, entry)
    hass.controller = c
    await c.async_load()
    c.async_start()
    await settle(hass)
    check("no native heat_cool -> emulation available", c.can_emulate() and not c.uses_native_heat_cool())
    check("startup write sets heat 68", hass.states_map[SRC].attributes["temperature"] == 68, hass.calls)

    hass.calls.clear()
    await c.async_set_mode("heat_cool"); await settle(hass)
    check("heat_cool picked -> emulating, device stays heat", c.emulating and hass.states_map[SRC].state == "heat")
    check("proxy shows heat_cool", c.proxy_mode() == "heat_cool")

    advance(5); hass.set_source(current_temperature=74.5); await settle(hass)
    check("74.5 (< cool+1) -> no switch", hass.states_map[SRC].state == "heat")
    hass.set_source(current_temperature=75.2); await settle(hass)
    check("75.2 but within 30 min of start -> no switch", hass.states_map[SRC].state == "heat")

    advance(30); hass.calls.clear(); c._changeover_tick(None); await settle(hass)
    s = hass.states_map[SRC]
    check("after 30 min -> switched to cool", s.state == "cool", hass.calls)
    check("cool set point written (74)", s.attributes["temperature"] == 74, hass.calls)
    check("still emulating after our own switch", c.emulating)

    # Device later reports the cool set point it had stored (stale), within grace of the mode change.
    advance(1); hass.set_source(temperature=78); await settle(hass)
    check("stale stored set point after switch is not a hold", c.hold is None)

    advance(10); hass.set_source(current_temperature=66.5); await settle(hass)
    check("66.5 within 30 min of last switch -> no switch", hass.states_map[SRC].state == "cool")
    advance(25); c._changeover_tick(None); await settle(hass)
    check("after dwell, 66.5 <= heat-1 -> switched to heat", hass.states_map[SRC].state == "heat")
    check("heat set point written (68)", hass.states_map[SRC].attributes["temperature"] == 68)

    # Someone turns it off at the wall.
    advance(5); hass.set_source("off"); await settle(hass)
    check("mode changed at the wall -> emulation stops", not c.emulating and c.proxy_mode() == "off")

    # turn back on via our entity with last_active_mode = heat_cool
    check("last active mode remembered as heat_cool", c.last_active_mode == "heat_cool", c.last_active_mode)

    # Manual set point change at the wall in heat mode (well after any mode change) -> hold.
    await c.async_set_mode("heat"); await settle(hass)
    advance(5); hass.set_source(temperature=70); await settle(hass)
    check("wall set point change -> hold 70/74", c.hold is not None and (c.hold.heat, c.hold.cool) == (70, 74),
          c.hold and (c.hold.heat, c.hold.cool))

    # Native thermostat: heat_cool passes straight through.
    hass2 = Hass(["off", "heat", "cool", "heat_cool"])
    c2 = controller_mod.ComfortController(hass2, entry); hass2.controller = c2
    await c2.async_load(); c2.async_start(); await settle(hass2)
    await c2.async_set_mode("heat_cool"); await settle(hass2)
    st = hass2.states_map[SRC]
    check("native thermostat -> real heat_cool, not emulated", st.state == "heat_cool" and not c2.emulating)
    check("native heat_cool gets low/high 68/74", (st.attributes.get("target_temp_low"), st.attributes.get("target_temp_high")) == (68, 74))

    # Forced emulation on a native thermostat.
    entry3 = types.SimpleNamespace(**{**entry.__dict__, "options": {"deadband": 3, "force_heat_cool_emulation": True}})
    hass3 = Hass(["off", "heat", "cool", "heat_cool"])
    c3 = controller_mod.ComfortController(hass3, entry3); hass3.controller = c3
    await c3.async_load(); c3.async_start(); await settle(hass3)
    await c3.async_set_mode("heat_cool"); await settle(hass3)
    check("forced emulation on native thermostat", c3.emulating and hass3.states_map[SRC].state in ("heat", "cool"))


    # --- Reported case: Heat/Cool on the cooling side, room 70, raise heat to 71 right away.
    hass4 = Hass(["off", "heat", "cool"])
    hass4.states_map[SRC] = State("cool", {**hass4.states_map[SRC].attributes, "current_temperature": 72})
    c4 = controller_mod.ComfortController(hass4, entry); hass4.controller = c4
    await c4.async_load(); c4.async_start(); await settle(hass4)
    await c4.async_set_mode("heat_cool"); await settle(hass4)
    check("starts on cooling side (72 between 68 and 74, was cool)", c4.emulating and hass4.states_map[SRC].state == "cool")
    advance(2); hass4.set_source(current_temperature=70); await settle(hass4)
    check("drift to 70 alone doesn't switch (not past heat 68)", hass4.states_map[SRC].state == "cool")
    hass4.calls.clear()
    await c4.async_set_hold(heat=71, changed="heat"); await settle(hass4)
    s4 = hass4.states_map[SRC]
    check("raising heat to 71 above room 70 switches to heat immediately", s4.state == "heat", hass4.calls)
    check("heat 71 written after the switch", s4.attributes["temperature"] == 71, hass4.calls)
    check("no wasted cool write before switching", not any(sv == "set_temperature" and d.get("temperature") == 74 for sv, d in hass4.calls), hass4.calls)
    # Drift right after still respects margin + minimum time.
    advance(5); hass4.set_source(current_temperature=75.5); await settle(hass4)
    check("drift to 75.5 within 30 min of the switch -> stays heat", hass4.states_map[SRC].state == "heat")
    # A schedule change is a set point change too: new week with cool 72 while room is 75.5.
    advance(1)
    await c4.async_resume(); await settle(hass4)
    await c4.async_set_schedule([[{"start": 0, "heat": 66, "cool": 72, "label": "Home"}] for _ in range(7)]); await settle(hass4)
    check("schedule change below room temp switches to cool immediately", hass4.states_map[SRC].state == "cool")
    check("cool 72 written", hass4.states_map[SRC].attributes["temperature"] == 72)

    # --- Per-block mode and fan ("use current" = None).
    CLOCK["now"] = datetime(2026, 9, 24, 7, 0, tzinfo=TZ).astimezone(timezone.utc)
    blocks = [{"start": 0, "heat": 65, "cool": 70, "label": "Sleep"},
              {"start": 480, "heat": 68, "cool": 74, "label": "Day", "mode": "cool", "fan": "Circulation"},
              {"start": 1020, "heat": 69, "cool": 73, "label": "Eve", "fan": "Low"}]
    entry5 = types.SimpleNamespace(entry_id="e5", title="Modes", options={"deadband": 3},
                                   data={"climate_entity": SRC, "initial_schedule": [blocks for _ in range(7)]})
    h5 = Hass(["off", "heat", "cool"])
    h5.states_map[SRC] = State("heat", {**h5.states_map[SRC].attributes,
                                        "fan_modes": ["Auto low", "Low", "Circulation"], "fan_mode": "Auto low"})
    c5 = controller_mod.ComfortController(h5, entry5); h5.controller = c5
    await c5.async_load(); c5.async_start(); await settle(h5)
    src = lambda: h5.states_map[SRC]
    check("restart mid-block doesn't touch mode/fan", src().state == "heat" and src().attributes["fan_mode"] == "Auto low")
    CLOCK["now"] = datetime(2026, 9, 24, 8, 0, 1, tzinfo=TZ).astimezone(timezone.utc)
    c5._on_timer(None); await settle(h5)
    check("8:00 block sets mode Cool", src().state == "cool", src().state)
    check("8:00 block sets fan Circulation", src().attributes["fan_mode"] == "Circulation")
    check("cool set point 74 written for the new mode", src().attributes["temperature"] == 74, src().attributes.get("temperature"))
    CLOCK["now"] = datetime(2026, 9, 24, 9, 0, tzinfo=TZ).astimezone(timezone.utc)
    h5.set_source("heat"); await settle(h5)
    CLOCK["now"] = datetime(2026, 9, 24, 12, 0, tzinfo=TZ).astimezone(timezone.utc)
    c5._on_timer(None); await settle(h5)
    check("manual mode change mid-block sticks (timer without a new block)", src().state == "heat")
    CLOCK["now"] = datetime(2026, 9, 24, 17, 0, 1, tzinfo=TZ).astimezone(timezone.utc)
    c5._on_timer(None); await settle(h5)
    check("17:00 'use current' mode leaves Heat alone", src().state == "heat")
    check("17:00 block sets fan Low", src().attributes["fan_mode"] == "Low")
    CLOCK["now"] = datetime(2026, 9, 24, 17, 30, tzinfo=TZ).astimezone(timezone.utc)
    await c5.async_set_hold(heat=71, changed="heat", duration="indefinite"); await settle(h5)
    CLOCK["now"] = datetime(2026, 9, 25, 8, 0, 1, tzinfo=TZ).astimezone(timezone.utc)
    c5._on_timer(None); await settle(h5)
    check("during a hold, the next block doesn't change mode", src().state == "heat" and c5.hold is not None)
    await c5.async_resume(); await settle(h5)
    check("resume applies the current block's mode and fan", src().state == "cool" and src().attributes["fan_mode"] == "Circulation")
    edited = [[dict(b) for b in blocks] for _ in range(7)]
    for day in edited: day[1]["mode"] = "heat"
    await c5.async_set_schedule(edited); await settle(h5)
    check("saving a new mode for the running block applies it now", src().state == "heat")
    bad = [[dict(b) for b in blocks] for _ in range(7)]; bad[0][1]["fan"] = "Turbo"
    try:
        await c5.async_set_schedule(bad); check("unknown fan mode rejected", False)
    except ValueError as err:
        check("unknown fan mode rejected (" + str(err) + ")", True)
    sched = sys.modules["cs.schedule"]
    wk = sched.week_from_json(edited, 3)
    check("mode/fan survive a save round trip", wk[0][1].mode == "heat" and wk[0][1].fan == "Circulation" and wk[0][0].mode is None)
    same_but_mode = [[{"start": 0, "heat": 68, "cool": 74, "label": "X"}, {"start": 600, "heat": 68, "cool": 74, "label": "X", "mode": "cool"}] for _ in range(7)]
    wk2 = sched.week_from_json(same_but_mode, 3)
    nxt = sched.next_change(wk2, datetime(2026, 9, 24, 9, 0, tzinfo=TZ))
    check("a block that only changes the mode still counts as a change", nxt is not None and nxt[1].mode == "cool")

    # --- Runtime statistics.
    rt_mod = sys.modules["cs.runtime"]
    CLOCK["now"] = datetime(2026, 9, 24, 23, 30, tzinfo=TZ).astimezone(timezone.utc)
    tr = rt_mod.RuntimeTracker()
    tr.update(State("heat", {"hvac_action": "heating"}))
    CLOCK["now"] = datetime(2026, 9, 25, 0, 30, tzinfo=TZ).astimezone(timezone.utc)
    tr.accrue()
    check("run across midnight split 30/30 min", tr.days.get("2026-09-24", {}).get("heat") == 1800 and tr.days.get("2026-09-25", {}).get("heat") == 1800, tr.days)
    tr.update(State("heat", {"hvac_action": "idle"}))
    CLOCK["now"] = datetime(2026, 9, 25, 14, 0, tzinfo=TZ).astimezone(timezone.utc)
    tr.update(State("cool", {"hvac_action": "cooling"}))
    CLOCK["now"] = datetime(2026, 9, 25, 15, 15, tzinfo=TZ).astimezone(timezone.utc)
    tr.update(State("cool", {"hvac_action": "idle"}))
    sh, sc = tr.summary("heat"), tr.summary("cool")
    check("today heat 0.5h / cool 1.25h", sh["today"] == 0.5 and sc["today"] == 1.25, (sh, sc))
    check("yesterday heat 0.5h", sh["yesterday"] == 0.5, sh)
    check("last 7 days heat 1h", sh["last_7_days"] == 1.0, sh)
    check("idle time isn't counted", tr.days["2026-09-25"]["heat"] == 1800)
    daily = tr.daily(3)
    check("daily list oldest-first, zero-filled, today last", [d["date"] for d in daily] == ["2026-09-23", "2026-09-24", "2026-09-25"] and daily[0]["heat"] == 0 and daily[2]["cool"] == 1.25, daily)
    tr2 = rt_mod.RuntimeTracker(); tr2.load(tr.dump())
    check("save/load round trip", tr2.summary("cool")["today"] == 1.25)
    old = rt_mod.RuntimeTracker(); old.load({"days": {"2024-01-01": {"heat": 99, "cool": 0}}})
    old.update(State("heat", {"hvac_action": "heating"})); CLOCK["now"] = CLOCK["now"] + timedelta(minutes=1); old.accrue()
    check("days older than ~13 months are pruned", "2024-01-01" not in old.days)
    # Through the controller: thermostat state changes feed the tracker.
    h6 = Hass(["off", "heat", "cool"])
    c6 = controller_mod.ComfortController(h6, types.SimpleNamespace(**{**entry.__dict__, "entry_id": "e6"})); h6.controller = c6
    await c6.async_load(); c6.async_start(); await settle(h6)
    h6.set_source(hvac_action="heating"); advance(20)
    c6._changeover_tick(None)
    check("controller accrues 20 min of heating", abs(c6.runtime.summary("heat")["today"] - 0.33) < 0.01, c6.runtime.summary("heat"))
    h6.set_source(hvac_action="idle"); advance(20); c6._changeover_tick(None)
    check("stops counting when idle", abs(c6.runtime.summary("heat")["today"] - 0.33) < 0.01)

    # --- Battery / humidity sensors found on the thermostat's device.
    er_mod = sys.modules["homeassistant.helpers.entity_registry"]
    E = lambda eid, dom, odc=None, dis=None: types.SimpleNamespace(entity_id=eid, domain=dom, device_class=None, original_device_class=odc, disabled_by=dis, device_id="dev1")
    class Reg2:
        def async_get(self, eid): return E(eid, "climate") if eid == SRC else None
    er_mod.async_get = lambda hass: Reg2()
    er_mod.async_entries_for_device = lambda reg, dev: [E(SRC, "climate"), E("sensor.t_temp", "sensor", "temperature"),
        E("sensor.t_batt_old", "sensor", "battery", "user"), E("sensor.t_batt", "sensor", "battery"), E("sensor.t_hum", "sensor", "humidity")]
    h7 = Hass(["off", "heat", "cool"])
    h7.states_map["sensor.t_batt"] = State("15", {})
    c7 = controller_mod.ComfortController(h7, types.SimpleNamespace(**{**entry.__dict__, "entry_id": "e7"})); h7.controller = c7
    await c7.async_load(); c7.async_start(); await settle(h7)
    check("battery sensor found on the same device (disabled one skipped)", c7.battery_entity == "sensor.t_batt", c7.battery_entity)
    check("humidity sensor found on the same device", c7.humidity_entity == "sensor.t_hum", c7.humidity_entity)
    check("battery level read as a number", c7.battery_level() == 15.0, c7.battery_level())
    h7.states_map["sensor.t_batt"] = State("unavailable", {})
    check("unavailable battery -> None", c7.battery_level() is None)

    # --- Last finished run (for the thermostat card subtitle).
    tr3 = rt_mod.RuntimeTracker()
    tr3.update(State("heat", {"hvac_action": "heating"})); advance(15)
    check("no last run while the first run is going", tr3.last_run is None)
    tr3.update(State("heat", {"hvac_action": "idle"}))
    check("last run recorded when heating stops", tr3.last_run and tr3.last_run["kind"] == "heat" and tr3.last_run["end"] == CLOCK["now"].isoformat(), tr3.last_run)
    tr4 = rt_mod.RuntimeTracker(); tr4.load(tr3.dump())
    check("last run survives save/load", tr4.last_run == tr3.last_run)

    # --- Runtime by week and month, and like-for-like comparisons (Wed 2026-09-23).
    saved_now = CLOCK["now"]
    CLOCK["now"] = datetime(2026, 9, 23, 12, 0, tzinfo=TZ).astimezone(timezone.utc)
    tr5 = rt_mod.RuntimeTracker()
    tr5.load({"days": {
        "2026-09-21": {"heat": 3600, "cool": 0}, "2026-09-22": {"heat": 3600, "cool": 0}, "2026-09-23": {"heat": 3600, "cool": 1800},
        "2026-09-15": {"heat": 7200, "cool": 0}, "2026-09-18": {"heat": 0, "cool": 3600},
        "2026-08-10": {"heat": 3600, "cool": 0}, "2026-08-30": {"heat": 3600, "cool": 0},
    }})
    wk5, mo5, cmp5 = tr5.weekly(12), tr5.monthly(12), tr5.compare()
    check("12 weeks, Monday start, current last", len(wk5) == 12 and wk5[-1]["start"] == "2026-09-21" and wk5[-2]["start"] == "2026-09-14", wk5[-2:])
    check("week totals", wk5[-1]["heat"] == 3 and wk5[-1]["cool"] == 0.5 and wk5[-2]["heat"] == 2 and wk5[-2]["cool"] == 1, wk5[-2:])
    check("12 months, current last", len(mo5) == 12 and mo5[-1]["start"] == "2026-09-01" and mo5[-2]["start"] == "2026-08-01" and mo5[0]["start"] == "2025-10-01", [m["start"] for m in mo5])
    check("month totals", mo5[-1]["heat"] == 5 and mo5[-2]["heat"] == 2, mo5[-2:])
    check("compare week: so far vs last week to the same weekday", cmp5["week"] == {"heat": 3, "cool": 0.5, "prev_heat": 2, "prev_cool": 0, "hdd": 0, "cdd": 0, "prev_hdd": 0, "prev_cdd": 0, "complete": True}, cmp5["week"])
    check("compare month: so far vs last month to the same day", cmp5["month"]["heat"] == 5 and cmp5["month"]["prev_heat"] == 1, cmp5["month"])
    check("compare day: last 7 days vs the 7 before", cmp5["day"] == {"heat": 3, "cool": 1.5, "prev_heat": 2, "prev_cool": 0, "hdd": 0, "cdd": 0, "prev_hdd": 0, "prev_cdd": 0, "complete": True}, cmp5["day"])
    CLOCK["now"] = datetime(2026, 3, 31, 12, 0, tzinfo=TZ).astimezone(timezone.utc)
    tr6 = rt_mod.RuntimeTracker(); tr6.load({"days": {"2026-02-28": {"heat": 3600, "cool": 0}, "2026-03-01": {"heat": 1800, "cool": 0}}})
    check("Mar 31 compares to all of Feb (shorter month)", tr6.compare()["month"]["prev_heat"] == 1, tr6.compare()["month"])
    # Tracking started recently: earlier stretches are "no data", not "didn't run".
    CLOCK["now"] = datetime(2026, 9, 23, 12, 0, tzinfo=TZ).astimezone(timezone.utc)
    tr7 = rt_mod.RuntimeTracker()
    tr7.update(State("cool", {"hvac_action": "cooling"}))
    check("tracking start date set on first update", tr7.since == "2026-09-23", tr7.since)
    check("no comparison history yet", not any(v["complete"] for v in tr7.compare().values()), tr7.compare())
    tr8 = rt_mod.RuntimeTracker(); tr8.load(tr7.dump())
    check("tracking start date survives save/load", tr8.since == "2026-09-23", tr8.since)
    tr9 = rt_mod.RuntimeTracker(); tr9.load({"days": {"2026-09-14": {"heat": 0, "cool": 60}}, "since": "2026-09-13"})
    c9 = tr9.compare()
    check("complete only once tracked for the whole earlier stretch", c9["week"]["complete"] and not c9["day"]["complete"] and not c9["month"]["complete"], c9)
    CLOCK["now"] = saved_now

    # --- Label colors saved with the schedule.
    sched_mod = sys.modules["cs.schedule"]
    await c7.async_set_schedule(sched_mod.week_to_json(c7.week), {"Home": "#2e9e6b", "Unused": "#000000"})
    check("label colors saved (upper-cased, unused labels dropped)", c7.label_colors == {"Home": "#2E9E6B"}, c7.label_colors)
    await c7.async_set_schedule(sched_mod.week_to_json(c7.week))
    check("colors kept when not sent", c7.label_colors == {"Home": "#2E9E6B"}, c7.label_colors)
    try:
        await c7.async_set_schedule(sched_mod.week_to_json(c7.week), {"Home": "red"}); check("rejects a non-hex color", False)
    except ValueError:
        check("rejects a non-hex color", True)
    check("colors saved to storage", c7._data_to_save().get("label_colors") == {"Home": "#2E9E6B"})

    await run_health()
    await run_features()
    await run_controller_pass2()
    await run_packet16()
    await run_packet19()
    await run_packet18()
    await run_packet20()
    await run_packet21()
    await run_packet22()
    await run_packet23()
    await run_window_open_delay()
    await run_failed_mode_writes()
    await run_rounding_coolonly()
    await run_planning_pass1()
    await run_unit_change()
    await run_echo_and_picks()
    await run_packet09()


# --- Packet 08: a rounded value is only in place as an echo, owed picks, followers after the main, pauses.
async def run_echo_and_picks():
    import logging
    saved_now = CLOCK["now"]
    F = "climate.f2"
    day71 = [{"start": 0, "heat": 71, "cool": 80, "label": "Home"}]
    def mode_of(h, e=SRC): return str(h.states_map[e].state)
    def sends(h, e=None): return [d for s, d in h.calls if s == "set_temperature" and d.get("entity_id") == e]
    def follower(state="heat", temp=60):
        return State(state, {"hvac_modes": ["off", "heat", "cool"], "temperature": temp, "min_temp": 40, "max_temp": 95})
    def follower_reports(h, c, **attrs):
        old = h.states_map[F]; new = State(old.state, {**old.attributes, **attrs}); h.states_map[F] = new
        c._window_device_changed(Event({"entity_id": F, "old_state": old, "new_state": new}))
    async def quiet(h, c, times=6):
        for i in range(times):
            advance(10); h.set_source(current_temperature=66 + i % 2 * 0.1); c._resync(None)
            await asyncio.gather(*h.tasks, return_exceptions=True); await settle(h)
    def cloud(h):  # fail / hold back / lose the answer of the main thermostat's mode and fan calls
        down = {"mode": False, "fan": False, "lost": False, "late": None, "gate": None, "drop": 0, "writes": [], "fans": []}
        real = h._call
        async def call(domain, service, data, blocking=False, return_response=False):
            if data.get("entity_id") == SRC and service == "set_hvac_mode":
                down["writes"].append(data["hvac_mode"])
                if down["gate"] is not None: await down["gate"].wait()
                if down["mode"]: raise HomeAssistantError("cloud API error")
                if down["late"] is not None:
                    down["late"].append(data["hvac_mode"]); raise TimeoutError("no reply yet")
                if down["lost"]:
                    await real(domain, service, data, blocking, return_response); raise TimeoutError("no reply")
            if data.get("entity_id") == SRC and service == "set_fan_mode":
                down["fans"].append(data["fan_mode"])
                if down["fan"]: raise HomeAssistantError("cloud API error")
            if data.get("entity_id") == SRC and service == "set_temperature" and down["drop"]:
                down["drop"] -= 1; return
            return await real(domain, service, data, blocking, return_response)
        h.services.async_call = call
        return down
    async def user(h, coro):
        try:
            await coro; ok = True
        except (HomeAssistantError, TimeoutError):
            ok = False
        await settle(h); return ok
    class Cap(logging.Handler):
        def __init__(self): super().__init__(logging.WARNING); self.lines = []
        def emit(self, record): self.lines.append(record.getMessage())
    cap = Cap(); logging.getLogger("cs.controller").addHandler(cap)

    # R2A-1: a wall change one rounding step from the plan is not the echo of our write.
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make(schedule=day71, entry_id="e8a")
    advance(30); h.set_source(temperature=72); await settle(h)
    check("R2A-1: (setup) 72 at the wall is a hold", c.hold is not None and c.hold.heat == 72, c.hold)
    advance(60); await c.async_resume(); await settle(h); await quiet(h, c, 2)
    check("R2A-1: after Resume the plan's 71 is written back over the wall's 72", temp_of(h) == 71, temp_of(h))
    # R2A-4: a dropped write whose old value happens to be a rounded form.
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make(schedule=day71, entry_id="e8b")
    down = cloud(h)
    await c.async_set_hold(heat=72, changed="heat"); await settle(h)
    advance(30); down["drop"] = 1
    await c.async_set_hold(heat=71, changed="heat"); await settle(h); await quiet(h, c, 3)
    check("R2A-4: a dropped write is sent again although the old value rounds to it", temp_of(h) == 71, temp_of(h))
    # A thermostat that already showed the rounded form: the usual repeats, then quiet, no warning.
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make(schedule=day71, entry_id="e8c")
    async def keeps_72(domain, service, data, blocking=False, return_response=False):
        h.calls.append((service, dict(data)))
    h.services.async_call = keeps_72
    h.states_map[SRC] = State("heat", {**h.states_map[SRC].attributes, "temperature": 72}); c._expected = {}; h.calls.clear(); cap.lines.clear()
    await quiet(h, c, 8)
    check("R2A-4: ...it showed the rounded value all along: repeats, then left alone without a warning",
          len([1 for s, d in h.calls if s == "set_temperature"]) == 3 and not cap.lines, (h.calls, cap.lines))
    # An echo that arrives after the write stays the echo (grace over), until something else is reported.
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make(schedule=day71, entry_id="e8d")
    real = h._call
    async def rounds(domain, service, data, blocking=False, return_response=False):
        if service == "set_temperature" and "entity_id" in data and data["entity_id"] == SRC:
            h.calls.append((service, dict(data))); h.set_source(temperature=72); return
        return await real(domain, service, data, blocking, return_response)
    h.services.async_call = rounds
    h.states_map[SRC] = State("heat", {**h.states_map[SRC].attributes, "temperature": 60}); c._expected = {}; h.calls.clear()
    await quiet(h, c)
    check("R2A-1: a rounded echo of the write is still in place", len([1 for s, d in h.calls if s == "set_temperature"]) == 1 and temp_of(h) == 72, h.calls)

    # The same for a follower.
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make({"follower_entities": [F]}, schedule=day71, states={F: follower()}, entry_id="e8e")
    advance(5); follower_reports(h, c, temperature=72); await quiet(h, c, 2)
    check("R2A-1: a follower changed by one step by hand is put back", temp_of(h, F) == 71, temp_of(h, F))
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make({"follower_entities": [F]}, schedule=day71, states={F: follower()}, entry_id="e8f")
    real = h._call
    async def f_rounds(domain, service, data, blocking=False, return_response=False):
        if service == "set_temperature" and data.get("entity_id") == F:
            h.calls.append((service, dict(data))); follower_reports(h, c, temperature=72); return
        return await real(domain, service, data, blocking, return_response)
    h.services.async_call = f_rounds
    h.states_map[F] = follower(); c._follower_sent.clear(); h.calls.clear()
    await quiet(h, c)
    check("R2A-1: a follower's rounded echo is in place", len(sends(h, F)) == 1 and temp_of(h, F) == 72, sends(h, F))
    advance(5); follower_reports(h, c, temperature=73); follower_reports(h, c, temperature=72); h.calls.clear(); await quiet(h, c, 1)
    check("R2A-1: ...but not once it has reported something else in between", len(sends(h, F)) >= 1, sends(h, F))

    # R2A-2: a pick that doesn't go through leaves the block's mode owed.
    day = [{"start": 0, "heat": 60, "cool": 80, "label": "Night", "mode": "off"},
           {"start": 360, "heat": 68, "cool": 74, "label": "Day", "mode": "heat", "fan": "high"}]
    async def owed_block(entry_id, fail=("mode",), modes=("off", "heat", "cool"), options=None):
        at(2026, 9, 24, 5, 0)
        h, c, _ = await feature_make(options, schedule=day, modes=modes, entry_id=entry_id)
        h.set_source(fan_modes=["low", "high", "auto"], fan_mode="auto"); await settle(h)
        await c.async_set_mode("off"); await settle(h)
        down = cloud(h)
        for k in fail: down[k] = True
        at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(h)
        advance(5)
        return h, c, down
    h, c, down = await owed_block("e8g")
    ok = await user(h, c.async_set_mode("cool"))
    check("R2A-2: (setup) the block's Heat and the user's Cool both failed", not ok and mode_of(h) == "off" and down["writes"] == ["heat", "cool"], (ok, down["writes"]))
    down["mode"] = False; await quiet(h, c)
    check("R2A-2: a failed pick leaves the block's mode owed", mode_of(h) == "heat" and c._reapply is None, (mode_of(h), c._reapply))
    h, c, down = await owed_block("e8h")
    down["mode"] = False
    await user(h, c.async_set_mode("cool")); await quiet(h, c)
    check("R2A-2: a pick that goes through wins", mode_of(h) == "cool" and down["writes"] == ["heat", "cool"], (mode_of(h), down["writes"]))
    for fails in (False, True):
        h, c, down = await owed_block(f"e8i{fails}")
        down["mode"] = fails; down["gate"] = asyncio.Event()
        task = asyncio.ensure_future(c.async_set_mode("cool"))
        for _ in range(3): await asyncio.sleep(0)
        advance(10); c._resync(None)
        for _ in range(5): await asyncio.sleep(0)
        inflight = list(down["writes"])
        down["gate"].set()
        try:
            await task
        except HomeAssistantError:
            pass
        down["gate"] = None; await settle(h); down["mode"] = False; await quiet(h, c)
        check(f"R2A-2: no owed retry while a pick is in flight (pick fails: {fails})",
              inflight == ["heat", "cool"] and mode_of(h) == ("heat" if fails else "cool"), (inflight, down["writes"], mode_of(h)))
    h, c, down = await owed_block("e8j")
    down["mode"] = False; down["late"] = []
    await user(h, c.async_set_mode("cool"))
    advance(1); h.set_source("cool"); await settle(h); down["late"] = None; await quiet(h, c)
    check("R2A-2: a pick that raised and landed late wins", mode_of(h) == "cool" and c._reapply is None, (mode_of(h), c._reapply, down["writes"]))
    h, c, down = await owed_block("e8k", fail=("mode", "fan"))
    down["mode"] = False
    ok = await user(h, c.async_set_fan("low"))
    down["fan"] = False; await quiet(h, c)
    check("R2A-2: a failed fan pick leaves the block's fan owed", h.states_map[SRC].attributes.get("fan_mode") == "high", (h.states_map[SRC].attributes.get("fan_mode"), down["fans"]))
    at(2026, 9, 24, 5, 0)
    cool_day = [day[0], {"start": 360, "heat": 68, "cool": 74, "label": "Day", "mode": "cool"}]
    h, c, _ = await feature_make({"off_fallback_temperature": 45}, schedule=cool_day, modes=("heat", "cool"), entry_id="e8l")
    await c.async_set_mode("off"); await settle(h)
    down = cloud(h); down["mode"] = True
    at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(h)
    advance(5); h.set_source("cool")  # at the wall: virtual Off puts it back (and can't, with the cloud down)
    await asyncio.gather(*h.tasks, return_exceptions=True)
    down["mode"] = False; await quiet(h, c)
    check("R2A-2: a wall change that virtual Off reverts doesn't clear what is owed", mode_of(h) == "cool" and not c.virtual_off, (mode_of(h), c.virtual_off, c._reapply))

    # R2A-3: followers get a mode only once the main has it.
    async def off_house(entry_id, options=None):
        at(2026, 9, 24, 12, 0)
        h, c, _ = await feature_make({"follower_entities": [F], **(options or {})}, states={F: follower("off"), "binary_sensor.w": State("off", {})}, entry_id=entry_id)
        await c.async_set_mode("off"); await settle(h)
        return h, c, cloud(h)
    h, c, down = await off_house("e8m")
    down["mode"] = True
    await user(h, c.async_set_mode("cool")); await quiet(h, c, 3)
    check("R2A-3: a main mode change that fails leaves the followers where they were", mode_of(h, F) == "off", (mode_of(h, F), temp_of(h, F)))
    h, c, down = await off_house("e8n")
    down["lost"] = True
    await user(h, c.async_set_mode("cool")); await quiet(h, c, 1)
    check("R2A-3: ...one that landed but raised takes them along", (mode_of(h, F), temp_of(h, F)) == ("cool", 74), (mode_of(h, F), temp_of(h, F)))
    h, c, down = await off_house("e8o")
    down["late"] = []
    await user(h, c.async_set_mode("cool"))
    check("R2A-3: ...(not before it lands)", mode_of(h, F) == "off", mode_of(h, F))
    advance(1); h.set_source("cool"); await settle(h)
    check("R2A-3: ...and so does a late landing", (mode_of(h, F), temp_of(h, F)) == ("cool", 74), (mode_of(h, F), temp_of(h, F)))
    h, c, down = await off_house("e8p")
    real = h.services.async_call
    async def f_times_out(domain, service, data, blocking=False, return_response=False):
        if data.get("entity_id") == F and service == "set_hvac_mode": raise TimeoutError("follower")
        return await real(domain, service, data, blocking, return_response)
    h.services.async_call = f_times_out
    ok = await user(h, c.async_set_mode("cool"))
    check("R2A-3: a follower that times out doesn't fail the main's change", ok and mode_of(h) == "cool" and temp_of(h) == 74, (ok, mode_of(h), temp_of(h)))
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make({"follower_entities": [F], "window_entities": ["binary_sensor.w"], "window_delay": 0},
                                 states={F: follower(), "binary_sensor.w": State("off", {})}, entry_id="e8q")
    down = cloud(h); down["mode"] = True
    h.states_map["binary_sensor.w"] = State("on", {}); c._update_windows()
    await asyncio.gather(*h.tasks, return_exceptions=True)
    check("R2A-3: a window pause turns the followers off although the main's Off fails", mode_of(h, F) == "off", mode_of(h, F))

    # R2A-5: a block that began while unavailable is part of what a pause comes back to.
    day = [{"start": 0, "heat": 68, "cool": 74, "label": "A", "mode": "off"}, {"start": 840, "heat": 68, "cool": 74, "label": "B", "mode": "heat"}]
    at(2026, 9, 24, 13, 50)
    h, c, _ = await feature_make({"window_entities": ["binary_sensor.w"], "window_delay": 0}, schedule=day, states={"binary_sensor.w": State("off", {})}, entry_id="e8r")
    await c.async_set_mode("off"); await settle(h)
    h.set_source("unavailable"); await settle(h)
    at(2026, 9, 24, 14, 0, 1); c._on_timer(None); await settle(h)
    at(2026, 9, 24, 14, 20); h.states_map["binary_sensor.w"] = State("on", {}); c._update_windows(); await settle(h)
    at(2026, 9, 24, 14, 23); h.set_source("off"); await settle(h)
    at(2026, 9, 24, 14, 26); await c.async_set_mode("off"); await settle(h)
    at(2026, 9, 24, 14, 40); h.states_map["binary_sensor.w"] = State("off", {}); c._update_windows(); await settle(h)
    await quiet(h, c, 2)
    check("R2A-5: the user's Off picked in the pause wins over a block from before it", mode_of(h) == "off", mode_of(h))

    # ...and followers that were off only because the main was come back on with it.
    at(2026, 9, 24, 13, 50)
    h, c, _ = await feature_make({"follower_entities": [F], "window_entities": ["binary_sensor.w"], "window_delay": 0}, schedule=day,
                                 states={F: follower(), "binary_sensor.w": State("off", {})}, entry_id="e8t")
    await c.async_set_mode("off"); await settle(h)
    h.set_source("unavailable"); await settle(h)
    at(2026, 9, 24, 14, 0, 1); c._on_timer(None); await settle(h)
    at(2026, 9, 24, 14, 20); h.states_map["binary_sensor.w"] = State("on", {}); c._update_windows(); await settle(h)
    at(2026, 9, 24, 14, 23); h.set_source("off"); await settle(h)
    at(2026, 9, 24, 14, 40); h.states_map["binary_sensor.w"] = State("off", {}); c._update_windows(); await settle(h)
    check("R2A-5: a follower off with the main follows the block's Heat after the pause", (mode_of(h), mode_of(h, F)) == ("heat", "heat"), (mode_of(h), mode_of(h, F)))

    # R2A-6: the mode last seen follows a card pick that needs nothing from the device.
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make({"window_entities": ["binary_sensor.w"], "window_delay": 0}, states={"binary_sensor.w": State("off", {})}, entry_id="e8s")
    advance(10); await c.async_set_mode("heat_cool"); await settle(h)
    advance(2); h.set_source("unavailable"); await settle(h)
    advance(5); h.states_map["binary_sensor.w"] = State("on", {}); c._update_windows(); await settle(h)
    check("R2A-6: a pause starting while unreachable remembers the Heat/Cool just picked", c._window_restore["mode"] == "heat_cool", c._window_restore)

    logging.getLogger("cs.controller").removeHandler(cap)
    CLOCK["now"] = saved_now


# --- Packet 23: a reconfigured entry (new source thermostat) starts without the old thermostat's stored state.
async def run_packet23():
    CC = controller_mod.ComfortController
    old = {"last_active_mode": "cool", "emulate_heat_cool": True, "range_seen": True, "virtual_off": True,
           "schedule_enabled": False}
    async def loaded(marked):
        hass = Hass(["off", "heat", "cool"]); hass.apply_updates = True
        data = {"climate_entity": SRC, "initial_schedule": [[{"start": 0, "heat": 68, "cool": 74, "label": "Home"}] for _ in range(7)]}
        if marked: data["source_changed"] = True
        entry = types.SimpleNamespace(entry_id="p23", title="Feat", options={"deadband": 3, "off_fallback_temperature": 45}, data=data)
        c = CC(hass, entry); hass.controller = c
        async def load(): return dict(old)
        c._store.async_load = load
        await c.async_load()
        return hass, c, entry
    hass, c, entry = await loaded(False)
    check("P4B-4: (setup) without a source change the stored mode state loads",
          (c.last_active_mode, c.emulating, c._range_seen) == ("cool", True, True), (c.last_active_mode, c.emulating, c._range_seen))
    hass, c, entry = await loaded(True)
    check("P4B-4: after a source change the old thermostat's mode, emulation, range and virtual Off are forgotten",
          (c.last_active_mode, c.emulating, c._range_seen, c.virtual_off) == (None, False, False, False),
          (c.last_active_mode, c.emulating, c._range_seen, c.virtual_off))
    check("P4B-4: ...the schedule's own settings are kept", c.schedule_enabled is False, c.schedule_enabled)
    check("P4B-4: ...and the marker is cleared from the entry so the next load keeps its state", "source_changed" not in entry.data, entry.data)


# --- Health: "not heating / not cooling" warnings, driven through the real controller.
async def health_make(temp=68, sp=70, options=None):
    hass = Hass(["off", "heat", "cool"])
    entry = types.SimpleNamespace(entry_id="h1", title="Test", options={"deadband": 3, **(options or {})},
        data={"climate_entity": SRC, "initial_schedule": [[{"start": 0, "heat": sp, "cool": 76, "label": "Home"}] for _ in range(7)]})
    c = controller_mod.ComfortController(hass, entry); hass.controller = c
    sent = []
    c.async_send_notification = lambda t, m: sent.append(t)
    await c.async_load(); c.async_start(); await settle(hass)
    hass.set_source(current_temperature=temp, hvac_action="idle"); await settle(hass)
    return hass, c, sent

def health_step(hass, c, minutes, **attrs):
    """Let `minutes` pass with a health tick each minute, then change the thermostat."""
    for _ in range(minutes):
        advance(1); c.health._tick(None)
    if attrs: hass.set_source(**attrs)

async def health_cool(temp):
    hass, c, sent = await health_make(temp)
    hass.set_source(state="cool", hvac_action="cooling"); await settle(hass); sent.clear()
    return hass, c, sent

async def run_health():
    saved_now = CLOCK["now"]
    hass, c, sent = await health_make(68)
    hass.set_source(hvac_action="heating")
    health_step(hass, c, 10, current_temperature=69); health_step(hass, c, 10, current_temperature=70); health_step(hass, c, 2, hvac_action="idle")
    check("health: normal heat run, no alerts", sent == [], sent)

    hass, c, sent = await health_make(68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 50)
    check("health: heating 50 min flat raises no_progress", c.health.problem == "no_progress" and len(sent) == 1, sent)

    # Whole-degree sensor: one tick the wrong way before the heat arrives is a normal cycle.
    hass, c, sent = await health_make(69)
    hass.set_source(hvac_action="heating")
    health_step(hass, c, 11, current_temperature=68); health_step(hass, c, 9, current_temperature=69)
    health_step(hass, c, 10, current_temperature=70); health_step(hass, c, 1, hvac_action="idle")
    check("health: 1° dip at 11 min that recovers, no alerts", sent == [], sent)
    hass, c, sent = await health_make(69)
    hass.set_source(hvac_action="heating")
    health_step(hass, c, 6, current_temperature=68); health_step(hass, c, 14, current_temperature=69); health_step(hass, c, 10, current_temperature=70)
    check("health: 1° dip at 6 min, back by 20 min, no alerts", sent == [], sent)

    # Outside the band: room 2° over the set point (76) and drifting further.
    hass, c, sent = await health_cool(78)
    health_step(hass, c, 15, current_temperature=79); health_step(hass, c, 10)
    check("health: AC 1° warmer, still after 10 more min: no wrong_way yet", c.health.problem is None, c.health.problem)
    health_step(hass, c, 1)
    check("health: ...and wrong_way once it lasts longer than 10 min", c.health.problem == "wrong_way" and len(sent) == 1, sent)

    # Documented: AC holding a hot room flat this long is flagged.
    hass, c, sent = await health_cool(78)
    health_step(hass, c, 70)
    check("health: AC flat 70 min raises no_progress", c.health.problem == "no_progress", sent)

    # Clearing.
    hass, c, sent = await health_make(68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 50); health_step(hass, c, 1, hvac_action="idle")
    health_step(hass, c, 360)
    check("health: idle below the set point keeps the warning", c.health.problem == "no_progress", c.health.problem)
    hass.set_source(state="off"); await settle(hass)
    check("health: turning the system off clears it", c.health.problem is None and len(sent) == 2, sent)

    hass, c, sent = await health_make(68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 50); health_step(hass, c, 5, hvac_action="idle")
    health_step(hass, c, 30, current_temperature=70)
    check("health: idle with the room at the set point clears it", c.health.problem is None, c.health.problem)

    hass, c, sent = await health_make(68.5)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 50); health_step(hass, c, 5, hvac_action="idle")
    check("health: 1.5° short of the set point, flat 50 min raises", c.health.problem == "no_progress", sent)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 8, current_temperature=69.0); health_step(hass, c, 5, hvac_action="idle")
    check("health: next run ends at the edge of the band (69.0), still flagged", c.health.problem == "no_progress" and len(sent) == 1, sent)
    health_step(hass, c, 0, current_temperature=69.5); health_step(hass, c, 10)
    check("health: ...cleared once the room is within half the band (69.5)", c.health.problem is None and sent[-1].endswith("back to normal"), sent)

    # Inside the band the room is as good as there: a dip there is never wrong_way.
    hass, c, sent = await health_make(70)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 5, current_temperature=69); health_step(hass, c, 40)
    check("health: wrong-way dip inside the band for 40 min, never raised", c.health.problem is None and sent == [], sent)
    health_step(hass, c, 0, current_temperature=68); health_step(hass, c, 1)
    check("health: ...flagged at once when it drifts out of the band", c.health.problem == "wrong_way", c.health.problem)

    # A room wiggling across the edge of the band gives one notification, not a pair per minute.
    hass, c, sent = await health_make(68.9)
    hass.set_source(hvac_action="heating")
    for _ in range(30):
        health_step(hass, c, 1, current_temperature=69.0); health_step(hass, c, 1, current_temperature=68.9)
    check("health: wiggle across the band edge, one notification", len(sent) == 1 and c.health.problem == "no_progress", sent)

    # Variable-speed heat pumps run for hours holding the room just short of the set point.
    hass, c, sent = await health_make(69.2)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 360)
    check("health: heating 6 h flat 0.8° under the set point, no alerts", c.health.problem is None and sent == [], sent)
    health_step(hass, c, 0, current_temperature=68.9); health_step(hass, c, 1)
    check("health: ...but drifting more than 1° away raises", c.health.problem == "no_progress", c.health.problem)
    hass, c, sent = await health_cool(76.8)
    health_step(hass, c, 240)
    check("health: AC 4 h flat 0.8° over the set point, no alerts", c.health.problem is None and sent == [], sent)

    # Health warnings turned off: runs are tracked, never warned about.
    ISSUES.pop("hvac_problem_h1", None)  # left open by an earlier check on the same entry id
    hass, c, sent = await health_make(68, options={"health_warnings": False})
    hass.set_source(hvac_action="heating"); health_step(hass, c, 120)
    check("health off: heating 2 h flat, no warning", c.health.problem is None and sent == [] and "hvac_problem_h1" not in ISSUES, sent)
    check("health off: the run is still tracked", c.health.run_minutes() == 120 and c.health.action == "heating", c.health.as_dict())
    hass, c, sent = await health_cool(75)
    c.entry.options = {**c.entry.options, "health_warnings": False}
    health_step(hass, c, 15, current_temperature=77); health_step(hass, c, 20)
    check("health off: the wrong way isn't warned about either", c.health.problem is None and sent == [], sent)

    hass, c, sent = await health_make(68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 50)
    health_step(hass, c, 0, current_temperature=69.5)
    check("health: progress during the run clears it", c.health.problem is None, c.health.problem)

    # A thermostat that blips to idle between updates is still one run.
    hass, c, sent = await health_make(68)
    for _ in range(3):
        hass.set_source(hvac_action="heating"); health_step(hass, c, 30); hass.set_source(hvac_action="idle"); health_step(hass, c, 1)
    check("health: 90 min of heating split by 1-min idle blips raises", c.health.problem == "no_progress", c.health.problem)
    hass, c, sent = await health_make(68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 30, hvac_action="idle")
    health_step(hass, c, 3, hvac_action="heating"); health_step(hass, c, 30)
    check("health: an idle gap over 2 min starts a new run", c.health.problem is None and c.health.run_minutes() == 30, c.health.as_dict())
    # Range-capable thermostats report target_temp_low/high as None in Heat.
    hass, c, sent = await health_make(69.5)
    hass.set_source(target_temp_low=None, target_temp_high=None); await settle(hass)
    hass.set_source(hvac_action="heating")
    health_step(hass, c, 20, current_temperature=70.0); health_step(hass, c, 30, current_temperature=70.3)
    check("health: low/high None in Heat still reads the set point", c.health.problem is None and c.health.heat_target == 70,
          (c.health.heat_target, c.health.problem))

    # A heat pump held just short of the set point for hours, then the schedule raises the target:
    # the warning clock starts at the raise, not at the start of the run.
    hass, c, sent = await health_make(67.6, sp=68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 180)
    check("health: held 0.4° under the set point for 3 h, no alerts", c.health.problem is None and sent == [], sent)
    hass.set_source(temperature=72); health_step(hass, c, 1)
    check("health: set point raised after a long run, no warning right away", c.health.problem is None and sent == [], (c.health.problem, sent))
    check("health: ...the run itself keeps its start (learning/runtime)", c.health.run_minutes() == 181, c.health.as_dict())
    health_step(hass, c, 43)
    check("health: ...still quiet inside the limit after the raise", c.health.problem is None and sent == [], (c.health.problem, sent))
    health_step(hass, c, 2)
    check("health: ...flagged once the limit passes with no progress", c.health.problem == "no_progress" and len(sent) == 1, (c.health.problem, sent))
    # Same for wrong-way: a dip that began before the raise doesn't carry over.
    hass, c, sent = await health_make(68.0, sp=68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 5, current_temperature=67.1); health_step(hass, c, 8)
    check("health: (setup) wrong-way spell under way, not yet flagged", c.health.problem is None and c.health.wrong_since is not None, (c.health.problem, c.health.wrong_since))
    hass.set_source(temperature=72); health_step(hass, c, 9)
    check("health: wrong-way spell reset by a raised set point", c.health.problem is None and c.health.wrong_since is None, (c.health.problem, c.health.wrong_since))
    # A room that never got there keeps its clock: nudging the set point up can't hide a dead furnace.
    hass, c, sent = await health_make(64, sp=68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 30)
    hass.set_source(temperature=69); health_step(hass, c, 10)
    check("health: stuck below an unreached target, still quiet at 40 min", c.health.problem is None, c.health.problem)
    hass.set_source(temperature=70); health_step(hass, c, 6)
    check("health: ...raising the target again doesn't restart the clock: flagged at the original limit",
          c.health.problem == "no_progress" and len(sent) == 1, (c.health.problem, sent))
    # AC: lowering the cool target restarts the clock the same way.
    hass, c, sent = await health_cool(76.6)
    hass.set_source(target_temp_low=None, target_temp_high=None, temperature=76.8); health_step(hass, c, 120)
    check("health: AC held 0.2° under the target for 2 h, no alerts", c.health.problem is None and sent == [], (c.health.problem, sent))
    hass.set_source(temperature=70); health_step(hass, c, 1)
    check("health: cool target lowered after a long run, no warning right away", c.health.problem is None and sent == [], (c.health.problem, sent))

    # The thermostat entity is removed (or renamed) mid-run: runtime and health stop.
    hass, c, sent = await health_make(68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 20)
    check("health: (setup) run in progress", c.health.action == "heating" and c.runtime.running, c.health.as_dict())
    old = hass.states_map[SRC]
    c._source_changed(Event({"old_state": old, "new_state": None}))
    check("health: thermostat removed ends the health run", c.health.action is None and c.health.run_minutes() == 0, c.health.as_dict())
    check("health: thermostat removed stops the runtime counter", not c.runtime.running)
    health_step(hass, c, 120)
    check("health: nothing is raised for a thermostat that is gone", c.health.problem is None and sent == [], (c.health.problem, sent))
    CLOCK["now"] = saved_now


# --- Features: vacation, presence, filter, outdoor, followers, early start, slowdown, suggestions.
def at(y, mo, d, h, mi=0, s=0):
    CLOCK["now"] = datetime(y, mo, d, h, mi, s, tzinfo=TZ).astimezone(timezone.utc)

async def feature_make(options=None, schedule=None, modes=("off", "heat", "cool"), states=None, entry_id="f1"):
    hass = Hass(list(modes))
    hass.states_map.update(states or {})
    day = schedule or [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}]
    entry = types.SimpleNamespace(entry_id=entry_id, title="Feat", options={"deadband": 3, **(options or {})},
                                  data={"climate_entity": SRC, "initial_schedule": [day for _ in range(7)]})
    c = controller_mod.ComfortController(hass, entry); hass.controller = c
    sent = []
    c.async_send_notification = lambda t, m: sent.append(t)
    await c.async_load(); c.async_start(); await settle(hass)
    return hass, c, sent

def temp_of(hass, eid=SRC):
    return hass.states_map[eid].attributes.get("temperature")

async def run_features():
    saved_now = CLOCK["now"]

    # Vacation.
    at(2026, 9, 23, 12)
    hass, c, sent = await feature_make()
    await c.async_set_hold(heat=70, changed="heat"); await settle(hass)
    end = CLOCK["now"] + timedelta(days=3)
    await c.async_set_vacation(end, 60, 82); await settle(hass)
    check("vacation now: hold cleared, 60 written", c.hold is None and c.status() == "vacation" and temp_of(hass) == 60, (c.status(), temp_of(hass)))
    await c.async_set_hold(heat=64, changed="heat"); await settle(hass)
    check("a manual change during a vacation is a hold on top", c.status() == "hold" and temp_of(hass) == 64)
    await c.async_resume(); await settle(hass)
    check("resume goes back to the vacation, not the schedule", c.status() == "vacation" and temp_of(hass) == 60, c.status())
    await c.async_pause(); await settle(hass)
    check("vacation applies while the schedule is paused", c.desired() == (60, 82, "vacation"), c.desired())
    await c.async_resume(); await settle(hass)
    saved = c._data_to_save()["vacation"]
    check("vacation saved", saved and saved["heat"] == 60 and saved["end"] == end.isoformat(), saved)
    hass2, c2, _ = await feature_make(entry_id="f1b")
    async def loader(): return {"vacation": saved}
    c2._store.async_load = loader; await c2.async_load()
    check("vacation survives a restart", c2.vacation_active() and c2.desired()[2] == "vacation")
    CLOCK["now"] = end + timedelta(seconds=1); c._on_timer(None); await settle(hass)
    check("vacation over: back to the schedule", c.vacation is None and c.status() == "schedule" and temp_of(hass) == 68, (c.status(), temp_of(hass)))
    # Starting later, with a naive (local) time.
    at(2026, 9, 23, 12)
    await c.async_set_hold(heat=71, changed="heat", duration="indefinite"); await settle(hass)
    await c.async_set_vacation(datetime(2026, 9, 26, 15, 0), 58, 85, datetime(2026, 9, 24, 8, 0)); await settle(hass)
    check("future vacation: not yet, hold stays", c.status() == "hold" and c.vacation["start"] == datetime(2026, 9, 24, 8, 0, tzinfo=TZ).astimezone(timezone.utc), c.vacation)
    at(2026, 9, 24, 8, 0, 1); c._on_timer(None); await settle(hass)
    check("vacation starts: earlier hold ends, 58 written", c.hold is None and c.status() == "vacation" and temp_of(hass) == 58, (c.status(), temp_of(hass)))
    await c.async_cancel_vacation(); await settle(hass)
    check("cancel vacation: back to the schedule", c.status() == "schedule" and temp_of(hass) == 68)
    try:
        await c.async_set_vacation(CLOCK["now"] - timedelta(hours=1), 60, 80); check("vacation ending in the past rejected", False)
    except ValueError:
        check("vacation ending in the past rejected", True)
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=1), 70, 71); await settle(hass)
    check("vacation set points kept a deadband apart", c.vacation["cool"] - c.vacation["heat"] >= 3, c.vacation)

    # Presence.
    at(2026, 9, 23, 12)
    pres = {"presence_entities": ["person.a", "person.b"], "away_heat": 62, "away_cool": 80, "away_delay": 10}
    people = {"person.a": State("home", {}), "person.b": State("not_home", {})}
    hass, c, sent = await feature_make(pres, states=people)
    check("someone home: schedule", not c.away and temp_of(hass) == 68)
    hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
    check("everyone left: waits for the delay", not c.away and c._away_unsub is not None)
    c._away_timer(None); await settle(hass)
    check("after the delay: away set points (62)", c.away and c.status() == "away" and temp_of(hass) == 62, (c.status(), temp_of(hass)))
    hass.states_map["person.b"] = State("home", {}); c._presence_changed(None); await settle(hass)
    check("someone back: schedule again", not c.away and temp_of(hass) == 68)
    hass.states_map["person.b"] = State("not_home", {}); c._presence_changed(None)
    hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); c._away_timer(None); await settle(hass)
    check("back before the delay ran out: never away", not c.away)
    hass.states_map["person.a"] = State("unavailable", {}); hass.states_map["person.b"] = State("unknown", {})
    c._presence_changed(None); await settle(hass)
    check("trackers unavailable count as home", not c.away and c._away_unsub is None)
    gone = {"person.a": State("not_home", {}), "zone.home": State("0", {})}
    hass, c, _ = await feature_make({**pres, "presence_entities": ["person.a", "zone.home"]}, states=gone, entry_id="f2")
    check("empty at a first start: the delay starts now", not c.away and c._away_unsub is not None and c._left_at == CLOCK["now"])
    c._away_timer(None); await settle(hass)
    check("...then away", c.away and temp_of(hass) == 62)
    hass.states_map["zone.home"] = State("2", {}); c._presence_changed(None); await settle(hass)
    check("zone with people in it counts as home", not c.away)
    hass, c, _ = await feature_make({"presence_entities": ["person.a"]}, states=gone, entry_id="f3")
    check("no away set points: presence does nothing", not c.away and c.away_setpoints is None)
    hass, c, _ = await feature_make(pres, states={"person.a": State("not_home", {}), "person.b": State("not_home", {})}, entry_id="f4")
    await c.async_set_hold(heat=66, changed="heat"); await settle(hass)
    check("a hold wins over away", c.status() == "hold" and temp_of(hass) == 66)

    # Filter reminder, outdoor degree-days, cost.
    at(2026, 9, 24, 8)
    hass, c, sent = await feature_make({"filter_hours": 2, "outdoor_entity": "sensor.out", "heat_cost": 0.9},
                                       states={"sensor.out": State("45", {})})
    check("filter count starts at setup", c.filter_since == "2026-09-24" and c.filter_used_hours() == 0)
    hass.set_source(hvac_action="heating")
    for _ in range(119):
        advance(1); c._changeover_tick(None)
    filter_sent = lambda: [t for t in sent if "filter" in t]
    check("filter not due at 1h59", not c.filter_due() and not filter_sent(), sent)
    for _ in range(2):
        advance(1); c._changeover_tick(None)
    check("filter due at 2h: issue and one notification", c.filter_due() and "filter_due_f1" in ISSUES and len(filter_sent()) == 1, (c.filter_used_hours(), sent))
    advance(1); c._changeover_tick(None)
    check("filter: notified once", len(filter_sent()) == 1)
    await c.async_filter_changed()
    check("filter changed: count restarts, issue gone", c.filter_used_hours() == 0 and not c.filter_due() and "filter_due_f1" not in ISSUES, c.filter_used_hours())
    hdd = c.runtime.days["2026-09-24"].get("hdd", 0)
    check("outdoor 45°F for 2h2m counts toward heating degree-days", abs(hdd - 20 * 122 / 1440) < 0.01, hdd)
    check("compare reports degree-days", c.runtime.compare()["day"]["hdd"] == round(hdd, 1), c.runtime.compare()["day"])
    check("costs: heat rate set, cool 0, currency", c.costs == {"heat": 0.9, "cool": 0.0, "currency": "USD"}, c.costs)
    hass.states_map["sensor.out"] = State("unavailable", {})
    check("unavailable outdoor sensor -> None", c.outdoor_temp() is None)
    hass, c, _ = await feature_make({"outdoor_entity": "weather.home"}, states={"weather.home": State("sunny", {"temperature": 50})}, entry_id="f5")
    check("weather entity: uses its temperature", c.outdoor_temp() == 50 and c.costs is None)

    # More thermostats on one schedule.
    at(2026, 9, 23, 12)
    f2 = State("heat", {"hvac_modes": ["off", "heat", "cool"], "temperature": 60, "min_temp": 45, "max_temp": 90})
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2", SRC]}, states={"climate.f2": f2})
    check("followers exclude the main thermostat", c.followers == ["climate.f2"])
    check("follower gets the heat set point", temp_of(hass, "climate.f2") == 68, hass.states_map["climate.f2"].attributes)
    await c.async_set_mode("cool"); await settle(hass)
    check("follower follows the mode, gets cool 74", hass.states_map["climate.f2"].state == "cool" and temp_of(hass, "climate.f2") == 74)
    hass.calls.clear()
    for _ in range(5):
        hass.states_map["climate.f2"] = State("cool", {**hass.states_map["climate.f2"].attributes, "temperature": 79})
        await c._async_write_followers(68, 74)
    n = sum(1 for sv, d in hass.calls if sv == "set_temperature" and d.get("entity_id") == "climate.f2")
    check("a follower that won't take it is sent the same thing at most 3 times", n == 3, n)
    check("writes are logged for diagnostics", any(w["entity_id"] == "climate.f2" for w in c.write_log))

    # Early start, learned from runs.
    sched = [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep"}, {"start": 390, "heat": 68, "cool": 76, "label": "Wake"}]
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make({"early_start_max": 90}, schedule=sched)
    hass.set_source(current_temperature=65); await settle(hass)
    # (a run that starts at its set point teaches nothing, so give this one a set point to climb to)
    await c.async_set_hold(heat=68, changed="heat"); await settle(hass)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 20, current_temperature=66.5, hvac_action="idle"); health_step(hass, c, 3)
    check("a finished run leaves a sample (1.5° in 20 min = 4.5°/h)", len(c.learning.samples) == 1 and c.learning.samples[0]["rate"] == 4.5, c.learning.samples)
    await c.async_resume(); await settle(hass)
    c.learning.samples = [{"t": (CLOCK["now"] - timedelta(days=i)).isoformat(), "kind": "heat", "rate": 4.0, "out": None} for i in range(5, 0, -1)]
    hass.set_source(current_temperature=65)
    at(2026, 9, 24, 5, 30); c._changeover_tick(None); await settle(hass)
    check("60 min out, 3° at 4°/h needs 45 min: not yet", c.status() == "schedule" and temp_of(hass) == 62, (c.status(), temp_of(hass)))
    at(2026, 9, 24, 5, 46); c._changeover_tick(None); await settle(hass)
    check("44 min out: Wake starts early (68)", c.status() == "early" and temp_of(hass) == 68 and c.early_info()["label"] == "Wake", (c.status(), temp_of(hass)))
    hass.set_source(current_temperature=67); at(2026, 9, 24, 6, 0); c._changeover_tick(None)
    check("stays started as the room warms", c.status() == "early")
    at(2026, 9, 24, 6, 30, 1); c._on_timer(None); await settle(hass)
    check("block begins: plain schedule again", c.status() == "schedule" and c.early_info() is None and temp_of(hass) == 68)
    hass, c, _ = await feature_make({"early_start_max": 0}, schedule=sched, entry_id="f6")
    at(2026, 9, 25, 5, 0)
    c.learning.samples = [{"t": (CLOCK["now"] - timedelta(days=i)).isoformat(), "kind": "heat", "rate": 4.0, "out": None} for i in range(5, 0, -1)]
    hass.set_source(current_temperature=60); at(2026, 9, 25, 6, 20); c._changeover_tick(None)
    check("early start off: nothing early", c.status() == "schedule")
    check("not enough samples: no lead time", c.learning.lead_minutes("cool", 3, None, 90) is None)

    # Slowdown warning, compared in similar weather.
    at(2026, 9, 24, 12)
    hass, c, sent = await feature_make(entry_id="f7")
    now = CLOCK["now"]
    def samples(days, rate, out):
        return [{"t": (now - timedelta(days=d, hours=1)).isoformat(), "kind": "heat", "rate": rate, "out": out} for d in days]
    c.learning.samples = samples(range(20, 30), 4.0, 40) + samples(range(0, 10), 2.5, 40)
    c._check_trend()
    check("heating 38% slower in the same weather: warning", "hvac_slowdown_f7_heat" in ISSUES and c.trend["heat"]["drop"] == 38 and len(sent) == 1, (c.trend, sent))
    c._check_trend()
    check("...notified once", len(sent) == 1)
    c.learning.samples = samples(range(20, 30), 4.0, 40) + samples(range(0, 10), 3.8, 40)
    c._check_trend()
    check("runs back to normal: warning cleared", "hvac_slowdown_f7_heat" not in ISSUES and not c.trend)
    c.learning.samples = samples(range(20, 30), 4.0, 45) + samples(range(0, 10), 2.5, 15)
    c._check_trend()
    check("slower in a cold snap isn't a slowdown", not c.trend, c.trend)
    c.learning.samples = samples(range(20, 30), 4.0, 40) + samples(range(0, 4), 2.5, 40)
    c._check_trend()
    check("too few recent runs: no verdict", not c.trend)
    c.learning.samples = samples(range(20, 30), 4.0, 40) + samples(range(0, 10), 2.5, 40)
    c._check_trend()
    at(2026, 10, 9, 0, 0, 1); c._midnight(None)
    check("no runs for two weeks: the warning clears at midnight", "hvac_slowdown_f7_heat" not in ISSUES and not c.trend, c.trend)
    at(2026, 9, 24, 12)
    hass, c, sent = await feature_make(entry_id="f7b")
    now = CLOCK["now"]
    c.learning.samples = samples(range(20, 30), 4.0, 40) + samples(range(0, 10), 2.5, 40)
    c._check_trend()
    c.entry.options = {**c.entry.options, "health_warnings": False}
    c._check_trend()
    check("health warnings off: an open slowdown warning clears", "hvac_slowdown_f7b_heat" not in ISSUES and not c.trend and len(sent) == 1, (c.trend, sent))
    c._check_trend()
    check("...and a slowdown isn't raised while they're off", "hvac_slowdown_f7b_heat" not in ISSUES and not c.trend and len(sent) == 1, (c.trend, sent))

    # Suggestions from repeated manual changes (Wed, Thu, Fri).
    hass, c, _ = await feature_make(entry_id="f8")
    for day in (23, 24, 25):
        at(2026, 9, day, 19); await c.async_set_hold(heat=70, changed="heat"); await c.async_resume()
    sug = c.current_suggestions()
    check("same change on 3 weekdays: set point suggestion", len(sug) == 1 and sug[0]["kind"] == "setpoint" and sug[0]["value"] == 70 and sug[0]["days"] == "weekdays", sug)
    await c.async_apply_suggestion(sug[0]["id"]); await settle(hass)
    check("applied: weekdays Home heat 70, weekend still 68", c.week[0][0].heat == 70 and c.week[4][0].heat == 70 and c.week[5][0].heat == 68)
    check("applied suggestion is gone", c.current_suggestions() == [], c.current_suggestions())
    try:
        await c.async_apply_suggestion("nope"); check("unknown suggestion rejected", False)
    except ValueError:
        check("unknown suggestion rejected", True)
    hass, c, _ = await feature_make(schedule=sched, entry_id="f9")
    for day in (23, 24, 25):
        at(2026, 9, day, 6, 0); await c.async_set_hold(heat=68, changed="heat"); await c.async_resume()
    sug = c.current_suggestions()
    check("changing to Wake's set point 30 min early, 3 times: start suggestion only", [s["kind"] for s in sug] == ["start"] and sug[0]["start"] == 360, sug)
    hass2, c2, _ = await feature_make(schedule=sched, entry_id="f10")
    c2.suggestions.load(c.suggestions.dump())
    await c2.async_dismiss_suggestion(sug[0]["id"])
    check("dismissed suggestion stays hidden", c2.current_suggestions() == [])
    await c.async_apply_suggestion(sug[0]["id"]); await settle(hass)
    check("applied: Wake starts at 6:00 on weekdays only", c.week[0][1].start == 360 and c.week[6][1].start == 390, [d[1].start for d in c.week])
    hass, c, _ = await feature_make({"suggestions": False}, entry_id="f11")
    for day in (23, 24, 25):
        at(2026, 9, day, 19); await c.async_set_hold(heat=70, changed="heat"); await c.async_resume()
    check("suggestions off: nothing logged or offered", c.current_suggestions() == [] and c.suggestions.log == [])

    async def early_changes(c, days, hour, minute, heat=68):
        for day in days:
            at(2026, 9, day, hour, minute); await c.async_set_hold(heat=heat, changed="heat"); await c.async_resume()

    # An earlier-start suggestion moves only the blocks that start when it was seen (Mon-Thu 6:30, Fri 8:00).
    hass, c, _ = await feature_make(schedule=sched, entry_id="f9b")
    c.week[4] = [c.week[4][0], replace(c.week[4][1], start=480)]
    await early_changes(c, (21, 22, 23), 6, 0)
    sug = c.current_suggestions()
    check("start suggestion for the Mon-Thu 6:30 Wake", [(s["kind"], s["was"]) for s in sug] == [("start", 390)], sug)
    await c.async_apply_suggestion(sug[0]["id"]); await settle(hass)
    check("applied: only Wake blocks that started at 6:30 move, Friday's 8:00 stays",
          [d[1].start for d in c.week] == [360, 360, 360, 360, 480, 390, 390], [d[1].start for d in c.week])

    # A suggestion for a start that's no longer in the schedule closes, and applying it says so.
    hass, c, _ = await feature_make(schedule=sched, entry_id="f9c")
    await early_changes(c, (23, 24, 25), 6, 0)
    stale = c.current_suggestions()[0]
    moved = [sched[0], {**sched[1], "start": 420}]
    await c.async_set_schedule([moved] * 7); await settle(hass)
    check("Wake moved off 6:30: its earlier-start suggestion closes", c.current_suggestions() == [], c.current_suggestions())
    c.current_suggestions = lambda: [stale]
    try:
        await c.async_apply_suggestion(stale["id"])
        check("applying a suggestion that changes nothing is an error", False)
    except ValueError:
        check("applying a suggestion that changes nothing is an error", stale["id"] not in c.suggestions.dismissed, c.suggestions.dismissed)

    # A dismissed earlier-start suggestion stays dismissed when the typical minute drifts.
    hass, c, _ = await feature_make(schedule=sched, entry_id="f9d")
    await early_changes(c, (23, 24, 25), 6, 0)
    await c.async_dismiss_suggestion(c.current_suggestions()[0]["id"])
    for day, month in ((28, 9), (29, 9), (30, 9), (1, 10)):
        at(2026, month, day, 6, 15); await c.async_set_hold(heat=68, changed="heat"); await c.async_resume()
    check("median drifted from 6:00 to 6:15: the dismissed suggestion stays hidden", c.current_suggestions() == [], c.current_suggestions())

    # Bumping a block's set point to just above the next block's equal one isn't starting that block early.
    flat = [{"start": 0, "heat": 68, "cool": 76, "label": "Sleep"}, {"start": 390, "heat": 68, "cool": 76, "label": "Wake"}]
    hass, c, _ = await feature_make(schedule=flat, entry_id="f9e")
    await early_changes(c, (23, 24, 25), 6, 0, heat=69)
    sug = c.current_suggestions()
    check("+1 before an equal next block: set point suggestion, not an earlier start",
          [(s["kind"], s["label"]) for s in sug] == [("setpoint", "Sleep")], sug)

    # Later steps of one manual adjustment update its log entry instead of being dropped.
    hass, c, _ = await feature_make(entry_id="f9f")
    for day in (23, 24, 25):
        at(2026, 9, day, 19)
        await c.async_set_hold(heat=70, changed="heat"); await c.async_set_hold(heat=72, changed="heat"); await c.async_resume()
    sug = c.current_suggestions()
    check("a 70 then 72 adjustment logs one entry per day, at 72",
          len(c.suggestions.log) == 3 and {e["heat"] for e in c.suggestions.log} == {72} and [s["value"] for s in sug] == [72], (c.suggestions.log, sug))

    # One tracker unavailable while the other is away: still counts as someone home.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(pres, states={"person.a": State("home", {}), "person.b": State("home", {})}, entry_id="f12")
    hass.states_map["person.b"] = State("unavailable", {}); c._presence_changed(None)
    hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
    check("one tracker unavailable, the other away: not away", not c.away and c._away_unsub is None)
    hass.states_map.pop("person.b"); c._presence_changed(None)
    check("a removed tracker has no say: away after the delay", c._away_unsub is not None)

    # A block that turns the system off doesn't do it during a vacation.
    at(2026, 9, 23, 12)
    sched = [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}, {"start": 780, "heat": 68, "cool": 74, "label": "Out", "mode": "off"}]
    hass, c, _ = await feature_make(schedule=sched, entry_id="f13")
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=3), 50, 85); await settle(hass)
    at(2026, 9, 23, 13); c._on_timer(None); await settle(hass)
    check("vacation: a block's mode isn't applied", hass.states_map[SRC].state == "heat" and c.status() == "vacation" and temp_of(hass) == 50,
          (hass.states_map[SRC].state, c.status(), temp_of(hass)))

    # A vacation that started while Home Assistant was down ends an earlier hold.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="f14")
    await c.async_set_hold(heat=71, changed="heat", duration="indefinite")
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=3), 58, 85, CLOCK["now"] + timedelta(days=1))
    saved = c._data_to_save()
    at(2026, 9, 24, 15)
    hass2, c2, _ = await feature_make(entry_id="f15")
    async def loader2(): return saved
    c2._store.async_load = loader2; await c2.async_load()
    check("restart after the vacation started: the earlier hold is gone", c2.hold is None and c2.status() == "vacation", c2.status())

    # A mode change at the wall reaches the followers too.
    at(2026, 9, 23, 12)
    f2 = State("heat", {"hvac_modes": ["off", "heat", "cool"], "temperature": 60, "min_temp": 45, "max_temp": 90})
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"]}, states={"climate.f2": f2}, entry_id="f16")
    hass.set_source("off"); await settle(hass)
    check("wall mode change: follower follows", hass.states_map["climate.f2"].state == "off", hass.states_map["climate.f2"].state)

    # An outdoor sensor in the other unit is converted.
    hass, c, _ = await feature_make({"outdoor_entity": "sensor.out"}, states={"sensor.out": State("10", {"unit_of_measurement": "°C"})}, entry_id="f17")
    check("outdoor sensor in °C on a °F system: 50°F", c.outdoor_temp() == 50, c.outdoor_temp())
    check("°F system: similar weather is within 10°", c.learning.near == 10.0)
    hass, c, _ = await feature_make({"outdoor_entity": "sensor.out", "similar_weather": 6, "degree_day_base": 60},
                                    states={"sensor.out": State("50", {"unit_of_measurement": "°F"})}, entry_id="f22")
    check("similar weather from the options", c.learning.near == 6 and c.similar_weather == 6)
    check("degree-day base from the options", c.degree_day_base == 60)

    # Offsets for the other thermostats.
    at(2026, 9, 23, 12)
    f2 = State("heat", {"hvac_modes": ["off", "heat", "cool"], "temperature": 60, "min_temp": 45, "max_temp": 90})
    f3 = State("heat", {"hvac_modes": ["off", "heat", "cool"], "temperature": 60})
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2", "climate.f3"], "follower_offsets": {"climate.f2": -2, "climate.f3": 1.5}},
                                    states={"climate.f2": f2, "climate.f3": f3}, entry_id="f23")
    check("follower offset -2: heats to 66", temp_of(hass, "climate.f2") == 66, temp_of(hass, "climate.f2"))
    check("follower without limits, offset +1.5: heats to 69.5", temp_of(hass, "climate.f3") == 69.5, temp_of(hass, "climate.f3"))
    check("main thermostat unaffected", temp_of(hass) == 68)

    # Presence across a reload: still away, or the same countdown.
    at(2026, 9, 23, 12)
    gone = {"person.a": State("not_home", {}), "person.b": State("not_home", {})}
    async def reload_with(data, entry_id):
        h, cc, _ = await feature_make(pres, states={"person.a": State("home", {}), "person.b": State("home", {})}, entry_id=entry_id)
        h.states_map.update(gone)
        async def loader3(): return data
        cc._store.async_load = loader3; await cc.async_load(); cc._update_presence(starting=True); await settle(h)
        return h, cc
    hass, c = await reload_with({"away": True}, "f18")
    check("reload while away: still away", c.away and temp_of(hass) == 62)
    left = (CLOCK["now"] - timedelta(minutes=4)).isoformat()
    hass, c = await reload_with({"left_at": left}, "f19")
    check("reload 4 min into a 10 min delay: 6 min to go", not c.away and c._left_at == CLOCK["now"] - timedelta(minutes=4))
    hass, c = await reload_with({"left_at": (CLOCK["now"] - timedelta(minutes=12)).isoformat()}, "f20")
    check("reload after the delay ran out: away", c.away)
    hass, c, _ = await feature_make(pres, states={"person.a": State("home", {}), "person.b": State("home", {})}, entry_id="f21")
    hass.states_map.update(gone); c._presence_changed(None)
    check("countdown saved", c._data_to_save()["left_at"] == CLOCK["now"].isoformat())
    hass.states_map["person.a"] = State("home", {}); c._presence_changed(None)
    check("back before the delay: countdown cleared from storage", c._data_to_save()["left_at"] is None and not c._data_to_save()["away"])

    # Coming home in a block that began while Away: its mode applies.
    at(2026, 9, 23, 6, 0)
    away_opts = {"presence_entities": ["person.a"], "away_heat": 62, "away_cool": 80, "away_delay": 0}
    sched = [{"start": 0, "heat": 62, "cool": 80, "label": "Night", "mode": "off"},
             {"start": 420, "heat": 68, "cool": 74, "label": "Morning", "mode": "heat"}]
    hass, c, _ = await feature_make(away_opts, schedule=sched, states={"person.a": State("home", {})}, entry_id="g1")
    hass.set_source("off"); await settle(hass)
    hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
    at(2026, 9, 23, 7, 0, 1); c._on_timer(None); await settle(hass)
    check("Morning (Heat) began while Away: system stays off", hass.states_map[SRC].state == "off")
    hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(hass)
    check("home again: Morning's Heat applies", hass.states_map[SRC].state == "heat" and temp_of(hass) == 68,
          (hass.states_map[SRC].state, temp_of(hass)))

    # Editing the block that's starting early.
    sched = [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep"}, {"start": 390, "heat": 68, "cool": 76, "label": "Wake"}]
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make({"early_start_max": 90}, schedule=sched, entry_id="g2")
    c.learning.samples = [{"t": (CLOCK["now"] - timedelta(days=i)).isoformat(), "kind": "heat", "rate": 4.0, "out": None} for i in range(5, 0, -1)]
    hass.set_source(current_temperature=65)
    at(2026, 9, 24, 5, 46); c._changeover_tick(None); await settle(hass)
    check("early start of Wake at 68", c.status() == "early" and temp_of(hass) == 68, (c.status(), temp_of(hass)))
    sched[1] = {**sched[1], "heat": 70}
    await c.async_set_schedule([sched] * 7); await settle(hass)
    check("Wake edited to 70 during its early start: 70 written", c.status() == "early" and temp_of(hass) == 70,
          (c.status(), temp_of(hass)))
    await c.async_set_hold(heat=72, changed="heat"); await settle(hass)
    entry = c.suggestions.log[-1] if c.suggestions.log else {}
    check("a change during an early start is logged against Wake (70), not the running Sleep block",
          (entry.get("label"), entry.get("block_heat"), "next_label" in entry) == ("Wake", 70, False), entry)

    # Set points that aren't numbers.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="g3")
    for name, call in (("hold", c.async_set_hold(heat=float("nan"), changed="heat")),
                       ("vacation", c.async_set_vacation(CLOCK["now"] + timedelta(days=1), float("inf"), 80)),
                       ("schedule", c.async_set_schedule([[{"start": 0, "heat": "nan", "cool": 74, "label": "H"}]] * 7))):
        try:
            await call
            check(f"NaN {name} rejected", False)
        except ValueError:
            check(f"NaN {name} rejected", c.hold is None and c.vacation is None and temp_of(hass) == 68)
    async def bad_store():
        return {"hold": {"heat": None, "cool": 74, "until": None},
                "vacation": {"start": CLOCK["now"].isoformat(), "end": (CLOCK["now"] + timedelta(days=1)).isoformat(), "heat": None, "cool": 80}}
    hass, c, _ = await feature_make(entry_id="g4")
    c._store.async_load = bad_store
    try:
        await c.async_load()
        check("saved hold/vacation with a null set point is dropped, not a crash", c.hold is None and c.vacation is None)
    except Exception as err:  # noqa: BLE001
        check("saved hold/vacation with a null set point is dropped, not a crash", False, repr(err))

    # A saved hold after the deadband was widened.
    hass, c, _ = await feature_make({"deadband": 5}, entry_id="g5")
    async def narrow_hold():
        return {"hold": {"heat": 70, "cool": 72, "until": None}}
    c._store.async_load = narrow_hold; await c.async_load()
    check("saved hold meets the wider deadband", c.hold is not None and c.hold.cool - c.hold.heat >= 5, c.hold)

    # Heat/Cool emulation: an edit elsewhere in the week isn't a set point change.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="g6")
    await c.async_set_mode("heat_cool"); await settle(hass)
    advance(2); hass.set_source(current_temperature=74.3); await settle(hass)
    check("74.3 against cool 74: still on Heat (inside the margin)", hass.states_map[SRC].state == "heat")
    week = [[{"start": 0, "heat": 68, "cool": 74, "label": "Home"}]] * 5 + [[{"start": 0, "heat": 66, "cool": 74, "label": "Home"}]] * 2
    await c.async_set_schedule(week); await settle(hass)
    check("editing the weekend doesn't switch to Cool", hass.states_map[SRC].state == "heat", hass.states_map[SRC].state)

    # A whole-degree thermostat rounds 68.5 to 69: that's our write, not a person at the wall.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(schedule=[{"start": 0, "heat": 68, "cool": 74, "label": "Home"},
                                              {"start": 780, "heat": 68.5, "cool": 74, "label": "Aft"}], entry_id="g7")
    orig = hass.services.async_call
    async def rounding(domain, service, data, blocking=False):
        if service == "set_temperature" and "temperature" in data:
            data = {**data, "temperature": float(round(data["temperature"] + 0.001))}
        await orig(domain, service, data, blocking)
    hass.services.async_call = rounding
    at(2026, 9, 23, 13, 0, 1); c._on_timer(None); await settle(hass)
    check("thermostat rounding 68.5 to 69 isn't a hold", c.hold is None and temp_of(hass) == 69, (c.hold, temp_of(hass)))
    hass.services.async_call = orig

    # A heat pump that keeps half degrees Celsius stores 71 as 21.5 °C and reports 70.5 a few
    # seconds after taking 71: still our write. A person changing it right after still holds.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(schedule=[{"start": 0, "heat": 68, "cool": 74, "label": "Home"},
                                              {"start": 780, "heat": 71, "cool": 74, "label": "Aft"}], entry_id="g7c")
    hass.set_source(target_temp_step=0.5); await settle(hass)
    at(2026, 9, 23, 13, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 23, 13, 0, 9); hass.set_source(temperature=70.5); await settle(hass)
    check("heat pump storing 71 as 21.5 °C (shows 70.5) isn't a hold", c.hold is None, c.hold)
    at(2026, 9, 23, 13, 0, 30); hass.set_source(temperature=72); await settle(hass)
    check("a change at the wall right after it still is", c.hold is not None and c.hold.heat == 72, c.hold)

    # A vacation that ends with the schedule paused puts the thermostat back where it was.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="g8")
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=1), 58, 85); await settle(hass)
    await c.async_pause(); await settle(hass)
    check("paused during a vacation: the vacation still runs", c.status() == "vacation" and temp_of(hass) == 58)
    CLOCK["now"] = CLOCK["now"] + timedelta(days=1, seconds=1); c._on_timer(None); await settle(hass)
    check("vacation over while paused: back to the 68 from before, still paused",
          c.status() == "paused" and temp_of(hass) == 68, (c.status(), temp_of(hass)))
    hass.set_source(temperature=71); await settle(hass)
    check("then left alone: a change at the wall stays", c.hold is None and temp_of(hass) == 71)

    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="g9")
    await c.async_pause(); await settle(hass)
    hass.set_source(temperature=64); await settle(hass)
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=1), 58, 85, CLOCK["now"] + timedelta(hours=1))
    at(2026, 9, 23, 13, 0, 1); c._on_timer(None); await settle(hass)
    check("paused, then a vacation starts later: vacation set points", temp_of(hass) == 58)
    check("what to go back to is saved", c._data_to_save()["vacation"]["before"] == (64.0, 74.0), c._data_to_save()["vacation"])
    await c.async_cancel_vacation(); await settle(hass)
    check("vacation cancelled while paused: back to 64", c.status() == "paused" and temp_of(hass) == 64, temp_of(hass))

    # Defaults in °C are about half the °F ones.
    hass, c, _ = await feature_make(entry_id="g10")
    hass.config.units.temperature_unit = "°C"
    check("°C defaults: progress 0.5, wrong way 0.4, Heat/Cool margin 0.5",
          (c.min_progress, c.wrong_way, c.changeover_margin) == (0.5, 0.4, 0.5),
          (c.min_progress, c.wrong_way, c.changeover_margin))
    hass.config.units.temperature_unit = "°F"

    # Another Comfort thermostat is never a follower.
    er_mod = sys.modules["homeassistant.helpers.entity_registry"]
    saved_get = er_mod.async_get
    class CReg:
        def async_get(self, eid):
            return types.SimpleNamespace(platform="comfort_schedule") if eid == "climate.upstairs_comfort" else None
    er_mod.async_get = lambda hass: CReg()
    hass, c, _ = await feature_make({"follower_entities": ["climate.upstairs_comfort", "climate.f2"]}, entry_id="g11")
    check("Comfort thermostats are left out of the followers", c.followers == ["climate.f2"], c.followers)
    er_mod.async_get = saved_get

    # The Away mode switch (issue #3).
    at(2026, 9, 23, 12)
    pres = {"presence_entities": ["person.a"], "away_heat": 62, "away_cool": 80, "away_delay": 10}
    hass, c, _ = await feature_make(pres, states={"person.a": State("not_home", {})}, entry_id="g12")
    c._set_away(); await settle(hass)
    check("away: away set points", c.status() == "away" and temp_of(hass) == 62)
    await c.async_set_away_enabled(False); await settle(hass)
    check("Away mode off: back to the schedule at once", not c.away and c.status() == "schedule" and temp_of(hass) == 68,
          (c.status(), temp_of(hass)))
    c._presence_changed(None); advance(30); await settle(hass)
    check("Away mode off: nobody home doesn't start a countdown", not c.away and c._away_unsub is None)
    check("Away mode off is saved", c._data_to_save()["away_enabled"] is False)
    async def stored(): return {"away_enabled": False, "away": True}
    c._store.async_load = stored; await c.async_load(); c._update_presence(starting=True); await settle(hass)
    check("Away mode off survives a restart, even if it was away before", not c.away_enabled and not c.away)
    await c.async_set_away_enabled(True); await settle(hass)
    check("Away mode on with nobody home: the usual delay starts", not c.away and c._away_unsub is not None)
    c._cancel_away_timer(); at(2026, 9, 23, 12, 30); c._away_timer(None); await settle(hass)
    check("then Away after the delay", c.away and temp_of(hass) == 62)

    # Cold snap guard after a restart: the weather entity loads after us.
    at(2026, 12, 1, 22)
    night = [{"start": 0, "heat": 62, "cool": 80, "label": "Night"}, {"start": 360, "heat": 70, "cool": 76, "label": "Day"},
             {"start": 1320, "heat": 62, "cool": 80, "label": "Night"}]
    snap = {"outdoor_entity": "weather.home", "cold_snap_below": 10, "cold_snap_setback": 3}
    Hass.forecast_error = True
    hass, c, _ = await feature_make(snap, schedule=night, entry_id="g13")
    Hass.forecast_error = False
    check("cold snap: no forecast while the weather entity is missing", not c._cold_snap and temp_of(hass) == 62, temp_of(hass))
    hass.forecasts = {"weather.home": {"forecast": [
        {"datetime": (CLOCK["now"] + timedelta(hours=h)).isoformat(), "temperature": 5} for h in range(24)]}}
    hass.states_map["weather.home"] = State("sunny", {"temperature": 8, "temperature_unit": "°F"})
    c._weather_changed(Event({"old_state": None, "new_state": hass.states_map["weather.home"]})); await settle(hass)
    check("cold snap: fetched as soon as the weather entity is up", c._cold_snap and temp_of(hass) == 67,
          (c._cold_snap, temp_of(hass)))
    n = len([x for x in hass.calls if x[0] == "get_forecasts"])
    c._weather_changed(Event({"old_state": None, "new_state": hass.states_map["weather.home"]})); await settle(hass)
    check("cold snap: no refetch on every weather update once there's a forecast",
          len([x for x in hass.calls if x[0] == "get_forecasts"]) == n)

    # Heating-only mode and virtual Off for thermostats that only advertise Heat.
    at(2026, 9, 23, 12)
    heat_only = {"cooling_enabled": False, "off_fallback_temperature": 45}
    hass, c, _ = await feature_make(heat_only, modes=("heat",), entry_id="ho1")
    check("heat-only disables Heat/Cool emulation", not c.can_emulate() and not c.uses_native_heat_cool())
    hass.set_source(hvac_action="cooling"); await settle(hass)
    check("heat-only ignores a raw cooling action for runtime and health",
          not c.runtime.running and c.health.action is None, (c.runtime.running, c.health.action))
    hass.set_source(hvac_action="idle"); await settle(hass)
    await c.async_set_mode("off"); await settle(hass)
    check("virtual Off: reports Off while the device stays in Heat at the fallback",
          c.virtual_off and c.proxy_mode() == "off" and hass.states_map[SRC].state == "heat" and temp_of(hass) == 45,
          (c.virtual_off, c.proxy_mode(), hass.states_map[SRC].state, temp_of(hass)))
    c._resync(None); await settle(hass)
    check("virtual Off: resync keeps the fallback", c.virtual_off and temp_of(hass) == 45, temp_of(hass))

    # Heat-only schedules can omit cool, but the paired value remains internally.
    single = [[{"start": 0, "heat": 64, "label": "Home"}]] * 7
    await c.async_set_schedule(single); await settle(hass)
    check("heat-only schedule accepts one target and retains internal cool",
          c.week[0][0].heat == 64 and c.week[0][0].cool == 74 and temp_of(hass) == 45,
          (c.week[0][0].heat, c.week[0][0].cool, temp_of(hass)))
    try:
        await c.async_set_schedule([[{"start": 0, "heat": 64, "mode": "cool"}]] * 7)
        check("heat-only schedule rejects Cool mode", False)
    except ValueError:
        check("heat-only schedule rejects Cool mode", True)

    # A real wall adjustment exits virtual Off and becomes a normal hold.
    hass.set_source(temperature=50); await settle(hass)
    check("wall target change exits virtual Off and creates a heating hold",
          not c.virtual_off and c.hold is not None and c.hold.heat == 50 and temp_of(hass) == 50,
          (c.virtual_off, c.hold, temp_of(hass)))

    # The runtime flag survives a reload and reapplies the low target.
    await c.async_set_mode("off"); await settle(hass)
    saved_off = c._data_to_save()
    hass2, c2, _ = await feature_make(heat_only, modes=("heat",), entry_id="ho2")
    async def load_virtual_off(): return saved_off
    c2._store.async_load = load_virtual_off
    await c2.async_load(); c2._resync(None); await settle(hass2)
    check("virtual Off survives reload and reapplies the fallback",
          c2.virtual_off and c2.proxy_mode() == "off" and temp_of(hass2) == 45,
          (c2.virtual_off, c2.proxy_mode(), temp_of(hass2)))
    c2.entry.options.pop("off_fallback_temperature")
    c2._resync(None); await settle(hass2)
    check("removing the fallback exits virtual Off and resumes the plan",
          not c2.virtual_off and temp_of(hass2) == 50,
          (c2.virtual_off, temp_of(hass2)))

    # The hidden cool value never blocks a warmer heat set point in the schedule editor.
    hass, c, _ = await feature_make(heat_only, modes=("off", "heat"), entry_id="ho2b")
    try:
        await c.async_set_schedule([[{"start": 0, "heat": 60, "label": "Night"}, {"start": 360, "heat": 78, "label": "Day"}]] * 7)
        check("heat-only schedule takes heat above the hidden cool", c.week[0][1].heat == 78 and c.week[0][1].cool >= 78,
              [(p.heat, p.cool) for p in c.week[0]])
    except ValueError as err:
        check("heat-only schedule takes heat above the hidden cool", False, err)
    entry_opts = c.entry.options
    saved = c._data_to_save()
    async def stored_week(): return saved
    c._store.async_load = stored_week
    c.entry.options = {**entry_opts, "cooling_enabled": True}
    await c.async_load()
    check("turning cooling back on restores the gap", c.week[0][1].cool - c.week[0][1].heat >= 3,
          [(p.heat, p.cool) for p in c.week[0]])
    c.entry.options = entry_opts

    # Native Off wins; followers use their own best available Off mechanism.
    hass, c, _ = await feature_make(heat_only, modes=("off", "heat"), entry_id="ho3")
    await c.async_set_mode("off"); await settle(hass)
    check("native Off takes precedence over the configured fallback",
          not c.virtual_off and hass.states_map[SRC].state == "off", (c.virtual_off, hass.states_map[SRC].state))
    native = State("heat", {"hvac_modes": ["off", "heat"], "temperature": 68, "min_temp": 40, "max_temp": 90})
    fallback = State("heat", {"hvac_modes": ["heat"], "temperature": 68, "min_temp": 50, "max_temp": 80})
    unsupported = State("cool", {"hvac_modes": ["cool"], "temperature": 70, "min_temp": 40, "max_temp": 90})
    opts = {**heat_only, "follower_entities": ["climate.native", "climate.fallback", "climate.unsupported"],
            "follower_offsets": {"climate.fallback": -3}}
    hass, c, _ = await feature_make(opts, modes=("heat",), states={
        "climate.native": native, "climate.fallback": fallback, "climate.unsupported": unsupported,
    }, entry_id="ho4")
    unsupported_before = (hass.states_map["climate.unsupported"].state, temp_of(hass, "climate.unsupported"))
    await c.async_set_mode("off"); await settle(hass)
    check("followers use native Off or a clamped offset fallback",
          hass.states_map["climate.native"].state == "off" and temp_of(hass, "climate.fallback") == 50,
          (hass.states_map["climate.native"].state, temp_of(hass, "climate.fallback")))
    check("a follower without Off or Heat is left unchanged",
          (hass.states_map["climate.unsupported"].state, temp_of(hass, "climate.unsupported")) == unsupported_before)

    # Periodic target resync does not repeat the follower mode transition. A
    # follower changed by hand remains in charge until the main mode changes.
    fallback_attrs = hass.states_map["climate.fallback"].attributes
    hass.states_map["climate.native"] = State("heat", {**hass.states_map["climate.native"].attributes, "temperature": 60})
    hass.states_map["climate.fallback"] = State("heat", {**fallback_attrs, "temperature": 60})
    c._resync(None); await settle(hass)
    check("virtual Off resync does not force followers Off again",
          hass.states_map["climate.native"].state == "heat" and temp_of(hass, "climate.fallback") == 60,
          (hass.states_map["climate.native"].state, temp_of(hass, "climate.fallback")))
    check("main in virtual Off: a follower turned back on still gets the schedule",
          temp_of(hass, "climate.native") == 68, temp_of(hass, "climate.native"))

    native_follower = State("heat", {"hvac_modes": ["off", "heat"], "temperature": 68})
    hass, c, _ = await feature_make(
        {**heat_only, "follower_entities": ["climate.native"]},
        modes=("off", "heat"), states={"climate.native": native_follower}, entry_id="ho4b",
    )
    await c.async_set_mode("off"); await settle(hass)
    hass.states_map["climate.native"] = State("heat", hass.states_map["climate.native"].attributes)
    c._resync(None); await settle(hass)
    hass.states_map["climate.native"] = State("heat", {**hass.states_map["climate.native"].attributes, "temperature": 60})
    c._resync(None); await settle(hass)
    check("native Off resync does not force a follower Off again",
          hass.states_map["climate.native"].state == "heat", hass.states_map["climate.native"].state)
    check("main Off: a follower turned back on still gets the schedule",
          temp_of(hass, "climate.native") == 68, temp_of(hass, "climate.native"))

    hass, c, _ = await feature_make({"cooling_enabled": False}, modes=("heat",), entry_id="ho5")
    try:
        await c.async_set_mode("off")
        check("heat-only device without native or virtual Off rejects Off", False)
    except HomeAssistantError:
        check("heat-only device without native or virtual Off rejects Off", True)

    # Scheduled Off uses the fallback; the following Heat block restores its target.
    scheduled_modes = [
        {"start": 0, "heat": 68, "cool": 74, "label": "Home", "mode": "heat"},
        {"start": 780, "heat": 62, "cool": 80, "label": "Off", "mode": "off"},
        {"start": 840, "heat": 68, "cool": 74, "label": "Home", "mode": "heat"},
    ]
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(heat_only, schedule=scheduled_modes, modes=("heat",), entry_id="ho6")
    at(2026, 9, 23, 13, 0, 1); c._on_timer(None); await settle(hass)
    check("scheduled Off block uses virtual Off", c.virtual_off and c.proxy_mode() == "off" and temp_of(hass) == 45)
    at(2026, 9, 23, 14, 0, 1); c._on_timer(None); await settle(hass)
    check("scheduled Heat block exits virtual Off and restores its target",
          not c.virtual_off and c.proxy_mode() == "heat" and temp_of(hass) == 68,
          (c.virtual_off, c.proxy_mode(), temp_of(hass)))

    # A raw cooling mode is corrected at most once per continuous episode, and
    # only to a mode the physical thermostat advertises.
    hass, c, _ = await feature_make({"cooling_enabled": False}, modes=("heat", "cool"), entry_id="ho7")
    original_call = hass.services.async_call
    async def ignore_mode_write(domain, service, data, blocking=False, return_response=False):
        if service == "set_hvac_mode":
            hass.calls.append((service, {k: v for k, v in data.items() if k != "entity_id"}))
            return
        return await original_call(domain, service, data, blocking, return_response)
    hass.services.async_call = ignore_mode_write
    hass.calls.clear()
    hass.set_source("cool"); await settle(hass)
    hass.set_source(current_temperature=71); await settle(hass)
    hass.set_source(current_temperature=72); await settle(hass)
    corrections = [call for call in hass.calls if call[0] == "set_hvac_mode"]
    check("heat-only safety retries an ignored correction only once", len(corrections) == 1, corrections)
    check("heat-only safety chooses an advertised Heat mode",
          corrections and corrections[0][1].get("hvac_mode") == "heat", corrections)

    hass, c, _ = await feature_make({"cooling_enabled": False}, modes=("off", "heat", "cool"), entry_id="ho7b")
    hass.calls.clear(); hass.set_source("cool"); await settle(hass)
    check("heat-only safety prefers Heat over Off", hass.states_map[SRC].state == "heat", hass.states_map[SRC].state)

    hass, c, _ = await feature_make({"cooling_enabled": False}, modes=("heat_cool",), entry_id="ho8")
    hass.calls.clear(); hass.set_source("heat_cool"); await settle(hass)
    hass.set_source(current_temperature=71); await settle(hass)
    check("heat-only safety leaves a Heat/Cool-only thermostat unchanged",
          hass.states_map[SRC].state == "heat_cool" and not any(call[0] == "set_hvac_mode" for call in hass.calls),
          hass.calls)

    hass, c, _ = await feature_make({"cooling_enabled": False}, modes=("off", "heat_cool"), entry_id="ho9")
    hass.calls.clear(); hass.set_source("heat_cool"); await settle(hass)
    corrections = [call for call in hass.calls if call[0] == "set_hvac_mode"]
    check("heat-only safety uses supported Off when Heat is unavailable",
          hass.states_map[SRC].state == "off" and len(corrections) == 1, (hass.states_map[SRC].state, corrections))


    # Paused schedule: virtual Off then On puts the thermostat's set point back.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(heat_only, modes=("heat",), entry_id="b3")
    await c.async_pause(); await settle(hass)
    hass.set_source(temperature=70); await settle(hass)  # set at the wall while paused: no hold
    await c.async_set_mode("off"); await settle(hass)
    check("paused, virtual Off: the fallback isn't read back as the set point",
          temp_of(hass) == 45 and c.setpoints()[0] == 70, (temp_of(hass), c.setpoints()))
    advance(60); c._resync(None); await settle(hass)
    await c.async_set_mode("heat"); await settle(hass)
    c._resync(None); await settle(hass)
    check("paused, virtual Off then On: back to 70, not the fallback",
          not c.virtual_off and temp_of(hass) == 70 and c.setpoints()[0] == 70, (temp_of(hass), c.setpoints()))
    await c.async_set_mode("off"); await settle(hass)
    c.entry.options.pop("off_fallback_temperature")
    c._resync(None); await settle(hass)
    check("paused, fallback removed during virtual Off: back to 70",
          not c.virtual_off and temp_of(hass) == 70, (c.virtual_off, temp_of(hass)))

    # A stale remembered set point (72 from an earlier pause) isn't what On goes back to: the schedule's 68 is.
    hass, c, _ = await feature_make(heat_only, modes=("heat",), entry_id="b3b")
    c._manual = (72.0, 76.0)
    await c.async_set_mode("off"); await settle(hass)
    await c.async_pause(); await settle(hass)
    await c.async_set_mode("heat"); await settle(hass)
    c._resync(None); await settle(hass)
    check("virtual Off with the schedule active, paused meanwhile: On goes back to 68, not a stale 72",
          not c.virtual_off and temp_of(hass) == 68, (c.virtual_off, temp_of(hass)))

    # Virtual Off runs the device in Heat; that must not become the mode to return to.
    hass, c, _ = await feature_make({"off_fallback_temperature": 45}, modes=("heat", "cool"), entry_id="b4")
    await c.async_set_mode("cool"); await settle(hass)
    await c.async_set_mode("off"); await settle(hass)
    check("virtual Off keeps Cool as the last active mode",
          c.virtual_off and hass.states_map[SRC].state == "heat" and c.last_active_mode == "cool", c.last_active_mode)
    saved_off = c._data_to_save()
    async def stored_off(): return saved_off
    c._store.async_load = stored_off; await c.async_load(); c.async_start(); await settle(hass)
    check("a restart in virtual Off keeps Cool as the last active mode", c.virtual_off and c.last_active_mode == "cool", c.last_active_mode)
    await c.async_set_mode("cool"); await settle(hass)
    check("...and Cool is picked up again once it's on", not c.virtual_off and c.last_active_mode == "cool")

    # Heat-only: modes kept from when cooling was on don't make an unchanged block fail.
    retained = [{"start": 0, "heat": 62, "cool": 76, "label": "Sleep", "mode": "cool"},
                {"start": 360, "heat": 68, "cool": 76, "label": "Home", "mode": "heat_cool"}]
    hass, c, _ = await feature_make({"cooling_enabled": False}, schedule=retained, modes=("heat",), entry_id="b5")
    sug = {"id": "x", "kind": "setpoint", "days": "weekdays", "label": "Sleep", "side": "heat", "value": 64.0, "days_seen": 3}
    c.current_suggestions = lambda: [sug]
    try:
        await c.async_apply_suggestion("x")
        check("heat-only: applying a suggestion with retained Cool and Heat/Cool blocks works",
              c.week[0][0].heat == 64 and (c.week[0][0].mode, c.week[0][1].mode) == ("cool", "heat_cool"),
              [(p.heat, p.mode) for p in c.week[0]])
    except ValueError as err:
        check("heat-only: applying a suggestion with retained Cool and Heat/Cool blocks works", False, err)
    hass, c, _ = await feature_make({"cooling_enabled": False}, schedule=retained, modes=("heat",), entry_id="b5b")
    early = {"id": "y", "kind": "start", "days": "weekdays", "label": "Home", "start": 330, "was": 360, "days_seen": 3}
    c.current_suggestions = lambda: [early]
    try:
        await c.async_apply_suggestion("y")
        check("heat-only: an earlier-start suggestion for a retained Heat/Cool block works",
              (c.week[0][1].start, c.week[0][1].mode) == (330, "heat_cool"), [(p.start, p.mode) for p in c.week[0]])
    except ValueError as err:
        check("heat-only: an earlier-start suggestion for a retained Heat/Cool block works", False, err)
    shown = [{"start": 0, "heat": 60, "label": "Sleep", "mode": "off"}, {"start": 360, "heat": 68, "label": "Home", "mode": "heat"}]
    try:
        await c.async_set_schedule([shown] * 7)
        check("heat-only: a card save echoing the shown modes works, retained modes stay",
              c.week[0][0].heat == 60 and (c.week[0][0].mode, c.week[0][1].mode) == ("cool", "heat_cool"),
              [(p.heat, p.mode) for p in c.week[0]])
    except ValueError as err:
        check("heat-only: a card save echoing the shown modes works, retained modes stay", False, err)
    moved = [{"start": 0, "heat": 60, "label": "Sleep", "mode": "off"}, {"start": 420, "heat": 68, "label": "Home", "mode": "heat"}]
    try:
        await c.async_set_schedule([moved] * 7)
        check("heat-only: a moved block keeps its retained mode", (c.week[0][1].start, c.week[0][1].mode) == (420, "heat_cool"),
              [(p.start, p.mode) for p in c.week[0]])
    except ValueError as err:
        check("heat-only: a moved block keeps its retained mode", False, err)
    newly = [{"start": 0, "heat": 60, "label": "Sleep", "mode": "off"}, {"start": 420, "heat": 68, "label": "Home", "mode": "cool"}]
    try:
        await c.async_set_schedule([newly] * 7)
        check("heat-only: newly picking Cool on a block is still rejected", False)
    except ValueError:
        check("heat-only: newly picking Cool on a block is still rejected", True)
    newly_off = [{"start": 0, "heat": 60, "label": "Sleep", "mode": "off"}, {"start": 420, "heat": 68, "label": "Home", "mode": "off"}]
    try:
        await c.async_set_schedule([newly_off] * 7)
        check("heat-only: newly picking Off with no Off available is still rejected", False)
    except ValueError:
        check("heat-only: newly picking Off with no Off available is still rejected", True)

    # Heat-only, virtual Off, then someone picks Cool at the wall: it stays Off.
    hass, c, _ = await feature_make(heat_only, modes=("heat", "cool"), entry_id="b6")
    await c.async_set_mode("off"); await settle(hass)
    hass.set_source("cool"); await settle(hass)
    advance(10); c._resync(None); await settle(hass)
    check("heat-only safety from virtual Off stays in virtual Off",
          c.virtual_off and hass.states_map[SRC].state == "heat" and temp_of(hass) == 45,
          (c.virtual_off, hass.states_map[SRC].state, temp_of(hass)))

    # A thermostat that rounds the fallback (45.5 shows as 46) isn't written to again and again.
    hass, c, _ = await feature_make({"cooling_enabled": False, "off_fallback_temperature": 45.5}, modes=("heat",), entry_id="b7")
    rounding_call = hass.services.async_call
    async def rounds(domain, service, data, blocking=False, return_response=False):
        if service == "set_temperature" and data.get("entity_id") == SRC:
            data = {**data, "temperature": round(data["temperature"])}
        return await rounding_call(domain, service, data, blocking, return_response)
    hass.services.async_call = rounds
    await c.async_set_mode("off"); await settle(hass)
    hass.calls.clear()
    for _ in range(12):
        advance(10); c._resync(None); await settle(hass)
    writes = [x for x in hass.calls if x[0] == "set_temperature"]
    check("virtual Off doesn't resend the fallback to a thermostat that rounds it", c.virtual_off and not writes, writes)

    # No early start while virtually Off, or for a block that turns the system Off.
    at(2026, 9, 23, 5, 30)
    wake = [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep"}, {"start": 360, "heat": 70, "cool": 80, "label": "Wake"}]
    hass, c, _ = await feature_make({**heat_only, "early_start_max": 60}, schedule=wake, modes=("heat",), entry_id="b8")
    for _ in range(4): c.learning.add("heat", 30, 2.0, None)
    hass.set_source(current_temperature=64); await settle(hass)
    c._changeover_tick(None); await settle(hass)
    check("early start: Wake starts early when heating", c.early_info() is not None and c.status() == "early", c.status())
    await c.async_set_mode("off"); await settle(hass)
    c._changeover_tick(None); await settle(hass)
    check("early start: none while virtually Off", c.early_info() is None and temp_of(hass) == 45, (c.early_info(), temp_of(hass)))
    for mode, early in (("heat", True), ("off", False)):
        blocks = [wake[0], {**wake[1], "mode": mode}]
        hass, c, _ = await feature_make({"early_start_max": 60}, schedule=blocks, entry_id="b8" + mode)
        for _ in range(4): c.learning.add("heat", 30, 2.0, None)
        hass.set_source(current_temperature=64); await settle(hass)
        c._changeover_tick(None); await settle(hass)
        check(f"early start: a {mode} block {'starts early' if early else 'never starts early, cooling on too'}",
              (c.early_info() is not None) == early, c.early_info())

    # A restart before the thermostat exists must not clamp the plan to the unit's defaults.
    at(2026, 9, 23, 12)
    wide = State("heat", {"hvac_modes": ["off", "heat", "cool"], "current_temperature": 70, "temperature": 60,
                          "min_temp": 35, "max_temp": 100, "hvac_action": "idle"})
    stretch = {"schedule": [[{"start": 0, "heat": 38, "cool": 98, "label": "Home"}] for _ in range(7)],
               "hold": {"heat": 37, "cool": 99, "until": None, "started": None}}
    hass, c, _ = await feature_make(entry_id="b9")
    hass.states_map.pop(SRC)
    async def stretched(): return stretch
    c._store.async_load = stretched; await c.async_load()
    check("load without the thermostat: plan and hold left unclamped",
          (c.week[0][0].heat, c.week[0][0].cool) == (38, 98) and (c.hold.heat, c.hold.cool) == (37, 99),
          ((c.week[0][0].heat, c.week[0][0].cool), c.hold))
    hass.states_map[SRC] = wide
    c._source_changed(Event({"old_state": None, "new_state": wide})); await settle(hass)
    check("...and still intact once the thermostat appears with wide limits",
          (c.week[0][0].heat, c.week[0][0].cool) == (38, 98) and (c.hold.heat, c.hold.cool) == (37, 99) and not c._limits_pending,
          ((c.week[0][0].heat, c.week[0][0].cool), c.hold))
    hass, c, _ = await feature_make(entry_id="b9b")
    hass.states_map.pop(SRC)
    c._store.async_load = stretched; await c.async_load()
    narrow = State("heat", {**wide.attributes, "min_temp": 45, "max_temp": 90})
    hass.states_map[SRC] = narrow
    c._source_changed(Event({"old_state": State("unavailable", {}), "new_state": narrow})); await settle(hass)
    check("the real limits clamp the plan once, when they arrive",
          (c.week[0][0].heat, c.week[0][0].cool) == (45, 90) and (c.hold.heat, c.hold.cool) == (45, 90),
          ((c.week[0][0].heat, c.week[0][0].cool), c.hold))
    hass, c, _ = await feature_make(entry_id="b9c")
    hass.states_map.pop(SRC)
    c._store.async_load = stretched; await c.async_load()
    hass.states_map[SRC] = wide; c.async_start(); await settle(hass)
    check("a thermostat already there when we start: limits applied then, nothing clamped",
          not c._limits_pending and (c.week[0][0].heat, c.week[0][0].cool) == (38, 98), (c._limits_pending, c.week[0][0].heat))

    # Away across a restart when the presence entities load after us.
    at(2026, 9, 23, 12)
    pres_b11 = {"presence_entities": ["person.a", "person.b"], "away_heat": 62, "away_cool": 80, "away_delay": 10}
    for name, data in (
        ("away", {"away": True}),
        ("countdown", {"left_at": (CLOCK["now"] - timedelta(minutes=12)).isoformat()}),
    ):
        hass, c, _ = await feature_make(pres_b11, states={"person.a": State("home", {}), "person.b": State("home", {})}, entry_id="b11" + name)
        for e in ("person.a", "person.b"): hass.states_map.pop(e)
        async def stored_presence(): return data
        c._store.async_load = stored_presence; await c.async_load(); c._update_presence(starting=True); await settle(hass)
        check(f"presence not loaded yet ({name}): not Away, nothing dropped", not c.away and c._presence_pending and c._away_unsub is None)
        hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
        check(f"...then the {name} carries on once an entity reports", c.away and not c._presence_pending and temp_of(hass) == 62,
              (c.away, c._presence_pending, temp_of(hass)))
        # While waiting, a save keeps what was stored (a second restart inside the window).
        hass, c, _ = await feature_make(pres_b11, states={"person.a": State("home", {}), "person.b": State("home", {})}, entry_id="b11s" + name)
        for e in ("person.a", "person.b"): hass.states_map.pop(e)
        c._store.async_load = stored_presence; await c.async_load(); c._update_presence(starting=True)
        saved_p = c._data_to_save()
        check(f"presence not loaded yet ({name}): a save keeps the stored away and left_at",
              saved_p["away"] == data.get("away", False) and saved_p["left_at"] == data.get("left_at"), saved_p)
    # A wait that never ends (no presence events) stops keeping the saved Away after the window.
    hass, c, _ = await feature_make(pres_b11, states={"person.a": State("home", {}), "person.b": State("home", {})}, entry_id="b11stale")
    for e in ("person.a", "person.b"): hass.states_map.pop(e)
    stale = {"away": True, "left_at": (CLOCK["now"] - timedelta(minutes=30)).isoformat()}
    async def stored_stale(): return stale
    c._store.async_load = stored_stale; await c.async_load(); c._update_presence(starting=True)
    advance(11)
    saved_p = c._data_to_save()
    check("presence still pending after the wait: a save no longer keeps a stale Away",
          saved_p["away"] is False and saved_p["left_at"] is None, saved_p)
    # A tracker that shows up after the wait is news, not where we left off: the usual delay applies.
    hass, c, _ = await feature_make(pres_b11, states={"person.a": State("home", {}), "person.b": State("home", {})}, entry_id="b11late")
    for e in ("person.a", "person.b"): hass.states_map.pop(e)
    async def stored_away(): return {"away": True}
    c._store.async_load = stored_away; await c.async_load(); c._update_presence(starting=True); await settle(hass)
    advance(11)
    hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
    check("a tracker reporting not_home after 11 min: normal delay, not an instant Away",
          not c.away and c._away_unsub is not None and not c._presence_pending, (c.away, c._away_unsub, c._presence_pending))
    CLOCK["now"] = saved_now

    # A wall change back to a value we wrote earlier is still a wall change (our old echo expires).
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="wc1")
    advance(30); hass.set_source(temperature=72); await settle(hass)
    check("wall 72 over the plan's 68: hold 72", c.hold is not None and c.hold.heat == 72, c.hold)
    advance(30); hass.set_source(temperature=68); await settle(hass)
    check("wall back to the 68 we once wrote: new hold 68, not ignored as our echo",
          c.hold is not None and c.hold.heat == 68, c.hold and c.hold.heat)
    advance(10); c._resync(None); await settle(hass)
    check("...and the resync leaves the thermostat at 68", temp_of(hass) == 68, temp_of(hass))

    # Mode switched at the wall, then a set point at the wall a minute later, is a hold.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="wc2")
    advance(30); hass.set_source("cool"); await settle(hass)
    check("wall mode change to Cool: plan's cool 74 written", temp_of(hass) == 74, temp_of(hass))
    advance(1); hass.set_source(temperature=77); await settle(hass)
    check("wall set point 1 min after a wall mode change: hold cool 77",
          c.hold is not None and c.hold.cool == 77, c.hold and c.hold.cool)
    advance(10); c._resync(None); await settle(hass)
    check("...and the resync leaves the thermostat at 77", temp_of(hass) == 77, temp_of(hass))
    # ...but the stored set point it reports before our write goes out is not a person.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="wc3")
    advance(30); hass.set_source("cool"); hass.set_source(temperature=78); await settle(hass)
    check("stored set point reported before our write: no hold, plan's 74 written",
          c.hold is None and temp_of(hass) == 74, (c.hold, temp_of(hass)))
    # Stored set point reported after our write went out but before its echo: still not a person.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="wc3b")
    advance(30)
    orig_call = hass.services.async_call
    async def stale_before_echo(domain, service, data, blocking=False, return_response=False):
        if service == "set_temperature" and data.get("entity_id", SRC) == SRC:
            hass.set_source(temperature=78)  # the device's stored value lands first
        await orig_call(domain, service, data, blocking, return_response)
    hass.services.async_call = stale_before_echo
    hass.set_source("cool"); await settle(hass)
    hass.services.async_call = orig_call
    check("wall mode change, stale stored set point after our send but before the echo: no hold",
          c.hold is None and temp_of(hass) == 74, (c.hold, temp_of(hass)))
    advance(1); hass.set_source(temperature=77); await settle(hass)
    check("...and a wall set point after the echo is a hold",
          c.hold is not None and c.hold.cool == 77, c.hold and c.hold.cool)
    # A wall mode change that needs no write (stored value already on plan) doesn't mute the wall either.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="wc4")
    advance(30); hass.set_source("cool", temperature=74); await settle(hass)
    advance(1); hass.set_source(temperature=77); await settle(hass)
    check("wall mode change that needed no write: a set point a minute later is a hold",
          c.hold is not None and c.hold.cool == 77, c.hold and c.hold.cool)
    CLOCK["now"] = saved_now

    # Followers: main Off at the wall, restores with the schedule paused, a follower that rounds.
    def heat_only_follower():
        return State("heat", {"hvac_modes": ["heat"], "temperature": 60, "min_temp": 40, "max_temp": 90})
    fb_follower = {"follower_entities": ["climate.f2"], "off_fallback_temperature": 45}
    fstate = lambda hass: (hass.states_map["climate.f2"].state, temp_of(hass, "climate.f2"))
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(fb_follower, states={"climate.f2": heat_only_follower()}, entry_id="fo1")
    advance(30); hass.set_source("off"); await settle(hass)
    advance(10); c._resync(None); await settle(hass)
    check("main turned Off at the wall: a follower without Off goes to the fallback", fstate(hass) == ("heat", 45), fstate(hass))
    advance(30); hass.set_source("heat"); await settle(hass)
    check("main back on at the wall: the follower is back on the schedule", fstate(hass) == ("heat", 68), fstate(hass))
    hass, c, _ = await feature_make(fb_follower, states={"climate.f2": heat_only_follower()}, entry_id="fo2")
    await c.async_pause(); await settle(hass)
    await c.async_set_mode("off"); await settle(hass)
    await c.async_set_mode("heat"); await settle(hass)
    check("paused, card Off then Heat: the follower comes back from the fallback", fstate(hass) == ("heat", 68), fstate(hass))
    hass, c, _ = await feature_make(fb_follower, states={"climate.f2": heat_only_follower()}, entry_id="fo3")
    await c.async_pause(); await settle(hass)
    advance(30); hass.set_source("off"); await settle(hass)
    check("paused, main Off at the wall: the follower goes to the fallback", fstate(hass) == ("heat", 45), fstate(hass))
    advance(30); hass.set_source("heat"); await settle(hass)
    check("paused, main back on at the wall: the follower comes back from the fallback", fstate(hass) == ("heat", 68), fstate(hass))

    f2 = State("heat", {"hvac_modes": ["off", "heat", "cool"], "temperature": 60, "min_temp": 40, "max_temp": 90})
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], "follower_offsets": {"climate.f2": -2}},
                                    states={"climate.f2": f2}, entry_id="fo4")
    await c.async_pause(); await settle(hass)
    end = CLOCK["now"] + timedelta(hours=5)
    await c.async_set_vacation(end, 55, 85); await settle(hass)
    check("paused, vacation: the follower follows it (offset -2)", temp_of(hass, "climate.f2") == 53, temp_of(hass, "climate.f2"))
    CLOCK["now"] = end + timedelta(seconds=1); c._on_timer(None); await settle(hass)
    check("paused, vacation over: main and follower go back to what they had",
          temp_of(hass) == 68 and temp_of(hass, "climate.f2") == 66, (temp_of(hass), temp_of(hass, "climate.f2")))

    windows = {"window_entities": ["binary_sensor.w"], "window_delay": 0}
    for entry_id, opts, modes in (("fo5", {**fb_follower, **windows}, ("off", "heat", "cool")),
                                  ("fo6", {**fb_follower, **windows, "cooling_enabled": False}, ("heat",))):
        hass, c, _ = await feature_make(opts, modes=modes, states={"climate.f2": heat_only_follower(), "binary_sensor.w": State("off", {})},
                                        entry_id=entry_id)
        await c.async_pause(); await settle(hass)
        hass.states_map["binary_sensor.w"] = State("on", {}); c._update_windows(); await settle(hass)
        check(f"window open ({entry_id}): the follower is at the fallback", fstate(hass) == ("heat", 45), fstate(hass))
        hass.states_map["binary_sensor.w"] = State("off", {}); c._update_windows(); await settle(hass)
        check(f"paused, window closed ({entry_id}): the follower comes back from the fallback and the main is restored",
              fstate(hass) == ("heat", 68) and temp_of(hass) == 68, (fstate(hass), temp_of(hass)))

    # A follower that rounds (step 1, 68.5 shows as 69) is in place and doesn't use up the repeats.
    f2 = State("heat", {"hvac_modes": ["off", "heat"], "temperature": 60, "min_temp": 40, "max_temp": 90, "target_temp_step": 1})
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"]}, schedule=[{"start": 0, "heat": 68.5, "cool": 76, "label": "Home"}],
                                    states={"climate.f2": f2}, entry_id="fr1")
    def follower_reports(value):
        s = hass.states_map["climate.f2"]; hass.states_map["climate.f2"] = State(s.state, {**s.attributes, "temperature": value})
    for _ in range(5):
        follower_reports(69); advance(10); c._resync(None); await settle(hass)
    follower_reports(80)
    for _ in range(3):
        advance(10); c._resync(None); await settle(hass)
    check("a follower that rounds, then changed by hand: put back", temp_of(hass, "climate.f2") == 68.5, temp_of(hass, "climate.f2"))
    # One that won't take a value is left alone after a few tries, but not once it reports something new.
    at(2026, 9, 23, 12)
    f2 = State("cool", {"hvac_modes": ["off", "heat", "cool"], "temperature": 60, "min_temp": 45, "max_temp": 90})
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"]}, states={"climate.f2": f2}, entry_id="fr2")
    hass.calls.clear()
    for _ in range(6):
        follower_reports(79); await c._async_write_followers(68, 74)
    tries = sum(1 for sv, d in hass.calls if sv == "set_temperature" and d.get("entity_id") == "climate.f2")
    follower_reports(85); await c._async_write_followers(68, 74)
    again = sum(1 for sv, d in hass.calls if sv == "set_temperature" and d.get("entity_id") == "climate.f2") - tries
    check("a follower that won't take it is left alone, until it reports a different value", tries <= 3 and again == 1, (tries, again))
    CLOCK["now"] = saved_now

    # Catching up on what happened while Home Assistant was down or the thermostat unavailable.
    night_wake = [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep", "mode": "off"},
                  {"start": 360, "heat": 68, "cool": 76, "label": "Wake", "mode": "heat"}]
    async def restart_from(saved, schedule, state, options=None, entry_id="cu", states=None):
        h = Hass(["off", "heat", "cool"])
        h.states_map[SRC] = State(state, h.states_map[SRC].attributes)
        h.states_map.update(states or {})
        e = types.SimpleNamespace(entry_id=entry_id, title="Feat", options={"deadband": 3, **(options or {})},
                                  data={"climate_entity": SRC, "initial_schedule": [schedule for _ in range(7)]})
        cc = controller_mod.ComfortController(h, e); h.controller = cc
        async def stored(): return saved
        cc._store.async_load = stored
        await cc.async_load(); cc.async_start(); await settle(h)
        return h, cc
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make(schedule=night_wake, entry_id="cu1")
    hass.set_source("off"); await settle(hass)
    saved_night = c._data_to_save()
    at(2026, 9, 24, 6, 5)   # Home Assistant was down across 06:00
    hass2, c2 = await restart_from(saved_night, night_wake, "off", entry_id="cu1b")
    check("restart across a block boundary: the new block's mode is applied", hass2.states_map[SRC].state == "heat", hass2.states_map[SRC].state)
    saved_after = c2._data_to_save()
    check("...and the new block is saved as applied", saved_after.get("applied_through") == CLOCK["now"].isoformat(), saved_after.get("applied_through"))
    at(2026, 9, 24, 6, 30)
    hass2.set_source("cool"); await settle(hass2)   # someone picks Cool at the wall mid-block
    hass3, c3 = await restart_from(c2._data_to_save(), night_wake, "cool", entry_id="cu1c")
    check("restart within the same block: mode not re-applied", hass3.states_map[SRC].state == "cool", hass3.states_map[SRC].state)
    old_data = {k: v for k, v in saved_night.items() if k not in ("applied_through", "reapply")}
    at(2026, 9, 24, 6, 5)
    hass4, c4 = await restart_from(old_data, night_wake, "off", entry_id="cu1d")
    check("stored data without the applied block (older version): no catch-up", hass4.states_map[SRC].state == "off", hass4.states_map[SRC].state)
    # Someone is home again after the restart, and Away ended while we were down.
    at(2026, 9, 24, 5, 0)
    pres_cu = {"presence_entities": ["person.a"], "away_heat": 60, "away_cool": 82, "away_delay": 10}
    hass, c, _ = await feature_make({**pres_cu}, schedule=night_wake, states={"person.a": State("home", {})}, entry_id="cu5")
    hass.set_source("off"); await settle(hass)
    saved_away = {**c._data_to_save(), "away": True}
    at(2026, 9, 24, 6, 5)
    hass5, c5 = await restart_from(saved_away, night_wake, "off", options=pres_cu, entry_id="cu5b", states={"person.a": State("home", {})})
    check("Away ended while down: the block that began meanwhile is applied", not c5.away and hass5.states_map[SRC].state == "heat", (c5.away, hass5.states_map[SRC].state))
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make(schedule=night_wake, entry_id="cu2")
    hass.set_source("off"); await settle(hass)
    hass.set_source("unavailable"); await settle(hass)
    at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(hass)
    check("block boundary while unavailable: nothing to write to yet", hass.states_map[SRC].state == "unavailable")
    advance(2); hass.set_source("off"); await settle(hass)
    check("thermostat available again: the block that began meanwhile is applied", hass.states_map[SRC].state == "heat", hass.states_map[SRC].state)

    # A window pause comes back to the right state: blocks that began meanwhile, user choices, an unavailable thermostat.
    import json
    wopts = {"window_entities": ["binary_sensor.w"], "window_delay": 0}
    def contact(hass, c, value):
        hass.states_map["binary_sensor.w"] = State(value, {}); c._update_windows()
    async def wmake(entry_id, schedule=None, options=None):
        return await feature_make({**wopts, **(options or {})}, schedule=schedule,
                                  states={"binary_sensor.w": State("off", {})}, entry_id=entry_id)
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await wmake("wp1", night_wake)
    hass.set_source("off"); await settle(hass)
    contact(hass, c, "on"); await settle(hass)
    at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(hass)
    check("window open: still off when the Wake block starts", hass.states_map[SRC].state == "off", hass.states_map[SRC].state)
    contact(hass, c, "off"); await settle(hass)
    check("window closed: a block with a mode that began meanwhile is applied even from Off", hass.states_map[SRC].state == "heat", hass.states_map[SRC].state)
    check("...and the block is saved as applied", c._data_to_save().get("applied_through") == datetime(2026, 9, 24, 6, 0, 1, tzinfo=TZ).astimezone(timezone.utc).isoformat(),
          c._data_to_save().get("applied_through"))
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await wmake("wp1b", night_wake)
    hass.set_source("off"); await settle(hass)
    contact(hass, c, "on"); await settle(hass)
    at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(hass)
    await c.async_set_mode("off"); await settle(hass)   # chosen on the card after the block began: that wins
    contact(hass, c, "off"); await settle(hass)
    check("window closed: Off chosen during the pause after the block began is kept", hass.states_map[SRC].state == "off", hass.states_map[SRC].state)

    at(2026, 9, 23, 12)
    heat_block = [{"start": 0, "heat": 68, "cool": 74, "label": "Home", "mode": "heat"}]
    hass, c, _ = await wmake("wp2", heat_block)
    hass.set_source("cool"); await settle(hass)   # picked at the wall; the block's Heat began long ago
    contact(hass, c, "on"); await settle(hass)
    contact(hass, c, "off"); await settle(hass)
    check("window closed, no block began: the mode chosen before is kept, not the block's", hass.states_map[SRC].state == "cool", hass.states_map[SRC].state)

    # A lone temperature while shown Off goes to the side that comes back: the window pause's mode, else the last one used.
    hass, c, _ = await wmake("wp2b", heat_block)
    hass.set_source("cool"); await settle(hass)
    check("shown Cool: nothing is hidden behind the mode", c.proxy_mode() == "cool", c.proxy_mode())
    contact(hass, c, "on"); await settle(hass)
    check("shown Off in a window pause after Cool: Cool is the mode behind the Off",
          c.proxy_mode() == "off" and c.mode_behind_off() == "cool", (c.proxy_mode(), c.mode_behind_off()))
    await c.async_set_mode("off"); await settle(hass)   # Off chosen during the pause: it comes back Off, so the last active mode decides
    check("Off chosen during the pause: the last active mode is behind the Off", c.mode_behind_off() == "cool", c.mode_behind_off())
    contact(hass, c, "off"); await settle(hass)
    hass, c, _ = await feature_make({"off_fallback_temperature": 45}, modes=("heat", "cool"), entry_id="wp2c")
    hass.set_source("cool"); await settle(hass)
    await c.async_set_mode("off"); await settle(hass)
    check("shown Off through virtual Off after Cool: Cool is the mode behind the Off",
          c.virtual_off and c.mode_behind_off() == "cool", (c.virtual_off, c.mode_behind_off()))

    hass, c, _ = await wmake("wp3")
    hass.set_source("unavailable"); await settle(hass)
    contact(hass, c, "on"); await settle(hass)
    hass.set_source("heat"); await settle(hass)
    check("window open, back from unavailable: held off", hass.states_map[SRC].state == "off", hass.states_map[SRC].state)
    contact(hass, c, "off"); await settle(hass)
    check("window opened while the thermostat was unavailable: it returns to its last active mode",
          hass.states_map[SRC].state == "heat", hass.states_map[SRC].state)
    bad = {**c._data_to_save(), "window_phase": "open", "window_restore": {"mode": "unavailable", "heat": 68, "cool": 74, "fan": None}}
    hass, c = await restart_from(bad, [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}], "off", options=wopts, entry_id="wp3b",
                                 states={"binary_sensor.w": State("off", {})})
    check("a stored 'unavailable' to come back to is not sent to the thermostat", hass.states_map[SRC].state == "heat", hass.states_map[SRC].state)

    hass, c, _ = await wmake("wp4")
    contact(hass, c, "on"); await settle(hass)
    check("window open: off", hass.states_map[SRC].state == "off", hass.states_map[SRC].state)
    hass.set_source("unavailable"); await settle(hass)
    contact(hass, c, "off"); await settle(hass)
    check("window closed while the thermostat is unavailable: the pause is kept", c.window_suppressed and c._window_restore is not None,
          (c._window_phase, c._window_restore))
    advance(30); hass.set_source("off"); await settle(hass)
    check("thermostat available again: it goes back to what it was", hass.states_map[SRC].state == "heat" and not c.window_suppressed,
          (hass.states_map[SRC].state, c._window_phase))
    hass, c, _ = await wmake("wp4b")
    contact(hass, c, "on"); await settle(hass)
    hass.set_source("unavailable"); await settle(hass)
    contact(hass, c, "off"); await settle(hass)
    saved_wp = json.loads(json.dumps(c._data_to_save()))
    hass, c = await restart_from(saved_wp, [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}], "unavailable", options=wopts, entry_id="wp4c",
                                 states={"binary_sensor.w": State("off", {})})
    check("restart with the thermostat unavailable: still paused", c.window_suppressed, c._window_phase)
    advance(30); hass.set_source("off"); await settle(hass)
    check("...and it comes back to what it was when the thermostat does", hass.states_map[SRC].state == "heat" and not c.window_suppressed,
          (hass.states_map[SRC].state, c._window_phase))

    hass, c, _ = await wmake("wp5")
    contact(hass, c, "on"); await settle(hass)
    real_services, reopened = hass.services, []
    async def reopen_midway(domain, service, data, blocking=False, return_response=False):
        if service == "set_hvac_mode" and data.get("hvac_mode") == "heat" and not reopened:
            reopened.append(True)
            contact(hass, c, "on")   # the window opens again while the restore is going out
        return await real_services.async_call(domain, service, data, blocking, return_response)
    hass.services = types.SimpleNamespace(async_call=reopen_midway)
    contact(hass, c, "off"); await settle(hass)
    hass.services = real_services
    check("window reopened while resuming: what to come back to is not replaced by the Off state",
          c._window_restore is not None and c._window_restore.get("mode") == "heat", c._window_restore)
    contact(hass, c, "off"); await settle(hass)
    check("...and when it closes again the thermostat is back on", hass.states_map[SRC].state == "heat" and not c.window_suppressed,
          (hass.states_map[SRC].state, c._window_phase))
    hass, c, _ = await wmake("wp6")
    contact(hass, c, "on"); await settle(hass)
    real_services, reopened = hass.services, []
    async def flicker_midway(domain, service, data, blocking=False, return_response=False):
        if service == "set_hvac_mode" and data.get("hvac_mode") == "heat" and not reopened:
            reopened.append(True)
            contact(hass, c, "on"); contact(hass, c, "off")   # open and shut again while the restore is going out
            await asyncio.sleep(0)
        return await real_services.async_call(domain, service, data, blocking, return_response)
    hass.services = types.SimpleNamespace(async_call=flicker_midway)
    contact(hass, c, "off"); await settle(hass)
    hass.services = real_services
    check("window flickers while resuming: it still ends up resumed", hass.states_map[SRC].state == "heat" and not c.window_suppressed,
          (hass.states_map[SRC].state, c._window_phase))
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="cu3")
    await c.async_pause(); hass.set_source(temperature=70); await settle(hass)
    vac_end = CLOCK["now"] + timedelta(hours=5)
    await c.async_set_vacation(vac_end, 55, 85); await settle(hass)
    import json
    saved_vac = json.loads(json.dumps(c._data_to_save()))  # as storage hands it back
    check("paused vacation: thermostat at the vacation set point", temp_of(hass) == 55, temp_of(hass))
    CLOCK["now"] = vac_end + timedelta(hours=1)
    hass6, c6 = await restart_from(saved_vac, [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}], "heat",
                                   entry_id="cu3b", states={SRC: State("heat", {**hass.states_map[SRC].attributes})})
    check("paused, vacation ended while down: thermostat put back", c6.vacation is None and temp_of(hass6) == 70, (c6.vacation, temp_of(hass6)))
    hass7, c7 = await restart_from(saved_vac, [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}], "unavailable",
                                   entry_id="cu3c", states={SRC: State("unavailable", {**hass.states_map[SRC].attributes})})
    c7.hass.states_map[SRC] = State("heat", {**hass.states_map[SRC].attributes})
    c7._source_changed(Event({"old_state": State("unavailable", {}), "new_state": c7.hass.states_map[SRC]})); await settle(hass7)
    check("...also when the thermostat only comes back later", temp_of(hass7) == 70, temp_of(hass7))
    CLOCK["now"] = saved_now

    # Unload: every store is saved (awaited) before the replacement controller can read it,
    # and stopping leaves nothing pending to land on the old Store objects afterwards.
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(entry_id="flush")
    hass.set_source(hvac_action="heating"); await settle(hass)
    advance(10)
    SAVES.clear(); DELAYED.clear()
    await c.async_save_now()
    saved = dict(SAVES)
    check("save_now writes the main, runtime and learning stores",
          set(saved) == {"comfort_schedule.flush", "comfort_schedule.flush.runtime", "comfort_schedule.flush.learning"},
          list(saved))
    heat_seconds = sum(d.get("heat", 0) for d in saved.get("comfort_schedule.flush.runtime", {}).get("days", {}).values())
    check("save_now accrues the run in progress into the runtime save", heat_seconds >= 600, heat_seconds)
    DELAYED.clear()
    c.async_stop()
    check("stop leaves no save pending", not DELAYED, DELAYED)

    # Regressions the second review pass found in the first pass's controller fixes.
    # A follower without a step attribute: a half-degree plan change still goes out once.
    at(2026, 9, 23, 12)
    wide = {"hvac_modes": ["off", "heat"], "min_temp": 5, "max_temp": 30}
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], "cooling_enabled": False, "deadband": 0},
                                    schedule=[{"start": 0, "heat": 20.5, "cool": 30, "label": "Home"}], modes=("off", "heat"),
                                    states={SRC: State("heat", {**wide, "current_temperature": 19, "temperature": 20.0, "hvac_action": "idle"}),
                                            "climate.f2": State("heat", {**wide, "temperature": 20.0})}, entry_id="p2a1")
    check("a follower 0.5 off with no step attribute is still written", temp_of(hass, "climate.f2") == 20.5, temp_of(hass, "climate.f2"))
    s = hass.states_map["climate.f2"]; new = State(s.state, {**s.attributes, "temperature": 21}); hass.states_map["climate.f2"] = new
    c._window_device_changed(Event({"entity_id": "climate.f2", "old_state": s, "new_state": new}))  # its answer
    hass.calls.clear(); advance(10); c._resync(None); await settle(hass)
    check("...and once it reports the rounded value it isn't written again", not [x for x in hass.calls if x[1].get("entity_id") == "climate.f2"], hass.calls)

    # A restart during Away, before the presence entities load: carry on as Away, don't enter the block.
    away_day = [{"start": 0, "heat": 68, "cool": 74, "label": "Night", "mode": "heat"}, {"start": 600, "heat": 60, "cool": 80, "label": "Out", "mode": "off"}]
    away_saved = {"away": True, "applied_block": [2, 0, 0], "last_active_mode": "heat", "filter_since": "2026-09-01"}
    away_opts = {"presence_entities": ["person.a"], "away_heat": 62, "away_cool": 80, "away_delay": 10}
    hass, c = await restart_from(away_saved, away_day, "heat", options=away_opts, entry_id="p2a2")
    check("restart during Away, presence not loaded: an Off block isn't entered",
          hass.states_map[SRC].state == "heat" and not [x for x in hass.calls if x[0] == "set_hvac_mode"], (hass.states_map[SRC].state, hass.calls))
    check("...and the Away set points are the ones written", temp_of(hass) == 62, temp_of(hass))
    hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
    check("...presence says still away: Away, thermostat untouched", c.away and hass.states_map[SRC].state == "heat" and temp_of(hass) == 62,
          (c.away, hass.states_map[SRC].state, temp_of(hass)))
    hass, c = await restart_from(away_saved, away_day, "heat", options=away_opts, entry_id="p2a2b")
    hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(hass)
    check("...presence says home: the block that began meanwhile is applied", not c.away and hass.states_map[SRC].state == "off", (c.away, hass.states_map[SRC].state))

    # A vacation that ended while down is dropped from storage, not restored on every start.
    vac_saved = {"schedule": [[{"start": 0, "heat": 68, "cool": 74, "label": "Home"}] for _ in range(7)], "schedule_enabled": False,
                 "applied_block": [2, 0, 0], "filter_since": "2026-09-01",
                 "vacation": {"start": (CLOCK["now"] - timedelta(days=3)).isoformat(), "end": (CLOCK["now"] - timedelta(hours=1)).isoformat(),
                              "heat": 55, "cool": 85, "before": [70, 76]}}
    DELAYED.clear()
    hass, c = await restart_from(vac_saved, [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}], "heat", entry_id="p2a3")
    check("a vacation that ended while down is saved away", ("comfort_schedule.p2a3", 1) in DELAYED, DELAYED)

    # The vacation ends during a window pause with the schedule paused: the window resume puts back what it was.
    hass, c, _ = await wmake("p2a4")
    await c.async_pause(); await settle(hass)
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=1), 55, 85); await settle(hass)
    before_vac = c.vacation["before"]
    contact(hass, c, "on"); await settle(hass)
    advance(24 * 60 + 1); c._on_timer(None); await settle(hass)
    contact(hass, c, "off"); await settle(hass)
    check("vacation ended during a window pause: the window resume writes the set points from before it",
          c.vacation is None and hass.states_map[SRC].state == "heat" and temp_of(hass) == before_vac[0], (c.vacation, hass.states_map[SRC].state, temp_of(hass), before_vac))

    # An edit during a block that continues past midnight keeps it applied, so a reconnect doesn't redo its mode.
    at(2026, 9, 22, 23)
    night_cont = [{"start": 0, "heat": 62, "cool": 80, "label": "Night", "mode": "heat"}, {"start": 360, "heat": 68, "cool": 74, "label": "Day", "mode": "heat"},
                  {"start": 1320, "heat": 62, "cool": 80, "label": "Night", "mode": "heat"}]
    hass, c, _ = await feature_make(schedule=night_cont, entry_id="p2a5")
    c._enter_running(); await settle(hass)
    at(2026, 9, 23, 1)
    await c.async_set_mode("off"); await settle(hass)
    edited = [[dict(p) for p in night_cont] for _ in range(7)]
    edited[2][0]["heat"] = 63
    await c.async_set_schedule(edited); await settle(hass)
    hass.set_source("unavailable"); await settle(hass); hass.set_source("off"); await settle(hass)
    check("schedule edit in a block that continues past midnight: a reconnect keeps what the user chose",
          hass.states_map[SRC].state == "off", hass.states_map[SRC].state)

    # A hold adjusted hours later isn't written over the log entry of the first change.
    at(2026, 9, 23, 8)
    day3 = [{"start": 0, "heat": 62, "cool": 80, "label": "Night"}, {"start": 360, "heat": 68, "cool": 74, "label": "Morning"},
            {"start": 1260, "heat": 62, "cool": 80, "label": "Night"}]
    hass, c, _ = await feature_make({"hold_default": "indefinite"}, schedule=day3, entry_id="p2a6")
    await c.async_set_hold(heat=70, changed="heat"); await settle(hass)
    advance(5)
    await c.async_set_hold(heat=72, changed="heat"); await settle(hass)
    check("a later step of the same adjustment still updates its log entry", [e["heat"] for e in c.suggestions.log] == [72.0], c.suggestions.log)
    at(2026, 9, 23, 22)
    await c.async_set_hold(heat=64, changed="heat"); await settle(hass)
    check("a hold adjusted hours later leaves the logged change alone", [(e["label"], e["heat"]) for e in c.suggestions.log] == [("Morning", 72.0)],
          [(e["label"], e["heat"]) for e in c.suggestions.log])

    # Off, then unavailable, then a window: it goes back to Off.
    at(2026, 9, 23, 12)
    hass, c, _ = await wmake("p2a7")
    await c.async_set_mode("off"); await settle(hass)
    hass.set_source("unavailable"); await settle(hass)
    contact(hass, c, "on"); await settle(hass)
    hass.set_source("off"); await settle(hass)
    contact(hass, c, "off"); await settle(hass)
    check("Off, unavailable, window open and closed: still Off", hass.states_map[SRC].state == "off" and not c.window_suppressed,
          (hass.states_map[SRC].state, c._window_phase, c._window_restore))

    # The delay timer fires while the restore is going out: that resume is turned away, and the pause must still end.
    hass, c, _ = await wmake("p2a8", options={"window_delay": 5})
    contact(hass, c, "on"); await settle(hass)
    contact(hass, c, "off"); await settle(hass)
    advance(6)
    real_services, fired = hass.services, []
    async def timer_midway(domain, service, data, blocking=False, return_response=False):
        if service == "set_hvac_mode" and data.get("hvac_mode") == "heat" and not fired:
            fired.append(True)
            contact(hass, c, "on"); contact(hass, c, "off")   # reopened and closed: a new delay starts
            advance(6); c._window_timer(None)                  # ...and its timer fires before this restore is done
            await asyncio.sleep(0)
        return await real_services.async_call(domain, service, data, blocking, return_response)
    hass.services = types.SimpleNamespace(async_call=timer_midway)
    c._window_timer(None); await settle(hass)
    hass.services = real_services
    check("delay timer fires during a resume: the pause still ends", not c.window_suppressed and hass.states_map[SRC].state == "heat",
          (c._window_phase, hass.states_map[SRC].state))
    CLOCK["now"] = saved_now


# --- Controller pass 2: native Heat/Cool without a range, forced emulation, device-widened gaps,
# re-applied block modes, virtual Off set points, half-degree steps.
async def run_controller_pass2():
    import logging
    saved_now = CLOCK["now"]
    warnings = []
    class Cap(logging.Handler):
        def emit(self, record): warnings.append(record.getMessage())
    cap = Cap(level=logging.WARNING)
    logging.getLogger("cs.controller").addHandler(cap)

    async def make(options=None, schedule=None, modes=("off", "heat", "cool"), states=None, entry_id="p15", src=None, unit=None, wrap=None):
        hass = Hass(list(modes))
        if unit: hass.config.units.temperature_unit = unit
        if wrap: wrap(hass)
        if src is not None: hass.states_map[SRC] = src
        hass.states_map.update(states or {})
        day = schedule or [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}]
        entry = types.SimpleNamespace(entry_id=entry_id, title="P15", options={"deadband": 3, **(options or {})},
                                      data={"climate_entity": SRC, "initial_schedule": [day for _ in range(7)]})
        c = controller_mod.ComfortController(hass, entry); hass.controller = c
        c.async_send_notification = lambda t, m: None
        await c.async_load(); c.async_start(); await settle(hass)
        return hass, c

    # A thermostat that doesn't publish target_temp_step is assumed to step by 1 in °C too. A device that rounds
    # to whole degrees then doesn't make our own 20.5 look like a wall change (or a 7.5 Off fallback that reads
    # back as 8 get resent); the price is that a real 0.5 wall change within the write grace goes unseen.
    at(2026, 9, 23, 12)
    base = {"hvac_modes": ["off", "heat"], "current_temperature": 19, "min_temp": 5, "max_temp": 30, "hvac_action": "idle"}
    hass, c = await make({"cooling_enabled": False, "deadband": 0}, schedule=[{"start": 0, "heat": 20.0, "cool": 30, "label": "Home"}],
                         src=State("heat", dict(base, temperature=18.0)), modes=("off", "heat"), unit="\u00b0C", entry_id="p15a")
    advance(0.5)
    hass.set_source(temperature=20.5); await settle(hass)
    check("no target_temp_step in C: 0.5 off our write within the grace is rounding, not a wall change", c.hold is None, c.hold)
    f2 = State("heat", {"hvac_modes": ["off", "heat"], "temperature": 20.0, "min_temp": 5, "max_temp": 30})
    hass, c = await make({"follower_entities": ["climate.f2"], "cooling_enabled": False, "deadband": 0}, schedule=[{"start": 0, "heat": 20.5, "cool": 30, "label": "Home"}],
                          src=State("heat", dict(base, temperature=20.0)), states={"climate.f2": f2}, modes=("off", "heat"), unit="\u00b0C", entry_id="p15b")
    check("a C follower without a step still gets 20.5 on the first write", hass.states_map["climate.f2"].attributes["temperature"] == 20.5,
          hass.states_map["climate.f2"].attributes["temperature"])

    # Heat/Cool without a target range: ours, or unsupported, never rejected writes forever.
    def reject_range(hass):
        orig = hass._call
        async def call(domain, service, data, blocking=False, return_response=False):
            if service == "set_temperature" and "target_temp_low" in data:
                hass.calls.append(("REJECTED", dict(data))); raise HomeAssistantError("entity does not support target temperature range")
            return await orig(domain, service, data, blocking, return_response)
        hass.services = types.SimpleNamespace(async_call=call)
    modes4 = ("off", "heat", "cool", "heat_cool")
    single = State("heat_cool", {"hvac_modes": list(modes4), "current_temperature": 70, "temperature": 72, "min_temp": 40, "max_temp": 95,
                                 "hvac_action": "idle", "supported_features": 1})
    hass, c = await make(src=single, modes=modes4, wrap=reject_range, entry_id="p15c")
    for _ in range(4):
        advance(10); c._resync(None); await settle(hass)
    rejected = [x for x in hass.calls if x[0] == "REJECTED"]
    check("heat_cool with a single target isn't native, and we switch Heat and Cool ourselves",
          not c.uses_native_heat_cool() and c.emulating and hass.states_map[SRC].state in ("heat", "cool") and not rejected,
          (c.uses_native_heat_cool(), c.emulating, hass.states_map[SRC].state, len(rejected)))
    advance(10); hass.set_source(temperature=71); await settle(hass)
    check("...so a wall set point change is seen as a hold", c.hold is not None and c.hold.heat == 71, c.hold)
    ranged = State("heat_cool", {"hvac_modes": list(modes4), "current_temperature": 70, "target_temp_low": 68, "target_temp_high": 74,
                                 "min_temp": 40, "max_temp": 95, "hvac_action": "idle", "supported_features": 3})
    hass, c = await make(src=ranged, modes=modes4, entry_id="p15c2")
    check("heat_cool with a target range stays native", c.uses_native_heat_cool() and not c.emulating and hass.states_map[SRC].state == "heat_cool")
    # No Cool to switch to: heat_cool stays unsupported. Nothing is sent (a low and a high would only be rejected).
    warnings.clear()
    single3 = State("heat_cool", {"hvac_modes": ["off", "heat", "heat_cool"], "current_temperature": 70, "temperature": 72, "min_temp": 40,
                                  "max_temp": 95, "hvac_action": "idle", "supported_features": 1})
    hass, c = await make(src=single3, modes=("off", "heat", "heat_cool"), wrap=reject_range, entry_id="p15d")
    for _ in range(5):
        advance(10); c._resync(None); await settle(hass)
    rejected = [x for x in hass.calls if x[0] == "REJECTED"]
    could_not = [w for w in warnings if w.startswith("Could not update")]
    check("a one-target Heat/Cool with no Cool to switch to is sent no low/high at all", len(rejected) == 0, len(rejected))
    check("...so there is nothing to warn about", len(could_not) == 0, could_not)

    # After a success, a new failure warns again.
    at(2026, 9, 23, 12)
    flaky = {"fail": True}
    def reject_while_failing(hass):
        orig = hass._call
        async def call(domain, service, data, blocking=False, return_response=False):
            if service == "set_temperature" and flaky["fail"]:
                hass.calls.append(("REJECTED", dict(data))); raise HomeAssistantError("cloud API error")
            return await orig(domain, service, data, blocking, return_response)
        hass.services = types.SimpleNamespace(async_call=call)
    warnings.clear()
    hass, c = await make(wrap=reject_while_failing, entry_id="p15i")
    for _ in range(3):
        advance(10); c._resync(None); await settle(hass)
    check("a cloud thermostat that keeps erroring: tried at every resync, one warning",
          len([x for x in hass.calls if x[0] == "REJECTED"]) == 4 and len([w for w in warnings if w.startswith("Could not update")]) == 1,
          (len([x for x in hass.calls if x[0] == "REJECTED"]), warnings))
    flaky["fail"] = False
    advance(10); c._resync(None); await settle(hass)
    check("...and it goes through once the API is back", temp_of(hass) == 68, temp_of(hass))
    flaky["fail"] = True
    await c.async_set_hold(heat=70, changed="heat"); await settle(hass)
    advance(10); c._resync(None); await settle(hass)
    check("after a success, a new failure warns again (and repeats of it don't)",
          len([w for w in warnings if w.startswith("Could not update")]) == 2, warnings)
    flaky["fail"] = False

    # "Switch Heat and Cool myself" turned on while the thermostat is already in its own heat_cool.
    at(2026, 9, 23, 12)
    hass, c = await make({"force_heat_cool_emulation": True}, src=ranged, modes=modes4, entry_id="p15e",
                         schedule=[{"start": 0, "heat": 66, "cool": 76, "label": "Home"}])
    check("forced emulation while already in heat_cool: we take over without re-picking the mode",
          c.emulating and hass.states_map[SRC].state in ("heat", "cool") and c.proxy_mode() == "heat_cool",
          (c.emulating, hass.states_map[SRC].state))

    # A thermostat whose own deadband is wider than ours widens the gap we wrote.
    def widen_gap(hass):
        orig = hass._call
        async def call(domain, service, data, blocking=False, return_response=False):
            if service == "set_temperature" and "target_temp_low" in data and data["target_temp_high"] - data["target_temp_low"] < 5:
                data = dict(data, target_temp_high=data["target_temp_low"] + 5)
            return await orig(domain, service, data, blocking, return_response)
        hass.services = types.SimpleNamespace(async_call=call)
    at(2026, 9, 23, 5, 59)
    wide = State("heat_cool", {"hvac_modes": list(modes4), "current_temperature": 70, "target_temp_low": 62, "target_temp_high": 80,
                               "min_temp": 40, "max_temp": 95, "hvac_action": "idle", "supported_features": 3})
    sched = [{"start": 0, "heat": 62, "cool": 80, "label": "Night"}, {"start": 360, "heat": 70, "cool": 74, "label": "Day"}]
    hass, c = await make(src=wide, modes=modes4, schedule=sched, wrap=widen_gap, entry_id="p15f")
    at(2026, 9, 23, 6, 0); c._on_timer(None); await settle(hass)
    check("a gap the thermostat itself widened (70/74 -> 70/75) isn't a wall change",
          c.hold is None and not c.suggestions.log, (c.hold, c.suggestions.log))
    advance(1); hass.set_source(target_temp_low=72); await settle(hass)
    check("...but a wall change of the low side right after still holds", c.hold is not None and c.hold.heat == 72, c.hold)

    # A block that's already applied isn't re-applied when Away, a vacation or a hold ends.
    at(2026, 9, 23, 8)
    blocks = [{"start": 0, "heat": 62, "cool": 80, "label": "Night", "mode": "heat"}, {"start": 360, "heat": 68, "cool": 74, "label": "Day", "mode": "heat"}]
    opts = {"presence_entities": ["person.a"], "away_heat": 60, "away_cool": 82, "away_delay": 0, "hold_default": 60}
    hass, c = await make(opts, schedule=blocks, states={"person.a": State("home", {})}, entry_id="p15g")
    c._enter_running(); await settle(hass)
    await c.async_set_mode("off"); await settle(hass)
    at(2026, 9, 23, 9)
    hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
    at(2026, 9, 23, 10)
    hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(hass)
    check("end of Away in an already applied block: what the user chose (Off) stays",
          not c.away and hass.states_map[SRC].state == "off", (c.away, hass.states_map[SRC].state))
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=2), 58, 85); await settle(hass)
    await c.async_cancel_vacation(); await settle(hass)
    check("a cancelled vacation in an already applied block: Off stays", hass.states_map[SRC].state == "off", hass.states_map[SRC].state)
    await c.async_set_mode("heat"); await settle(hass)
    await c.async_set_hold(heat=70, changed="heat", duration=60); await settle(hass)
    await c.async_set_mode("off"); await settle(hass)
    advance(61); c._on_timer(None); await settle(hass)
    check("a hold ending in an already applied block: Off stays", c.hold is None and hass.states_map[SRC].state == "off", (c.hold, hass.states_map[SRC].state))
    # ...but a block that began meanwhile is still applied.
    await c.async_set_hold(heat=70, changed="heat", duration="indefinite"); await settle(hass)
    at(2026, 9, 23, 23)
    await c.async_resume(); await settle(hass)
    await c.async_set_hold(heat=70, changed="heat", duration=30); await settle(hass)
    at(2026, 9, 24, 0, 40)
    c._on_timer(None); await settle(hass)
    check("a hold ending after a new block began: the new block's mode applies", hass.states_map[SRC].state == "heat", hass.states_map[SRC].state)

    # A set point change while the thermostat only pretends to be Off.
    at(2026, 9, 23, 12)
    cool_only = State("cool", {"hvac_modes": ["heat", "cool"], "current_temperature": 75, "temperature": 74, "min_temp": 40, "max_temp": 95, "hvac_action": "idle"})
    hass, c = await make({"off_fallback_temperature": 45}, src=cool_only, modes=("heat", "cool"), entry_id="p15h")
    await c.async_set_mode("off"); await settle(hass)
    check("virtual Off on a thermostat without Off runs it in Heat at the fallback", c.virtual_off and hass.states_map[SRC].state == "heat" and temp_of(hass) == 45)
    await c.async_set_hold(c.setpoints()[0], 76, "cool"); await settle(hass)
    check("a lone cool set point in virtual Off brings Cool back and writes it",
          not c.virtual_off and hass.states_map[SRC].state == "cool" and temp_of(hass) == 76 and c.proxy_mode() == "cool",
          (c.virtual_off, hass.states_map[SRC].state, temp_of(hass)))

    logging.getLogger("cs.controller").removeHandler(cap)
    CLOCK["now"] = saved_now


# --- Packet 16: learning rates, filter hours, degree-day coverage, units, forecast staleness, health message, old dismissals.
async def run_packet16():
    saved_now = CLOCK["now"]
    sug_mod = sys.modules["cs.suggestions"]; run_mod = sys.modules["cs.runtime"]; learn_mod = sys.modules["cs.learning"]

    # A variable-speed system recovers in 60 min, then holds the set point for 3 h: the sample is the recovery.
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await health_make(66, sp=70)
    hass.set_source(hvac_action="heating")
    health_step(hass, c, 60, current_temperature=69); health_step(hass, c, 180, current_temperature=70)
    health_step(hass, c, 0, hvac_action="idle"); health_step(hass, c, 3)
    check("P2E-1: rate is learned up to reaching the target band (3 in 60 min = 3/h), not over the 4 h hold",
          len(c.learning.samples) == 1 and c.learning.samples[0]["rate"] == 3.0, c.learning.samples)
    # A run that never gets there is measured whole, as before.
    hass, c, _ = await health_make(60, sp=70)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 20, current_temperature=62)
    health_step(hass, c, 0, hvac_action="idle"); health_step(hass, c, 3)
    check("P2E-1: a run that never reaches the target keeps the whole run (2 in 20 min = 6/h)",
          len(c.learning.samples) == 1 and c.learning.samples[0]["rate"] == 6.0, c.learning.samples)
    # A run that started at the target teaches nothing.
    hass, c, _ = await health_make(69.5, sp=70)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 30, current_temperature=70.4)
    health_step(hass, c, 0, hvac_action="idle"); health_step(hass, c, 3)
    check("P2E-1: a run that started at the target leaves no sample", c.learning.samples == [], c.learning.samples)
    hass, c, _ = await health_cool(76)  # cooling, set point 76 (cool side), starts at it
    health_step(hass, c, 30, current_temperature=75.2); health_step(hass, c, 0, hvac_action="idle"); health_step(hass, c, 3)
    check("P2E-1: same for cooling", c.learning.samples == [], c.learning.samples)

    # Filter hours are a running counter, not a sum of day buckets that get pruned.
    at(2026, 9, 24, 8)
    hass, c, _ = await feature_make({"filter_hours": 100}, entry_id="p16a")
    c.filter_since = "2025-01-01"; c.filter_offset = 0.0
    c.runtime.filter_seconds = 40 * 3600.0
    check("P2E-3: filter hours come from the running counter (40 h, though no day buckets are left)",
          c.filter_used_hours() == 40.0, c.filter_used_hours())
    hass.set_source(hvac_action="heating")
    for _ in range(60):
        advance(1); c._changeover_tick(None)
    check("P2E-3: ...and it grows while the system runs", c.filter_used_hours() == 41.0, c.filter_used_hours())
    data = c.runtime.dump()
    r2 = run_mod.RuntimeTracker(); r2.load(data)
    check("P2E-3: the counter is saved and loaded", getattr(r2, 'filter_seconds', None) == 41 * 3600.0, getattr(r2, 'filter_seconds', None))
    await c.async_filter_changed()
    check("P2E-3: Filter changed resets the counter", getattr(c.runtime, 'filter_seconds', None) == 0.0 and c.filter_used_hours() == 0.0, getattr(c.runtime, "filter_seconds", None))
    # Saved by v1.5.1: no counter; start it from the day buckets and the saved filter date.
    old = {"days": {"2026-09-20": {"heat": 7200.0, "cool": 0.0}, "2026-09-21": {"heat": 3600.0, "cool": 0.0}}, "since": "2026-09-20"}
    c.runtime.load(old); c.filter_since = "2026-09-20"; c.filter_offset = 3600.0
    check("P2E-3: old data without the counter starts it from the saved filter date (2 h)",
          c.filter_used_hours() == 2.0 and getattr(c.runtime, 'filter_seconds', None) == 7200.0, (c.filter_used_hours(), getattr(c.runtime, 'filter_seconds', None)))

    # Degree-day coverage: scale to the whole stretch when at least half of it had outdoor data.
    at(2026, 9, 24, 12)
    r = run_mod.RuntimeTracker()
    day = lambda d, hdd, cov=None: {"heat": 0.0, "cool": 0.0, "hdd": hdd, **({} if cov is None else {"cov": cov})}
    days = {f"2026-09-{d}": day(d, 10.0, 1440.0) for d in (21, 22, 23)}
    days["2026-09-24"] = day(24, 5.0, 720.0)
    days.update({f"2026-09-{d}": day(d, 10.0, 720.0) for d in (14, 15, 16, 17)})
    r.load({"days": days, "since": "2026-08-01"})
    w = r.compare()["week"]
    check("P2E-4: half coverage is scaled up to the whole stretch (40 -> 80)", w["prev_hdd"] == 80.0, w)
    check("P2E-4: full coverage (today counted to the minute) is unchanged", w["hdd"] == 35.0, w)
    for d in (14, 15, 16, 17): days[f"2026-09-{d}"]["cov"] = 360.0
    r.load({"days": days, "since": "2026-08-01"})
    check("P2E-4: under half coverage the degree-days are reported as 0", r.compare()["week"]["prev_hdd"] == 0, r.compare()["week"])
    for d in (14, 15, 16, 17): del days[f"2026-09-{d}"]["cov"]
    r.load({"days": days, "since": "2026-08-01"})
    check("P2E-4: old days without a coverage field count as fully covered", r.compare()["week"]["prev_hdd"] == 40.0, r.compare()["week"])
    r.add_degree_minutes(40, 65, 30)
    check("P2E-4: add_degree_minutes records the minutes counted", r.days["2026-09-24"].get("cov") == 750.0, r.days["2026-09-24"])
    # A stretch that starts on the first, partial tracked day isn't complete.
    r.load({"days": days, "since": "2026-09-14"})
    check("P2E-5: stretch starting on the first tracked day is not complete", r.compare()["week"]["complete"] is False, r.compare()["week"])
    r.load({"days": days, "since": "2026-09-13"})
    check("P2E-5: ...one that starts after it is", r.compare()["week"]["complete"] is True, r.compare()["week"])

    # Units: stored with the data, converted when it was saved in the other unit.
    try:
        rc = run_mod.RuntimeTracker("\u00b0C")
        rc.load({"days": {"2026-09-20": {"heat": 60.0, "cool": 0.0, "hdd": 18.0, "cdd": 9.0}}, "unit": "\u00b0F", "since": "2026-09-20"})
        d = rc.days["2026-09-20"]
        check("P2E-2: runtime saved in F loads into C (degree-days x5/9)", d["hdd"] == 10.0 and d["cdd"] == 5.0, d)
        check("P2E-2: runtime stores its unit", rc.dump().get("unit") == "\u00b0C", rc.dump())
        rc.load({"days": {"2026-09-20": {"heat": 60.0, "cool": 0.0, "hdd": 18.0}}})
        check("P2E-2: runtime saved without a unit is taken as the current one", rc.days["2026-09-20"]["hdd"] == 18.0, rc.days)
        rf = run_mod.RuntimeTracker("\u00b0F")
        rf.load({"days": {"2026-09-20": {"heat": 60.0, "cool": 0.0, "hdd": 10.0}}, "unit": "\u00b0C"})
        check("P2E-2: runtime saved in C loads into F (x9/5)", rf.days["2026-09-20"]["hdd"] == 18.0, rf.days)
        lc = learn_mod.Learning("\u00b0C")
        now = CLOCK["now"].isoformat()
        lc.load([{"t": now, "kind": "heat", "rate": 9.0, "out": 50.0}, {"t": now, "kind": "cool", "rate": 4.5, "out": None}], "\u00b0F")
        check("P2E-2: learning saved in F loads into C (rate x5/9, outdoor converted)",
              lc.samples[0]["rate"] == 5.0 and lc.samples[0]["out"] == 10.0 and lc.samples[1]["rate"] == 2.5 and lc.samples[1]["out"] is None, lc.samples)
        lc.load([{"t": now, "kind": "heat", "rate": 9.0, "out": 50.0}])
        check("P2E-2: learning saved without a unit is taken as the current one", lc.samples[0]["rate"] == 9.0 and lc.samples[0]["out"] == 50.0, lc.samples)
        check("P2E-2: learning stores its unit", getattr(lc, 'unit', None) == "\u00b0C", lc.unit)
    except TypeError as err:
        check("P2E-2: runtime and learning take a unit", False, repr(err))
    hass, c, _ = await feature_make(entry_id="p16u")
    check("P2E-2: both stores save the unit", c._learn_data().get("unit") == "\u00b0F" and c._runtime_data().get("unit") == "\u00b0F", (c._learn_data(), c._runtime_data()))

    # Forecast: a failed or empty refresh keeps the last good forecast until it's 6 hours old.
    at(2026, 12, 1, 22)
    night = [{"start": 0, "heat": 62, "cool": 80, "label": "Night"}, {"start": 360, "heat": 70, "cool": 76, "label": "Day"},
             {"start": 1320, "heat": 62, "cool": 80, "label": "Night"}]
    snap = {"outdoor_entity": "weather.home", "cold_snap_below": 10, "cold_snap_setback": 3}
    hass, c, _ = await feature_make(snap, schedule=night, entry_id="p16f")
    hass.states_map["weather.home"] = State("sunny", {"temperature": 8, "temperature_unit": "\u00b0F"})
    hass.forecasts = {"weather.home": {"forecast": [
        {"datetime": (CLOCK["now"] + timedelta(hours=h)).isoformat(), "temperature": 5} for h in range(24)]}}
    await c.async_refresh_forecast(); await settle(hass)
    check("P2C-9: (setup) cold snap on from the forecast", c._cold_snap, c._cold_snap)
    hass.forecasts = {"weather.home": {"forecast": []}}
    advance(60); await c.async_refresh_forecast(); await settle(hass)
    check("P2C-9: an empty refresh keeps the last forecast", c._cold_snap and c._forecast, (c._cold_snap, len(c._forecast)))
    hass.forecast_error = True
    advance(60); await c.async_refresh_forecast(); await settle(hass)
    check("P2C-9: a failed refresh keeps it too", c._cold_snap and c._forecast, (c._cold_snap, len(c._forecast)))
    advance(5 * 60); await c.async_refresh_forecast(); await settle(hass)
    check("P2C-9: ...until it is 6 hours old, then the guard stops trusting it", not c._cold_snap, c._cold_snap)
    hass.forecast_error = False
    hass.forecasts = {"weather.home": {"forecast": [
        {"datetime": (CLOCK["now"] + timedelta(hours=h)).isoformat(), "temperature": 5} for h in range(24)]}}
    await c.async_refresh_forecast(); await settle(hass)
    check("P2C-9: a good refresh brings it back", c._cold_snap, c._cold_snap)

    # The problem message measures from the re-based warning clock: expose those numbers.
    at(2026, 9, 24, 5, 0)
    hass, c, sent = await health_make(67.6, sp=68)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 180)
    check("P2B-4: no warning numbers without a problem", "warn_minutes" in c.health.as_dict() and c.health.as_dict()["warn_minutes"] is None and c.health.as_dict()["warn_change"] is None, c.health.as_dict())
    hass.set_source(temperature=72); health_step(hass, c, 45)
    h = c.health.as_dict()
    check("P2B-4: (setup) flagged after the re-based clock ran out", c.health.problem == "no_progress", (c.health.problem, h))
    check("P2B-4: warn_minutes is what the message says, shorter than the whole run",
          h.get("warn_minutes") is not None and f"{h['warn_minutes']} min" in c.health.problem_detail["message"] and h["warn_minutes"] < h["run_minutes"], (h, c.health.problem_detail))
    check("P2B-4: warn_change is the change since then", h.get("warn_change") == 0.0, h)

    # A suggestion dismissed under the old id (which included the minute) stays dismissed.
    sched = [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep"}, {"start": 390, "heat": 68, "cool": 76, "label": "Wake"}]
    hass, c, _ = await feature_make(schedule=sched, entry_id="p16s")
    for d in (23, 24, 25):
        at(2026, 9, d, 6, 0); await c.async_set_hold(heat=68, changed="heat"); await c.async_resume()
    sug = c.current_suggestions()
    check("P2B-5: (setup) an earlier start for Wake at 6:00", [(s["kind"], s["start"]) for s in sug] == [("start", 360)], sug)
    c.suggestions.dismissed = [sug_mod._id("early", "weekdays", "Wake", 390, 360)]
    check("P2B-5: dismissed under the old id (with the minute): stays hidden", c.current_suggestions() == [], c.current_suggestions())
    c.suggestions.dismissed = []
    check("P2B-5: (control) not dismissed: shown", len(c.current_suggestions()) == 1)
    CLOCK["now"] = saved_now


# --- Packet 19: learning baseline, unit change while running, upgrade-day coverage, filter reset save, warning numbers.
async def run_packet19():
    saved_now = CLOCK["now"]
    run_mod = sys.modules["cs.runtime"]

    def end_run(hass, c):
        health_step(hass, c, 1, hvac_action="idle"); health_step(hass, c, 4)

    # P3E-1: a 0.1 degree "recovery" is sensor noise, not a sample; a real one still is.
    at(2026, 12, 1, 6, 0)
    hass, c, _ = await health_make(68.9, sp=70)
    hass.set_source(hvac_action="heating")
    health_step(hass, c, 12, current_temperature=69.0); health_step(hass, c, 20, current_temperature=70.0); end_run(hass, c)
    check("P3E-1: 68.9 -> 69.0 in 12 min (to the band edge) leaves no sample", c.learning.samples == [], c.learning.samples)
    hass, c, _ = await health_make(66, sp=70)
    hass.set_source(hvac_action="heating")
    health_step(hass, c, 40, current_temperature=69.0); health_step(hass, c, 10, current_temperature=70.0); end_run(hass, c)
    check("P3E-1: 66 -> 69 in 40 min still leaves a sample at the recovery rate (4.5/h)",
          len(c.learning.samples) == 1 and c.learning.samples[0]["rate"] == 4.5, c.learning.samples)
    hass, c, _ = await health_make(60, sp=70)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 20, current_temperature=60.5, hvac_action="idle"); health_step(hass, c, 4)
    check("P3E-1: a run that never reaches the band keeps a small gain (0.5 in 20 min, the failing-system sample)",
          len(c.learning.samples) == 1 and c.learning.samples[0]["rate"] == 1.5, c.learning.samples)

    # P3E-2: the set point moves away from a room that was holding: learn the recovery from there.
    at(2026, 12, 2, 5, 0)
    hass, c, _ = await health_make(65.5, sp=66)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 5)
    hass.set_source(temperature=70)
    health_step(hass, c, 60, current_temperature=69.0); health_step(hass, c, 15, current_temperature=70.0); end_run(hass, c)
    check("P3E-2: furnace holding a setback, set point raised: one sample, measured from the raise (3.5 in 60 min)",
          len(c.learning.samples) == 1 and c.learning.samples[0]["rate"] == 3.5, c.learning.samples)
    at(2026, 12, 3, 5, 0)
    hass, c, _ = await health_make(64.5, sp=66)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 12, current_temperature=65.0)
    hass.set_source(temperature=70)
    health_step(hass, c, 60, current_temperature=69.0); health_step(hass, c, 15, current_temperature=70.0); end_run(hass, c)
    check("P3E-2: reached the setback band, then raised: only the recovery after the raise is learned (4 in 60 min)",
          len(c.learning.samples) == 1 and c.learning.samples[0]["rate"] == 4.0, c.learning.samples)
    # Raised, but the run ends before the room gets there: still measured from the raise, not the hold before it.
    at(2026, 12, 3, 9, 0)
    hass, c, _ = await health_make(65.5, sp=66)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 120)
    hass.set_source(temperature=70); health_step(hass, c, 30, current_temperature=67.0, hvac_action="idle"); health_step(hass, c, 4)
    check("P3E-2: ...and a raised run that ends short is measured from the raise too (1.5 in 30 min = 3/h)",
          len(c.learning.samples) == 1 and c.learning.samples[0]["rate"] == 3.0, c.learning.samples)

    # P3E-3: HA's unit system changes live; reload so both stores save with the old label and load converted.
    at(2026, 12, 6, 5, 0)
    hass, c, _ = await feature_make(entry_id="p19u")
    cbs = [cb for ev, cb in hass.listeners if ev == "core_config_updated"]
    check("P3E-3: listens for core config updates", len(cbs) == 1, hass.listeners)
    for cb in cbs: cb(Event({"action": "update"}))
    check("P3E-3: a config update with the same unit schedules no reload", hass.reloads == [], hass.reloads)
    hass.config.units.temperature_unit = "\u00b0C"
    for cb in cbs: cb(Event({"action": "update"}))
    check("P3E-3: ...a changed unit schedules a reload of the entry", hass.reloads == ["p19u"], hass.reloads)
    c.async_stop()
    check("P3E-3: the listener is removed when the entry stops", not [1 for ev, _ in hass.listeners if ev == "core_config_updated"], hass.listeners)

    # P3E-4: saved by v1.5.1 (degree-days, no coverage): counted as covered up to now, so the week doesn't jump.
    at(2026, 12, 15, 18, 0)
    t = run_mod.RuntimeTracker()
    days = {f"2026-12-{d:02d}": {"heat": 3600.0, "cool": 0.0, "hdd": 30.0, "cdd": 0.0} for d in range(1, 15)}
    days["2026-12-15"] = {"heat": 3600.0, "cool": 0.0, "hdd": 22.5, "cdd": 0.0}
    t.load({"days": days, "since": "2026-11-01"})
    before = t.compare()["week"]["hdd"]
    for _ in range(60):
        advance(1); t.add_degree_minutes(35, 65)
    after = t.compare()["week"]["hdd"]
    check("P3E-4: upgrade at 18:00 with a day's degree-days: the week figure is about the same an hour later",
          before == 52.5 and 50 < after < 58, (before, after, t.days["2026-12-15"]))
    t2 = run_mod.RuntimeTracker()
    t2.load({"days": {"2026-12-15": {"heat": 60.0, "cool": 0.0}}, "since": "2026-11-01"})
    t2.add_degree_minutes(35, 65)
    check("P3E-4: a day with no degree-days yet starts its coverage at the minutes added (1)", t2.days["2026-12-15"].get("cov") == 1.0, t2.days)

    # P3E-5: Filter changed is saved at once (a crash within the delay mustn't bring the old hours back).
    at(2026, 12, 7, 9, 0)
    hass, c, _ = await feature_make({"filter_hours": 300}, entry_id="p19f")
    c.runtime.filter_seconds = 100 * 3600.0
    SAVES.clear()
    await c.async_filter_changed()
    saved = [d for k, d in SAVES if k and k.endswith("runtime")]
    check("P3E-5: Filter changed saves the runtime store right away with the counter at 0",
          len(saved) == 1 and saved[0].get("filter_seconds") == 0.0, [(k, (d or {}).get("filter_seconds")) for k, d in SAVES])

    # P3E-6: the open warning keeps the numbers in its message after the run ends.
    at(2026, 12, 4, 5, 0)
    hass, c, _ = await health_make(64, sp=70)
    hass.set_source(hvac_action="heating"); health_step(hass, c, 200)
    live = c.health.as_dict()
    check("P3E-6: (setup) warning open while the run goes", c.health.problem == "no_progress", c.health.problem)
    end_run(hass, c)
    h = c.health.as_dict()
    msg = c.health.problem_detail.get("message", "")
    check("P3E-6: run ended, warning still open: warn_minutes/warn_change are the message's numbers",
          c.health.problem == "no_progress" and h["warn_minutes"] and f"{h['warn_minutes']} min" in msg and h["warn_change"] == 0.0 and f"{h['warn_change']:+.1f}" in msg, (h, msg))
    check("P3E-6: while the run was going the live numbers were reported",
          live["warn_minutes"] is not None and live["warn_minutes"] >= 45, live)
    CLOCK["now"] = saved_now


# --- Packet 18: follow a renamed source thermostat; the detected humidity sensor.
async def run_packet18():
    saved_now = CLOCK["now"]
    er_mod = sys.modules["homeassistant.helpers.entity_registry"]
    saved_er = (er_mod.async_get, er_mod.async_entries_for_device)
    at(2026, 12, 8, 9, 0)

    def RE(entity_id, reg_id, domain="climate", device_class=None):
        return types.SimpleNamespace(id=reg_id, entity_id=entity_id, domain=domain, device_class=None,
                                     original_device_class=device_class, disabled_by=None, device_id="dev1")
    class Reg:
        """Entity registry stub: async_get takes an entity id or the registry id, like the real one."""
        def __init__(self, *entities): self.by_id = {e.entity_id: e for e in entities}
        def async_get(self, key):
            return self.by_id.get(key) or next((e for e in self.by_id.values() if e.id == key), None)
    def use_registry(*entities):
        reg = Reg(*entities)
        er_mod.async_get = lambda hass: reg
        er_mod.async_entries_for_device = lambda r, dev: list(reg.by_id.values())
        return reg

    async def make(data=None, entry_id="p18"):
        hass = Hass(["off", "heat", "cool"]); hass.apply_updates = True
        entry = types.SimpleNamespace(entry_id=entry_id, title="P18", unique_id=SRC, options={"deadband": 3},
                                      data={"climate_entity": SRC, "marker": 1, **(data or {})})
        c = controller_mod.ComfortController(hass, entry); hass.controller = c
        await c.async_load(); REG_TRACKS.clear(); TRACKS.clear(); c.async_start(); await settle(hass)
        hass.updates.clear()
        return hass, c, entry
    rename = lambda new, old=SRC: Event({"action": "update", "entity_id": new, "old_entity_id": old, "changes": {"entity_id": old}})

    # P3B-1, while loaded: a renamed source thermostat is followed (the entry reloads through its update listener).
    use_registry(RE(SRC, "reg-1"))
    hass, c, entry = await make()
    check("P3B-1: while loaded, listens for entity registry updates of the source thermostat",
          [ids for ids, _ in REG_TRACKS] == [[SRC]], REG_TRACKS)
    for _, cb in list(REG_TRACKS): cb(Event({"action": "update", "entity_id": SRC, "changes": {"name": None}}))
    for _, cb in list(REG_TRACKS): cb(Event({"action": "remove", "entity_id": SRC}))
    check("P3B-1: an update that isn't a rename, and a removal, change nothing", hass.updates == [], hass.updates)
    use_registry(RE("climate.renamed", "reg-1"))
    for _, cb in list(REG_TRACKS): cb(rename("climate.renamed"))
    check("P3B-1: renamed -> entry data follows, the rest of the data kept",
          entry.data.get("climate_entity") == "climate.renamed" and entry.data.get("marker") == 1, entry.data)
    check("P3B-1: renamed -> the unique id follows", entry.unique_id == "climate.renamed", entry.unique_id)
    check("P3B-1: renamed -> the registry id is remembered", entry.data.get("climate_registry_id") == "reg-1", entry.data)
    for _, cb in list(REG_TRACKS): cb(rename("climate.renamed"))
    check("P3B-1: the same rename arriving twice updates nothing more", len(hass.updates) == 1, hass.updates)
    c.async_stop()
    check("P3B-1: the listener is removed when the entry stops", REG_TRACKS == [], REG_TRACKS)

    # ...another entry already has the new id as its unique id: data follows, the unique id stays.
    use_registry(RE(SRC, "reg-1"))
    hass, c, entry = await make(entry_id="p18b")
    hass.entries["climate.taken"] = types.SimpleNamespace(entry_id="other")
    use_registry(RE("climate.taken", "reg-1"))
    for _, cb in list(REG_TRACKS): cb(rename("climate.taken"))
    check("P3B-1: new id is another entry's unique id -> data follows, unique id stays",
          entry.data.get("climate_entity") == "climate.taken" and entry.unique_id == SRC, (entry.data, entry.unique_id))
    c.async_stop()

    # P3B-1, not loaded: setup finds the entry on an old id (renamed while HA was down or the entry disabled).
    def setup_sync(reg, data, unique_id=SRC, others=None):
        hass = Hass(["off"]); hass.apply_updates = True; hass.entries.update(others or {})
        entry = types.SimpleNamespace(entry_id="p18s", unique_id=unique_id, data=dict(data))
        er_mod.async_get = lambda hass: reg
        controller_mod.sync_source_entity(hass, entry)
        return hass, entry
    try:
        reg = Reg(RE(SRC, "reg-1"))
        hass, entry = setup_sync(reg, {"climate_entity": SRC})
        check("P3B-1: setup backfills the source's registry id when missing, nothing else changes",
              entry.data == {"climate_entity": SRC, "climate_registry_id": "reg-1"} and entry.unique_id == SRC, entry.data)
        hass, entry = setup_sync(reg, {"climate_entity": SRC, "climate_registry_id": "reg-1"})
        check("P3B-1: setup with nothing changed writes nothing", hass.updates == [], hass.updates)
        hass, entry = setup_sync(Reg(), {"climate_entity": SRC})
        check("P3B-1: setup with the source not in the registry writes nothing (as today)", hass.updates == [], hass.updates)
        reg = Reg(RE("climate.renamed", "reg-1"))
        hass, entry = setup_sync(reg, {"climate_entity": SRC, "climate_registry_id": "reg-1", "marker": 1})
        check("P3B-1: renamed while down -> setup moves data and unique id to the new id first",
              entry.data == {"climate_entity": "climate.renamed", "climate_registry_id": "reg-1", "marker": 1}
              and entry.unique_id == "climate.renamed", (entry.data, entry.unique_id))
        hass, entry = setup_sync(reg, {"climate_entity": SRC, "climate_registry_id": "reg-1"},
                                 others={"climate.renamed": types.SimpleNamespace(entry_id="other")})
        check("P3B-1: ...but the unique id stays when another entry has the new one",
              entry.data["climate_entity"] == "climate.renamed" and entry.unique_id == SRC, (entry.data, entry.unique_id))
        reg = Reg(RE(SRC, "reg-2"))
        hass, entry = setup_sync(reg, {"climate_entity": SRC, "climate_registry_id": "reg-1"})
        check("P3B-1: a saved registry id that no longer exists is replaced by the source's current one",
              entry.data == {"climate_entity": SRC, "climate_registry_id": "reg-2"}, entry.data)
    except Exception as err:
        check("P3B-1: setup sync runs (" + repr(err) + ")", False)

    # P3D-2: the humidity sensor found on the thermostat's device is read, and redraws the entity.
    use_registry(RE(SRC, "reg-1"), RE("sensor.t_hum", "reg-h", "sensor", "humidity"))
    hass = Hass(["off", "heat", "cool"])
    hass.states_map["sensor.t_hum"] = State("41.5", {})
    entry = types.SimpleNamespace(entry_id="p18h", title="P18", unique_id=SRC, options={"deadband": 3},
                                  data={"climate_entity": SRC, "initial_schedule": [[{"start": 0, "heat": 68, "cool": 74, "label": "Home"}] for _ in range(7)]})
    c = controller_mod.ComfortController(hass, entry); hass.controller = c
    await c.async_load(); TRACKS.clear(); c.async_start(); await settle(hass)
    check("P3D-2: (setup) humidity sensor detected", c.humidity_entity == "sensor.t_hum", c.humidity_entity)
    try:
        check("P3D-2: the detected humidity sensor's number is available", c.humidity_level() == 41.5, c.humidity_level())
        hass.states_map["sensor.t_hum"] = State("unavailable", {})
        check("P3D-2: an unavailable sensor gives no humidity", c.humidity_level() is None, c.humidity_level())
    except Exception as err:
        check("P3D-2: humidity_level exists (" + repr(err) + ")", False)
    seen = []; c._listeners.append(lambda: seen.append(1))
    for ids, cb in list(TRACKS):
        if "sensor.t_hum" in ids: cb(Event({"entity_id": "sensor.t_hum"}))
    check("P3D-2: a change of the humidity sensor redraws the entity",
          any("sensor.t_hum" in ids for ids, _ in TRACKS) and seen, (TRACKS, seen))
    c.async_stop()

    er_mod.async_get, er_mod.async_entries_for_device = saved_er
    CLOCK["now"] = saved_now


# --- Packet 20: Heat/Cool range writes, dropped write requests, late echoes, virtual Off exits, follower fallback, range memory.
async def run_packet20():
    saved_now = CLOCK["now"]
    CC = controller_mod.ComfortController
    at(2026, 12, 9, 9, 0)

    # P3A-1: a device in Heat/Cool that takes no range is never sent low/high; it's taken over on reappearing.
    plain = State("heat_cool", {"supported_features": 1, "temperature": 70})
    ranged = State("heat_cool", {"supported_features": 2, "target_temp_low": 66, "target_temp_high": 75})
    seen = State("heat_cool", {"supported_features": 1, "target_temp_low": 66, "target_temp_high": 75})
    check("P3A-1: heat_cool with no range gets nothing", CC._needed(plain, 68, 74) == {}, CC._needed(plain, 68, 74))
    check("P3A-1: heat_cool with the range feature still gets low/high",
          CC._needed(ranged, 68, 74) == {"target_temp_low": 68, "target_temp_high": 74}, CC._needed(ranged, 68, 74))
    check("P3A-1: heat_cool that reports a range (no feature flag) still gets low/high",
          CC._needed(seen, 68, 74) == {"target_temp_low": 68, "target_temp_high": 74}, CC._needed(seen, 68, 74))
    modes4 = ["off", "heat", "cool", "heat_cool"]
    gone = State("unavailable", {"hvac_modes": modes4, "min_temp": 40, "max_temp": 95, "supported_features": 1, "current_temperature": 70})
    hass, c, _ = await feature_make({"cooling_enabled": True}, modes=modes4, states={SRC: gone}, entry_id="p20a")
    hass.calls.clear()
    hass.set_source("heat_cool", supported_features=1, temperature=None); await settle(hass)
    ranges = [d for s, d in hass.calls if s == "set_temperature" and ("target_temp_low" in d or "target_temp_high" in d)]
    check("P3A-1: reappears in a one-target Heat/Cool: no low/high is sent", ranges == [], hass.calls)
    check("P3A-1: ...and Comfort Schedule takes over the mode (switches Heat/Cool itself)",
          c.emulating and hass.states_map[SRC].state in ("heat", "cool"), (c.emulating, hass.states_map[SRC].state))

    # P3A-2: a write request that arrives while a write is in flight is not lost.
    class LockingDebouncer:
        """HA's Debouncer drops a request whose timer fires while the job still runs."""
        def __init__(self, function): self.function = function; self.running = False
        async def async_call(self):
            if self.running: return
            self.running = True
            try: await self.function()
            finally: self.running = False
        def async_shutdown(self): pass
    hass, c, _ = await feature_make(entry_id="p20b")
    c._writer = LockingDebouncer(c._async_write)
    real, fired = hass.services.async_call, []
    async def slow(domain, service, data, **kw):
        if service == "set_temperature" and data.get("entity_id") == SRC and not fired:
            fired.append(1)
            hass.async_create_task(c.async_set_hold(72, 78))
            for _ in range(3): await asyncio.sleep(0)
        return await real(domain, service, data, **kw)
    hass.services.async_call = slow
    hass.states_map[SRC] = State("heat", {**hass.states_map[SRC].attributes, "temperature": 60})
    c._request_write(); await settle(hass)
    check("P3A-2: a hold set while a write is in flight still gets written (72)",
          c.hold is not None and temp_of(hass) == 72, (c.hold, temp_of(hass)))

    # P3A-3 / P3A-4: a wall set point that equals the plan still leaves virtual Off; followers come back too.
    f2 = State("heat", {"hvac_modes": ["off", "heat", "cool"], "temperature": 60, "min_temp": 40, "max_temp": 90})
    hass, c, _ = await feature_make({"off_fallback_temperature": 45, "follower_entities": ["climate.f2"]}, modes=("heat", "cool"),
                                    states={"climate.f2": f2}, entry_id="p20c")
    await c.async_set_mode("off"); await settle(hass)
    check("P3A-3: (setup) virtual Off, the follower is off", c.virtual_off and hass.states_map["climate.f2"].state == "off",
          (c.virtual_off, hass.states_map["climate.f2"].state))
    advance(30); hass.set_source(temperature=68); await settle(hass)
    check("P3A-3: a wall set point equal to the planned one still exits virtual Off with a hold",
          not c.virtual_off and c.hold is not None and c.hold.heat == 68, (c.virtual_off, c.hold))
    check("P3A-4: ...and the follower that was turned off comes back on", hass.states_map["climate.f2"].state == "heat",
          hass.states_map["climate.f2"].state)

    hass, c, _ = await feature_make({"off_fallback_temperature": 45, "follower_entities": ["climate.f2"]}, modes=("heat", "cool"),
                                    states={"climate.f2": f2}, entry_id="p20c2")
    await c.async_set_mode("off"); await settle(hass)
    advance(30); hass.set_source(temperature=50); await settle(hass)
    check("P3A-4: a wall set point that differs from the plan also brings the follower back (heat, back in the mode behind Off)",
          not c.virtual_off and hass.states_map["climate.f2"].state == "heat", (c.virtual_off, hass.states_map["climate.f2"].state))

    # P3A-5: a late echo of an earlier write (two writes in quick succession) is not a wall change.
    hass, c, _ = await feature_make(entry_id="p20d")
    sent = []
    async def nothing(domain, service, data, **kw): sent.append((service, data))
    hass.services.async_call = nothing
    await c._async_send(hass.states_map[SRC], {"temperature": 70})
    await c._async_send(hass.states_map[SRC], {"temperature": 72})
    hass.set_source(temperature=70); await settle(hass)
    check("P3A-5: the thermostat reporting the first of two quick writes starts no hold", c.hold is None, c.hold)
    hass.set_source(temperature=75); await settle(hass)
    check("P3A-5: ...but a different value still does", c.hold is not None and c.hold.heat == 75, c.hold)

    # P3A-6: the Off fallback goes to a follower once; one within a step of it is in place.
    def heat_f(step=None):
        a = {"hvac_modes": ["heat"], "temperature": 60, "min_temp": 40, "max_temp": 90}
        if step: a["target_temp_step"] = step
        return State("heat", a)
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2", "climate.f3"], "off_fallback_temperature": 45.5},
                                    states={"climate.f2": heat_f(1), "climate.f3": heat_f()}, entry_id="p20e")
    ignored = hass.states_map["climate.f3"].attributes["temperature"]
    real_call = hass._call
    async def f3_ignores(domain, service, data, **kw):  # climate.f3 takes the call and keeps what it had
        if data.get("entity_id") == "climate.f3": hass.calls.append((service, dict(data))); return
        return await real_call(domain, service, data, **kw)
    hass.services.async_call = f3_ignores
    hass.calls.clear(); await c._async_set_followers_off(45.5)
    check("P3A-6: (setup) both followers got the fallback",
          [d["entity_id"] for s, d in hass.calls if s == "set_temperature" and d.get("entity_id", "").startswith("climate.f")] == ["climate.f2", "climate.f3"], hass.calls)
    f2s, f3s = hass.states_map["climate.f2"], hass.states_map["climate.f3"]
    hass.states_map["climate.f2"] = State("heat", {**f2s.attributes, "temperature": 46})  # rounds 45.5 up
    hass.states_map["climate.f3"] = State("heat", {**f3s.attributes, "temperature": ignored})  # ignores it
    hass.calls.clear()
    await c._async_set_followers_off(45.5)
    check("P3A-6: a follower that rounds the fallback, and one that ignores it, are not sent it again",
          not [1 for s, d in hass.calls if s == "set_temperature"], hass.calls)

    # P3A-7: the thermostat having shown a range is remembered across a restart, and forgotten when Heat/Cool goes.
    hass, c, _ = await feature_make(modes=modes4, entry_id="p20f")
    check("P3A-7: (setup) a thermostat with a range uses native Heat/Cool", c.uses_native_heat_cool())
    check("P3A-7: ...and the saved data remembers it", c._data_to_save().get("range_seen") is True, c._data_to_save().get("range_seen"))
    hass.set_source(hvac_modes=["off", "heat", "cool"])
    check("P3A-7: Heat/Cool leaving hvac_modes clears it", not c.uses_native_heat_cool() and not c._data_to_save().get("range_seen"),
          c._data_to_save().get("range_seen"))
    for saved, want in (({"range_seen": True}, True), ({}, False)):
        hass = Hass(modes4)
        hass.states_map[SRC] = State("heat", {**hass.states_map[SRC].attributes, "supported_features": 1})
        entry = types.SimpleNamespace(entry_id="p20g", title="Feat", options={"deadband": 3},
                                      data={"climate_entity": SRC, "initial_schedule": [[{"start": 0, "heat": 68, "cool": 74, "label": "Home"}] for _ in range(7)]})
        c = CC(hass, entry); hass.controller = c
        async def load(saved=saved): return dict(saved)
        c._store.async_load = load
        await c.async_load(); c.async_start(); await settle(hass)
        check(f"P3A-7: a restart with {saved or 'no saved flag'} and a one-target report: native Heat/Cool is {want}",
              c.uses_native_heat_cool() is want, c.uses_native_heat_cool())

    CLOCK["now"] = saved_now


# --- Packet 21: one "applied through" bookkeeping for block mode and fan.
async def run_packet21():
    saved_now = CLOCK["now"]

    async def restart_from(saved, schedule, state, options=None, entry_id="p21r", states=None):
        h = Hass(["off", "heat", "cool"])
        h.states_map[SRC] = State(state, h.states_map[SRC].attributes)
        h.states_map.update(states or {})
        e = types.SimpleNamespace(entry_id=entry_id, title="Feat", options={"deadband": 3, **(options or {})},
                                  data={"climate_entity": SRC, "initial_schedule": [schedule for _ in range(7)]})
        cc = controller_mod.ComfortController(h, e); h.controller = cc
        async def stored(): return saved
        cc._store.async_load = stored
        await cc.async_load(); cc.async_start(); await settle(h)
        return h, cc
    def mode_of(h): return h.states_map[SRC].state
    def week_of(day): return [[dict(b) for b in day] for _ in range(7)]

    three = [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep", "mode": "off"},
             {"start": 360, "heat": 68, "cool": 76, "label": "Wake", "mode": "heat"},
             {"start": 480, "heat": 66, "cool": 78, "label": "Day"}]
    night_wake = [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep", "mode": "off"},
                  {"start": 360, "heat": 68, "cool": 76, "label": "Wake", "mode": "heat"}]
    pres = {"presence_entities": ["person.a"], "away_heat": 60, "away_cool": 82, "away_delay": 0}

    # P3C-1: a mode set by an earlier block that was skipped is applied, not just the running block's.
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make(schedule=three, entry_id="p21a")
    hass.set_source("off"); await settle(hass)
    saved = c._data_to_save()
    at(2026, 9, 24, 8, 5)
    hass2, c2 = await restart_from(saved, three, "off", entry_id="p21a2")
    check("P3C-1: down across Wake and Day (use current): Wake's Heat is applied", mode_of(hass2) == "heat", mode_of(hass2))
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make(pres, schedule=three, states={"person.a": State("home", {})}, entry_id="p21b")
    hass.set_source("off"); await settle(hass)
    hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
    at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 8, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 9, 0)
    hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(hass)
    check("P3C-1: Away across Wake and Day: Wake's Heat is applied when Away ends", not c.away and mode_of(hass) == "heat", (c.away, mode_of(hass)))
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make(schedule=three, entry_id="p21c")
    hass.set_source("off"); await settle(hass)
    hass.set_source("unavailable"); await settle(hass)
    at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 8, 0, 1); c._on_timer(None); await settle(hass)
    advance(2); hass.set_source("off"); await settle(hass)
    check("P3C-1: unavailable across Wake and Day: Wake's Heat is applied when it's back", mode_of(hass) == "heat", mode_of(hass))

    # P3C-2 / P3C-7: the wait for presence after a restart during Away.
    away_day = [{"start": 0, "heat": 68, "cool": 74, "label": "Night", "mode": "heat"}, {"start": 600, "heat": 60, "cool": 80, "label": "Out", "mode": "off"}]
    away_saved = {"away": True, "applied_block": [2, 0, 0], "last_active_mode": "heat", "filter_since": "2026-09-01"}
    away_opts = {"presence_entities": ["person.a"], "away_heat": 62, "away_cool": 80, "away_delay": 10}
    timers = []
    real_track = controller_mod.async_track_point_in_time
    controller_mod.async_track_point_in_time = lambda hass, cb, when: (timers.append((cb, when)), (lambda: None))[1]
    try:
        at(2026, 9, 23, 12)
        hass, c = await restart_from(away_saved, away_day, "heat", options=away_opts, entry_id="p21d")
        due = CLOCK["now"] + timedelta(minutes=10)
        lapse = [cb for cb, when in timers if when == due]
        check("P3C-2: a timer is set for the end of the presence wait", len(lapse) == 1, [w for _, w in timers])
        check("P3C-2: (setup) carried as Away during the wait", c._away_now() and c.status() == "away", c.status())
        CLOCK["now"] = due + timedelta(seconds=1)
        for cb in lapse: cb(due)
        await settle(hass)
        check("P3C-2: the wait runs out: the block that began meanwhile is applied without another event",
              not c._away_now() and c.status() == "schedule" and mode_of(hass) == "off", (c.status(), mode_of(hass)))
        check("P3C-2: ...and the stored Away is gone", not c._data_to_save().get("away"), c._data_to_save().get("away"))
        at(2026, 9, 23, 12)
        hass, c = await restart_from(away_saved, away_day, "heat", options=away_opts, entry_id="p21d2")
        advance(5); hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(hass)
        check("P3C-2: presence home within the wait: the block is applied", mode_of(hass) == "off", mode_of(hass))
        # P3C-7: the Away switch turned off while carried Away.
        at(2026, 9, 23, 12)
        hass, c = await restart_from(away_saved, away_day, "heat", options=away_opts, entry_id="p21d3")
        advance(1)
        await c.async_set_away_enabled(False); await settle(hass)
        check("P3C-7: Away switched off during the wait: the schedule is in charge and the block applied",
              not c._away_now() and c.status() == "schedule" and mode_of(hass) == "off", (c._away_now(), c.status(), mode_of(hass)))
        advance(11); c._resync(None); await settle(hass)
        check("P3C-7: ...and stays so when the wait would have run out", c.status() == "schedule", c.status())
        at(2026, 9, 23, 12)
        hass, c = await restart_from(away_saved, away_day, "heat", options=away_opts, entry_id="p21d4")
        await c.async_set_away_enabled(False); await settle(hass)
        await c.async_set_away_enabled(True); await settle(hass)
        check("P3C-7: switched back on inside the wait: carried Away resumes", c._away_now() and c.status() == "away", c.status())
    finally:
        controller_mod.async_track_point_in_time = real_track

    # P3C-3: data from before the applied block was stored, while a start is deferred.
    at(2026, 9, 24, 7, 0)
    old = {"away": True, "last_active_mode": "heat", "filter_since": "2026-09-01"}
    hass, c = await restart_from(old, night_wake, "off", options=pres, entry_id="p21e", states={"person.a": State("not_home", {})})
    hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(hass)
    check("P3C-3: upgrade while Away: the running block's mode is applied when Away ends", not c.away and mode_of(hass) == "heat", (c.away, mode_of(hass)))
    at(2026, 9, 24, 7, 0)
    old = {"hold": {"heat": 64, "cool": 80, "until": (CLOCK["now"] + timedelta(minutes=30)).isoformat(),
                    "started": (CLOCK["now"] - timedelta(hours=2)).isoformat()}, "filter_since": "2026-09-01"}
    hass, c = await restart_from(old, night_wake, "off", entry_id="p21e2")
    advance(30); c._on_timer(None); await settle(hass)
    check("P3C-3: upgrade on a hold: the running block's mode is applied when it ends", c.hold is None and mode_of(hass) == "heat", (c.hold, mode_of(hass)))

    # P3C-4: an edit to the running block's mode while its entry is deferred is applied afterwards.
    for label in ("away", "hold", "vacation", "unavailable"):
        at(2026, 9, 24, 7, 0)
        hass, c, _ = await feature_make(pres, schedule=night_wake, states={"person.a": State("home", {})}, entry_id="p21f" + label)
        if label == "away":
            hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
        elif label == "hold":
            await c.async_set_hold(heat=70, changed="heat", duration=60); await settle(hass)
        elif label == "vacation":
            await c.async_set_vacation(CLOCK["now"] + timedelta(hours=2), 55, 85); await settle(hass)
        else:
            hass.set_source("unavailable"); await settle(hass)
        advance(5)
        new = week_of(night_wake)
        for d in new: d[1]["mode"] = "cool"
        await c.async_set_schedule(new); await settle(hass)
        advance(5)
        if label == "away":
            hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(hass)
        elif label == "hold":
            advance(60); c._on_timer(None); await settle(hass)
        elif label == "vacation":
            await c.async_cancel_vacation(); await settle(hass)
        else:
            hass.set_source("heat"); await settle(hass)
        check(f"P3C-4: Wake's mode edited to Cool during {label}: applied afterwards", mode_of(hass) == "cool", mode_of(hass))

    # P3C-5: a hold that ends where a same-settings block just continues keeps what the user chose.
    sleepy = [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep", "mode": "heat"},
              {"start": 360, "heat": 68, "cool": 76, "label": "Wake", "mode": "heat"},
              {"start": 1320, "heat": 62, "cool": 80, "label": "Sleep", "mode": "heat"}]
    for end_h, name in ((23, "before midnight"), (26, "after midnight")):
        at(2026, 9, 23, 21, 0)
        hass, c, _ = await feature_make(schedule=sleepy, entry_id="p21g" + name[:2])
        at(2026, 9, 23, 22, 0, 1); c._on_timer(None); await settle(hass)
        at(2026, 9, 23, 22, 30)
        hass.set_source("off"); await settle(hass)
        await c.async_set_hold(heat=64, changed="heat", duration=(end_h - 22) * 60 - 30); await settle(hass)
        CLOCK["now"] = c.hold.until
        c._on_timer(None); await settle(hass)
        check(f"P3C-5: hold ending {name} in a continuing Sleep block: Off chosen after it began is kept", c.hold is None and mode_of(hass) == "off", (c.hold, mode_of(hass)))
    one = [{"start": 0, "heat": 68, "cool": 74, "label": "Home", "mode": "heat"}]
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(schedule=one, entry_id="p21g3")
    at(2026, 9, 25, 12)
    hass.set_source("cool"); await settle(hass)
    advance(10); await c.async_set_hold(cool=72, changed="cool", duration=60); await settle(hass)
    advance(60); c._on_timer(None); await settle(hass)
    check("P3C-5: one block all week, hold ends two days later: the user's Cool stays", mode_of(hass) == "cool", mode_of(hass))

    # P3C-6: the same settings an Away-skipped block later are not "already applied".
    home3 = [{"start": 0, "heat": 68, "cool": 76, "label": "Home", "mode": "heat"},
             {"start": 480, "heat": 62, "cool": 80, "label": "Work"},
             {"start": 1020, "heat": 68, "cool": 76, "label": "Home", "mode": "heat"}]
    at(2026, 9, 24, 7, 0)
    hass, c, _ = await feature_make(pres, schedule=home3, states={"person.a": State("home", {})}, entry_id="p21h")
    hass.set_source("off"); await settle(hass)
    hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
    at(2026, 9, 24, 8, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 17, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 17, 30)
    hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(hass)
    check("P3C-6: home in the evening Home block that began during Away: its Heat is applied", mode_of(hass) == "heat", mode_of(hass))

    # Several boundaries while the thermostat or Home Assistant was away, or Away.
    week4 = three + [{"start": 1320, "heat": 62, "cool": 80, "label": "Sleep", "mode": "off"}]
    at(2026, 9, 24, 4, 0)
    hass, c, _ = await feature_make(schedule=week4, entry_id="p21i")
    hass.set_source("off"); await settle(hass)
    at(2026, 9, 24, 5, 0); hass.set_source("unavailable"); await settle(hass)
    at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 8, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 9, 0); hass.set_source("off"); await settle(hass)
    check("unavailable 05:00-09:00: the mode of Wake (then Day, use current) is applied", mode_of(hass) == "heat", mode_of(hass))
    at(2026, 9, 24, 5, 50)
    hass, c, _ = await feature_make(schedule=week4, entry_id="p21i2")
    hass.set_source("off"); await settle(hass)
    saved = c._data_to_save()
    at(2026, 9, 24, 8, 10)
    hass2, c2 = await restart_from(saved, week4, "off", entry_id="p21i3")
    check("down 05:50-08:10: the mode of Wake is applied at the restart", mode_of(hass2) == "heat", mode_of(hass2))

    # Edits to the running block's mode while it is deferred, and while it isn't.
    day = [{"start": 0, "heat": 68, "cool": 74, "label": "Home", "mode": "heat"}]
    day_off = [[{"start": 0, "heat": 68, "cool": 74, "label": "Home", "mode": "off"}] for _ in range(7)]
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(pres, schedule=day, states={"person.a": State("home", {})}, entry_id="p21j")
    hass.states_map["person.a"] = State("not_home", {}); c._presence_changed(None); await settle(hass)
    await c.async_set_schedule(day_off); await settle(hass)
    check("edit of the running block's mode during Away: nothing applied yet", mode_of(hass) == "heat", mode_of(hass))
    hass.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(hass)
    check("...and applied when Away ends", mode_of(hass) == "off", mode_of(hass))
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(schedule=day, entry_id="p21j2")
    await c.async_set_schedule(day_off); await settle(hass)
    check("edit of the running block's mode with nothing deferred: applied at once", mode_of(hass) == "off", mode_of(hass))
    at(2026, 9, 23, 12)
    hass, c, _ = await feature_make(schedule=day, entry_id="p21j3")
    hass.set_source("cool"); await settle(hass)
    await c.async_set_schedule(week_of([{"start": 0, "heat": 68, "cool": 74, "label": "Home", "mode": "heat"},
                                        {"start": 700, "heat": 66, "cool": 76, "label": "Eve"}])); await settle(hass)
    at(2026, 9, 23, 11, 40)
    await c.async_set_schedule(week_of([{"start": 0, "heat": 68, "cool": 74, "label": "Home", "mode": "heat"},
                                        {"start": 690, "heat": 66, "cool": 76, "label": "Eve"}])); await settle(hass)
    check("a block start moved to just before now is not a phantom start: the user's Cool stays", mode_of(hass) == "cool", mode_of(hass))

    # A schedule where a hold covers several blocks: the last mode named wins.
    week = [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep", "mode": "heat"},
            {"start": 360, "heat": 68, "cool": 76, "label": "Day", "mode": "cool"},
            {"start": 1320, "heat": 62, "cool": 80, "label": "Sleep", "mode": "heat"}]
    at(2026, 9, 23, 22, 30)
    hass, c, _ = await feature_make(schedule=week, entry_id="p21k")
    await c.async_set_hold(64, None, "heat", 24 * 60 + 30); await settle(hass)
    at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 12, 0); hass.set_source("off"); await settle(hass)
    at(2026, 9, 24, 22, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 23, 0, 1); c._on_timer(None); await settle(hass)
    check("hold over several blocks: the last block's mode is applied when it ends", c.hold is None and mode_of(hass) == "heat", (c.hold, mode_of(hass)))

    # P3C-9: a vacation in progress moved to start later ends the way a cancelled one does.
    at(2026, 9, 24, 7, 0)
    hass, c, _ = await feature_make(schedule=night_wake, entry_id="p21l")
    hass.set_source("heat"); await settle(hass)
    await c.async_pause(); await settle(hass)
    hass.set_source(temperature=71); await settle(hass)
    far = datetime(2026, 9, 30, 12, tzinfo=TZ)
    await c.async_set_vacation(far, 55, 85); await settle(hass)
    check("P3C-9: (setup) the vacation's set points are on the thermostat", temp_of(hass) == 55, temp_of(hass))
    await c.async_set_vacation(far, 55, 85, datetime(2026, 9, 25, 12, tzinfo=TZ)); await settle(hass)
    check("P3C-9: moved to tomorrow with the schedule paused: back to what it was before", temp_of(hass) == 71, temp_of(hass))
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make(schedule=night_wake, entry_id="p21l2")
    hass.set_source("off"); await settle(hass)
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=3), 55, 85); await settle(hass)
    at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 7, 0)
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=3), 55, 85, CLOCK["now"] + timedelta(days=1)); await settle(hass)
    check("P3C-9: moved to tomorrow with the schedule on: the block that began meanwhile is applied", mode_of(hass) == "heat" and c.status() == "schedule", (mode_of(hass), c.status()))

    # Stored data: the new fields, the earlier ones, and none.
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make(schedule=night_wake, entry_id="p21m")
    hass.set_source("off"); await settle(hass)
    saved_night = c._data_to_save()
    check("the saved data says how far the schedule has been applied", isinstance(saved_night.get("applied_through"), str), saved_night.get("applied_through"))
    at(2026, 9, 24, 6, 5)
    hass2, c2 = await restart_from(saved_night, night_wake, "off", entry_id="p21m2")
    check("restart across a boundary with the new stored data: the block is applied", mode_of(hass2) == "heat", mode_of(hass2))
    check("...and what was applied is saved", c2._data_to_save().get("applied_through") != saved_night.get("applied_through"), c2._data_to_save().get("applied_through"))
    at(2026, 9, 24, 6, 30)
    pend = {k: v for k, v in c2._data_to_save().items()}
    hass3, c3 = await restart_from({**pend, "reapply": True}, night_wake, "cool", entry_id="p21m3")
    check("a saved reapply flag applies the running block's mode at the next start", mode_of(hass3) == "heat", mode_of(hass3))
    hass4, c4 = await restart_from(pend, night_wake, "cool", entry_id="p21m4")
    check("...and without it a restart in the same block leaves the user's choice", mode_of(hass4) == "cool", mode_of(hass4))
    legacy = {k: v for k, v in pend.items() if k not in ("applied_through", "reapply")}
    hass5, c5 = await restart_from({**legacy, "applied_block": [3, 1, 360]}, night_wake, "cool", entry_id="p21m5")
    check("stored applied_block of the running block: not re-applied", mode_of(hass5) == "cool", mode_of(hass5))
    hass6, c6 = await restart_from({**legacy, "applied_block": [3, 0, 0]}, night_wake, "off", entry_id="p21m6")
    check("stored applied_block of an earlier block: the blocks since are applied", mode_of(hass6) == "heat", mode_of(hass6))
    CLOCK["now"] = saved_now



# --- Packet 22: pass-4 controller fixes.
async def run_packet22():
    saved_now = CLOCK["now"]
    def mode_of(h): return h.states_map[SRC].state
    def fol(h, e="climate.f2"): s = h.states_map[e]; return (str(s.state), s.attributes.get("temperature"))
    def win(h, c, state):
        h.states_map["binary_sensor.w"] = State(state, {}); c._update_windows()
    heat_only = lambda: State("heat", {"hvac_modes": ["heat"], "temperature": 68, "min_temp": 40, "max_temp": 90})
    wopts = {"follower_entities": ["climate.f2"], "off_fallback_temperature": 45, "window_entities": ["binary_sensor.w"], "window_delay": 0}

    # P4A-1: the Off fallback goes back onto a follower that was changed by hand, and is tried again after a failed write.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make(wopts, states={"climate.f2": heat_only(), "binary_sensor.w": State("off", {})}, entry_id="p22a")
    win(hass, c, "on"); await settle(hass)
    hass.states_map["climate.f2"] = State("heat", {**hass.states_map["climate.f2"].attributes, "temperature": 68})
    c._window_device_changed(None); await settle(hass)
    check("P4A-1: a follower put back to 68 by hand during a window pause is set to the fallback again", fol(hass) == ("heat", 45.0), fol(hass))
    hass, c, _ = await feature_make(wopts, states={"climate.f2": heat_only(), "binary_sensor.w": State("off", {})}, entry_id="p22b")
    real = hass._call
    fail = {"on": True}
    async def flaky(domain, service, data, **kw):
        if fail["on"] and data.get("entity_id") == "climate.f2" and service == "set_temperature": raise HomeAssistantError("timeout")
        return await real(domain, service, data, **kw)
    hass.services.async_call = flaky
    win(hass, c, "on"); await settle(hass)
    fail["on"] = False
    advance(10); c._resync(None); await settle(hass)
    check("P4A-1: a failed first write to the follower is tried again", fol(hass) == ("heat", 45.0), fol(hass))
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], "off_fallback_temperature": 45}, states={"climate.f2": heat_only()}, entry_id="p22c")
    await c.async_set_mode("off"); await settle(hass)
    hass.states_map["climate.f2"] = State("heat", {**hass.states_map["climate.f2"].attributes, "temperature": 68})
    advance(5); await c.async_set_mode("heat"); await settle(hass)
    advance(5); await c.async_set_mode("off"); await settle(hass)
    check("P4A-1: Off, the follower set by hand, Heat, Off again: the follower is at the fallback again", fol(hass) == ("heat", 45.0), fol(hass))

    # P4A-4: followers while the main thermostat is unavailable in Off.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], "off_fallback_temperature": 45}, states={"climate.f2": heat_only()}, entry_id="p22d")
    await c.async_set_mode("off"); await settle(hass)
    advance(5); hass.set_source("unavailable"); await settle(hass)
    advance(10); c._resync(None); await settle(hass)
    check("P4A-4: the main thermostat unavailable after Off: the follower keeps the fallback", fol(hass) == ("heat", 45.0), fol(hass))
    hass.states_map["climate.f2"] = State("heat", {**hass.states_map["climate.f2"].attributes, "temperature": 68})
    advance(5); hass.set_source("off"); await settle(hass)
    check("P4A-4: ...and one turned up meanwhile goes back to it when the main thermostat returns in Off", fol(hass) == ("heat", 45.0), fol(hass))

    # P4A-5: a follower without Heat/Cool follows the main thermostat's Heat/Cool in Heat (or Cool), and comes back in its own mode.
    at(2026, 9, 24, 12, 0)
    modes4 = ("off", "heat", "cool", "heat_cool")
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"]}, modes=modes4,
                                    states={"climate.f2": State("heat", {"hvac_modes": ["off", "heat"], "temperature": 68})}, entry_id="p22e")
    await c.async_set_mode("off"); await settle(hass)
    advance(5); await c.async_set_mode("heat_cool"); await settle(hass)
    check("P4A-5: main Off to Heat/Cool: a follower without Heat/Cool is turned on in Heat", fol(hass)[0] == "heat", fol(hass))
    two = State("cool", {"hvac_modes": ["off", "heat", "cool"], "temperature": 74})
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], "window_entities": ["binary_sensor.w"], "window_delay": 0}, modes=modes4,
                                    states={"climate.f2": two, "binary_sensor.w": State("off", {})}, entry_id="p22f")
    await c.async_set_mode("heat_cool"); await settle(hass)
    hass.states_map["climate.f2"] = State("cool", hass.states_map["climate.f2"].attributes)
    win(hass, c, "on"); await settle(hass)
    win(hass, c, "off"); await settle(hass)
    check("P4A-5: after a window pause the follower is back in the mode it had", fol(hass)[0] == "cool", fol(hass))

    # P4A-6: the fan chosen during a window pause is restored whatever the mode.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make({"window_entities": ["binary_sensor.w"], "window_delay": 0}, states={"binary_sensor.w": State("off", {})}, entry_id="p22g")
    hass.set_source("off", fan_mode="auto", fan_modes=["auto", "on"]); await settle(hass)
    win(hass, c, "on"); await settle(hass)
    await c.async_set_fan("on"); await settle(hass)
    win(hass, c, "off"); await settle(hass)
    check("P4A-6: a window pause over a thermostat that is Off puts the chosen fan back", hass.states_map[SRC].attributes.get("fan_mode") == "on", hass.states_map[SRC].attributes.get("fan_mode"))

    # P4A-7: the echo of our own mode write is used up, so the same mode at the wall a moment later is a wall change.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"]},
                                    states={"climate.f2": State("heat", {"hvac_modes": ["off", "heat", "cool"], "temperature": 68})}, entry_id="p22h")
    await c.async_set_mode("cool"); await settle(hass)
    advance(0.2); await c.async_set_mode("heat"); await settle(hass)
    advance(0.5); hass.set_source("off"); await settle(hass)
    advance(0.5); hass.set_source("heat"); await settle(hass)
    check("P4A-7: Heat at the wall within the grace of our own Heat: the followers follow it", fol(hass)[0] == "heat" and not c._mode_ours, (fol(hass), c._mode_ours))

    # P4A-2 / P4A-3: the mode and fan owed when Resume (or a schedule edit) is asked for are fixed then.
    three = [{"start": 0, "heat": 62, "cool": 80, "label": "Night", "mode": "heat"},
             {"start": 480, "heat": 68, "cool": 74, "label": "Day", "mode": "cool"},
             {"start": 1080, "heat": 66, "cool": 78, "label": "Evening"}]
    def week_of(day): return [[dict(b) for b in day] for _ in range(7)]
    at(2026, 9, 24, 7, 0)
    hass, c, _ = await feature_make(schedule=three, entry_id="p22i")
    await c.async_set_hold(64, 80, "heat", "indefinite"); await settle(hass)
    at(2026, 9, 24, 8, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 18, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 19, 0); await c.async_resume(); await settle(hass)
    check("P4A-3: Resume in a block without a mode still applies the one a block set during the hold", mode_of(hass) == "cool", mode_of(hass))
    xday = [{"start": 0, "heat": 62, "cool": 80, "label": "Night"}, {"start": 300, "heat": 66, "cool": 78, "label": "X", "mode": "heat"},
            {"start": 480, "heat": 68, "cool": 74, "label": "Day"}]
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make(schedule=xday, entry_id="p22j")
    at(2026, 9, 24, 5, 30); hass.set_source("cool"); await settle(hass)
    await c.async_set_vacation(CLOCK["now"] + timedelta(hours=4), 55, 85); await settle(hass)
    at(2026, 9, 24, 6, 0); await c.async_resume(); await settle(hass)
    at(2026, 9, 24, 9, 30, 1); c._on_timer(None); await settle(hass)
    check("P4A-2: Resume during a vacation owes the running block's mode when the vacation ends in a block without one", mode_of(hass) == "heat", mode_of(hass))
    at(2026, 9, 24, 5, 0)
    hass, c, _ = await feature_make(schedule=xday, entry_id="p22k")
    at(2026, 9, 24, 5, 30); await c.async_set_hold(64, 80, "heat", 180); await settle(hass)
    edited = [dict(b) for b in xday]; edited[1]["mode"] = "cool"
    at(2026, 9, 24, 6, 0); await c.async_set_schedule(week_of(edited)); await settle(hass)
    at(2026, 9, 24, 8, 30, 1); c._on_timer(None); await settle(hass)
    check("P4A-2: editing the running block's mode during a hold: it applies when the hold ends in a block without one", mode_of(hass) == "cool", mode_of(hass))
    check("P4A-2: the owed mode and fan are stored as a pair", isinstance(c._data_to_save().get("reapply"), (list, type(None))), c._data_to_save().get("reapply"))

    # P4D-3: a duration alone only re-times the hold of a virtual Off.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make({"off_fallback_temperature": 45, "cooling_enabled": False}, modes=("heat",), entry_id="p22l")
    await c.async_set_hold(70, None, "heat", "indefinite"); await settle(hass)
    await c.async_set_mode("off"); await settle(hass)
    advance(5); await c.async_set_hold(duration=120); await settle(hass)
    check("P4D-3: a duration-only hold call during virtual Off leaves it Off", c.virtual_off and c.proxy_mode() == "off", (c.virtual_off, c.proxy_mode()))
    await c.async_set_hold(71, None, "heat"); await settle(hass)
    check("P4D-3: ...a set point still leaves it", not c.virtual_off, c.virtual_off)

    # P4B-3: a leg that reached the set point is reported when a higher set point starts the learning over.
    at(2026, 9, 24, 6, 0)
    hass, c, _ = await health_make(temp=60, sp=68)
    got = []
    c.run_finished = lambda a, m, g: got.append((a, round(m, 1), None if g is None else round(g, 1)))
    hass.set_source(hvac_action="heating", current_temperature=60)
    health_step(hass, c, 40, current_temperature=67.2)
    health_step(hass, c, 60, current_temperature=67.5)
    hass.set_source(temperature=72)
    check("P4B-3: the 40 minute leg to the old set point is reported when the set point is raised", ("heating", 40.0, 7.2) in got, got)

    # Pass 5: followers when the main returns, owed-mode undo, limits while unavailable, small fixes.
    p5_full = lambda st="heat": State(st, {"hvac_modes": ["off", "heat", "cool"], "temperature": 68, "min_temp": 40, "max_temp": 90})
    p5_heat_only = lambda t=68: State("heat", {"hvac_modes": ["heat"], "temperature": t, "min_temp": 40, "max_temp": 90})
    p5_win = {"window_entities": ["binary_sensor.w"], "window_delay": 0}
    def p5_fol(h, e="climate.f2"): s = h.states_map[e]; return (str(s.state), s.attributes.get("temperature"))
    def p5_window(h, c, state):
        h.states_map["binary_sensor.w"] = State(state, {}); c._update_windows()
    def p5_week(day, **kw):
        d = [dict(b) for b in day]
        for i, k, v in [(a[0], a[1], a[2]) for a in kw.get("edits", [])]:
            if v is None: d[i].pop(k, None)
            else: d[i][k] = v
        return [[dict(b) for b in d] for _ in range(7)]

    # P5A-1: followers go to the mode the main is actually in after a window pause.
    day = [{"start": 0, "heat": 62, "cool": 80, "label": "Night", "mode": "heat"}, {"start": 480, "heat": 68, "cool": 74, "label": "Day", "mode": "cool"}]
    at(2026, 9, 24, 7, 0)
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], **p5_win}, schedule=day, states={"climate.f2": p5_full(), "binary_sensor.w": State("off", {})}, entry_id="p5a")
    at(2026, 9, 24, 7, 50); p5_window(hass, c, "on"); await settle(hass)
    at(2026, 9, 24, 8, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 8, 10); p5_window(hass, c, "off"); await settle(hass); advance(10); c._resync(None); await settle(hass)
    check("P5A-1: a block mode that began during a window pause is followed on close", p5_fol(hass)[0] == "cool" and hass.states_map[SRC].state == "cool", (hass.states_map[SRC].state, p5_fol(hass)))
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], **p5_win}, states={"climate.f2": p5_full(), "binary_sensor.w": State("off", {})}, entry_id="p5b")
    hass.set_source(current_temperature=66); await c.async_set_mode("heat_cool"); await settle(hass)
    p5_window(hass, c, "on"); await settle(hass); hass.set_source(current_temperature=78); await settle(hass)
    advance(30); p5_window(hass, c, "off"); await settle(hass); advance(10); c._resync(None); await settle(hass)
    check("P5A-1: emulated heat_cool that changed side during the pause: followers match the main", p5_fol(hass)[0] == hass.states_map[SRC].state == "cool", (hass.states_map[SRC].state, p5_fol(hass)))

    # P5A-2: back from unavailable in Off with a block mode owed.
    day = [{"start": 0, "heat": 62, "cool": 80, "label": "Night"}, {"start": 360, "heat": 68, "cool": 74, "label": "Wake", "mode": "heat"}]
    for kind, fol in (("native follower on meanwhile", p5_full("heat")), ("heat-only follower", p5_heat_only(45))):
        at(2026, 9, 24, 5, 0)
        hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], "off_fallback_temperature": 45}, schedule=day, states={"climate.f2": p5_full()}, entry_id="p5c" + kind[:3])
        await c.async_set_mode("off"); await settle(hass)
        hass.set_source("unavailable"); await settle(hass)
        hass.states_map["climate.f2"] = fol
        at(2026, 9, 24, 6, 0, 1); c._on_timer(None); await settle(hass)
        at(2026, 9, 24, 6, 5); hass.set_source("off"); await settle(hass); advance(10); c._resync(None); await settle(hass)
        check(f"P5A-2: back from unavailable in Off with a mode owed, {kind}: followers follow the mode applied", hass.states_map[SRC].state == "heat" and p5_fol(hass) == ("heat", 68), (hass.states_map[SRC].state, p5_fol(hass)))

    # P5A-4: back from unavailable in another mode is followed; the same mode leaves followers alone.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"]}, states={"climate.f2": p5_full()}, entry_id="p5d")
    hass.set_source("unavailable"); await settle(hass); advance(5); hass.set_source("cool"); await settle(hass); advance(10); c._resync(None); await settle(hass)
    check("P5A-4: heat, unavailable, back in cool: the follower goes to cool", p5_fol(hass)[0] == "cool", p5_fol(hass))
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"]}, states={"climate.f2": p5_full()}, entry_id="p5e")
    await c.async_set_mode("off"); await settle(hass)
    hass.set_source("unavailable"); await settle(hass); advance(5); hass.set_source("heat"); await settle(hass); advance(10); c._resync(None); await settle(hass)
    check("P5A-4: off, unavailable, back in heat: the follower goes to heat", p5_fol(hass)[0] == "heat", p5_fol(hass))
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"]}, states={"climate.f2": State("off", {"hvac_modes": ["off", "heat", "cool"], "temperature": 68})}, entry_id="p5f")
    hass.set_source("unavailable"); await settle(hass); advance(5); hass.set_source("heat"); await settle(hass)
    check("P5A-4: heat, unavailable, back in heat: a follower turned off by hand stays off", p5_fol(hass)[0] == "off", p5_fol(hass))

    # P5A-6: the mode last seen survives a restart.
    saved = c._data_to_save()
    check("P5A-6: the mode last seen is saved", saved.get("last_seen_mode") == "heat", saved.get("last_seen_mode"))

    # P5A-3: removing an edit also removes what it owed.
    day = [{"start": 0, "heat": 62, "cool": 80, "label": "Night"}, {"start": 300, "heat": 66, "cool": 78, "label": "X", "mode": "heat"},
           {"start": 480, "heat": 68, "cool": 74, "label": "Day"}]
    at(2026, 9, 24, 5, 0); hass, c, _ = await feature_make(schedule=day, entry_id="p5g")
    at(2026, 9, 24, 5, 30); await c.async_set_hold(64, 80, "heat", 60); await settle(hass)
    at(2026, 9, 24, 5, 40); await c.async_set_schedule(p5_week(day, edits=[(1, "mode", "cool")])); await settle(hass)
    at(2026, 9, 24, 5, 50); await c.async_set_schedule(p5_week(day)); await settle(hass)
    at(2026, 9, 24, 6, 30, 1); c._on_timer(None); await settle(hass)
    check("P5A-3: a mode edited to cool and back during a hold: the block's own heat applies when it ends", hass.states_map[SRC].state == "heat", hass.states_map[SRC].state)
    at(2026, 9, 24, 1, 0); hass, c, _ = await feature_make(schedule=day, entry_id="p5h")
    hass.set_source(fan_mode="auto", fan_modes=["auto", "on"]); await settle(hass)
    await c.async_set_hold(64, 80, "heat", 60); await settle(hass)
    advance(5); await c.async_set_schedule(p5_week(day, edits=[(0, "fan", "on")])); await settle(hass)
    advance(5); await c.async_set_schedule(p5_week(day)); await settle(hass)
    at(2026, 9, 24, 2, 0, 1); c._on_timer(None); await settle(hass)
    check("P5A-3: a fan edited in and out during a hold leaves the fan alone", hass.states_map[SRC].attributes.get("fan_mode") == "auto", hass.states_map[SRC].attributes.get("fan_mode"))
    at(2026, 9, 24, 4, 0); hass, c, _ = await feature_make(schedule=day, entry_id="p5i"); hass.set_source("cool"); await settle(hass)
    await c.async_set_hold(64, 80, "heat", 180); await settle(hass)
    at(2026, 9, 24, 5, 0, 1); c._on_timer(None); await settle(hass)
    at(2026, 9, 24, 5, 30); await c.async_set_schedule(p5_week(day, edits=[(1, "mode", "cool")])); await settle(hass)
    at(2026, 9, 24, 5, 40); await c.async_set_schedule(p5_week(day)); await settle(hass)
    at(2026, 9, 24, 7, 0, 1); c._on_timer(None); await settle(hass)
    check("P5A-3: a block start owed under an edit survives the edit being undone", hass.states_map[SRC].state == "heat", hass.states_map[SRC].state)

    # P5A-5: a heat-only follower that reports its Off set point late is put back when changed by hand.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], "off_fallback_temperature": 45, **p5_win}, states={"climate.f2": p5_heat_only(), "binary_sensor.w": State("off", {})}, entry_id="p5j")
    orig_call = hass._call; late = []
    async def late_call(domain, service, data, blocking=False, return_response=False):
        if data.get("entity_id") == "climate.f2" and service == "set_temperature":
            hass.calls.append((service, dict(data))); late.append(data["temperature"]); return
        return await orig_call(domain, service, data, blocking, return_response)
    hass.services.async_call = late_call
    def report():
        if late: hass.states_map["climate.f2"] = State("heat", {**hass.states_map["climate.f2"].attributes, "temperature": late.pop()}); late.clear()
    p5_window(hass, c, "on"); await settle(hass); report(); c._window_device_changed(None); await settle(hass)
    hass.states_map["climate.f2"] = p5_heat_only(68); c._window_device_changed(None); await settle(hass); report(); advance(10); c._resync(None); await settle(hass); report()
    check("P5A-5: a heat-only follower handed back to its set point during the pause is put back to the Off one", p5_fol(hass)[1] == 45, p5_fol(hass))

    # P5A-7: the pause's own mode write, echoed, is not left as a target.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make({"follower_entities": ["climate.f2"], **p5_win}, states={"climate.f2": p5_full(), "binary_sensor.w": State("off", {})}, entry_id="p5k")
    p5_window(hass, c, "on"); await settle(hass)
    await c.async_set_mode("off"); await settle(hass)
    advance(0.3); p5_window(hass, c, "off"); await settle(hass)
    advance(0.3); hass.set_source("heat"); await settle(hass)
    advance(0.3); hass.set_source("off"); await settle(hass)
    check("P5A-7: a wall Off after a window pause is a wall change (followers off, not ours)", p5_fol(hass)[0] == "off" and not c._mode_ours, (p5_fol(hass), c._mode_ours))

    # P5B-2: no limits to clamp to while the thermostat is unavailable.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make({}, entry_id="p5l"); hass.set_source(min_temp=35, max_temp=99); await settle(hass)
    old = hass.states_map[SRC]; gone = State("unavailable", {}); hass.states_map[SRC] = gone
    c._source_changed(Event({"old_state": old, "new_state": gone})); await settle(hass)
    await c.async_set_vacation(CLOCK["now"] + timedelta(days=3), 38, 97)
    check("P5B-2: a vacation set while the thermostat is unavailable isn't clamped to the unit defaults", (c.vacation["heat"], c.vacation["cool"]) == (38.0, 97.0), c.vacation)
    try:
        await c.async_set_schedule(p5_week([{"start": 0, "heat": 38, "cool": 80, "label": "A"}])); schedule_ok = True
    except ValueError:
        schedule_ok = False
    check("P5B-2: a schedule set while the thermostat is unavailable isn't rejected against the unit defaults", schedule_ok)
    hass.states_map[SRC] = State("heat", {**old.attributes, "min_temp": 42, "max_temp": 90}); c._source_changed(Event({"old_state": gone, "new_state": hass.states_map[SRC]})); await settle(hass)
    check("P5B-2: ...and the real limits clamp it once seen", c.vacation["heat"] == 42.0 and c.vacation["cool"] == 90.0, c.vacation)
    CLOCK["now"] = saved_now


# --- Packet 26 (issue #15): wait after a contact opens before pausing.
async def run_window_open_delay():
    import json
    saved_now = CLOCK["now"]
    def mode_of(h): return h.states_map[SRC].state
    def off_sent(h): return [call for call in h.calls if call[0] == "set_hvac_mode"]
    def contact(h, c, value, eid="binary_sensor.w"):
        h.states_map[eid] = State(value, {}); c._update_windows()
    wo = {"window_entities": ["binary_sensor.w"], "window_delay": 0, "window_open_delay": 5}
    closed = {"binary_sensor.w": State("off", {})}
    day = [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}]
    async def make(entry_id, options=None, states=None):
        return await feature_make({**wo, **(options or {})}, states=states or dict(closed), entry_id=entry_id)
    async def restart(saved, state="heat", options=None, states=None, entry_id="wod-r"):
        h = Hass(["off", "heat", "cool"])
        h.states_map[SRC] = State(state, h.states_map[SRC].attributes)
        h.states_map.update(states if states is not None else closed)
        e = types.SimpleNamespace(entry_id=entry_id, title="Feat", options={"deadband": 3, **{**wo, **(options or {})}},
                                  data={"climate_entity": SRC, "initial_schedule": [day for _ in range(7)]})
        cc = controller_mod.ComfortController(h, e); h.controller = cc
        async def stored(): return saved
        cc._store.async_load = stored
        await cc.async_load(); cc.async_start(); await settle(h)
        return h, cc
    timers = []
    real_track = controller_mod.async_track_point_in_time
    controller_mod.async_track_point_in_time = lambda hass, cb, when: (timers.append((cb, when)), (lambda: None))[1]
    try:
        # A contact opens: the wait starts and nothing is touched; the schedule keeps running.
        at(2026, 9, 24, 12, 0)
        hass, c, _ = await make("wod1")
        opened_at = CLOCK["now"]
        hass.calls.clear(); timers.clear()
        contact(hass, c, "on"); await settle(hass)
        check("P26: a contact opens: waiting, not paused", c._window_phase == "pending" and not c.window_suppressed, c._window_phase)
        check("P26: ...nothing is sent and the thermostat stays on", not hass.calls and mode_of(hass) == "heat", (hass.calls, mode_of(hass)))
        check("P26: ...the status is still the schedule's", c.status() == "schedule", c.status())
        check("P26: ...the pause is due after the wait", c._window_pause_at == opened_at + timedelta(minutes=5), c._window_pause_at)
        check("P26: ...a timer is set for then", any(when == opened_at + timedelta(minutes=5) for _, when in timers), [w for _, w in timers])
        info = c.window_info()
        check("P26: the window attribute shows the phase and when the pause is due",
              info["phase"] == "pending" and info["pause_at"] == (opened_at + timedelta(minutes=5)).isoformat(), info)
        saved = json.loads(json.dumps(c._data_to_save()))
        check("P26: the wait is saved", saved["window_phase"] == "pending" and saved["window_pause_at"] == info["pause_at"], saved["window_phase"])

        # Opens and closes inside the wait: never touched.
        advance(2); contact(hass, c, "off"); await settle(hass)
        check("P26: closed inside the wait: nothing was paused", c._window_phase is None and c._window_pause_at is None and not c.window_suppressed, c._window_phase)
        check("P26: ...no writes at all", not hass.calls and mode_of(hass) == "heat", hass.calls)
        check("P26: ...and the saved wait is gone", c._data_to_save()["window_phase"] is None and c._data_to_save()["window_pause_at"] is None)
        check("P26: ...the timer is dropped", c._window_timer_unsub is None)
        advance(10); c._window_timer(None); await settle(hass)
        check("P26: ...a late timer does nothing", c._window_phase is None and not hass.calls, (c._window_phase, hass.calls))

        # Still open when the wait ends: paused as an immediate open would, with the snapshot taken then.
        at(2026, 9, 24, 12, 0)
        hass, c, _ = await make("wod2")
        contact(hass, c, "on"); await settle(hass)
        advance(2); hass.set_source("cool"); await settle(hass)
        check("P26: a change made during the wait is left alone", mode_of(hass) == "cool" and c._window_phase == "pending", (mode_of(hass), c._window_phase))
        advance(3.1); c._window_timer(None); await settle(hass)
        check("P26: still open when the wait ends: paused", c._window_phase == "open" and c.window_suppressed and mode_of(hass) == "off", (c._window_phase, mode_of(hass)))
        check("P26: ...with what was in force at that moment to come back to", (c._window_restore or {}).get("mode") == "cool", c._window_restore)
        check("P26: ...and the wait is cleared", c._window_pause_at is None and c._window_delay_started is None)
        contact(hass, c, "off"); await settle(hass)
        check("P26: ...closing brings that back", mode_of(hass) == "cool" and c._window_phase is None, (mode_of(hass), c._window_phase))

        # A second contact during the wait does not restart it; either one holds the pause.
        at(2026, 9, 24, 12, 0)
        two = {"window_entities": ["binary_sensor.w", "binary_sensor.w2"]}
        hass, c, _ = await make("wod3", two, {**closed, "binary_sensor.w2": State("off", {})})
        hass.calls.clear(); contact(hass, c, "on"); await settle(hass)
        first = c._window_pause_at
        advance(2); contact(hass, c, "on", "binary_sensor.w2"); await settle(hass)
        check("P26: a second contact during the wait doesn't restart it", c._window_phase == "pending" and c._window_pause_at == first and not hass.calls, (c._window_pause_at, first))
        contact(hass, c, "off"); await settle(hass)
        check("P26: ...the first closing leaves it waiting", c._window_phase == "pending" and c._window_pause_at == first, c._window_phase)
        advance(3); c._window_timer(None); await settle(hass)
        check("P26: ...the second one still open when it ends: paused", c._window_phase == "open" and mode_of(hass) == "off", (c._window_phase, mode_of(hass)))
        contact(hass, c, "on"); await settle(hass)
        check("P26: another opening during the pause changes nothing", c._window_phase == "open", c._window_phase)

        # Already off (pause or close delay): a contact opening pauses at once.
        at(2026, 9, 24, 12, 0)
        hass, c, _ = await make("wod4", {"window_delay": 5})
        contact(hass, c, "on"); await settle(hass)
        advance(5); c._window_timer(None); await settle(hass)
        contact(hass, c, "off"); await settle(hass)
        check("P26: (setup) all closed: the close delay runs", c._window_phase == "delay" and mode_of(hass) == "off", (c._window_phase, mode_of(hass)))
        contact(hass, c, "on"); await settle(hass)
        check("P26: a contact opening during the close delay pauses at once", c._window_phase == "open" and c._window_pause_at is None and mode_of(hass) == "off", c._window_phase)
        contact(hass, c, "off"); await settle(hass)
        advance(5); c._window_timer(None); await settle(hass)
        check("P26: ...and after it the thermostat is back", mode_of(hass) == "heat" and c._window_phase is None, (mode_of(hass), c._window_phase))

        # The resume service and the skip button act only on the close delay.
        at(2026, 9, 24, 12, 0)
        hass, c, _ = await make("wod5")
        hass.calls.clear(); contact(hass, c, "on"); await settle(hass)
        try:
            await c.async_resume_window_pause(); raised = False
        except HomeAssistantError:
            raised = True
        await settle(hass)
        check("P26: resume_window_pause leaves the wait alone", raised and c._window_phase == "pending" and not hass.calls, (raised, c._window_phase))

        # An unavailable contact counts as the option says.
        at(2026, 9, 24, 12, 0)
        hass, c, _ = await make("wod6", {"window_unavailable_behavior": "open"}, {"binary_sensor.w": State("unavailable", {})})
        contact(hass, c, "unavailable"); await settle(hass)
        check("P26: an unavailable contact kept as open also waits first", c._window_phase == "pending" and mode_of(hass) == "heat", (c._window_phase, mode_of(hass)))
        advance(5); c._window_timer(None); await settle(hass)
        check("P26: ...and pauses when the wait ends", c._window_phase == "open" and mode_of(hass) == "off", (c._window_phase, mode_of(hass)))
        hass, c, _ = await make("wod6b", {"window_unavailable_behavior": "closed"}, {"binary_sensor.w": State("unavailable", {})})
        contact(hass, c, "unavailable"); await settle(hass)
        check("P26: an unavailable contact kept as closed starts nothing", c._window_phase is None, c._window_phase)

        # The end of the wait tells the entity even when no write follows (the thermostat is already Off, or its Off is mocked).
        def listen(c):
            seen = []; c._listeners.append(lambda: seen.append(c._window_phase)); return seen
        at(2026, 9, 24, 12, 0)
        hass, c, _ = await make("wod6c")
        hass.set_source("off"); await settle(hass)
        seen = listen(c)
        contact(hass, c, "on"); await settle(hass); seen.clear()
        advance(5.1); c._window_timer(None); await settle(hass)
        check("P26: the wait ends with the thermostat already Off: listeners are told it is paused", c._window_phase == "open" and "open" in seen, (c._window_phase, seen))
        hass, c, _ = await make("wod6d")
        async def mocked(domain, service, data, blocking=False, return_response=False): hass.calls.append((service, dict(data)))
        hass.services.async_call = mocked
        seen = listen(c)
        contact(hass, c, "on"); await settle(hass); seen.clear()
        advance(5.1); c._window_timer(None); await settle(hass)
        check("P26: ...and when the thermostat's Off call changes nothing", c._window_phase == "open" and "open" in seen, (c._window_phase, seen))

        # The option at 0 is today's behaviour: pause at once, no wait.
        at(2026, 9, 24, 12, 0)
        hass, c, _ = await make("wod7", {"window_open_delay": 0})
        contact(hass, c, "on"); await settle(hass)
        check("P26: no wait set: paused at once", c._window_phase == "open" and mode_of(hass) == "off" and c._window_pause_at is None, (c._window_phase, mode_of(hass)))
        hass, c, _ = await feature_make({"window_entities": ["binary_sensor.w"], "window_delay": 0}, states=dict(closed), entry_id="wod7b")
        contact(hass, c, "on"); await settle(hass)
        check("P26: the option left out (older setups): paused at once", c._window_phase == "open" and mode_of(hass) == "off", (c._window_phase, mode_of(hass)))

        # Restart during the wait.
        at(2026, 9, 24, 12, 0)
        hass, c, _ = await make("wod8")
        contact(hass, c, "on"); await settle(hass)
        due = c._window_pause_at
        saved = json.loads(json.dumps(c._data_to_save()))
        advance(2)
        hass2, c2 = await restart(saved, states={"binary_sensor.w": State("on", {})}, entry_id="wod8a")
        check("P26: restart in the wait, not due: still waiting for the same time", c2._window_phase == "pending" and c2._window_pause_at == due and mode_of(hass2) == "heat", (c2._window_phase, c2._window_pause_at))
        check("P26: ...and the timer is set again", any(when == due for _, when in timers[-3:]), [w for _, w in timers[-3:]])
        advance(3.5); c2._window_timer(None); await settle(hass2)
        check("P26: ...and it pauses when the wait ends", c2._window_phase == "open" and mode_of(hass2) == "off", (c2._window_phase, mode_of(hass2)))
        advance(2)   # now past the due time
        hass3, c3 = await restart(saved, states={"binary_sensor.w": State("on", {})}, entry_id="wod8b")
        check("P26: restart in the wait, past due, still open: paused now", c3._window_phase == "open" and mode_of(hass3) == "off", (c3._window_phase, mode_of(hass3)))
        hass4, c4 = await restart(saved, states={"binary_sensor.w": State("off", {})}, entry_id="wod8c")
        check("P26: restart in the wait, closed meanwhile: cleared, nothing touched",
              c4._window_phase is None and c4._window_pause_at is None and mode_of(hass4) == "heat" and not off_sent(hass4), (c4._window_phase, hass4.calls))
        check("P26: ...and the cleared wait is stored", c4._data_to_save()["window_phase"] is None)
        old = {k: v for k, v in saved.items() if k != "window_pause_at"}
        hass5, c5 = await restart(old, states={"binary_sensor.w": State("on", {})}, entry_id="wod8d")
        check("P26: a stored wait with no time (older data) pauses now if still open", c5._window_phase == "open" and mode_of(hass5) == "off", c5._window_phase)
        old_open = {**{k: v for k, v in saved.items() if k != "window_pause_at"}, "window_phase": "open", "window_restore": {"mode": "heat", "heat": 68, "cool": 74, "fan": None}}
        hass6, c6 = await restart(old_open, state="off", states={"binary_sensor.w": State("on", {})}, entry_id="wod8e")
        check("P26: data saved before the option existed loads as before", c6._window_phase == "open" and c6._window_pause_at is None, c6._window_phase)

        # P26R-1: a restart in the wait before the contact loads, with "assume closed": the wait carries on.
        for label, st in (("not loaded yet", {}), ("unavailable", {"binary_sensor.w": State("unavailable", {})})):
            CLOCK["now"] = due - timedelta(minutes=3)
            hass7, c7 = await restart(saved, options={"window_unavailable_behavior": "closed"}, states=st, entry_id="wod8f")
            check(f"P26R-1: restart in the wait, contact {label}, assume closed: still waiting for the same time",
                  c7._window_phase == "pending" and c7._window_pause_at == due and mode_of(hass7) == "heat", (c7._window_phase, c7._window_pause_at))
            contact(hass7, c7, "on"); await settle(hass7)
            check(f"P26R-1: ...and when it reports open the wait isn't started over", c7._window_phase == "pending" and c7._window_pause_at == due, c7._window_pause_at)
        CLOCK["now"] = due - timedelta(minutes=3)
        hass8, c8 = await restart(saved, options={"window_unavailable_behavior": "closed"}, states={}, entry_id="wod8g")
        CLOCK["now"] = due + timedelta(seconds=1); c8._window_timer(None); await settle(hass8)
        check("P26R-1: ...and if it never reports, assume closed applies when the wait ends: cleared, nothing touched",
              c8._window_phase is None and mode_of(hass8) == "heat" and not off_sent(hass8), (c8._window_phase, mode_of(hass8)))

        # Option changes while waiting (a change reloads the entry, so it's a restart with the new options).
        at(2026, 9, 24, 12, 0)
        hass, c, _ = await make("wod9")
        contact(hass, c, "on"); await settle(hass)
        saved = json.loads(json.dumps(c._data_to_save()))
        advance(2)
        on = {"binary_sensor.w": State("on", {})}
        h, cc = await restart(saved, options={"window_open_delay": 1}, states=on, entry_id="wod9a")
        check("P26: the wait lowered below the time already waited: paused now", cc._window_phase == "open" and mode_of(h) == "off", (cc._window_phase, mode_of(h)))
        h, cc = await restart(saved, options={"window_open_delay": 3}, states=on, entry_id="wod9b")
        check("P26: the wait lowered but not yet up: due when the new wait counts from the opening",
              cc._window_phase == "pending" and cc._window_pause_at == datetime.fromisoformat(saved['window_delay_started']) + timedelta(minutes=3) and mode_of(h) == "heat", (cc._window_phase, cc._window_pause_at))
        h, cc = await restart(saved, options={"window_open_delay": 0}, states=on, entry_id="wod9c")
        check("P26: the wait set to 0 while waiting: paused now", cc._window_phase == "open" and mode_of(h) == "off", (cc._window_phase, mode_of(h)))
        h, cc = await restart(saved, options={"window_entities": []}, states=on, entry_id="wod9d")
        check("P26: every contact removed while waiting: cleared, nothing touched", cc._window_phase is None and mode_of(h) == "heat" and not off_sent(h), (cc._window_phase, h.calls))
    finally:
        controller_mod.async_track_point_in_time = real_track
        CLOCK["now"] = saved_now


# --- r2 packet 02: a mode or fan write that fails.
async def run_failed_mode_writes():
    import json, logging
    saved_now = CLOCK["now"]
    warnings = []
    class Cap(logging.Handler):
        def emit(self, record): warnings.append(record.getMessage())
    cap = Cap(level=logging.WARNING)
    logging.getLogger("cs.controller").addHandler(cap)
    async def settle(h):  # (a task that raises must not end the run: the check after it says what's wrong)
        for _ in range(5):
            if pending := [t for t in h.tasks if not t.done()]:
                await asyncio.gather(*pending, return_exceptions=True)
    def mode_of(h): return h.states_map[SRC].state
    def fan_of(h): return h.states_map[SRC].attributes.get("fan_mode")
    wo = {"window_entities": ["binary_sensor.w"], "window_delay": 0}
    def win(h, c, state):
        h.states_map["binary_sensor.w"] = State(state, {}); c._update_windows()
    def flaky(h, error=HomeAssistantError):
        """Make mode / fan writes to the main thermostat fail while down["mode"] / down["fan"]."""
        down = {"mode": False, "fan": False, "tries": 0, "fan_tries": 0}
        real = h._call
        async def call(domain, service, data, blocking=False, return_response=False):
            if data.get("entity_id") == SRC and service == "set_hvac_mode":
                down["tries"] += 1
                if down["mode"]: raise error("cloud API error")
            if data.get("entity_id") == SRC and service == "set_fan_mode":
                down["fan_tries"] += 1
                if down["fan"]: raise error("cloud API error")
            return await real(domain, service, data, blocking, return_response)
        h.services.async_call = call
        return down
    async def tick(h, c, minutes=10):
        advance(minutes); c._resync(None); await settle(h)
    async def paused(entry_id, error=HomeAssistantError, modes=("off", "heat", "cool"), options=None):
        at(2026, 9, 24, 12, 0)
        h, c, _ = await feature_make({**wo, **(options or {})}, modes=modes, states={"binary_sensor.w": State("off", {})}, entry_id=entry_id)
        down = flaky(h, error)
        win(h, c, "on"); await settle(h)
        down["mode"] = True
        warnings.clear()
        win(h, c, "off"); await settle(h)
        return h, c, down

    # R1A-1: the restore after a window pause fails.
    for error in (HomeAssistantError, TimeoutError):
        n = error.__name__
        h, c, down = await paused("r2a" + n, error)
        check(f"R1A-1 ({n}): the failed restore stays owed", mode_of(h) == "off" and (c._window_restore or {}).get("mode") == "heat", (mode_of(h), c._window_restore))
        tries = down["tries"]
        await tick(h, c); await tick(h, c)
        check(f"R1A-1 ({n}): ...retried at the resyncs, with one warning", down["tries"] == tries + 2 and len([w for w in warnings if "restore" in w]) == 1, (down["tries"] - tries, warnings))
        down["mode"] = False
        await tick(h, c)
        check(f"R1A-1 ({n}): ...and goes through once the API is back", mode_of(h) == "heat" and c._window_phase is None and c._window_restore is None, (mode_of(h), c._window_phase))

    h, c, down = await paused("r2b")
    tries = down["tries"]
    h.set_source(current_temperature=71); await settle(h); h.set_source(current_temperature=72); await settle(h)
    check("R1A-1: reports right after a failed try don't retry it (no loop on an echo)", down["tries"] == tries, down["tries"] - tries)
    down["mode"] = False
    advance(3); h.set_source(current_temperature=71); await settle(h)
    check("R1A-1: ...the next report later does", mode_of(h) == "heat" and c._window_phase is None, (mode_of(h), c._window_phase))

    h, c, down = await paused("r2c")
    win(h, c, "on"); await settle(h)
    check("R1A-1: a window reopening keeps the same restore", c._window_phase == "open" and c._window_restore["mode"] == "heat", (c._window_phase, c._window_restore))
    tries = down["tries"]
    await tick(h, c)
    check("R1A-1: ...and nothing is retried while it's open", down["tries"] == tries, down["tries"] - tries)
    down["mode"] = False; win(h, c, "off"); await settle(h)
    check("R1A-1: ...closing it restores Heat", mode_of(h) == "heat" and c._window_phase is None, mode_of(h))

    h, c, down = await paused("r2d")
    await c.async_set_mode("off"); await settle(h)
    down["mode"] = False
    await tick(h, c)
    check("R1A-1: Off picked meanwhile wins over the retry", mode_of(h) == "off" and c._window_phase is None, (mode_of(h), c._window_phase))

    h, c, down = await paused("r2e")
    down["mode"] = False
    await c.async_set_mode("cool"); await settle(h); await tick(h, c)
    check("R1A-1: another mode picked on the card wins over the retry", mode_of(h) == "cool" and c._window_phase is None, (mode_of(h), c._window_phase))

    h, c, down = await paused("r2f")
    try:
        await c.async_set_mode("cool"); raised = False
    except HomeAssistantError as err:
        raised = "cloud" in str(err)
    await settle(h)
    check("R1A-1: a pick that fails raises its error, and the restore is still owed", raised and c._window_restore and c._window_restore["mode"] == "heat", (raised, c._window_restore))

    h, c, down = await paused("r2g")
    down["mode"] = False
    advance(3); h.set_source("cool"); await settle(h); await tick(h, c)
    check("R1A-1: a mode picked at the wall wins over the retry", mode_of(h) == "cool" and c._window_phase is None, (mode_of(h), c._window_phase))

    h, c, down = await paused("r2h")
    saved = json.loads(json.dumps(c._data_to_save()))
    h2 = Hass(["off", "heat", "cool"]); h2.states_map[SRC] = State("off", h.states_map[SRC].attributes); h2.states_map["binary_sensor.w"] = State("off", {})
    e2 = types.SimpleNamespace(entry_id="r2h2", title="Feat", options={"deadband": 3, **wo}, data={"climate_entity": SRC})
    c2 = controller_mod.ComfortController(h2, e2); h2.controller = c2
    async def stored(): return saved
    c2._store.async_load = stored
    await c2.async_load(); c2.async_start(); await settle(h2)
    check("R1A-1: an owed restore survives a restart", mode_of(h2) == "heat" and c2._window_phase is None, (mode_of(h2), c2._window_phase))

    h, c, down = await paused("r2i", modes=("off", "heat", "cool"))
    h.set_source(hvac_modes=["off", "cool"]); c.last_active_mode = None
    down["mode"] = False; tries = down["tries"]
    await tick(h, c); await tick(h, c)
    check("R1A-1: a mode the thermostat no longer offers isn't retried forever", c._window_phase is None and down["tries"] == tries, (c._window_phase, down["tries"] - tries))

    # R1A-2: a block's mode or fan write fails.
    day = [{"start": 0, "heat": 68, "cool": 74, "label": "A"}, {"start": 780, "heat": 68, "cool": 74, "label": "B", "mode": "cool", "fan": "high"},
           {"start": 1200, "heat": 66, "cool": 76, "label": "C", "mode": "heat"}]
    async def block(entry_id, fail=("mode",), error=HomeAssistantError, options=None, states=None):
        at(2026, 9, 24, 12, 0)
        h, c, _ = await feature_make(options, schedule=day, states=states, entry_id=entry_id)
        h.set_source(fan_modes=["low", "high"], fan_mode="low"); await settle(h)
        down = flaky(h, error)
        for part in fail: down[part] = True
        warnings.clear()
        at(2026, 9, 24, 13, 0, 1); c._on_timer(None); await settle(h)
        return h, c, down

    for error in (HomeAssistantError, TimeoutError):
        n = error.__name__
        h, c, down = await block("r2j" + n, error=error)
        check(f"R1A-2 ({n}): a failed block mode stays owed, the fan that went through doesn't", c._reapply == ("cool", None) and fan_of(h) == "high", (c._reapply, fan_of(h)))
        await tick(h, c); await tick(h, c)
        check(f"R1A-2 ({n}): ...retried at the resyncs, with one warning", down["tries"] == 3 and down["fan_tries"] == 1 and len([w for w in warnings if "Schedule" in w]) == 1, (down["tries"], down["fan_tries"], warnings))
        down["mode"] = False; await tick(h, c)
        check(f"R1A-2 ({n}): ...and goes through", mode_of(h) == "cool" and c._reapply is None, (mode_of(h), c._reapply))

    h, c, down = await block("r2k", fail=("fan",))
    check("R1A-2: a failed block fan stays owed", c._reapply == (None, "high") and mode_of(h) == "cool", (c._reapply, mode_of(h)))
    down["fan"] = False; advance(3); h.set_source(current_temperature=71); await settle(h)
    check("R1A-2: ...retried on the next report", fan_of(h) == "high" and c._reapply is None, (fan_of(h), c._reapply))

    h, c, down = await block("r2l", fail=("mode", "fan"))
    saved = json.loads(json.dumps(c._data_to_save()))
    check("R1A-2: what failed is stored for a restart", saved["reapply"] == ["cool", "high"], saved["reapply"])
    at(2026, 9, 24, 13, 0, 1)
    h, c, _ = await feature_make(schedule=day, entry_id="r2l1")
    at(2026, 9, 24, 12, 0); c._applied_through = CLOCK["now"]
    gate = asyncio.Event(); seen = []
    real = h._call
    async def slow(domain, service, data, blocking=False, return_response=False):
        if service == "set_hvac_mode":
            seen.append(c._data_to_save()["reapply"])
        return await real(domain, service, data, blocking, return_response)
    h.services.async_call = slow
    at(2026, 9, 24, 13, 0, 1); c._on_timer(None); await settle(h)
    check("R1A-2: the block is owed while its write is going out", seen and seen[0] and seen[0][0] == "cool", seen)

    for label, pick in (("card mode", lambda h, c: c.async_set_mode("heat")),):
        h, c, down = await block("r2m")
        down["mode"] = False
        await pick(h, c); await settle(h); tries = down["tries"]; await tick(h, c)
        check(f"R1A-2: a {label} picked afterwards wins", mode_of(h) == "heat" and c._reapply is None and down["tries"] == tries, (mode_of(h), c._reapply))
    h, c, down = await block("r2n")
    down["mode"] = False
    advance(3); h.set_source("off"); await settle(h); await tick(h, c)
    check("R1A-2: a wall mode picked afterwards wins", mode_of(h) == "off" and c._reapply is None, (mode_of(h), c._reapply))
    for label, how in (("card", "card"), ("wall", "wall")):
        h, c, down = await block("r2o" + how, fail=("fan",))
        down["fan"] = False
        if how == "card":
            await c.async_set_fan("low")
        else:
            h.set_source(fan_mode="auto")
        await settle(h); await tick(h, c)
        check(f"R1A-2: a {label} fan picked afterwards wins", fan_of(h) != "high" and c._reapply is None, (fan_of(h), c._reapply))

    h, c, down = await block("r2p")
    await c.async_set_hold(heat=70, changed="heat"); await settle(h)
    down["mode"] = False; tries = down["tries"]; await tick(h, c)
    check("R1A-2: a hold defers the retry", down["tries"] == tries and c._reapply == ("cool", None), (down["tries"] - tries, c._reapply))
    await c.async_resume(); await settle(h)
    check("R1A-2: ...and Resume applies it", mode_of(h) == "cool" and c._reapply is None, (mode_of(h), c._reapply))

    h, c, down = await block("r2q", options=wo, states={"binary_sensor.w": State("off", {})})
    win(h, c, "on"); await settle(h); down["mode"] = False; await tick(h, c)
    check("R1A-2: a window pause defers the retry", mode_of(h) == "off", mode_of(h))
    win(h, c, "off"); await settle(h)
    check("R1A-2: ...and it applies after the pause", mode_of(h) == "cool" and c._reapply is None, (mode_of(h), c._reapply))

    h, c, down = await block("r2r")
    at(2026, 9, 24, 20, 0, 1); down["mode"] = False; c._on_timer(None); await settle(h); await tick(h, c)
    check("R1A-2: a later block that names a mode replaces the owed one", mode_of(h) == "heat" and c._reapply is None, (mode_of(h), c._reapply))

    h, c, down = await block("r2s")
    h.set_source(hvac_modes=["off", "heat"]); await settle(h); tries = down["tries"]; await tick(h, c); await tick(h, c)
    check("R1A-2: a mode the thermostat no longer offers isn't retried forever", c._reapply is None and down["tries"] <= tries + 1, (c._reapply, down["tries"] - tries))

    h, c, down = await block("r2t", fail=())
    down["mode"] = down["fan"] = True
    try:
        await c.async_set_mode("heat"); raised = False
    except HomeAssistantError:
        raised = True
    tries = down["tries"]; await tick(h, c)
    check("R1A-2: a user's mode that fails raises and is not retried", raised and down["tries"] == tries and c._reapply is None, (raised, down["tries"] - tries))

    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make(schedule=day, entry_id="r2v")
    gate = asyncio.Event(); real = h._call
    async def held_up(domain, service, data, blocking=False, return_response=False):
        if service == "set_hvac_mode": await gate.wait()
        return await real(domain, service, data, blocking, return_response)
    h.services.async_call = held_up
    at(2026, 9, 24, 13, 0, 1); c._on_timer(None)
    for _ in range(3): await asyncio.sleep(0)
    await c.async_set_hold(heat=70, changed="heat")
    edited = [day[0], {**day[1], "mode": "heat"}, day[2]]
    await c.async_set_schedule([edited for _ in range(7)])
    gate.set(); await settle(h)
    check("R1A-2: an edit made while the write is going out stays owed", (c._reapply or (None,))[0] == "heat", c._reapply)

    # R1B-2b: a failed mode change leaves Heat/Cool switching and virtual Off as they were.
    def fields(c): return (c.emulating, c.virtual_off, c.last_active_mode)
    for label, options, pre, pick in (
        ("Off during Heat/Cool switching", None, ["heat_cool"], "off"),
        ("virtual Off during Heat/Cool switching", {"off_fallback_temperature": 45}, ["heat_cool"], "off"),
        ("Heat/Cool from Cool", None, ["cool"], "heat_cool"),
        ("Cool from virtual Off", {"off_fallback_temperature": 45}, ["cool", "off"], "cool"),
    ):
        at(2026, 9, 24, 12, 0)
        virtual = bool(options)
        h, c, _ = await feature_make(options, modes=("heat", "cool") if virtual else ("off", "heat", "cool"), entry_id="r2u" + label)
        if virtual:
            h.states_map[SRC] = State("heat", h.states_map[SRC].attributes)
        for m in pre:
            await c.async_set_mode(m); await settle(h)
        if pick == "heat_cool":
            h.set_source(current_temperature=60); await settle(h)  # (starts on the Heat side: a write goes out)
        before = fields(c)
        down = flaky(h); down["mode"] = True
        if virtual and pick == "off":
            h.states_map[SRC] = State("cool", h.states_map[SRC].attributes)
        try:
            await c.async_set_mode(pick); raised = False
        except HomeAssistantError:
            raised = True
        await settle(h)
        check(f"R1B-2b: {label} fails: nothing changes", raised and fields(c) == before, (raised, before, fields(c), mode_of(h)))

    # A call that raises although the thermostat applies it (a cloud timeout): (a) reported before the
    # raise, (b) reported after it.
    def lost_reply(h, order):
        box = {"on": True, "held": None, "writes": []}
        real = h._call
        async def call(domain, service, data, blocking=False, return_response=False):
            if data.get("entity_id") == SRC and service == "set_hvac_mode":
                box["writes"].append(data["hvac_mode"])
                if box["on"]:
                    box["on"] = False
                    if order == "a": await real(domain, service, data, blocking, return_response)
                    else: box["held"] = data["hvac_mode"]
                    raise TimeoutError("no reply")
            return await real(domain, service, data, blocking, return_response)
        h.services.async_call = call
        return box
    async def echo(h, box):
        if box["held"] is not None:
            advance(0.5); h.set_source(box["held"]); box["held"] = None; await settle(h)
    async def hour(h, c, temp=None):
        for i in range(12):
            advance(5)
            if temp is not None: h.set_source(current_temperature=temp + i % 2 * 0.2)
            c._changeover_tick(None); c._resync(None); await settle(h)
    async def user(h, coro):
        try:
            await coro
        except (HomeAssistantError, TimeoutError):
            pass
        await settle(h)
    for order in ("a", "b"):
        # A user's Off during emulated Heat/Cool.
        for label, opts, modes in (("Off", None, ("off", "heat", "cool")), ("virtual Off", {"off_fallback_temperature": 45}, ("heat", "cool"))):
            at(2026, 9, 24, 12, 0)
            h, c, _ = await feature_make(opts, modes=modes, entry_id="r2w" + order + label)
            h.states_map[SRC] = State("cool", h.states_map[SRC].attributes)
            h.set_source(current_temperature=80); await settle(h)
            await c.async_set_mode("heat_cool"); await settle(h)
            box = lost_reply(h, order)
            if label == "virtual Off":
                await user(h, c.async_set_mode("off"))
            else:
                await user(h, c.async_set_mode("off"))
            await echo(h, box); await hour(h, c, temp=80)
            if label == "Off":
                ok = not c.emulating and mode_of(h) == "off" and c.proxy_mode() == "off"
            else:
                ok = not c.emulating and c.virtual_off and mode_of(h) == "heat" and temp_of(h) == 45
            check(f"R1B-2b ({order}): a user's {label} that landed but raised stays {label}", ok, (c.emulating, c.virtual_off, mode_of(h), temp_of(h), box["writes"]))
        # Heat/Cool picked from Cool: the Heat write lands but raises.
        at(2026, 9, 24, 12, 0)
        h, c, _ = await feature_make(entry_id="r2x" + order)
        await c.async_set_mode("cool"); h.set_source(current_temperature=60); await settle(h)
        box = lost_reply(h, order); await user(h, c.async_set_mode("heat_cool")); await echo(h, box); await hour(h, c)
        check(f"R1B-2b ({order}): Heat/Cool that landed but raised is on", c.emulating and c.proxy_mode() == "heat_cool", (c.emulating, mode_of(h)))
        # Heat to Cool switching inside emulation.
        at(2026, 9, 24, 12, 0)
        h, c, _ = await feature_make(entry_id="r2y" + order)
        h.set_source(current_temperature=60); await settle(h); await c.async_set_mode("heat_cool"); await settle(h)
        advance(60); box = lost_reply(h, order); h.set_source(current_temperature=80)
        await asyncio.gather(*h.tasks, return_exceptions=True)
        await echo(h, box); await hour(h, c, temp=80)
        check(f"R1B-2b ({order}): a Heat/Cool switch that landed but raised keeps switching on", c.emulating and mode_of(h) == "cool", (c.emulating, mode_of(h), box["writes"]))
        # The restore after a window pause.
        for label, opts, modes, pre in (("Heat", None, ("off", "heat", "cool"), "heat"), ("Heat/Cool", None, ("off", "heat", "cool"), "heat_cool")):
            at(2026, 9, 24, 12, 0)
            h, c, _ = await feature_make({**wo, **(opts or {})}, modes=modes, states={"binary_sensor.w": State("off", {})}, entry_id="r2z" + order + label)
            h.set_source(current_temperature=60, fan_modes=["low", "high"], fan_mode="high"); await settle(h)
            await c.async_set_mode(pre); await settle(h)
            win(h, c, "on"); await settle(h); h.set_source(fan_mode="low"); await settle(h)
            box = lost_reply(h, order); win(h, c, "off"); await settle(h); await echo(h, box); await settle(h)
            done = (c._window_phase, c._window_restore, fan_of(h), temp_of(h), c.proxy_mode())
            await hour(h, c)
            check(f"R1A-1 ({order}): a {label} restore that landed but raised finishes",
                  done[:4] == (None, None, "high", 68) and done[4] == pre and c.hold is None and len(box["writes"]) == 1, (done, c.hold, box["writes"]))
        # A block's mode.
        at(2026, 9, 24, 12, 0)
        h, c, _ = await feature_make(schedule=day, entry_id="r2bb" + order)
        box = lost_reply(h, order)
        at(2026, 9, 24, 13, 0, 1); c._on_timer(None); await settle(h); await echo(h, box); await settle(h)
        owed = c._reapply
        await hour(h, c)
        check(f"R1A-2 ({order}): a block mode that landed but raised isn't owed", owed is None and mode_of(h) == "cool" and box["writes"] == ["cool"], (owed, mode_of(h), box["writes"]))

    logging.getLogger("cs.controller").removeHandler(cap)
    CLOCK["now"] = saved_now


# --- Packet 03: rounded echoes, cooling-only devices, returning followers.
async def run_rounding_coolonly():
    saved_now = CLOCK["now"]
    day = [{"start": 0, "heat": 71, "cool": 80, "label": "Home"}]
    def mode_of(h): return h.states_map[SRC].state
    def sends(h): return [d for s, d in h.calls if s == "set_temperature" and "entity_id" not in d]
    def whole_c(h, ignore=False):  # a °F house, the thermostat keeping whole °C (71 is stored as 22 °C, shown as 72)
        real = h._call
        async def call(domain, service, data, blocking=False, return_response=False):
            if data.get("entity_id") == SRC and service == "set_temperature":
                if ignore: h.calls.append((service, {"temperature": data["temperature"]})); return
                h.calls.append((service, {"temperature": data["temperature"]}))
                h.set_source(temperature=round(round((data["temperature"] - 32) / 1.8) * 1.8 + 32)); return
            return await real(domain, service, data, blocking, return_response)
        h.services.async_call = call

    # R1A-3: the whole °C round trip of our write is not a wall change.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make(schedule=day, entry_id="r3a")
    advance(0.5); hass.set_source(temperature=72); await settle(hass)
    check("R1A-3: 71 stored in whole C and shown as 72 starts no hold", c.hold is None, c.hold)
    advance(0.5); hass.set_source(temperature=73); await settle(hass)
    check("R1A-3: a value that is not the round trip is still a wall change", c.hold is not None and c.hold.heat == 73, c.hold)

    # R1A-6: an echo that rounds is in place on the main thermostat.
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make(schedule=day, entry_id="r3b")
    whole_c(hass); hass.states_map[SRC] = State("heat", {**hass.states_map[SRC].attributes, "temperature": 72}); c._expected = {}; hass.calls.clear()
    advance(5); c._resync(None); await settle(hass)
    check("R1A-6: a value near the plan that we never sent is written", len(sends(hass)) == 1, sends(hass))
    hass.states_map[SRC] = State("heat", {**hass.states_map[SRC].attributes, "temperature": 60}); c._expected = {}; hass.calls.clear()
    advance(5); c._resync(None); await settle(hass)  # this one is answered: 60 -> 72
    for _ in range(5):
        advance(5); c._resync(None); await settle(hass)
    check("R1A-6: a rounded echo on the main thermostat is not sent again", len(sends(hass)) == 1 and c._repeats == 0, (sends(hass), c._repeats))
    at(2026, 9, 24, 12, 0)
    hass, c, _ = await feature_make(schedule=day, entry_id="r3c")
    whole_c(hass, ignore=True); hass.states_map[SRC] = State("heat", {**hass.states_map[SRC].attributes, "temperature": 60}); c._expected = {}; hass.calls.clear()
    for _ in range(6):
        advance(5); c._resync(None); await settle(hass)
    check("R1A-6: a thermostat that ignores the write still gets its retries, then is left alone", len(sends(hass)) == 3, (sends(hass), c._repeats))

    # R1A-4: a thermostat with neither Off nor Heat.
    cool_opts = {"off_fallback_temperature": 45, "window_entities": ["binary_sensor.w"], "window_delay": 0, "follower_entities": ["climate.f2"]}
    at(2026, 9, 24, 12, 0)
    f2 = State("cool", {"hvac_modes": ["off", "cool"], "temperature": 80, "min_temp": 40, "max_temp": 95})
    hass = Hass(["cool"]); hass.states_map[SRC] = State("cool", {**hass.states_map[SRC].attributes, "temperature": 74})
    hass.states_map.update({"climate.f2": f2, "binary_sensor.w": State("off", {})})
    entry = types.SimpleNamespace(entry_id="r3d", title="Cool", options={"deadband": 3, **cool_opts},
                                  data={"climate_entity": SRC, "initial_schedule": [[{"start": 0, "heat": 68, "cool": 74, "label": "Home"}] for _ in range(7)]})
    c = controller_mod.ComfortController(hass, entry); hass.controller = c
    async def stored(): return {"virtual_off": True}
    c._store.async_load = stored
    await c.async_load(); c.async_start()
    await asyncio.gather(*hass.tasks, return_exceptions=True)
    check("R1A-4: a stored virtual Off on a cooling-only thermostat clears itself", not c.virtual_off and c.proxy_mode() == "cool", (c.virtual_off, c.proxy_mode()))
    check("R1A-4: Off isn't offered without Off or Heat", not c.off_available)
    try:
        await c.async_set_mode("off"); raised = False
    except HomeAssistantError:
        raised = True
    await settle(hass)
    check("R1A-4: Off is refused and nothing is left virtually Off", raised and not c.virtual_off and c.proxy_mode() == "cool", (raised, c.virtual_off))
    hass.calls.clear()
    hass.states_map["binary_sensor.w"] = State("on", {}); c._update_windows(); await settle(hass)
    check("R1A-4: a window pause doesn't send the Off fallback to a thermostat without Heat", sends(hass) == [] and hass.states_map[SRC].attributes["temperature"] != 45, hass.calls)
    check("R1A-4: ...the follower is still turned off", hass.states_map["climate.f2"].state == "off", hass.states_map["climate.f2"].state)

    # R1A-5: a follower that missed a mode or Off gets the main thermostat's current one when it is back.
    full = lambda state="heat": State(state, {"hvac_modes": ["off", "heat", "cool"], "temperature": 68, "min_temp": 40, "max_temp": 90})
    gone = lambda: State("unavailable", {})
    def back(h, c, state):
        h.states_map["climate.f2"] = state; c._window_device_changed(None)
    def f2_of(h): return h.states_map["climate.f2"].state
    fo = {"follower_entities": ["climate.f2"]}
    async def owed(entry_id, options=None, states=None):
        at(2026, 9, 24, 12, 0)
        h, c, _ = await feature_make({**fo, **(options or {})}, states={"climate.f2": full(), **(states or {})}, entry_id=entry_id)
        h.states_map["climate.f2"] = gone()
        return h, c
    h, c = await owed("r3e")
    await c.async_set_mode("off"); await settle(h)
    back(h, c, full()); await settle(h)
    check("R1A-5: a follower that was unavailable for Off is turned off when it is back", f2_of(h) == "off", f2_of(h))
    back(h, c, full("cool")); await settle(h)
    check("R1A-5: ...once: a mode picked by hand after that stays", f2_of(h) == "cool", f2_of(h))
    h, c = await owed("r3f")
    await c.async_set_mode("cool"); await settle(h); await c.async_set_mode("off"); await settle(h)
    back(h, c, full("cool")); await settle(h)
    check("R1A-5: the follower gets the main thermostat's current mode, not the one it missed first", f2_of(h) == "off", f2_of(h))
    h, c = await owed("r3g")
    back(h, c, full("cool")); await settle(h)
    check("R1A-5: a follower that missed nothing is left alone", f2_of(h) == "cool", f2_of(h))
    h, c = await owed("r3h", {"window_entities": ["binary_sensor.w"], "window_delay": 0}, {"binary_sensor.w": State("off", {})})
    await c.async_set_mode("cool"); await settle(h)
    h.states_map["binary_sensor.w"] = State("on", {}); c._update_windows(); await settle(h)
    back(h, c, full()); await settle(h)
    check("R1A-5: nothing is delivered during a window pause", f2_of(h) == "off", f2_of(h))
    h.states_map["binary_sensor.w"] = State("off", {}); c._update_windows(); await settle(h)
    check("R1A-5: ...after it the follower is in the main thermostat's mode", f2_of(h) == "cool", f2_of(h))
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make({**fo, "window_entities": ["binary_sensor.w"], "window_delay": 0},
                                 states={"climate.f2": full("off"), "binary_sensor.w": State("off", {})}, entry_id="r3l")
    h.states_map["binary_sensor.w"] = State("on", {}); c._update_windows(); await settle(h)
    h.states_map["climate.f2"] = gone(); await c._async_apply_window_off(); await settle(h)
    h.states_map["binary_sensor.w"] = State("off", {}); c._update_windows(); await settle(h)
    back(h, c, full("off")); await settle(h)
    check("R1A-5: a follower that was off before a window pause stays off", f2_of(h) == "off", f2_of(h))
    h, c = await owed("r3i")
    await c.async_set_mode("cool"); await settle(h)
    h.set_source("unavailable"); await settle(h)
    back(h, c, full()); await settle(h)
    check("R1A-5: nothing is delivered while the main thermostat is unavailable", f2_of(h) == "heat", f2_of(h))
    h.set_source("cool"); await settle(h)
    check("R1A-5: ...it is when the main thermostat is back", f2_of(h) == "cool", f2_of(h))
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make(fo, modes=("off", "heat", "cool", "heat_cool"), states={"climate.f2": full("off")}, entry_id="r3j")
    h.states_map["climate.f2"] = gone()
    await c.async_set_mode("heat_cool"); await settle(h)
    back(h, c, full("off")); await settle(h)
    check("R1A-5: a follower without Heat/Cool gets Heat for it", f2_of(h) == "heat", f2_of(h))
    h, c = await owed("r3k")
    await c.async_set_mode("off"); await settle(h)
    saved = c._data_to_save()
    c.async_stop()
    c = controller_mod.ComfortController(h, c.entry); h.controller = c
    async def stored_owed(): return saved
    c._store.async_load = stored_owed
    await c.async_load(); c.async_start(); await settle(h)
    back(h, c, full()); await settle(h)
    check("R1A-5: what a follower is owed survives a restart", f2_of(h) == "off", f2_of(h))

    CLOCK["now"] = saved_now


# --- Packet 07: Home Assistant's unit system changes: saved temperatures and options are converted, once.
async def run_unit_change():
    import json
    saved_now = CLOCK["now"]
    F, C = "\u00b0F", "\u00b0C"
    at(2027, 1, 5, 12, 0)

    def thermostat(unit, target, current, state="heat"):
        low, high = (5, 35) if unit == C else (40, 95)
        return State(state, {"hvac_modes": ["off", "heat", "cool"], "current_temperature": current, "temperature": target,
                             "min_temp": low, "max_temp": high, "hvac_action": "idle", "supported_features": 1})

    def house(unit, target, current):
        h = Hass(["off", "heat", "cool"]); h.apply_updates = True
        h.config.units.temperature_unit = unit
        h.states_map[SRC] = thermostat(unit, target, current)
        return h

    def as_stored(c): return json.loads(json.dumps(c._data_to_save()))

    async def boot(h, entry):
        if convert := getattr(controller_mod, "async_convert_units", None):
            await convert(h, entry)
        c = controller_mod.ComfortController(h, entry); h.controller = c
        await c.async_load(); c.async_start(); await settle(h)
        return c

    def make_entry(entry_id, options, **data):
        return types.SimpleNamespace(entry_id=entry_id, title="U", options=dict(options), data={"climate_entity": SRC, **data})

    def key(entry_id, suffix=""): return f"comfort_schedule.{entry_id}{suffix}"

    def block(heat, cool): return {"start": 0, "heat": heat, "cool": cool, "label": "Home", "mode": None, "fan": None}

    def stored_data(heat, cool, hold, vac, before, restore, **more):
        return {"schedule": [[block(heat, cool)] for _ in range(7)], "schedule_enabled": True,
                "hold": {"heat": hold[0], "cool": hold[1], "until": None, "started": CLOCK["now"].isoformat()},
                "vacation": {"start": (CLOCK["now"] + timedelta(days=5)).isoformat(), "end": (CLOCK["now"] + timedelta(days=9)).isoformat(),
                             "heat": vac[0], "cool": vac[1], "before": list(before)},
                "window_restore": {"mode": "heat", "heat": restore[0], "cool": restore[1], "fan": None},
                "window_phase": "open", "window_last": {"binary_sensor.w": True},
                "applied_through": CLOCK["now"].isoformat(), "filter_since": "2027-01-01", **more}

    def temps(c):
        p = c.week[0][0]
        v = c.vacation or {}
        r = c._window_restore or {}
        return ((p.heat, p.cool), c.hold and (c.hold.heat, c.hold.cool), (v.get("heat"), v.get("cool")),
                tuple(v.get("before") or ()), (r.get("heat"), r.get("cool")))

    f_options = {"deadband": 3, "off_fallback_temperature": 50, "away_heat": 62, "away_cool": 80, "cold_snap_below": 14,
                 "degree_day_base": 65, "min_progress": 1.0, "wrong_way": 0.8, "changeover_margin": 1.0, "similar_weather": 10,
                 "cold_snap_setback": 3, "follower_entities": ["climate.up"], "follower_offsets": {"climate.up": -2},
                 "window_entities": ["binary_sensor.w"], "heat_minutes": 45}
    c_want = {"deadband": 1.5, "off_fallback_temperature": 10, "away_heat": 16.5, "away_cool": 26.5, "cold_snap_below": -10,
              "degree_day_base": 18.5, "min_progress": 0.6, "wrong_way": 0.4, "changeover_margin": 0.5, "similar_weather": 5.5,
              "cold_snap_setback": 1.5, "follower_offsets": {"climate.up": -1.0}, "heat_minutes": 45}
    f_data = lambda: stored_data(68, 74, (70, 76), (59, 86), (68, 74), (69, 75))
    c_temps = ((20, 23.5), (21, 24.5), (15, 30), (20, 23.5), (20.5, 24))

    # A restart into the other unit, with what v1.6.0 saved (no unit; the learning store is the witness).
    STORED.clear()
    STORED[key("u1")] = f_data()
    STORED[key("u1", ".learning")] = {"unit": F, "samples": [], "suggestions": {"log": [{"t": CLOCK["now"].isoformat(), "heat": 70}], "dismissed": ["x"]}}
    h = house(C, 21, 20); h.states_map["binary_sensor.w"] = State("on", {})
    entry = make_entry("u1", f_options)
    c = await boot(h, entry)
    check("P07: °F->°C restart: week, hold, vacation and window restore are converted", temps(c) == c_temps, temps(c))
    check("P07: °F->°C restart: the options are converted", {k: entry.options.get(k) for k in c_want} == c_want, entry.options)
    check("P07: ...and the unit is recorded in the entry and the store", entry.data.get("unit") == C and c._data_to_save().get("unit") == C, (entry.data, c._data_to_save().get("unit")))
    check("P07: the suggestion log (old unit) is dropped, dismissals kept", c.suggestions.log == [] and c.suggestions.dismissed == ["x"], c.suggestions.dump())
    # Crash between converting the options and saving the store: neither is converted twice.
    before = dict(entry.options); c.async_stop()
    h = house(C, 21, 20); h.states_map["binary_sensor.w"] = State("on", {})
    c = await boot(h, entry)  # STORED still holds the old-unit data
    check("P07: crash before the store was saved: the store is converted, the options not again", temps(c) == c_temps and entry.options == before, (temps(c), entry.options))
    # A converted store is left alone on the next start, and going back lands within a degree.
    STORED[key("u1")] = as_stored(c); c.async_stop()
    c = await boot(h, entry)
    check("P07: a converted store is not converted again", temps(c) == c_temps and entry.options == before, temps(c))
    STORED[key("u1")] = as_stored(c); c.async_stop()
    h = house(F, 70, 68); h.states_map["binary_sensor.w"] = State("on", {})
    c = await boot(h, entry)
    f_temps = ((68, 74), (70, 76), (59, 86), (68, 74), (69, 75))
    check("P07: °F->°C->°F lands within a degree", all(abs(a - b) <= 1 for x, y in zip(temps(c), f_temps) for a, b in zip(x, y)), temps(c))
    check("P07: ...options too", entry.options["deadband"] == 3 and abs(entry.options["away_heat"] - 62) <= 1 and entry.options["follower_offsets"] == {"climate.up": -2.0}, entry.options)
    c.async_stop()

    # °C -> °F restart, the runtime store as the only witness.
    STORED.clear()
    STORED[key("u2")] = stored_data(20, 23.5, (21, 24.5), (15, 30), (20, 23.5), (20.5, 24))
    STORED[key("u2", ".runtime")] = {"unit": C, "days": {}}
    h = house(F, 70, 68); h.states_map["binary_sensor.w"] = State("on", {})
    entry = make_entry("u2", {"deadband": 1.5, "away_heat": 16.5, "window_entities": ["binary_sensor.w"], "similar_weather": 5.5})
    c = await boot(h, entry)
    check("P07: °C->°F restart: converted to whole degrees", temps(c) == f_temps, temps(c))
    check("P07: °C->°F restart: options", (entry.options["deadband"], entry.options["away_heat"], entry.options["similar_weather"]) == (3, 62, 10), entry.options)
    c.async_stop()

    # No unit change: v1.6.0 data is loaded as it was, only the unit is noted.
    STORED.clear()
    STORED[key("u3")] = f_data()
    STORED[key("u3", ".learning")] = {"unit": F, "samples": []}
    STORED[key("u3", ".runtime")] = {"unit": F, "days": {}}
    h = house(F, 70, 68); h.states_map["binary_sensor.w"] = State("on", {})
    entry = make_entry("u3", f_options)
    DELAYED.clear()
    c = await boot(h, entry)
    check("P07: same unit: schedule, hold, vacation and options are unchanged", temps(c) == f_temps and entry.options == f_options, (temps(c), entry.options))
    check("P07: ...and the unit is saved", c._data_to_save().get("unit") == F and entry.data.get("unit") == F and (key("u3"), 1) in DELAYED, DELAYED)
    c.async_stop()
    # One witness already in the current unit (re-saved since a change under v1.6.0): nothing is converted.
    STORED[key("u3", ".learning")] = {"unit": C, "samples": []}
    h = house(F, 70, 68); h.states_map["binary_sensor.w"] = State("on", {})
    entry = make_entry("u3", f_options)
    c = await boot(h, entry)
    check("P07: a witness in the current unit wins over a stale one", temps(c) == f_temps and entry.options == f_options, temps(c))
    c.async_stop()

    # A live change: the event, the reload, and a thermostat that still shows the old unit.
    async def live(entry_id, old, new, target, current, week, hold, options, report=True):
        STORED.clear()
        STORED[key(entry_id)] = stored_data(*week, hold, week, week, week, window_phase=None, window_restore=None)
        STORED[key(entry_id)]["vacation"] = None
        h = house(old, target, current)
        entry = make_entry(entry_id, options, unit=old)
        STORED[key(entry_id)]["unit"] = old
        c = await boot(h, entry)
        advance(1)
        h.config.units.temperature_unit = new
        for ev, cb in list(h.listeners):
            if ev == "core_config_updated": cb(Event({}))
        SAVES.clear(); h.calls.clear()
        await c.async_save_now()  # the unload
        STORED.update(dict(SAVES))
        check(f"P07: live {old}->{new}: the unload saves in the old unit", STORED[key(entry_id)].get("unit") == old, STORED[key(entry_id)])
        c2 = await boot(h, entry)
        return h, c2

    for name, old, new, target, current, week, hold, options, want_week, want_hold, new_target, new_current in (
        ("u4", F, C, 70, 68, (68, 74), (70, 76), {"deadband": 3}, (20, 23.5), (21, 24.5), 21, 20),
        ("u5", C, F, 21, 20, (20, 23.5), (21, 24.5), {"deadband": 1.5}, (68, 74), (70, 76), 70, 68),
    ):
        h, c = await live(name, old, new, target, current, week, hold, options)
        p = c.week[0][0]
        check(f"P07: live {old}->{new}: not clamped to the old limits", (p.heat, p.cool) == want_week and (c.hold.heat, c.hold.cool) == want_hold,
              (p, c.hold))
        check(f"P07: live {old}->{new}: nothing written while it shows the old unit", h.calls == [], h.calls)
        c._resync(None); await settle(h)
        check(f"P07: ...nor at a resync", h.calls == [], h.calls)
        advance(1)
        # Its first report in the new unit: the old target, converted (not a change at the wall).
        low, high = (5, 35) if new == C else (40, 95)
        h.set_source(temperature=new_target - 2, current_temperature=new_current, min_temp=low, max_temp=high); await settle(h)
        check(f"P07: live {old}->{new}: the first report is no manual hold, and the converted target is written",
              (c.hold.heat, c.hold.cool) == want_hold and temp_of(h) == want_hold[0], (c.hold, h.calls))
        advance(10); h.set_source(temperature=want_hold[0] - 1); await settle(h)
        check(f"P07: ...and a later change at the wall is a hold again", c.hold.heat == want_hold[0] - 1, c.hold)
        c.async_stop()

    # A thermostat that never reports again: the wait ends by itself, still without clamping to its old limits.
    h, c = await live("u6", F, C, 70, 68, (68, 74), (70, 76), {"deadband": 3})
    async def silent(domain, service, data, blocking=False, return_response=False):  # takes it, reports nothing
        h.calls.append((service, {k: v for k, v in data.items() if k != "entity_id"}))
    h.services.async_call = silent
    advance(6); c._resync(None); await settle(h)
    check("P07: no new report: written after the wait", h.calls == [("set_temperature", {"temperature": 21.0})] and c.limits() == (5.0, 35.0) and c.hold.heat == 21, (h.calls, c.limits(), c.hold))
    c.async_stop()
    # A report that changes nothing (state_reported) ends the wait too.
    h, c = await live("u7", F, C, 70, 68, (68, 74), (70, 76), {"deadband": 3})
    advance(1); h.states_map[SRC].last_reported = CLOCK["now"]; c._resync(None); await settle(h)
    check("P07: any new report ends the wait", temp_of(h) == 21, h.calls)
    c.async_stop()

    # Packet 09 (R2B-2): no unit recorded, but the numbers can only be the current unit: re-entered since the change.
    for name, current, witness, week, options in (
        ("u8", C, F, (20, 23.5), {"deadband": 1.5, "away_heat": 16.5}),
        ("u9", F, C, (68, 74), {"deadband": 3, "away_heat": 62}),
        ("u10", C, F, (32, 35), {"deadband": 1.5, "away_heat": 16.5}),  # clamped by the change under v1.6.0: can't be recovered
    ):
        STORED.clear()
        STORED[key(name)] = stored_data(*week, week, week, week, week)
        STORED[key(name, ".learning")] = {"unit": witness, "samples": []}
        h = house(current, week[0], week[0]); h.states_map["binary_sensor.w"] = State("on", {})
        entry = make_entry(name, {**options, "window_entities": ["binary_sensor.w"]})
        c = await boot(h, entry)
        p = c.week[0][0]
        check(f"P09: {week[0]}/{week[1]} in a {current} house with a {witness} witness is not converted",
              (p.heat, p.cool, c.hold.heat) == (*week, week[0]), (p, c.hold))
        check(f"P09: ...nor are its options ({name})", {k: entry.options[k] for k in options} == options, entry.options)
        c.async_stop()
    STORED.clear()
    STORED[key("u11")] = stored_data(32, 35, (32, 35), (32, 35), (32, 35), (32, 35), unit=F)
    h = house(C, 21, 20); h.states_map["binary_sensor.w"] = State("on", {})
    c = await boot(h, make_entry("u11", {"window_entities": ["binary_sensor.w"]}))
    check("P09: data that carries its own unit is converted whatever its numbers", c.week[0][0].heat == 5, c.week[0][0])
    c.async_stop()

    # Packet 09 (R2B-3): the room temperature is in the old unit until the thermostat reports after the change.
    h, c = await live("u12", F, C, 70, 68, (68, 74), (70, 76), {"deadband": 3})
    check("P09: after a live change the temperatures are stale", getattr(c, "temperatures_stale", None) is True)
    advance(1); h.set_source(current_temperature=20, temperature=21, min_temp=5, max_temp=35); await settle(h)
    check("P09: ...until the thermostat reports", getattr(c, "temperatures_stale", None) is False)
    c.async_stop()

    STORED.clear()
    CLOCK["now"] = saved_now


# --- Packet 09: followers in virtual Off, after a missed mode, and when one of them times out.
async def run_packet09():
    saved_now = CLOCK["now"]
    def follower(state, modes=("off", "heat", "cool"), temp=60):
        return State(state, {"hvac_modes": list(modes), "temperature": temp, "min_temp": 40, "max_temp": 95})
    def follow(h, c, state, eid="climate.f2"):
        old = h.states_map[eid]; h.states_map[eid] = state
        c._window_device_changed(Event({"entity_id": eid, "old_state": old, "new_state": state}))
    def f_of(h, eid="climate.f2"): return str(h.states_map[eid].state)
    fo = {"follower_entities": ["climate.f2"]}

    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make({**fo, "off_fallback_temperature": 45}, modes=("heat", "cool"),
                                 states={"climate.f2": follower("heat")}, entry_id="p09a")
    await c.async_set_mode("off"); await settle(h)
    advance(10); h.set_source("cool"); await settle(h)
    check("P09: a wall change that virtual Off puts back isn't copied to the followers",
          f_of(h) == "off" and h.states_map[SRC].state == "heat", (f_of(h), h.states_map[SRC].state))
    c.async_stop()

    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make({**fo, "window_entities": ["binary_sensor.w"], "window_delay": 0},
                                 states={"climate.f2": follower("heat"), "binary_sensor.w": State("off", {})}, entry_id="p09b")
    def window(value):
        h.states_map["binary_sensor.w"] = State(value, {}); c._update_windows()
    follow(h, c, follower("unavailable")); await settle(h)
    await c.async_set_mode("cool"); await settle(h)  # the follower misses it
    h.set_source("unavailable"); await settle(h)
    follow(h, c, follower("off")); await settle(h)  # back, off, before the main thermostat
    window("on"); await settle(h)
    h.set_source("cool"); await settle(h)
    window("off"); await settle(h)
    check("P09: a follower still owed a mode isn't taken as turned off by hand before a pause", f_of(h) == "cool", f_of(h))
    c.async_stop()

    # One follower timing out must not stop the next one.
    def times_out(h, service_down):
        real = h._call
        async def call(domain, service, data, blocking=False, return_response=False):
            if data.get("entity_id") == "climate.f1" and service == service_down:
                raise TimeoutError("cloud")
            return await real(domain, service, data, blocking, return_response)
        h.services.async_call = call
    two = {"follower_entities": ["climate.f1", "climate.f2"], "off_fallback_temperature": 45}
    for name, service, modes, want in (
        ("native Off", "set_hvac_mode", ("off", "heat", "cool"), ("off", 60)),
        ("fallback mode", "set_hvac_mode", ("heat", "cool"), ("heat", 45)),
        ("fallback set point", "set_temperature", ("heat", "cool"), ("heat", 45)),
    ):
        at(2026, 9, 24, 12, 0)
        h, c, _ = await feature_make(two, states={
            "climate.f1": follower("cool", modes), "climate.f2": follower("cool", modes, 60)}, entry_id="p09d")
        h.states_map["climate.f1"] = follower("cool", modes)
        h.states_map["climate.f2"] = follower("cool", modes)
        times_out(h, service)
        try:
            await c._async_set_followers_off(45)
        except TimeoutError:
            pass
        got = (f_of(h), temp_of(h, "climate.f2"))
        check(f"P09: a follower timing out ({name}) doesn't stop the next one", got[0] == want[0] and (name == "native Off" or got[1] == want[1]), got)
        c.async_stop()
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make(two, states={"climate.f1": follower("heat"), "climate.f2": follower("heat")}, entry_id="p09e")
    h.states_map["climate.f1"] = follower("heat"); h.states_map["climate.f2"] = follower("heat")
    times_out(h, "set_temperature")
    try:
        await c._async_write_followers(70, 76)
    except TimeoutError:
        pass
    check("P09: a follower timing out on its set point doesn't stop the next one", temp_of(h, "climate.f2") == 70, temp_of(h, "climate.f2"))
    c.async_stop()

    CLOCK["now"] = saved_now


# --- Packet 06: early start modes, startup order, stored presence, huge numbers, saves after stop.
async def run_planning_pass1():
    saved_now = CLOCK["now"]
    def sched(mode=None, cool=80):
        wake = {"start": 390, "heat": 68, "cool": cool, "label": "Wake"}
        if mode: wake["mode"] = mode
        return [{"start": 0, "heat": 62, "cool": 80, "label": "Sleep"}, wake]
    async def early(entry_id, mode=None, modes=("off", "heat", "cool"), pick=None, temp=65, cool=80, kind="heat"):
        at(2026, 9, 24, 5, 0)
        h, c, _ = await feature_make({"early_start_max": 90}, schedule=sched(mode, cool), modes=modes, entry_id=entry_id)
        if pick:
            await c.async_set_mode(pick); await settle(h)
        c.learning.samples = [{"t": (CLOCK["now"] - timedelta(days=i)).isoformat(), "kind": kind, "rate": 4.0, "out": None} for i in range(5, 0, -1)]
        h.set_source(current_temperature=temp); await settle(h)
        at(2026, 9, 24, 6, 0); c._changeover_tick(None); await settle(h)
        return h, c
    h, c = await early("p6a", "cool")
    check("R1B-5: no early heating for a block that switches to Cool", c.status() == "schedule" and temp_of(h) == 62, (c.status(), temp_of(h)))
    h, c = await early("p6b", "heat", pick="cool", temp=65)
    check("R1B-5: no early heating while in Cool", c.status() == "schedule", c.status())
    h, c = await early("p6c", "heat", pick="heat_cool", temp=78, cool=74, kind="cool")
    check("R1B-5: no early cooling for a block that switches to Heat", c.status() == "schedule", c.status())
    h, c = await early("p6d", "heat_cool")
    check("R1B-5: a Heat/Cool block still starts early from Heat", c.status() == "early", c.status())
    h, c = await early("p6e")
    check("R1B-5: (setup) early start running", c.status() == "early", c.status())
    week = [sched("cool") for _ in range(7)]
    await c.async_set_schedule(week); await settle(h)
    check("R1B-5: editing the block's mode to Cool stops the early start", c.status() == "schedule" and c.early_info() is None, c.status())

    # R1B-3: a vacation that ended while down, paused, with a window open at start.
    at(2026, 9, 24, 12, 0)
    day = [{"start": 0, "heat": 68, "cool": 74, "label": "Home"}]
    async def restart(saved, options, states, entry_id):
        h = Hass(["off", "heat", "cool"])
        h.states_map.update(states)
        e = types.SimpleNamespace(entry_id=entry_id, title="Feat", options={"deadband": 3, **options},
                                  data={"climate_entity": SRC, "initial_schedule": [day for _ in range(7)]})
        c = controller_mod.ComfortController(h, e); h.controller = c
        async def stored(): return saved
        c._store.async_load = stored
        DELAYED.clear()
        await c.async_load(); c.async_start(); await settle(h)
        return h, c
    base = {"schedule": [day for _ in range(7)], "filter_since": "2026-09-01", "applied_through": CLOCK["now"].isoformat()}
    ended = {**base, "schedule_enabled": False,
             "vacation": {"start": (CLOCK["now"] - timedelta(days=3)).isoformat(), "end": (CLOCK["now"] - timedelta(hours=1)).isoformat(),
                          "heat": 55, "cool": 85, "before": [70, 76]}}
    h, c = await restart(ended, {"window_entities": ["binary_sensor.w"], "window_delay": 0}, {"binary_sensor.w": State("on", {})}, "p6f")
    check("R1B-3: window open at start: the pause restores the set points from before the vacation",
          c.window_suppressed and (c._window_restore or {}).get("heat") == 70, c._window_restore)
    h.states_map["binary_sensor.w"] = State("off", {}); c._update_windows(); await settle(h)
    check("R1B-3: ...and they are written when the window closes", h.states_map[SRC].state == "heat" and temp_of(h) == 70, (h.states_map[SRC].state, temp_of(h)))
    h, c = await restart(ended, {"window_entities": ["binary_sensor.w"], "window_delay": 0, "window_open_delay": 5},
                         {"binary_sensor.w": State("on", {})}, "p6g")
    check("R1B-3: with an open delay the set points are written at once", c._window_phase == "pending" and temp_of(h) == 70, (c._window_phase, temp_of(h)))

    # R1B-4: a stored away / left_at that isn't carried on is dropped from storage.
    pres = {"presence_entities": ["person.a"], "away_heat": 62, "away_cool": 80, "away_delay": 10}
    left = (CLOCK["now"] - timedelta(minutes=30)).isoformat()
    for name, stored in (("away", {"away": True}), ("countdown", {"left_at": left})):
        h, c = await restart({**base, **stored}, pres, {"person.a": State("home", {})}, "p6h" + name)
        check(f"R1B-4: someone home at start: the stored {name} is saved away",
              (f"comfort_schedule.p6h{name}", 1) in DELAYED and not c._was_away and c._saved_left_at is None, (DELAYED, c._was_away, c._saved_left_at))
        h, c = await restart({**base, **stored}, pres, {}, "p6i" + name)
        check(f"R1B-4: ...(presence not loaded: the {name} is kept)", c._data_to_save()["away"] == stored.get("away", False) and c._data_to_save()["left_at"] == stored.get("left_at"))
        DELAYED.clear()
        h.states_map["person.a"] = State("home", {}); c._presence_changed(None); await settle(h)
        check(f"R1B-4: ...presence then says home: the {name} is saved away",
              (f"comfort_schedule.p6i{name}", 1) in DELAYED and not c._was_away and c._saved_left_at is None, DELAYED)
        h, c = await restart({**base, **stored}, pres, {}, "p6j" + name)
        DELAYED.clear(); advance(11); c._presence_wait_over(None); await settle(h)
        check(f"R1B-4: the presence wait runs out: the {name} is saved away",
              (f"comfort_schedule.p6j{name}", 1) in DELAYED and not c._was_away and c._saved_left_at is None, DELAYED)

    # R1B-6: numbers too big to convert are a readable ValueError, not an OverflowError.
    h, c, _ = await feature_make(entry_id="p6k")
    h2, c2, _ = await feature_make({"cooling_enabled": False}, entry_id="p6l")
    for who, ctl, block in (
        ("start", c, {"start": float("inf"), "heat": 68, "cool": 74}),
        ("heat", c, {"start": 0, "heat": 10**400, "cool": 74}),
        ("heat-only start", c2, {"start": float("inf"), "heat": 68}),
        ("heat-only heat", c2, {"start": 0, "heat": 10**400}),
    ):
        try:
            await ctl.async_set_schedule([[block] for _ in range(7)]); got = "accepted"
        except ValueError:
            got = "ValueError"
        except OverflowError:
            got = "OverflowError"
        check(f"R1B-6: an oversized {who} is rejected as invalid", got == "ValueError", got)

    # R1C-2: a stopped controller schedules no saves; the awaited final save still works.
    at(2026, 9, 24, 12, 0)
    h, c, _ = await feature_make(entry_id="p6m")
    c.async_stop(); c.async_stop()
    DELAYED.clear(); SAVES.clear()
    c._save(); c._save_runtime(); c._save_learning()
    check("R1C-2: no delayed save once stopped", not DELAYED, DELAYED)
    await c.async_save_now()
    check("R1C-2: the final save after stopping writes all three stores", len(SAVES) == 3, [k for k, _ in SAVES])

    CLOCK["now"] = saved_now
