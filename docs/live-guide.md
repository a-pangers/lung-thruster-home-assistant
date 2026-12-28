# Connect your own system to a ride

Your lights, fans, scoreboard or anything else can follow your Lung Thruster ride as it happens: power, heart rate, the workout, and what goes on in the game. This page gets you from nothing to a working link. Every value and moment is listed in [live-api.md](live-api.md).

## See it work first
You need Python 3.11 or newer and a rider account in the game.

1. Run `python tools/live_follow.py`. It opens the game.
2. Sign in and press **Allow**. The page says you can close it.
3. Start a ride. The colour for your power zone is printed whenever it changes.

`--feed` listens to the live feed instead of asking once a second, and shows moments too (`pip install websockets` first). `--forget` removes the keys from your computer. To end the link itself, press **Disconnect** in the game's menu.

## Make it yours
Two functions in the example know what the ride is for. Change those and leave the rest.

- `light(state)` gets the whole ride and gives a colour. Send it to your lamp where `Gentle` prints it.
- `on_moment(moment)` gets each thing that happens.

| If you want | Use |
| --- | --- |
| A fan that follows how hard you work | `power_30s_w` against `ftp_w`, or `heart_pct` |
| A light for your zone | `power_zone` or `heart_zone` |
| A light that tells you to push or ease | `on_target` |
| A warning before the next effort | the moment `stage_ending` |
| A blink when you come back to life | the moment `halo_gained` |
| Everything off afterwards | `state` is `finished` or `not_riding` |

## Read it or listen to it
**Asking once a second** (`GET /ride`) is enough for fans and slow lights, and needs no extra library. **The feed** is for anything that should react at once.

## Good manners
- **No fast flashing.** Hits can come several times a second, and fast flashing can cause seizures. Fade between colours and leave at least a second between changes, as `Gentle` does.
- **`null` is not zero.** It means the ride cannot say, for example power on a ride with heart rate only. Leave things as they are.
- **Plan for silence.** After 15 seconds without a state, treat the ride as over and turn things off.
- **Keep the newest refresh token.** Each renewal gives a new one. If the answer was lost, ask again at once.
- **Never put keys in a shared file or a log.** They let anyone follow the ride until you disconnect.

## When it does not work
| You see | What to do |
| --- | --- |
| 401 | Renew the access token; it lasts an hour |
| 400 `invalid_grant` when renewing | The link is gone: link again |
| `not_riding` during a ride | Ride signed in to the same account; the game sends nothing for a guest |
| The feed closes | Ask for a new address with `GET /feed` |
