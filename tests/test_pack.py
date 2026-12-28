"""What Home Assistant and HACS read before anything runs."""

import json
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_the_manifest() -> None:
    said = json.loads((ROOT / "custom_components/lung_thruster/manifest.json").read_text(encoding="utf-8"))
    home = "https://github.com/a-pangers/lung-thruster-home-assistant"
    assert said == {
        "domain": "lung_thruster", "name": "Lung Thruster", "codeowners": ["@a-pangers"], "config_flow": True,
        "dependencies": ["auth", "http"], "documentation": home, "integration_type": "service", "iot_class": "cloud_push",
        "issue_tracker": f"{home}/issues", "requirements": [], "version": "0.1.0",
    }
    # Home Assistant wants the domain and the name first and the rest by the alphabet.
    assert list(said) == ["domain", "name", *sorted(set(said) - {"domain", "name"})]


def test_the_words_for_hacs() -> None:
    assert json.loads((ROOT / "hacs.json").read_text(encoding="utf-8")) == {"name": "Lung Thruster", "homeassistant": "2026.12.0"}


def test_the_fixed_names_and_addresses() -> None:
    from custom_components.lung_thruster import const

    assert const.DOMAIN == "lung_thruster"
    assert const.GAME == "https://a-pangers.github.io/lung-thruster/"
    assert const.API == "https://egwaawqzdxttvideleuu.supabase.co/functions/v1/live"
    assert const.SYSTEM == "Home Assistant"
