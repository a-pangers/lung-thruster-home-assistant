"""Every entity, word and moment has words for the rider."""

import json
from pathlib import Path

from custom_components.lung_thruster.values import MOMENTS, VALUES

WORDS = json.loads((Path(__file__).parent.parent / "custom_components/lung_thruster/translations/en.json").read_text(encoding="utf-8"))


def test_every_entity_word_and_moment_has_a_name() -> None:
    entity = WORDS["entity"]
    assert set(entity["sensor"]) == {name for name, value in VALUES.items() if not value.yes_no}
    assert set(entity["binary_sensor"]) == {name for name, value in VALUES.items() if value.yes_no}
    assert set(entity["event"]) == {"training_moment", "game_moment"}
    for name, value in VALUES.items():
        words = entity["binary_sensor" if value.yes_no else "sensor"][name]
        assert words["name"].strip() and "_" not in words["name"], name
        assert set(words.get("state", {})) == set(value.options or ()), name
    for part, moments in MOMENTS.items():
        words = entity["event"][f"{part}_moment"]
        assert words["name"].strip()
        assert set(words["state_attributes"]["event_type"]["state"]) == set(moments), part
    every = [each["name"] for kind in ("sensor", "binary_sensor", "event") for each in entity[kind].values()]
    assert len(every) == len(set(every)), "two entities with one name"


def test_the_linking_has_words_for_every_way_it_ends() -> None:
    config = WORDS["config"]
    assert {"single_instance_allowed", "reauth_successful", "user_rejected_authorize", "oauth_error", "oauth_failed", "oauth_timeout", "oauth_unauthorized", "no_url_available", "authorize_url_timeout", "missing_configuration"} <= set(config["abort"])
    assert config["step"]["reauth_confirm"]["title"] and config["step"]["reauth_confirm"]["description"]
    assert "—" not in json.dumps(WORDS, ensure_ascii=False)
