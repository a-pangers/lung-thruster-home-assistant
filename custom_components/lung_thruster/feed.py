"""The live feed: the ride as it happens, and the silence around it."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

import aiohttp
from aiohttp import WSMessage, WSMsgType

NOT_RIDING: dict[str, Any] = {"api": 1, "training": {"state": "not_riding"}, "game": {}}
HEARTBEAT = 25
SILENCE = 15
WAITS = (2, 5, 15, 60)

_LOST = (aiohttp.ClientError, OSError, TimeoutError, KeyError, TypeError, ValueError)
_JOIN = {"event": "phx_join", "payload": {"config": {"broadcast": {"self": False}, "private": False}}, "ref": "1"}
_BEAT = {"topic": "phoenix", "event": "heartbeat", "payload": {}, "ref": "2"}
_LOGGER = logging.getLogger(__name__)


class Refused(Exception):
    """The rider ended the link; only a new link brings a feed back."""


class Feed:
    """Follows one rider's ride until the task is cancelled or Refused comes through."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        ask: Callable[[str], Awaitable[dict[str, Any]]],
        on_state: Callable[[dict[str, Any]], None],
        on_moment: Callable[[dict[str, Any]], None],
    ) -> None:
        """Keeps the session, the way to ask and the places to tell."""
        self.session = session
        self.ask = ask
        self.on_state = on_state
        self.on_moment = on_moment
        self._timer: asyncio.TimerHandle | None = None

    async def run(self) -> None:
        """Asks and listens again and again until cancelled or refused."""
        failures = 0
        try:
            while True:
                started = time.monotonic()
                window: asyncio.Timeout | None = None
                try:
                    self._tell(await self.ask("ride"))
                    address = await self.ask("feed")
                    async with asyncio.timeout(address["expires_in"]) as window:
                        await self._listen(address["url"], address["topic"])
                except _LOST as error:
                    _LOGGER.debug("%s", type(error).__name__)
                    if window is not None and window.expired():
                        failures = 0
                        continue
                    if time.monotonic() - started > WAITS[-1]:
                        failures = 0
                    await asyncio.sleep(WAITS[min(failures, len(WAITS) - 1)])
                    failures += 1
        finally:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def _tell(self, state: dict[str, Any]) -> None:
        """Passes a state on and keeps the silence timer fresh."""
        if not isinstance(state, dict):
            return
        self.on_state(state)
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        training = state.get("training")
        if not isinstance(training, dict):
            training = {}
        if training.get("state") != NOT_RIDING["training"]["state"]:
            self._timer = asyncio.get_running_loop().call_later(SILENCE, self._gone)

    def _gone(self) -> None:
        """Says the ride is over, once."""
        self._timer = None
        self._tell(NOT_RIDING)

    async def _listen(self, url: str, topic: str) -> None:
        """Joins the topic and passes on what the game says until the link is gone."""
        beat = time.monotonic() + HEARTBEAT
        async with self.session.ws_connect(url) as link:
            await link.send_json({**_JOIN, "topic": topic})
            while True:
                if beat <= time.monotonic():
                    await link.send_str(json.dumps(_BEAT))
                    beat = time.monotonic() + HEARTBEAT
                    continue
                try:
                    message = await link.receive(timeout=max(beat - time.monotonic(), 0))
                except TimeoutError:
                    await link.send_str(json.dumps(_BEAT))
                    beat += HEARTBEAT
                    continue
                await self._say(message)

    async def _say(self, message: WSMessage) -> None:
        """Tells one message the game sent, or raises when the link is gone."""
        if message.type is not WSMsgType.TEXT:
            raise aiohttp.ClientConnectionError
        said = message.json()
        if not isinstance(said, dict):
            raise aiohttp.ClientConnectionError
        kind = said.get("event")
        if kind in ("phx_error", "phx_close"):
            raise aiohttp.ClientConnectionError
        if kind == "phx_reply":
            reply = said.get("payload")
            if not isinstance(reply, dict) or reply.get("status") != "ok":
                raise aiohttp.ClientConnectionError
            return
        if kind != "broadcast":
            return
        payload = said.get("payload")
        if not isinstance(payload, dict):
            return
        name = payload.get("event")
        said_payload = payload.get("payload")
        if name == "state":
            self._tell(said_payload)
        elif name == "moment" and isinstance(said_payload, dict):
            self.on_moment(said_payload)
