"""Constants for the Ventik integration."""

from __future__ import annotations

import logging

DOMAIN = "ventik"
MANUFACTURER = "Ventmatika"
LOGGER = logging.getLogger(__package__)

CONF_BAUDRATE = "baudrate"
CONF_UNIT_ID = "unit_id"
CONF_VARIANT = "variant"

CONNECTION_RTU_OVER_TCP = "rtu_over_tcp"
CONNECTION_SERIAL = "serial"

DEFAULT_NAME = "Ventik"
DEFAULT_RTU_OVER_TCP_PORT = 4002
DEFAULT_BAUDRATE = 19200
DEFAULT_SOCKET_BAUDRATE = 115200
DEFAULT_UNIT_ID = 1
SUPPORTED_BAUDRATES: tuple[int, ...] = (
    1200,
    2400,
    4800,
    9600,
    19200,
    38400,
    57600,
    115200,
)

SCAN_INTERVAL = 10
SETTINGS_SCAN_INTERVAL = 60
