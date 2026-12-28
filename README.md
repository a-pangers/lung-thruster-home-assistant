# Lung Thruster for Home Assistant

Your ride, live, in Home Assistant: power, heart rate, the workout and what happens in the game, as sensors and events for your own automations. It only reads the ride. The game never controls anything in your home.

## Install
1. Add this repository to HACS as a custom repository (type: integration), or copy `custom_components/lung_thruster` into your `custom_components` folder. Restart Home Assistant.
2. Settings, Devices & services, Add integration, Lung Thruster.
3. The game opens. Sign in and press Allow. You come back linked.

You come back through [My Home Assistant](https://my.home-assistant.io), which is on in a normal installation (`default_config`). To end the link, press Disconnect in the game: Menu, More, Connections.

## What you get
- Sensors for every value of the [live ride](docs/live-api.md). The ones most people want are switched on; turn on the others in the entity's settings.
- Two event entities, Training moment and Game moment. The event type says what happened; `count` and the data come with it as attributes.
- `unknown` means the ride cannot give that value now, such as power without a power meter. It never means zero.
- The ride goes to Not riding within 15 seconds of a lost game, so a fan is not left following an old number.

## A gentle light
Hits can come several times a second. **Never flash a light at each one: fast flashing can cause seizures.** Fade, and leave time between changes.

```yaml
automation:
  - alias: "Light follows my power zone"
    mode: single
    max_exceeded: silent
    triggers:
      - trigger: state
        entity_id: sensor.lung_thruster_power_zone
    conditions:
      - condition: numeric_state
        entity_id: sensor.lung_thruster_power_zone
        above: 0
    actions:
      - action: light.turn_on
        target:
          entity_id: light.my_lamp
        data:
          transition: 2
          hs_color: "{{ [(200, 60), (160, 70), (120, 80), (50, 90), (25, 95), (0, 100)][states('sensor.lung_thruster_power_zone') | int - 1] }}"
      - delay: 2
```

## Your own system
The game shares the same live ride with anything that asks for it, not only Home Assistant. [Start here](docs/live-guide.md); `tools/live_follow.py` is a small working example.

## Tests
`docker build -t lt-ha-tests tools`, then `python tools/check.py`. They run a real Home Assistant against a pretend game on a local socket.
