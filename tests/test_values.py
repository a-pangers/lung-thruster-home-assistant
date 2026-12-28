"""The names are exactly those of docs/live-api.md."""

import re
from pathlib import Path

import pytest
from custom_components.lung_thruster.values import MOMENTS, VALUES, read

GUIDE = (Path(__file__).parent.parent / "docs" / "live-api.md").read_text(encoding="utf-8")


def names(chapter: str, part: str) -> set[str]:
    """The names in the first column of a table of the guide."""
    table = GUIDE.split(f"\n## {chapter}\n")[1].split("\n## ")[0].split(f"\n### {part}\n")[1].split("\n### ")[0]
    found: set[str] = set()
    for row in re.findall(r"^\| (`.*?) \|", table, re.M):
        for each in row.split(", "):
            if span := re.fullmatch(r"`(\w+_)(\d)(_s)` to `\1(\d)\3`", each):
                found |= {f"{span[1]}{n}{span[3]}" for n in range(int(span[2]), int(span[4]) + 1)}
            else:
                found.add(each.strip("`"))
    return found - {"moment"}


@pytest.mark.parametrize("part", ["Training", "Game"])
def test_every_value_of_the_guide_and_no_other(part: str) -> None:
    assert {name for name, value in VALUES.items() if value.part == part.lower()} == names("State", part)


@pytest.mark.parametrize("part", ["Training", "Game"])
def test_every_moment_of_the_guide_and_no_other(part: str) -> None:
    assert set(MOMENTS[part.lower()]) == names("Moments", part)


def test_what_the_ride_cannot_give_is_unknown_and_never_zero() -> None:
    assert read("power_w", {"training": {"power_w": None}, "game": {}}) is None
    assert read("power_w", {"training": {}, "game": {}}) is None
    assert read("power_w", {}) is None
    assert read("power_w", {"training": {"power_w": 0}}) == 0
    assert read("shield_low", {"game": {"shield_low": False}}) is False


def test_a_word_nobody_knows_is_unknown_and_a_long_line_is_cut() -> None:
    assert read("boss", {"game": {"boss": "dancing"}}) is None
    assert read("boss", {"game": {"boss": "hunting"}}) == "hunting"
    assert len(read("companion_says", {"game": {"companion_says": "x" * 400}})) == 255


def test_the_first_look_is_short_and_has_what_matters_most() -> None:
    shown = {name for name, value in VALUES.items() if value.shown}
    assert {"state", "power_w", "target_power_w", "on_target", "heart_bpm", "cadence_rpm", "stage", "stage_left_s", "shield_pct", "stars"} <= shown
    assert len(shown) <= 40


def test_the_kind_of_every_value_is_that_of_the_guide() -> None:
    rows = {row[1]: row[2] for row in re.finditer(r"^\| `(\w+)` \| (.*?) \|$", GUIDE.split("\n## State\n")[1].split("\n## Moments")[0], re.M)}
    sensors = ("real", "simulated", "missing")
    choices = {name: tuple(re.findall(r"`(\w+)`", rows[name])) for name in ("state", "on_target", "nearest_enemy_kind", "boss", "refuelling") if name in rows}
    choices |= dict.fromkeys(("sensor_power", "sensor_heart", "sensor_cadence"), sensors) | dict.fromkeys(("stage", "next_stage"), ("warm_up", "effort", "recovery", "cooldown"))
    choices |= {"nearest_enemy_kind": ("swarm", "hunter", "boss", "other"), "boss": ("none", "hunting", "running")}
    assert {name: value.options for name, value in VALUES.items() if value.options} == choices
    assert {name for name, value in VALUES.items() if value.yes_no} == {"shield_low", "cooling", "companion_shield"}
    assert {name for name, value in VALUES.items() if value.text} == {"workout", "stage_name", "next_stage_name", "companion_says"}
