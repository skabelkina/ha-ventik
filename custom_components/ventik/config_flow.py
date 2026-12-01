"""Config flow for the Ventmatika Ventik integration."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.modbus import async_get_temporary_unit
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.const import CONF_DEVICE, CONF_HOST, CONF_NAME, CONF_PORT, CONF_TYPE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    SerialPortSelector,
    TextSelector,
)
from modbus_connection import ModbusError, ModbusSerialParams
import voluptuous as vol

from .const import (
    CONF_BAUDRATE,
    CONF_UNIT_ID,
    CONF_VARIANT,
    CONNECTION_RTU_OVER_TCP,
    CONNECTION_SERIAL,
    DEFAULT_BAUDRATE,
    DEFAULT_NAME,
    DEFAULT_RTU_OVER_TCP_PORT,
    DEFAULT_SOCKET_BAUDRATE,
    DEFAULT_UNIT_ID,
    DOMAIN,
    LOGGER,
    SUPPORTED_BAUDRATES,
)
from .device import VentikDevice
from .protocol import VentikVariant


def _unit_id_selector() -> vol.All:
    return vol.All(
        NumberSelector(
            NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=1, max=247)
        ),
        vol.Coerce(int),
    )


def _port_selector() -> vol.All:
    return vol.All(
        NumberSelector(
            NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=1, max=65535)
        ),
        vol.Coerce(int),
    )


def _baudrate_selector() -> vol.All:
    return vol.All(
        SelectSelector(
            SelectSelectorConfig(
                options=[str(rate) for rate in SUPPORTED_BAUDRATES],
                mode=SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Coerce(int),
    )


def _variant_selector() -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=[variant.value for variant in VentikVariant],
            mode=SelectSelectorMode.DROPDOWN,
            translation_key=CONF_VARIANT,
        )
    )


SCHEMAS: dict[str, vol.Schema] = {
    CONNECTION_RTU_OVER_TCP: vol.Schema(
        {
            vol.Required(CONF_NAME, default=DEFAULT_NAME): TextSelector(),
            vol.Required(
                CONF_VARIANT, default=VentikVariant.ELECTRIC.value
            ): _variant_selector(),
            vol.Required(CONF_HOST): TextSelector(),
            vol.Required(
                CONF_PORT, default=DEFAULT_RTU_OVER_TCP_PORT
            ): _port_selector(),
            vol.Required(CONF_UNIT_ID, default=DEFAULT_UNIT_ID): _unit_id_selector(),
        }
    ),
    CONNECTION_SERIAL: vol.Schema(
        {
            vol.Required(CONF_NAME, default=DEFAULT_NAME): TextSelector(),
            vol.Required(
                CONF_VARIANT, default=VentikVariant.ELECTRIC.value
            ): _variant_selector(),
            vol.Required(CONF_DEVICE): SerialPortSelector(),
            vol.Required(
                CONF_BAUDRATE, default=str(DEFAULT_BAUDRATE)
            ): _baudrate_selector(),
            vol.Required(CONF_UNIT_ID, default=DEFAULT_UNIT_ID): _unit_id_selector(),
        }
    ),
}


def _normalize_host(host: str) -> str:
    """Strip whitespace and fold host to lower case without altering IPv6 scope."""
    address, separator, scope = host.strip().partition("%")
    return address.lower() + separator + scope


def _validate_and_normalize_input(
    connection_type: str, user_input: Mapping[str, Any]
) -> tuple[str, dict[str, Any], dict[str, str]]:
    """Validate user input and return ``(name, normalized_data, errors)``."""
    errors: dict[str, str] = {}
    name = str(user_input.get(CONF_NAME, "")).strip()
    if not name:
        errors[CONF_NAME] = "invalid_name"

    data: dict[str, Any] = {
        CONF_TYPE: connection_type,
        CONF_VARIANT: user_input[CONF_VARIANT],
        CONF_UNIT_ID: int(user_input[CONF_UNIT_ID]),
    }

    if connection_type == CONNECTION_SERIAL:
        device = str(user_input.get(CONF_DEVICE, "")).strip()
        if not device:
            errors[CONF_DEVICE] = "invalid_device"
        data[CONF_DEVICE] = device
        data[CONF_BAUDRATE] = int(user_input[CONF_BAUDRATE])
    else:
        host = _normalize_host(str(user_input.get(CONF_HOST, "")))
        if not host:
            errors[CONF_HOST] = "invalid_host"
        data[CONF_HOST] = host
        data[CONF_PORT] = int(user_input[CONF_PORT])

    return name, data, errors


def _suggested_values(
    connection_type: str,
    user_input: Mapping[str, Any] | None,
    reconfigure_entry: ConfigEntry[Any] | None,
) -> dict[str, Any] | None:
    """Build suggested form values for initial setup or reconfigure."""
    if user_input is not None:
        suggested = dict(user_input)
    elif reconfigure_entry is not None:
        suggested = {
            **reconfigure_entry.data,
            CONF_NAME: reconfigure_entry.title,
        }
    else:
        return None

    if connection_type == CONNECTION_SERIAL and CONF_BAUDRATE in suggested:
        suggested[CONF_BAUDRATE] = str(suggested[CONF_BAUDRATE])
    return suggested


def connection_params(data: Mapping[str, Any]) -> ModbusSerialParams:
    """Build ``modbus-connection`` transport parameters from config entry data."""
    if data[CONF_TYPE] == CONNECTION_SERIAL:
        return ModbusSerialParams(
            device=str(data[CONF_DEVICE]).strip(),
            baudrate=int(data[CONF_BAUDRATE]),
        )
    host = _normalize_host(str(data[CONF_HOST]))
    formatted_host = f"[{host}]" if ":" in host else host
    # Match homeassistant.components.modbus.connection._canonical so RTU-over-TCP
    # entries share the same underlying socket:// connection across integrations
    # without triggering ModbusTcpParams(framer="rtu") deprecation warnings.
    return ModbusSerialParams(
        device=f"socket://{formatted_host}:{data[CONF_PORT]}",
        baudrate=DEFAULT_SOCKET_BAUDRATE,
    )


def _entry_match_dict(data: Mapping[str, Any]) -> dict[str, Any]:
    """Return the connection fields that uniquely identify an existing config entry."""
    if data[CONF_TYPE] == CONNECTION_SERIAL:
        return {
            CONF_TYPE: CONNECTION_SERIAL,
            CONF_DEVICE: data[CONF_DEVICE],
            CONF_UNIT_ID: data[CONF_UNIT_ID],
        }
    return {
        CONF_TYPE: data[CONF_TYPE],
        CONF_HOST: data[CONF_HOST],
        CONF_PORT: data[CONF_PORT],
        CONF_UNIT_ID: data[CONF_UNIT_ID],
    }


class VentikConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the Ventmatika Ventik configuration and reconfiguration flows."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user choose the Modbus transport."""
        del user_input
        return self.async_show_menu(
            step_id="user",
            menu_options=[
                CONNECTION_RTU_OVER_TCP,
                CONNECTION_SERIAL,
            ],
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user choose the Modbus transport when reconfiguring."""
        del user_input
        return self.async_show_menu(
            step_id="user",
            menu_options=[
                CONNECTION_RTU_OVER_TCP,
                CONNECTION_SERIAL,
            ],
        )

    async def async_step_rtu_over_tcp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure a Ventik controller behind an RTU-over-TCP serial bridge."""
        return await self._async_step_connection(CONNECTION_RTU_OVER_TCP, user_input)

    async def async_step_serial(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure a Ventik controller connected via a local RS-485 serial port."""
        return await self._async_step_connection(CONNECTION_SERIAL, user_input)

    async def _async_step_connection(
        self,
        connection_type: str,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        """Validate connection details by probing the Ventik controller."""
        is_reconfigure = self.source == SOURCE_RECONFIGURE
        reconfigure_entry = self._get_reconfigure_entry() if is_reconfigure else None
        errors: dict[str, str] = {}
        description_placeholders: dict[str, str] = {}

        if user_input is not None:
            name, data, errors = _validate_and_normalize_input(
                connection_type, user_input
            )
            if not errors:
                self._async_abort_entries_match(_entry_match_dict(data))
                try:
                    await self._async_probe(data)
                except (ModbusError, HomeAssistantError) as err:
                    errors["base"] = "cannot_connect"
                    description_placeholders["error"] = str(err) or type(err).__name__
                except Exception:  # noqa: BLE001
                    LOGGER.exception("Unexpected error probing Ventik controller")
                    errors["base"] = "unknown"
                else:
                    if is_reconfigure and reconfigure_entry is not None:
                        return self.async_update_reload_and_abort(
                            reconfigure_entry,
                            title=name,
                            data=data,
                        )
                    return self.async_create_entry(
                        title=name,
                        data=data,
                    )

        return self.async_show_form(
            step_id=connection_type,
            data_schema=self.add_suggested_values_to_schema(
                SCHEMAS[connection_type],
                _suggested_values(connection_type, user_input, reconfigure_entry),
            ),
            errors=errors,
            description_placeholders=description_placeholders,
        )

    async def _async_probe(self, data: Mapping[str, Any]) -> VentikDevice:
        """Connect over a temporary shared unit and verify the controller answers."""
        async with async_get_temporary_unit(
            self.hass,
            connection_params(data),
            data[CONF_UNIT_ID],
        ) as unit:
            device = VentikDevice(unit, VentikVariant(data[CONF_VARIANT]))
            report = await device.async_update_readings()
            if not report.updated:
                first_error = next(iter(report.failed.values()), None)
                if first_error is not None:
                    raise first_error
                raise HomeAssistantError("No Ventik component answered")
            return device
