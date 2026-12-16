"""The schedule model: next_change and active_period agree across daylight saving changes."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.comfort_schedule.schedule import Period, active_period, next_change


def utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=dt_util.UTC)


def assert_agrees(week: list[list[Period]], first: datetime, hours: int) -> None:
    """Every next_change answer is the exact minute active_period switches to that block."""
    now = first
    while now < first + timedelta(hours=hours):
        found = next_change(week, now)
        assert found is not None
        when, period = found
        assert when > now
        assert active_period(week, when)[2] == period
        # Nothing changes between now and the answer, and the minute before it is different.
        current = active_period(week, now)[2]
        probe = now
        while probe < when:
            assert active_period(week, probe)[2].same_settings(current)
            probe += timedelta(minutes=1)
        assert not active_period(week, when - timedelta(minutes=1))[2].same_settings(period)
        now += timedelta(minutes=5)


@pytest.fixture
async def eastern(hass: HomeAssistant):
    await hass.config.async_set_time_zone("America/New_York")
    return dt_util.get_default_time_zone()


async def test_next_change_in_a_skipped_hour_matches_active_period(hass: HomeAssistant, eastern) -> None:
    # Sunday 8 March 2026: 2:00 EST becomes 3:00 EDT, so a block at 2:30 starts at 3:00.
    week = [[Period(0, 62, 80, "Night"), Period(150, 68, 76, "Early")]] * 7
    when, period = next_change(week, datetime(2026, 3, 8, 1, 0, tzinfo=eastern))
    assert period.label == "Early"
    assert dt_util.as_utc(when) == utc(2026, 3, 8, 7, 0)  # 3:00 EDT
    assert active_period(week, when)[2].label == "Early"
    assert active_period(week, when - timedelta(minutes=1))[2].label == "Night"
    assert_agrees(week, utc(2026, 3, 8, 5, 0), 6)


async def test_next_change_sees_the_clocks_going_back(hass: HomeAssistant, eastern) -> None:
    # Sunday 1 November 2026: 2:00 EDT becomes 1:00 EST, so 1:00 to 2:00 happens twice.
    day = [Period(0, 62, 80, "Night"), Period(30, 66, 78, "A"), Period(90, 68, 76, "B")]
    week = [day] * 7
    when, period = next_change(week, utc(2026, 11, 1, 5, 31))  # 1:31 EDT, block B
    assert (period.label, dt_util.as_utc(when)) == ("A", utc(2026, 11, 1, 6, 0))  # back at 1:00 EST
    when, period = next_change(week, utc(2026, 11, 1, 6, 1))
    assert (period.label, dt_util.as_utc(when)) == ("B", utc(2026, 11, 1, 6, 30))  # 1:30 EST
    assert_agrees(week, utc(2026, 11, 1, 3, 0), 6)


async def test_next_change_returns_to_the_previous_block_when_the_clocks_go_back(
    hass: HomeAssistant, eastern
) -> None:
    # Block B starts at 1:30 only, so after 1:30 EDT the clocks go back to 1:00 EST (Night).
    week = [[Period(0, 62, 80, "Night"), Period(90, 68, 76, "B")]] * 7
    when, period = next_change(week, utc(2026, 11, 1, 5, 31))
    assert (period.label, dt_util.as_utc(when)) == ("Night", utc(2026, 11, 1, 6, 0))
    when, period = next_change(week, utc(2026, 11, 1, 6, 1))
    assert (period.label, dt_util.as_utc(when)) == ("B", utc(2026, 11, 1, 6, 30))
    assert_agrees(week, utc(2026, 11, 1, 3, 0), 6)
