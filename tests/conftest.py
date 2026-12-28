"""A pretend game: the live ride API of docs/live-api.md on a real local socket."""

from __future__ import annotations

import asyncio
import copy
from typing import Any

import custom_components  # noqa: F401  Ours, before the test package brings a folder with the same name.
import pytest
from aiohttp import WSMsgType, web
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = "lung_thruster"
RIDING = {
    "api": 1,
    "ride_id": "r1",
    "seq": 1,
    "sent_at": "2026-12-29T00:00:00Z",
    "training": {"state": "riding", "power_w": 201, "target_power_w": 210, "on_target": "on", "heart_bpm": None, "stage": "effort", "workout": "Test ride"},
    "game": {"shield_pct": 80, "shield_low": False, "boss": "none", "refuelling": "off", "stars": 1.5},
}
NOT_RIDING = {"api": 1, "training": {"state": "not_riding"}, "game": {}}


class Game:
    """What the pretend game answers, and what it was asked."""

    def __init__(self) -> None:
        self.state: dict[str, Any] = copy.deepcopy(NOT_RIDING)
        self.good = {"access-1"}
        self.refresh = "refresh-1"
        self.status = 200
        self.token_status = 200
        self.hang = False
        self.join_reply = "ok"
        self.expires_in: float = 3600
        self.asked: list[str] = []
        self.forms: list[dict[str, str]] = []
        self.joins: list[dict[str, Any]] = []
        self.beats = 0
        self.sockets: list[web.WebSocketResponse] = []
        self.address = ""

    def _may(self, request: web.Request) -> bool:
        return request.headers.get("Authorization", "").removeprefix("Bearer ") in self.good

    async def ride(self, request: web.Request) -> web.Response:
        self.asked.append("ride")
        while self.hang:
            await asyncio.sleep(0.02)
        if self.status != 200:
            return web.json_response({"error": "trouble"}, status=self.status)
        return web.json_response(self.state) if self._may(request) else web.json_response({"error": "invalid_token"}, status=401)

    async def feed(self, request: web.Request) -> web.Response:
        self.asked.append("feed")
        if not self._may(request):
            return web.json_response({"error": "invalid_token"}, status=401)
        return web.json_response({"url": f"{self.address.replace('http', 'ws')}/socket", "topic": "realtime:t1", "expires_in": self.expires_in})

    async def token(self, request: web.Request) -> web.Response:
        form = {key: str(value) for key, value in (await request.post()).items()}
        self.forms.append(form)
        if self.token_status != 200:
            return web.json_response({"error": "trouble"}, status=self.token_status)
        if form.get("grant_type") == "refresh_token" and form.get("refresh_token") != self.refresh:
            return web.json_response({"error": "invalid_grant"}, status=400)
        n = len(self.good) + 1
        self.good.add(f"access-{n}")
        self.refresh = f"refresh-{n}"
        return web.json_response({"access_token": f"access-{n}", "refresh_token": self.refresh, "expires_in": 3600, "token_type": "bearer"})

    async def socket(self, request: web.Request) -> web.WebSocketResponse:
        socket = web.WebSocketResponse()
        await socket.prepare(request)
        async for message in socket:
            if message.type is not WSMsgType.TEXT:
                break
            said = message.json()
            if said["event"] == "phx_join":
                self.joins.append(said)
                await socket.send_json({"topic": said["topic"], "event": "phx_reply", "payload": {"status": self.join_reply, "response": {}}, "ref": said["ref"]})
                if self.join_reply == "ok":
                    self.sockets.append(socket)
            elif said["event"] == "heartbeat":
                self.beats += 1
                await socket.send_json({"topic": "phoenix", "event": "phx_reply", "payload": {"status": "ok", "response": {}}, "ref": said["ref"]})
        return socket

    async def send(self, name: str, what: dict[str, Any]) -> None:
        """Broadcasts to the newest listener, as Supabase does."""
        await self.sockets[-1].send_json({"topic": "realtime:t1", "event": "broadcast", "payload": {"event": name, "payload": what, "type": "broadcast"}, "ref": None})


async def until(true, seconds: float = 5) -> None:
    """Waits for something real to happen."""
    async with asyncio.timeout(seconds):
        while not true():
            await asyncio.sleep(0.01)


@pytest.fixture(autouse=True)
def _ours(enable_custom_integrations: None) -> None:
    """Home Assistant may load this integration."""


@pytest.fixture
async def pretend(socket_enabled: None, monkeypatch: pytest.MonkeyPatch):
    """The pretend game on a local address, with short waits in the feed."""
    from custom_components.lung_thruster import feed

    pretend = Game()
    app = web.Application()
    app.router.add_get("/live/ride", pretend.ride)
    app.router.add_get("/live/feed", pretend.feed)
    app.router.add_post("/live/token", pretend.token)
    app.router.add_get("/socket", pretend.socket)
    runner = web.AppRunner(app, shutdown_timeout=0.1)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    pretend.address = f"http://127.0.0.1:{site._server.sockets[0].getsockname()[1]}"
    monkeypatch.setattr(feed, "WAITS", (0.05, 0.1))
    yield pretend
    pretend.hang = False
    await asyncio.sleep(0.05)
    await runner.cleanup()


@pytest.fixture
async def game(pretend: Game, monkeypatch: pytest.MonkeyPatch) -> Game:
    """The pretend game in place of the real address."""
    import custom_components.lung_thruster as ours
    from custom_components.lung_thruster import oauth

    for module in (ours, oauth):
        monkeypatch.setattr(module, "API", f"{pretend.address}/live")
    return pretend


def token(**change: Any) -> dict[str, Any]:
    """A link as Home Assistant keeps it."""
    return {"access_token": "access-1", "refresh_token": "refresh-1", "expires_in": 3600, "expires_at": 4_000_000_000, "token_type": "bearer", **change}


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """A rider who is linked."""
    made = MockConfigEntry(domain=DOMAIN, title="Lung Thruster", data={"auth_implementation": DOMAIN, "token": token()})
    made.add_to_hass(hass)
    return made
