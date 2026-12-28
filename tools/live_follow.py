"""Follow your own ride live from a computer: a small example for docs/live-guide.md.

    python tools/live_follow.py            asks for the ride once a second (needs nothing but Python)
    python tools/live_follow.py --feed     listens to the live feed (needs: pip install websockets)
    python tools/live_follow.py --forget   forgets the keys kept on this computer

The first time it opens the game, where you sign in and press Allow. Change `light` and `on_moment`
to make it do something: they are the only parts that know what the ride is for.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import http.server
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Any

GAME = "https://a-pangers.github.io/lung-thruster/"
API = "https://egwaawqzdxttvideleuu.supabase.co/functions/v1/live"
SYSTEM = "Live ride example"
KEYS = Path.home() / ".lung-thruster-live.json"

# One colour for each power zone, and a dim white when there is no ride.
ZONES = {1: (120, 120, 120), 2: (40, 90, 255), 3: (0, 180, 90), 4: (255, 200, 0), 5: (255, 110, 0), 6: (255, 30, 30)}
RESTING = (60, 60, 60)


class Refused(Exception):
    """The rider said no, or the link is gone."""


def light(state: dict[str, Any]) -> tuple[int, int, int]:
    """The colour for this moment of the ride. A value that is missing or null is never zero."""
    training = state.get("training") or {}
    if training.get("state") != "riding":
        return RESTING
    return ZONES.get(training.get("power_zone"), RESTING)


def on_moment(moment: dict[str, Any]) -> str | None:
    """What to say when something happens; None for the moments this example leaves alone."""
    data = moment.get("data") or {}
    match moment.get("moment"):
        case "effort_started":
            return f"Effort {data.get('effort_number')}: go"
        case "recovery_started":
            return "Recovery: fan up"
        case "halo_gained":
            return "Back to life"
    return None


class Gentle:
    """Lets a light change at most once a second: hits come fast, and fast flashing can cause seizures."""

    def __init__(self, show: Callable[[tuple[int, int, int]], None], clock: Callable[[], float] = time.monotonic) -> None:
        self.show, self.clock = show, clock
        self.now: tuple[int, int, int] | None = None
        self.at = float("-inf")

    def set(self, colour: tuple[int, int, int]) -> None:
        if colour != self.now and self.clock() - self.at >= 1:
            self.now, self.at = colour, self.clock()
            self.show(colour)


def call(path: str, form: dict[str, str] | None = None, key: str | None = None) -> dict[str, Any]:
    """One question to the API: a form is posted, anything else is read."""
    request = urllib.request.Request(f"{API}/{path}", data=urllib.parse.urlencode(form).encode() if form else None)
    if key:
        request.add_header("Authorization", f"Bearer {key}")
    with urllib.request.urlopen(request, timeout=10) as answer:
        return json.load(answer)


def keep(keys: dict[str, Any]) -> dict[str, Any]:
    """Keeps the keys for next time, readable by you alone."""
    with os.fdopen(os.open(KEYS, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
        json.dump(keys, file)
    return keys


def link(open_page: Callable[[str], object] = webbrowser.open) -> dict[str, Any]:
    """Sends the rider to the game to press Allow, waits for them to come back, and trades the code for keys."""
    answer: dict[str, str] = {}
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)

    class Back(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            asked = urllib.parse.urlsplit(self.path)
            given = dict(urllib.parse.parse_qsl(asked.query))
            ours = asked.path == "/back" and secrets.compare_digest(given.get("state", "").encode(), state.encode())
            if ours:
                answer.update(given)
            self.send_response(200 if ours else 404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Done. You can close this page." if ours else b"Nothing here.")

        def log_message(self, *_: object) -> None:
            """Says nothing: the address has the code in it."""

    with http.server.HTTPServer(("127.0.0.1", 0), Back) as server:
        back = f"http://127.0.0.1:{server.server_port}/back"
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        ask = {"response_type": "code", "client_id": SYSTEM, "redirect_uri": back, "state": state, "code_challenge": challenge, "code_challenge_method": "S256"}
        page = f"{GAME}?{urllib.parse.urlencode(ask)}"
        print(f"Sign in and press Allow on this page:\n{page}")
        open_page(page)
        while not answer:
            server.handle_request()
    if "code" not in answer:
        raise Refused(f"Not linked: {answer.get('error', 'no answer')}")
    form = {"grant_type": "authorization_code", "code": answer["code"], "redirect_uri": back, "client_id": SYSTEM, "code_verifier": verifier}
    return keep(call("token", form))


def renew(keys: dict[str, Any]) -> dict[str, Any]:
    """New keys for old. A lost answer is asked for again at once: the old key still works for a minute."""
    form = {"grant_type": "refresh_token", "refresh_token": keys["refresh_token"]}
    for left in (2, 1, 0):
        try:
            return keep(call("token", form))
        except urllib.error.HTTPError as error:
            if error.code == 400:
                KEYS.unlink(missing_ok=True)
                raise Refused("The link is gone. Start again to link anew.") from None
            if not left:
                raise
        except OSError:
            if not left:
                raise
        time.sleep(1)
    raise AssertionError("not reached")


class Ride:
    """Asks the API with keys that renew themselves."""

    def __init__(self, keys: dict[str, Any]) -> None:
        self.keys = keys

    def ask(self, path: str) -> dict[str, Any]:
        try:
            return call(path, key=self.keys["access_token"])
        except urllib.error.HTTPError as error:
            if error.code != 401:
                raise
        self.keys = renew(self.keys)
        return call(path, key=self.keys["access_token"])


async def listen(address: dict[str, Any], on_event: Callable[[str, dict[str, Any]], None]) -> None:
    """The live feed until its socket closes: joins the topic, keeps it awake, hands over each event."""
    import websockets

    async with websockets.connect(address["url"]) as socket:
        await socket.send(json.dumps({"topic": address["topic"], "event": "phx_join", "payload": {"config": {"broadcast": {"self": False}, "private": False}}, "ref": "1"}))

        async def awake() -> None:
            while True:
                await asyncio.sleep(25)
                await socket.send(json.dumps({"topic": "phoenix", "event": "heartbeat", "payload": {}, "ref": "2"}))

        beat = asyncio.create_task(awake())
        try:
            async for text in socket:
                message = json.loads(text)
                if message.get("event") == "broadcast":
                    on_event(message["payload"]["event"], message["payload"]["payload"])
        finally:
            beat.cancel()


def main() -> None:
    parser = argparse.ArgumentParser(description="Follow your own ride live.")
    parser.add_argument("--feed", action="store_true", help="listen to the live feed instead of asking once a second")
    parser.add_argument("--forget", action="store_true", help="forget the keys kept on this computer")
    given = parser.parse_args()
    if given.forget:
        KEYS.unlink(missing_ok=True)
        print("Forgotten here. To end the link itself, press Disconnect in the game's menu.")
        return
    ride = Ride(json.loads(KEYS.read_text()) if KEYS.exists() else link())
    lamp = Gentle(lambda colour: print("light", colour))

    def on_event(name: str, what: dict[str, Any]) -> None:
        if name == "state":
            lamp.set(light(what))
        elif line := on_moment(what):
            print(line)

    while True:
        try:
            if given.feed:
                asyncio.run(listen(ride.ask("feed"), on_event))
            else:
                on_event("state", ride.ask("ride"))
        except Refused:
            raise
        except Exception as error:  # noqa: BLE001  A lost line: wait a little and go on.
            print(f"No answer ({type(error).__name__}), trying again")
            time.sleep(4)
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except Refused as why:
        raise SystemExit(str(why)) from None
    except KeyboardInterrupt:
        pass
