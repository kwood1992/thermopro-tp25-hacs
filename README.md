# ThermoPro TP25 for Home Assistant

A Home Assistant integration for the ThermoPro TP25 four-probe Bluetooth
thermometer, built on
[`thermopro-tp25-ble`](https://github.com/kwood1992/thermopro-tp25-ble).

The integration keeps a persistent Bluetooth LE connection to the hub,
reconnects on its own when the link drops, and exposes each probe's
temperature plus the hub's battery level as sensors.

## Requirements

- Home Assistant 2025.2.4 or newer
- A Bluetooth adapter that Home Assistant can use for active connections
- The hub within range of that adapter

## Installation

### HACS

1. Add this repository as a custom repository in HACS (category:
   *Integration*).
2. Install **Thermopro TP25**.
3. Restart Home Assistant.

### Manually

Copy `custom_components/thermopro_tp25_hacs` into
`<config>/custom_components/`, then restart Home Assistant.

## Configuration

The hub is discovered automatically when it advertises itself. Accept the
discovered entry and the sensors appear.

If discovery does not fire, add the integration from **Settings → Devices &
services → Add integration → Thermopro TP25** and enter the hub's Bluetooth
address, for example `F5:CF:F9:DD:0D:C0`.

### Options

Use the integration's **Configure** button to store the hub settings Home
Assistant owns: display unit, buzzer state and each probe's mode and thresholds.
These values are re-pushed after a reconnect or restart. An empty options store
means the hub remains authoritative and nothing is pushed. Thresholds are always
Celsius; the display unit changes only what the hub's screen shows. A pre-alarm
offset is not offered yet because the hub cannot store one alongside a meat
target.

## Entities

| Entity | Unit | Notes |
| --- | --- | --- |
| `sensor.thermopro_tp25_probe_1` … `_probe_4` | °C | One per probe, 1-based to match the hub's labelling |
| `sensor.thermopro_tp25_battery` | % | Hub battery |
| `binary_sensor.thermopro_tp25_alarm_ringing` | — | The alarm bit from the hub's stream, with no per-probe attribution |
| `binary_sensor.thermopro_tp25_connected` | — | BLE link state: unknown before the first connect, then on/off |
| `button.thermopro_tp25_silence_alarm` | — | Silences the hub's current alarm with `0x27` |

Sensors are unavailable while the link is down; the last value is kept and
restored when the hub reconnects.

Temperatures are always reported in Celsius — the hub's own display unit does
not change the sensor unit.

## Notes

- The battery percentage is derived from the hub's status frame. The byte is
  confirmed to move with the battery, but the percentage mapping has not been
  bench-verified against a controlled discharge.
- Command failures follow one policy for every control: the library waits for the
  echo and raises `TP25CommandError` on timeout; the integration logs the failure
  and raises `HomeAssistantError` to the caller. It does not optimistically change
  a displayed value, tear down the connection, or retry automatically — a retry
  could duplicate a command that actually arrived. The user can retry the action.
  Background re-pushes from the options store log a warning instead, since there
  is no service caller to report the error to.
- The alarm-ringing binary sensor follows a bit in the hub's temperature stream,
  not a device event. It is `unknown` before the first frame. Silencing the alarm
  clears the bit on the next stream interval (about 1.5 s); the sensor does not
  say which probe caused the alarm. Buzzer mute is a different setting and is
  not yet exposed as an entity.

## Development

```shell
python3 -m pip install -r requirements_test.txt
python3 -m pytest
```

Lint with `ruff check .` and `ruff format --check .`; the same checks run in CI
alongside hassfest and HACS validation.

## License

MIT — see [LICENSE](LICENSE).
