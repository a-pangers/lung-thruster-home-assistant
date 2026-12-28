# Live ride API (version 1)

One way for any system to follow a rider's ride as it happens. A linked system can read the live ride and nothing else: no saved rides, no account details, no linked services. The game never controls anything on the other side.

## Rules that never change
- Names in use keep their meaning and unit. New ones are added; none are renamed or removed. Ignore names you do not know.
- `null` means the ride cannot give this value now (no sensor, wrong kind of ride). It never means zero.
- Units are in the name: `_w` watts, `_bpm`, `_rpm`, `_s` seconds, `_pct` percent, `_kj`, `_deg` degrees.
- Nothing is sent for a rider who has linked no system.

## Linking a system
OAuth 2.1 authorization code with PKCE (`S256` only). There is no client to register and no secret.

1. Send the rider to the game: `https://a-pangers.github.io/lung-thruster/` with `response_type=code`, `client_id` (the name of your system, up to 40 characters, shown to the rider), `redirect_uri`, `state`, `code_challenge`, `code_challenge_method=S256`. The redirect must be `https`, or `http` on `localhost` or `127.0.0.1` with any port, up to 300 characters, without a `#` part. The page shows your name and the host the rider is sent back to.
2. The rider signs in, presses Allow and comes back to `redirect_uri` with `code` and `state`, or with `error=access_denied`.
3. `POST {API}/token`, form encoded: `grant_type=authorization_code`, `code`, `redirect_uri`, `client_id`, `code_verifier`. The answer has `access_token` (1 hour), `refresh_token`, `expires_in`, `token_type`. A code works once, within 60 seconds.
4. Renew with `grant_type=refresh_token`. Keep the new refresh token each time: the old one stops working within a minute, so ask again at once if the answer was lost. A code or refresh token that no longer works gives 400 with `error` `invalid_grant`: link again.

The rider can disconnect the system in the menu at any time. Its tokens then fail with 401 and its feed address goes silent.

## Reading
Send `Authorization: Bearer <access_token>`.

- **Plain read**, `GET {API}/ride`: the latest state, in the shape below. Ask at most once a second.
- **Live feed**, `GET {API}/feed`: `{ url, topic, expires_in }`. Open the websocket `url`, join `topic` (Supabase Realtime, Phoenix protocol 1.0.0; heartbeat every 25 seconds) and receive two events: `state`, about once a second, and `moment`, as it happens. Ask for a new address when the socket closes.

When a ride is on, a state comes at least every 5 seconds, paused or not. After 15 seconds without one, treat the ride as `not_riding`; the plain read does so itself.

## State
Every state has `api` (1), `ride_id`, `seq` (counts up in a ride) and `sent_at` (ISO time), and the values below in `training` and `game`.

### Training
| Name | Meaning |
| --- | --- |
| `state` | `not_riding`, `getting_ready`, `riding`, `stopped`, `finished` |
| `sensor_power`, `sensor_heart`, `sensor_cadence` | `real`, `simulated` or `missing` |
| `target_power_w` | The target on the screen; `null` when heart rate leads the ride |
| `target_heart_low_bpm`, `target_heart_high_bpm` | The range to ride in, when heart rate leads |
| `target_pct` | Power now (3 second average) as percent of the target |
| `on_target` | `on`, `under` or `over`: the same judge as the ship's flame on the screen, holding times included |
| `on_target_effort_s`, `on_target_ride_s` | Seconds on target in this effort, and in all efforts so far |
| `power_w`, `power_3s_w`, `power_10s_w`, `power_30s_w` | Power now, and averaged |
| `power_zone` | 1 to 6 |
| `power_avg_effort_w`, `power_max_effort_w`, `power_avg_ride_w`, `power_max_ride_w` | |
| `ftp_w` | The threshold power the rider rides by |
| `heart_bpm`, `heart_pct` | Heart rate, and as percent of maximum |
| `heart_zone` | 1 to 5: from 60, 70, 80 and 90% of maximum, by the figure the rider chose in Settings |
| `heart_avg_ride_bpm`, `heart_max_ride_bpm` | |
| `heart_drop_bpm` | Beats fallen since the start of this recovery; `null` outside one |
| `cadence_rpm`, `cadence_avg_ride_rpm` | |
| `power_zone_1_s` to `power_zone_6_s`, `heart_zone_1_s` to `heart_zone_5_s` | Seconds in each zone this ride |
| `energy_kj` | Work done on the pedals |
| `power_normalised_w`, `intensity`, `training_load` | From 30 second averages; `null` for the first 30 seconds |
| `workout`, `stage`, `stage_name` | Its name; `warm_up`, `effort`, `recovery` or `cooldown`; the block's own label |
| `effort_number`, `effort_count` | Effort 3 of 8. In a recovery, the effort just ridden; 0 before the first |
| `stage_elapsed_s`, `stage_left_s` | |
| `next_stage`, `next_stage_name`, `next_target_w`, `next_target_pct_ftp`, `next_stage_s` | What comes next, how hard and how long |
| `elapsed_s`, `left_s` | Of the workout |

### Game
| Name | Meaning |
| --- | --- |
| `shield_pct`, `shield_low` | Shield left; true once it is under 35%, until it is back over 50% |
| `danger_pct` | How hard the chase presses, 0 on target |
| `enemies_near`, `enemies_chasing`, `enemies_approaching` | Within 320 px of the ship; all in the arena; announced but not arrived |
| `nearest_enemy_px`, `nearest_enemy_deg`, `nearest_enemy_kind` | Distance; side as seen from the ship, 0 ahead, 90 right, -90 left; `swarm`, `hunter`, `boss`, `other` |
| `boss`, `boss_health_pct`, `boss_weapon_pct` | `none`, `hunting` or `running` |
| `refuelling` | `off`, `joining`, `joined`, `too_fast`, `too_slow`, `leaving` |
| `hits`, `enemies_destroyed`, `scrap_collected`, `stars`, `stars_possible`, `halos` | So far this ride |
| `heat_pct`, `cooling` | `null` unless the rider has turned heat on |
| `companion_says`, `companion_shield` | The line on the screen; whether the companion's dome is up |

## Moments
Each has `api`, `ride_id`, `seq`, `sent_at`, `moment`, `count` and `data`. The same moment within a quarter of a second comes once, with the count.

### Training
| `moment` | `data` |
| --- | --- |
| `ride_started`, `ride_stopped`, `ride_resumed` | `workout` |
| `ride_finished` | The final state, and `completed` |
| `effort_started` | `effort_number`, `target_power_w`, `duration_s` |
| `stage_ending` | Ten seconds before a stage ends: `next_stage`, `next_target_w` |
| `on_target`, `under_target`, `over_target` | `target_pct` |
| `effort_finished` | `effort_number`, `power_avg_w`, `power_max_w`, `target_pct`, `star` |
| `recovery_started` | `duration_s` |
| `power_zone_changed`, `heart_zone_changed` | `from`, `to`; only once the new zone has held for 3 seconds |
| `best_power` | A new highest power this ride, after the first effort: `power_w` |
| `sensor_lost`, `sensor_back` | `sensor`: `power`, `heart`, `cadence` |

### Game
| `moment` | `data` |
| --- | --- |
| `enemies_approaching` | The count is how many |
| `hit_taken` | `shield_pct` |
| `shield_low`, `shield_recovered` | Under 35%, and back over 50% |
| `ship_lost`, `halo_gained` | `halos` |
| `enemy_destroyed` | |
| `swarm_cleared` | |
| `refuelling_started`, `refuelling_ended` | |
| `star_earned` | `star`: `full` or `half` |
| `boss_arrived`, `boss_weapon_broken`, `boss_destroyed` | |
| `scrap_collected`, `dome_up` | |

## Lights and people
Hits can come several times a second. Never flash a light at each one: fade it, and leave at least a second between changes. Fast flashing can cause seizures.
