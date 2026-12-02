<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/skabelkina/ha-ventik/main/custom_components/ventik/brand/dark_logo.png">
  <img alt="Ventmatika Ventik" src="https://raw.githubusercontent.com/skabelkina/ha-ventik/main/custom_components/ventik/brand/logo.png" width="220">
</picture>

# Ventmatika Ventik for Home Assistant

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=skabelkina&repository=ha-ventik&category=integration)
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ventik)

</div>

---

Home Assistant integration for **Ventmatika Ventik** supply-air HVAC controllers (`Ventik-6`, `Ventik-15`, and `Ventik-W`) over Modbus RTU.

Requires Home Assistant 2026.11+.

> [!NOTE]
> This is an unofficial community integration and is not affiliated with or endorsed by Ventmatika.

### Supported Controllers

| Model | Heater & Cooling | Features |
| --- | --- | --- |
| **Ventik-6 / Ventik-15** | Electric heater | Climate control, supply temperature, heater output, damper status, diagnostic alarms, PI & cooldown settings, restart |
| **Ventik-W** | Water heater + DX cooler | Same as Ventik-6/15 + outdoor & return water temperatures, EC fan output, water pump, DX cooling, freeze protection, motor & fan settings |

### Installation & Configuration

- **Marketplace / HACS**: click **Open Repository in Marketplace** above (or add `https://github.com/skabelkina/ha-ventik`), install, and restart HA.
- **Manual**: copy `custom_components/ventik` to `config/custom_components/ventik` and restart HA.
- **Setup**: click **Add Integration** above (or add **Ventmatika Ventik** under **Devices & services**):
  - **Modbus RTU over TCP**: host, port (default `4002`), unit ID (default `1`).
  - **Serial port**: serial device, baud rate (default `19200`), unit ID (default `1`).
  - Update settings or switch connection type anytime via **Reconfigure**.

### Entities

Polled every 10 s for readings and 60 s for settings. Entities depend on the selected model.

#### Enabled by default
- **Climate**: HVAC mode (`off` / `auto`), 3 fan speeds, target temperature (`0–30 °C`), live action
- **Sensors**: supply air temperature (`°C`), heater output (`%`); **Ventik-W**: outdoor & return water temperatures (`°C`), EC fan output (`%`)
- **Binary sensors**: supply damper, diagnostic alarms (fire, filter, overheat, low voltage, low supply temperature, sensor faults); **Ventik-W**: water pump, DX cooling, fan speed reduction, freeze protection
- **Configuration**: heater PI (`Kp` / `Ki`), fan cooldown delay (`Ventik-6/15`), restart button; **Ventik-W**: critical return water temperature, antifrost P-band, EC fan PI (`Kp` / `Ki`), automatic fan speed reduction, AC/EC fan motor type

<details>
<summary><strong>Disabled by default</strong></summary>

- **EC fan speed levels** (`%`, config): low, medium, and high (`20–100%`)

</details>

---

## Development

```bash
ruff check .
ruff format --check .
pytest --cov=custom_components.ventik --cov-report=term-missing
```

---

Licensed under the [Apache License 2.0](LICENSE).
