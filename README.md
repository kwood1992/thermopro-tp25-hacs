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
Celsius; the display unit changes only what the hub's screen shows. The
early-warning offset is different: it is HA-only, never written to the hub, and
applies to every MEAT probe.

On each connect Home Assistant reads all four stored probe profiles. While the
options store is empty the hub's profiles are shown as-is and never rewritten;
once options are saved, HA re-pushes its desired settings over any drift and
reads them back again to confirm. A failed read is logged and leaves the
affected entities unknown.

## Entities

| Entity | Unit | Notes |
| --- | --- | --- |
| `sensor.thermopro_tp25_probe_1` … `_probe_4` | °C | One per probe, 1-based to match the hub's labelling |
| `sensor.thermopro_tp25_battery` | % | Hub battery |
| `binary_sensor.thermopro_tp25_alarm_ringing` | — | The alarm bit from the hub's stream, with no per-probe attribution |
| `binary_sensor.thermopro_tp25_connected` | — | BLE link state: unknown before the first connect, then on/off |
| `button.thermopro_tp25_silence_alarm` | — | Silences the hub's current alarm with `0x27` |
| `select.thermopro_tp25_probe_1_mode` … `_probe_4_mode` | — | `NONE`, `MEAT` or `AMBIENT`; each change writes a whole `0x23` profile |
| `number.thermopro_tp25_probe_1_target` … `_probe_4_target` | °C | MEAT target; always Celsius, never converted from the display unit |
| `number.thermopro_tp25_probe_1_high` / `_low` … `_probe_4_low` | °C | Ambient bounds; always Celsius, never converted from the display unit |
| `number.thermopro_tp25_pre_alarm_offset` | °C | One HA-only offset for all MEAT probes; never written to the hub |
| `binary_sensor.thermopro_tp25_probe_1_pre_alarm` … `_probe_4_pre_alarm` | — | HA-computed warning window; on from `target − offset` up to the target |
| `select.thermopro_tp25_display_unit` | — | Cosmetic hub C/F setting; sensor units stay °C |
| `switch.thermopro_tp25_hub_alarm_sound` | — | Hub buzzer: off mutes the sound, not alarm detection |

Sensors are unavailable while the link is down; the last value is kept and
restored when the hub reconnects.

Temperatures are always reported in Celsius — the hub's own display unit does
not change the sensor unit. HA converts temperature **sensor** states to the
unit system configured in Settings → General (or a per-entity override); that
conversion happens in HA's sensor state machine, not on the hub or in this
integration. Threshold **number** entities stay fixed to Celsius. The hub's
clock is set automatically from HA's local time on every connect; no clock
sensor or manual sync control is exposed because the hub has no command to read
its clock back.

## Notes

- Mode, target, threshold and display-unit entities start `unknown` until a value
  is saved or read back. An `unknown` value means HA has neither a desired value
  nor a successful read-back for that setting, not that the hub has no value.
  The pre-alarm offset and pre-alarm sensors start `unknown` until an offset, a
  MEAT target and a temperature reading are all available.
- Live testing showed that the app's pre-alarm offset is not a hub setting: the
  `0x24` profile holds only a MEAT target and slot B, and the hub does not alarm
  at `target − offset`. HA therefore computes the warning itself. A pre-alarm
  sensor is `on` while a MEAT probe is at or above `target − offset` but still
  below the target, then turns `off` when the hub's own target alarm takes over.
  The hub's buzzer does not sound early; use the pre-alarm sensor in an
  automation for the early notification.
- The hub's comparison against the written ambient low bound is not fully
  characterised — the app appears to write one tenth below the entered value.
  Do not treat the displayed low bound as an exact trip point; see
  [BLE #11](https://github.com/kwood1992/thermopro-tp25-ble/issues/11).
- Config-entry diagnostics show HA's saved desired settings next to the hub's
  last read-back profiles and status, with the MAC address redacted. A profile
  whose read failed is reported as `null` rather than a guessed value.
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
  say which probe caused the alarm. The hub alarm sound switch is the separate
  buzzer setting: turning it off mutes the hub's sound but the alarm bit can
  still rise. Its state comes from the `0x26` status read, so it is `unknown`
  until the first successful read after connect.

## Development

```shell
python3 -m pip install -r requirements_test.txt
python3 -m pytest
```

Lint with `ruff check .` and `ruff format --check .`; the same checks run in CI
alongside hassfest and HACS validation.

## License

MIT — see [LICENSE](LICENSE).
