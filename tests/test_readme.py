"""The example in README.md works as it is written, and is gentle."""

import re
from pathlib import Path

import yaml
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service

from .conftest import RIDING, Game, until

README = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")


async def test_the_light_follows_the_power_zone(hass: HomeAssistant, game: Game, entry) -> None:
    calls = async_mock_service(hass, "light", "turn_on")
    example = yaml.safe_load(re.search(r"```yaml\n(.*?)```", README, re.S)[1])
    assert await async_setup_component(hass, "automation", example)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await until(lambda: game.sockets)

    async def zone(number: int | None) -> None:
        await game.send("state", {**RIDING, "training": {**RIDING["training"], "power_zone": number}})
        wanted = "unknown" if number is None else str(number)
        await until(lambda: hass.states.get("sensor.lung_thruster_power_zone").state == wanted)

    await zone(1)
    await until(lambda: calls)
    assert (list(calls[0].data["hs_color"]), calls[0].data["transition"]) == ([200, 60], 2)
    for number in (4, 5, 6, None):  # All within its two quiet seconds.
        await zone(number)
    assert len(calls) == 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.services.async_call("automation", "turn_off", {"entity_id": "all"}, blocking=True)
    await hass.async_block_till_done()
