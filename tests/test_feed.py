"""The feed on its own, against the pretend game."""

import asyncio
import copy
import time

import aiohttp
import pytest
from custom_components.lung_thruster import feed

from .conftest import NOT_RIDING, RIDING, Game, until


def riding(watts: int = 201) -> dict:
    state = copy.deepcopy(RIDING)
    state["training"]["power_w"] = watts
    return state


@pytest.fixture
async def heard(pretend: Game):
    """The feed running; what it told, and how it ended."""
    pretend.states, pretend.moments = [], []
    async with aiohttp.ClientSession() as session:

        async def ask(path: str) -> dict:
            async with session.get(f"{pretend.address}/live/{path}", headers={"Authorization": "Bearer access-1"}, timeout=aiohttp.ClientTimeout(total=1)) as answer:
                if answer.status == 401:
                    raise feed.Refused
                answer.raise_for_status()
                return await answer.json()

        pretend.runs = lambda: asyncio.create_task(feed.Feed(session, ask, pretend.states.append, pretend.moments.append).run())
        started = []

        def start():
            started.append(pretend.runs())
            return started[-1]

        pretend.start = start
        yield pretend
        for each in started:
            each.cancel()
        await asyncio.gather(*started, return_exceptions=True)


async def test_tells_the_ride_that_is_on_and_what_comes(heard) -> None:
    heard.state = riding()
    heard.start()
    await until(lambda: heard.sockets)
    assert heard.states == [riding()]
    assert heard.joins[0] == {"topic": "realtime:t1", "event": "phx_join", "payload": {"config": {"broadcast": {"self": False}, "private": False}}, "ref": "1"}
    await heard.send("state", riding(250))
    await heard.send("moment", {"moment": "hit_taken", "count": 2, "data": {}})
    await heard.send("something new", {})
    await until(lambda: heard.moments)
    assert heard.states == [riding(), riding(250)]
    assert heard.moments == [{"moment": "hit_taken", "count": 2, "data": {}}]


async def test_a_lost_game_is_over_after_the_silence_and_told_once(heard, monkeypatch) -> None:
    monkeypatch.setattr(feed, "SILENCE", 0.3)
    heard.state = riding()
    heard.start()
    await until(lambda: heard.sockets)
    for _ in range(4):
        await asyncio.sleep(0.15)
        await heard.send("state", riding())
    assert NOT_RIDING not in heard.states
    await until(lambda: heard.states[-1] == NOT_RIDING, 1)
    await asyncio.sleep(0.5)
    assert heard.states.count(NOT_RIDING) == 1


async def test_also_over_while_the_api_hangs(heard, monkeypatch) -> None:
    monkeypatch.setattr(feed, "SILENCE", 0.4)
    heard.state = riding()
    heard.start()
    await until(lambda: heard.sockets)
    heard.hang = True
    await heard.sockets[-1].close()
    await until(lambda: heard.states[-1] == NOT_RIDING, 0.9)


async def test_a_hanging_api_is_asked_again_after_a_wait(heard, monkeypatch) -> None:
    monkeypatch.setattr(feed, "WAITS", (0.5,))
    heard.hang = True
    heard.start()
    await asyncio.sleep(1.2)
    assert heard.asked == ["ride"]
    heard.hang = False
    await until(lambda: heard.sockets)


async def test_connects_again_with_a_new_address(heard) -> None:
    heard.start()
    await until(lambda: heard.sockets)
    await heard.sockets[-1].close()
    await until(lambda: len(heard.sockets) == 2)
    assert heard.asked == ["ride", "feed", "ride", "feed"]


async def test_a_used_up_address_is_no_failure(heard, monkeypatch) -> None:
    monkeypatch.setattr(feed, "WAITS", (60,))
    heard.expires_in = 0.2
    heard.start()
    await until(lambda: len(heard.sockets) >= 3)


async def test_waits_longer_after_each_failure(heard, monkeypatch) -> None:
    monkeypatch.setattr(feed, "WAITS", (0.05, 0.4))
    heard.status = 500
    heard.start()
    await asyncio.sleep(1.1)
    assert 3 <= len(heard.asked) <= 5


async def test_waits_when_the_topic_is_refused(heard, monkeypatch) -> None:
    monkeypatch.setattr(feed, "WAITS", (0.3,))
    heard.join_reply = "error"
    heard.start()
    await asyncio.sleep(0.5)
    assert 1 <= len(heard.joins) <= 2
    heard.join_reply = "ok"
    await until(lambda: heard.sockets)


async def test_keeps_the_socket_awake_also_while_states_come(heard, monkeypatch) -> None:
    monkeypatch.setattr(feed, "HEARTBEAT", 0.2)
    heard.start()
    await until(lambda: heard.sockets)
    for _ in range(10):
        await asyncio.sleep(0.07)
        await heard.send("state", riding())
    assert 2 <= heard.beats <= 4


async def test_ends_when_the_rider_ended_the_link(heard) -> None:
    heard.good = set()
    task = heard.start()
    with pytest.raises(feed.Refused):
        await asyncio.wait_for(task, 2)


async def test_a_used_up_address_forgets_the_failures_before_it(heard, monkeypatch) -> None:
    monkeypatch.setattr(feed, "WAITS", (0.05, 60))
    heard.expires_in = 0.2
    heard.status = 500
    heard.start()
    await until(lambda: heard.asked)
    heard.status = 200
    await until(lambda: len(heard.sockets) >= 2)
    await heard.sockets[-1].close()
    sockets = len(heard.sockets)
    await until(lambda: len(heard.sockets) > sockets, 2)


async def test_a_message_without_contents_does_not_end_the_feed(heard) -> None:
    task = heard.start()
    await until(lambda: heard.sockets)
    for name in ("state", "moment"):
        for what in (None, "words", 7, {"training": None}):
            await heard.send(name, what)
            await asyncio.sleep(0.05)
    await heard.sockets[-1].send_json({"event": "broadcast", "payload": "words"})
    await heard.sockets[-1].send_json({"event": "phx_reply", "payload": None})
    await asyncio.sleep(0.3)
    assert not task.done()
    assert all(isinstance(each, dict) for each in heard.states + heard.moments)
    await heard.send("state", riding(250))
    await until(lambda: riding(250) in heard.states)


async def test_a_heartbeat_that_is_late_still_goes(heard, monkeypatch) -> None:
    monkeypatch.setattr(feed, "HEARTBEAT", 0.2)
    real = heard.states

    class Slow(list):
        def append(self, state: dict) -> None:
            time.sleep(0.3)  # Home Assistant is busy: the heartbeat is due before the feed looks again.
            real.append(state)

    heard.states = Slow()
    heard.start()
    await until(lambda: heard.sockets)
    await heard.send("state", riding(250))
    await until(lambda: riding(250) in real)
    beats = heard.beats
    await until(lambda: heard.beats > beats, 1)
