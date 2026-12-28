"""The OAuth2 sign-in this integration uses for the game."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.config_entry_oauth2_flow import LocalOAuth2ImplementationWithPkce

from .const import API, DOMAIN, GAME, SYSTEM


def implementation(hass: HomeAssistant) -> LocalOAuth2ImplementationWithPkce:
    """Gives the sign-in that asks the game to allow this Home Assistant."""
    return LocalOAuth2ImplementationWithPkce(hass, DOMAIN, SYSTEM, GAME, f"{API}/token")
