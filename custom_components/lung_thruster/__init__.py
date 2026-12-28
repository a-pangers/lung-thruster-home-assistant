"""Lung Thruster: one rider's link, ride and live feed."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import OAuth2TokenRequestReauthError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import OAuth2Session

from .const import API
from .feed import NOT_RIDING, Feed, Refused
from .oauth import implementation

DOMAIN = "lung_thruster"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.EVENT, Platform.SENSOR]

StateListener = Callable[[], None]
MomentListener = Callable[[dict[str, Any]], None]
Remover = Callable[[], None]
Ask = Callable[[str], Awaitable[dict[str, Any]]]


class Ride:
    """One rider's ride, as its platforms see it."""

    def __init__(self) -> None:
        """Holds no ride yet and no listeners yet."""
        self.state: dict[str, Any] = NOT_RIDING
        self._states: list[StateListener] = []
        self._moments: list[MomentListener] = []

    def tell_state(self, state: dict[str, Any]) -> None:
        """Keeps a state and calls every state listener."""
        self.state = state
        for listener in list(self._states):
            listener()

    def tell_moment(self, moment: dict[str, Any]) -> None:
        """Calls every moment listener with the moment."""
        for listener in list(self._moments):
            listener(moment)

    def on_state(self, listener: StateListener) -> Remover:
        """Adds a state listener and gives back a function that takes it away."""
        self._states.append(listener)
        return lambda: _drop(self._states, listener)

    def on_moment(self, listener: MomentListener) -> Remover:
        """Adds a moment listener and gives back a function that takes it away."""
        self._moments.append(listener)
        return lambda: _drop(self._moments, listener)


RideEntry = ConfigEntry[Ride]


def _drop(how: list[Any], listener: Any) -> None:
    """Takes one listener away."""
    if listener in how:
        how.remove(listener)


async def async_setup_entry(hass: HomeAssistant, entry: RideEntry) -> bool:
    """Sets up one rider's link, its platforms and its feed."""
    session = OAuth2Session(hass, entry, implementation(hass))

    async def ask(path: str) -> dict[str, Any]:
        """Asks the live API with the rider's key."""
        try:
            await session.async_ensure_token_valid()
        except OAuth2TokenRequestReauthError as error:
            raise Refused from error
        async with asyncio.timeout(15):
            async with async_get_clientsession(hass).get(
                f"{API}/{path}",
                headers={"Authorization": f"Bearer {session.token['access_token']}"},
            ) as reply:
                if reply.status == 401:
                    raise Refused
                reply.raise_for_status()
                return await reply.json()

    ride = Ride()
    entry.runtime_data = ride
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(hass, _follow(hass, entry, ask, ride), f"{DOMAIN} feed")
    return True


async def _follow(hass: HomeAssistant, entry: RideEntry, ask: Ask, ride: Ride) -> None:
    """Runs the feed of one rider and asks to link again when it is refused."""
    try:
        await Feed(async_get_clientsession(hass), ask, ride.tell_state, ride.tell_moment).run()
    except Refused:
        ride.tell_state(NOT_RIDING)
        entry.async_start_reauth(hass)


async def async_unload_entry(hass: HomeAssistant, entry: RideEntry) -> bool:
    """Unloads the platforms of one rider's link."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
