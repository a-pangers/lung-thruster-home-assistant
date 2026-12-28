"""Every value and moment of the live ride, with no Home Assistant import."""

from dataclasses import dataclass
from typing import Any

MAX_TEXT = 255


@dataclass(frozen=True, slots=True)
class Value:
    """One name of the live ride, how it reads and how much of it to show."""

    part: str
    options: tuple[str, ...] | None = None
    yes_no: bool = False
    text: bool = False
    shown: bool = False


def _make(part: str, names: str, **kind: Any) -> dict[str, Value]:
    """One Value for every name of the space separated line."""
    return {name: Value(part, **kind) for name in names.split()}


def _zone(part: str, prefix: str, count: int) -> dict[str, Value]:
    """One Value for every zone of a range, as the seconds spent in it."""
    return {f"{prefix}{n}_s": Value(part) for n in range(1, count + 1)}


VALUES: dict[str, Value] = {
    **_make("training", "state", options=("not_riding", "getting_ready", "riding", "stopped", "finished"), shown=True),
    **_make("training", "sensor_power sensor_heart sensor_cadence", options=("real", "simulated", "missing")),
    **_make("training", "target_power_w", shown=True),
    **_make("training", "target_heart_low_bpm target_heart_high_bpm"),
    **_make("training", "target_pct", shown=True),
    **_make("training", "on_target", options=("on", "under", "over"), shown=True),
    **_make("training", "on_target_effort_s on_target_ride_s"),
    **_make("training", "power_w power_3s_w power_30s_w", shown=True),
    **_make("training", "power_10s_w"),
    **_make("training", "power_zone", shown=True),
    **_make("training", "power_avg_effort_w power_max_effort_w power_avg_ride_w power_max_ride_w"),
    **_make("training", "ftp_w", shown=True),
    **_make("training", "heart_bpm heart_pct heart_zone", shown=True),
    **_make("training", "heart_avg_ride_bpm heart_max_ride_bpm heart_drop_bpm"),
    **_make("training", "cadence_rpm", shown=True),
    **_make("training", "cadence_avg_ride_rpm"),
    **_zone("training", "power_zone_", 6),
    **_zone("training", "heart_zone_", 5),
    **_make("training", "energy_kj", shown=True),
    **_make("training", "power_normalised_w intensity training_load"),
    **_make("training", "workout", text=True, shown=True),
    **_make("training", "stage", options=("warm_up", "effort", "recovery", "cooldown"), shown=True),
    **_make("training", "stage_name", text=True),
    **_make("training", "effort_number effort_count", shown=True),
    **_make("training", "stage_elapsed_s"),
    **_make("training", "stage_left_s", shown=True),
    **_make("training", "next_stage", options=("warm_up", "effort", "recovery", "cooldown"), shown=True),
    **_make("training", "next_stage_name", text=True),
    **_make("training", "next_target_w", shown=True),
    **_make("training", "next_target_pct_ftp next_stage_s"),
    **_make("training", "elapsed_s"),
    **_make("training", "left_s", shown=True),
    **_make("game", "shield_pct", shown=True),
    **_make("game", "shield_low", yes_no=True, shown=True),
    **_make("game", "danger_pct", shown=True),
    **_make("game", "enemies_near enemies_chasing", shown=True),
    **_make("game", "enemies_approaching"),
    **_make("game", "nearest_enemy_px nearest_enemy_deg"),
    **_make("game", "nearest_enemy_kind", options=("swarm", "hunter", "boss", "other")),
    **_make("game", "boss", options=("none", "hunting", "running"), shown=True),
    **_make("game", "boss_health_pct boss_weapon_pct"),
    **_make("game", "refuelling", options=("off", "joining", "joined", "too_fast", "too_slow", "leaving"), shown=True),
    **_make("game", "hits halos stars", shown=True),
    **_make("game", "enemies_destroyed scrap_collected stars_possible"),
    **_make("game", "heat_pct"),
    **_make("game", "cooling", yes_no=True),
    **_make("game", "companion_says", text=True),
    **_make("game", "companion_shield", yes_no=True),
}

MOMENTS: dict[str, tuple[str, ...]] = {
    "training": (
        "ride_started",
        "ride_stopped",
        "ride_resumed",
        "ride_finished",
        "effort_started",
        "stage_ending",
        "on_target",
        "under_target",
        "over_target",
        "effort_finished",
        "recovery_started",
        "power_zone_changed",
        "heart_zone_changed",
        "best_power",
        "sensor_lost",
        "sensor_back",
    ),
    "game": (
        "enemies_approaching",
        "hit_taken",
        "shield_low",
        "shield_recovered",
        "ship_lost",
        "halo_gained",
        "enemy_destroyed",
        "swarm_cleared",
        "refuelling_started",
        "refuelling_ended",
        "star_earned",
        "boss_arrived",
        "boss_weapon_broken",
        "boss_destroyed",
        "scrap_collected",
        "dome_up",
    ),
}


def read(name: str, ride: dict[str, dict[str, Any]]) -> Any:
    """One name of a live ride state, or None when the ride cannot give it."""
    value = VALUES.get(name)
    if value is None:
        return None
    raw = (ride.get(value.part) or {}).get(name)
    if raw is None:
        return None
    if value.options is not None:
        return raw if raw in value.options else None
    if value.text:
        return str(raw)[:MAX_TEXT]
    return raw
