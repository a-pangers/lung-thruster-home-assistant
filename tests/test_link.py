"""Linking: to the game, Allow, and back."""

from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_entry_oauth2_flow as oauth2
from homeassistant.setup import async_setup_component

from .conftest import DOMAIN, Game, token

BACK = "https://my.home-assistant.io/redirect/oauth"


@pytest.fixture(autouse=True)
async def _way_back(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "http", {})
    hass.config.components.add("my")


async def there(hass: HomeAssistant, flow_id: str, url: str) -> dict[str, str]:
    """Checks the address the rider is sent to and gives what it asks."""
    address = urlparse(url)
    assert f"{address.scheme}://{address.netloc}{address.path}" == "https://a-pangers.github.io/lung-thruster/"
    asked = {key: value[0] for key, value in parse_qs(address.query).items()}
    assert asked["response_type"] == "code"
    assert asked["client_id"] == "Home Assistant"
    assert asked["redirect_uri"] == BACK
    assert asked["code_challenge_method"] == "S256"
    assert len(asked["code_challenge"]) == 43
    assert asked["state"] == oauth2._encode_jwt(hass, {"flow_id": flow_id, "redirect_uri": BACK})
    return asked


async def back(hass: HomeAssistant, flow_id: str, answer: dict[str, str]):
    """The rider comes back with an answer."""
    step = await hass.config_entries.flow.async_configure(flow_id, {"state": {"flow_id": flow_id, "redirect_uri": BACK}, **answer})
    return await hass.config_entries.flow.async_configure(step["flow_id"]) if step["type"] is FlowResultType.EXTERNAL_STEP_DONE else step


async def test_the_rider_allows_it(hass: HomeAssistant, game: Game) -> None:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert flow["type"] is FlowResultType.EXTERNAL_STEP
    await there(hass, flow["flow_id"], flow["url"])
    with patch("custom_components.lung_thruster.async_setup_entry", return_value=True):
        done = await back(hass, flow["flow_id"], {"code": "the-code"})
        await hass.async_block_till_done()
    assert done["type"] is FlowResultType.CREATE_ENTRY
    assert done["title"] == "Lung Thruster"
    assert done["data"]["token"]["access_token"] == "access-2"
    sent = game.forms[0]
    assert (sent["grant_type"], sent["code"], sent["redirect_uri"], sent["client_id"]) == ("authorization_code", "the-code", BACK, "Home Assistant")
    assert len(sent["code_verifier"]) >= 43
    assert "client_secret" not in sent


async def test_the_proof_belongs_to_the_question(hass: HomeAssistant, game: Game) -> None:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    asked = await there(hass, flow["flow_id"], flow["url"])
    with patch("custom_components.lung_thruster.async_setup_entry", return_value=True):
        await back(hass, flow["flow_id"], {"code": "c"})
        await hass.async_block_till_done()
    assert oauth2.LocalOAuth2ImplementationWithPkce.compute_code_challenge(game.forms[0]["code_verifier"]) == asked["code_challenge"]


async def test_the_rider_says_no(hass: HomeAssistant, game: Game) -> None:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    done = await back(hass, flow["flow_id"], {"error": "access_denied"})
    assert (done["type"], done["reason"]) == (FlowResultType.ABORT, "user_rejected_authorize")
    assert game.forms == []


async def test_only_one_rider(hass: HomeAssistant, entry) -> None:
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert (flow["type"], flow["reason"]) == (FlowResultType.ABORT, "single_instance_allowed")


async def test_linking_again_keeps_the_entry(hass: HomeAssistant, game: Game, entry) -> None:
    flow = await entry.start_reauth_flow(hass)
    assert (flow["type"], flow["step_id"]) == (FlowResultType.FORM, "reauth_confirm")
    flow = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert flow["type"] is FlowResultType.EXTERNAL_STEP
    await there(hass, flow["flow_id"], flow["url"])
    with patch("custom_components.lung_thruster.async_setup_entry", return_value=True):
        done = await back(hass, flow["flow_id"], {"code": "again"})
        await hass.async_block_till_done()
    assert (done["type"], done["reason"]) == (FlowResultType.ABORT, "reauth_successful")
    assert hass.config_entries.async_entries(DOMAIN) == [entry]
    assert entry.data["token"]["access_token"] == "access-2"
    assert token()["access_token"] == "access-1"


async def test_linking_again_is_known_by_the_word_and_not_by_the_object(hass: HomeAssistant, game: Game, entry) -> None:
    word = "".join(("re", "auth"))  # Equal to SOURCE_REAUTH, but another object.
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": word, "entry_id": entry.entry_id}, data=entry.data)
    flow = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert flow["type"] is FlowResultType.EXTERNAL_STEP
