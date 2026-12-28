"""A ride as Home Assistant sees it."""

import asyncio
import copy

import pytest
from custom_components.lung_thruster import feed
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import NOT_RIDING, RIDING, Game, token, until


def shown(hass: HomeAssistant, kind: str, name: str) -> str | None:
    """The state of an entity by the name of the guide."""
    found = next((each for each in er.async_get(hass).entities.values() if each.domain == kind and each.unique_id.endswith(f"_{name}") and each.translation_key == name), None)
    state = hass.states.get(found.entity_id) if found else None
    return state.state if state else None


async def start(hass: HomeAssistant, entry, game: Game) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await until(lambda: game.sockets)


def riding(**change) -> dict:
    state = copy.deepcopy(RIDING)
    for part in ("training", "game"):
        state[part].update({key: value for key, value in change.items() if key in state[part]})
    return state


@pytest.fixture(autouse=True)
async def _stop(hass: HomeAssistant, entry):
    yield
    if entry.state is ConfigEntryState.LOADED:
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_shows_the_ride_that_is_on_and_follows_it(hass: HomeAssistant, game: Game, entry) -> None:
    game.state = riding()
    await start(hass, entry, game)
    await until(lambda: shown(hass, "sensor", "power_w") == "201")
    assert shown(hass, "sensor", "state") == "riding"
    assert shown(hass, "sensor", "heart_bpm") == "unknown"
    assert shown(hass, "binary_sensor", "shield_low") == "off"
    assert shown(hass, "sensor", "stars") == "1.5"
    await game.send("state", riding(power_w=250, shield_low=True, on_target="over"))
    await until(lambda: shown(hass, "sensor", "power_w") == "250")
    assert shown(hass, "sensor", "on_target") == "over"
    assert shown(hass, "binary_sensor", "shield_low") == "on"
    assert game.joins[0]["topic"] == "realtime:t1"


async def test_before_a_ride_it_is_not_riding(hass: HomeAssistant, game: Game, entry) -> None:
    await start(hass, entry, game)
    await until(lambda: shown(hass, "sensor", "state") == "not_riding")
    assert shown(hass, "sensor", "power_w") == "unknown"
    assert shown(hass, "binary_sensor", "shield_low") == "unknown"


async def test_units_come_from_the_names(hass: HomeAssistant, game: Game, entry) -> None:
    game.state = riding()
    await start(hass, entry, game)
    found = {each.translation_key: each for each in er.async_get(hass).entities.values()}
    units = {name: found[name].unit_of_measurement for name in ("power_w", "heart_bpm", "cadence_rpm", "stage_left_s", "shield_pct", "energy_kj", "power_zone", "stars", "next_target_pct_ftp", "nearest_enemy_deg", "power_zone_1_s", "effort_number")}
    assert units == {"power_w": "W", "heart_bpm": "bpm", "cadence_rpm": "rpm", "stage_left_s": "s", "shield_pct": "%", "energy_kj": "kJ", "power_zone": None, "stars": None, "next_target_pct_ftp": "%", "nearest_enemy_deg": "°", "power_zone_1_s": "s", "effort_number": None}


async def test_moments_fire_with_their_count_and_data(hass: HomeAssistant, game: Game, entry) -> None:
    await start(hass, entry, game)
    events = {each.translation_key: each.entity_id for each in er.async_get(hass).entities.values() if each.domain == "event"}
    await game.send("moment", {"api": 1, "moment": "hit_taken", "count": 3, "data": {"shield_pct": 40}})
    await until(lambda: hass.states.get(events["game_moment"]).attributes.get("event_type") == "hit_taken")
    attributes = hass.states.get(events["game_moment"]).attributes
    assert (attributes["count"], attributes["shield_pct"]) == (3, 40)
    assert hass.states.get(events["training_moment"]).state == "unknown"
    await game.send("moment", {"api": 1, "moment": "brand_new", "count": 1, "data": {}})
    await game.send("moment", {"api": 1, "moment": "ride_started", "count": 1, "data": {"workout": "Test ride"}})
    await until(lambda: hass.states.get(events["training_moment"]).attributes.get("workout") == "Test ride")
    assert hass.states.get(events["game_moment"]).attributes["event_type"] == "hit_taken"


async def test_a_lost_game_is_over_after_the_silence(hass: HomeAssistant, game: Game, entry, monkeypatch) -> None:
    monkeypatch.setattr(feed, "SILENCE", 0.4)
    game.state = riding()
    await start(hass, entry, game)
    await until(lambda: shown(hass, "sensor", "state") == "riding")
    for _ in range(4):
        await asyncio.sleep(0.2)
        await game.send("state", riding())
        assert shown(hass, "sensor", "state") == "riding"
    await until(lambda: shown(hass, "sensor", "state") == "not_riding", 1)
    assert shown(hass, "sensor", "power_w") == "unknown"


async def test_connects_again_after_the_socket_closed(hass: HomeAssistant, game: Game, entry) -> None:
    game.state = riding()
    await start(hass, entry, game)
    await game.sockets[-1].close()
    await until(lambda: len(game.sockets) == 2)
    await game.send("state", riding(power_w=300))
    await until(lambda: shown(hass, "sensor", "power_w") == "300")


async def test_waits_between_tries_when_the_api_is_in_trouble(hass: HomeAssistant, game: Game, entry) -> None:
    game.status = 500
    assert await hass.config_entries.async_setup(entry.entry_id)
    await asyncio.sleep(0.55)
    assert 3 <= game.asked.count("ride") <= 8
    game.status = 200
    game.state = riding()
    await until(lambda: shown(hass, "sensor", "state") == "riding")
    assert not hass.config_entries.flow.async_progress()


async def test_renews_the_key_and_keeps_the_new_one(hass: HomeAssistant, game: Game, entry) -> None:
    hass.config_entries.async_update_entry(entry, data={**entry.data, "token": token(expires_at=1)})
    await start(hass, entry, game)
    assert game.forms[0]["grant_type"] == "refresh_token"
    assert entry.data["token"]["refresh_token"] == "refresh-2"


async def test_trouble_with_the_renewal_does_not_end_the_link(hass: HomeAssistant, game: Game, entry) -> None:
    hass.config_entries.async_update_entry(entry, data={**entry.data, "token": token(expires_at=1)})
    game.token_status = 500
    assert await hass.config_entries.async_setup(entry.entry_id)
    await until(lambda: len(game.forms) >= 2)
    assert not hass.config_entries.flow.async_progress()
    game.token_status = 200
    await until(lambda: game.sockets)


@pytest.mark.parametrize("how", ["refused", "renewal"])
async def test_a_link_the_rider_ended_asks_to_link_again(hass: HomeAssistant, game: Game, entry, how: str) -> None:
    game.state = riding()
    game.good = set()
    if how == "renewal":
        game.refresh = "another"
        hass.config_entries.async_update_entry(entry, data={**entry.data, "token": token(expires_at=1)})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await until(lambda: hass.config_entries.flow.async_progress())
    assert hass.config_entries.flow.async_progress()[0]["context"]["source"] == "reauth"
    assert shown(hass, "sensor", "state") == NOT_RIDING["training"]["state"]
    asked = len(game.asked)
    await asyncio.sleep(0.3)
    assert len(game.asked) == asked


async def test_stops_when_it_is_taken_out(hass: HomeAssistant, game: Game, entry) -> None:
    await start(hass, entry, game)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await until(lambda: game.sockets[-1].closed)
    asked = len(game.asked)
    await asyncio.sleep(0.3)
    assert len(game.asked) == asked
