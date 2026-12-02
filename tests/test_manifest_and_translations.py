"""Static integrity checks for manifest, HACS config, translations, icons, and brand assets."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
import struct

from homeassistant.const import Platform
from modbus_connection.mock import MockModbusUnit

from custom_components.ventik import PLATFORMS
from custom_components.ventik.binary_sensor import _build_descriptions
from custom_components.ventik.button import RESET_BUTTON
from custom_components.ventik.device import VentikDevice
from custom_components.ventik.number import NUMBER_DESCRIPTIONS
from custom_components.ventik.protocol import VentikVariant
from custom_components.ventik.select import FAN_TYPE_SELECT
from custom_components.ventik.sensor import SENSOR_DESCRIPTIONS
from custom_components.ventik.switch import FAN_LOW_SWITCH

REPO_ROOT = Path(__file__).resolve().parent.parent
COMPONENT_DIR = REPO_ROOT / "custom_components" / "ventik"


def test_manifest_and_hacs_json() -> None:
    manifest = json.loads((COMPONENT_DIR / "manifest.json").read_text(encoding="utf-8"))
    keys = list(manifest.keys())
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:])
    assert manifest["domain"] == "ventik"
    assert manifest["name"] == "Ventmatika Ventik"
    assert manifest["categories"] == ["climate.fans_ventilation"]
    assert manifest["config_flow"] is True
    assert manifest["integration_type"] == "device"
    assert manifest["iot_class"] == "local_polling"
    assert "modbus" in manifest["dependencies"]
    assert not (COMPONENT_DIR / "strings.json").exists()

    hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["name"] == "Ventmatika Ventik"
    assert hacs["homeassistant"] == "2026.11.0"


def test_translations_and_icons_cover_all_entity_descriptions(
    mock_modbus_unit: MockModbusUnit,
) -> None:
    en = json.loads(
        (COMPONENT_DIR / "translations" / "en.json").read_text(encoding="utf-8")
    )
    icons = json.loads((COMPONENT_DIR / "icons.json").read_text(encoding="utf-8"))
    entities = en["entity"]

    sensor_keys = {d.translation_key for d in SENSOR_DESCRIPTIONS}
    number_keys = {d.translation_key for d in NUMBER_DESCRIPTIONS}
    button_keys = {RESET_BUTTON.translation_key}
    switch_keys = {FAN_LOW_SWITCH.translation_key}
    select_keys = {FAN_TYPE_SELECT.translation_key}

    water_device = VentikDevice(mock_modbus_unit, VentikVariant.WATER)
    binary_keys = {d.translation_key for d in _build_descriptions(water_device)}

    assert sensor_keys == set(entities["sensor"].keys())
    assert number_keys == set(entities["number"].keys())
    assert button_keys == set(entities["button"].keys())
    assert switch_keys == set(entities["switch"].keys())
    assert select_keys == set(entities["select"].keys())
    assert binary_keys == set(entities["binary_sensor"].keys())
    assert set(en["selector"]["variant"]["options"].keys()) == {
        variant.value for variant in VentikVariant
    }

    icon_entities = icons["entity"]
    assert set(icon_entities["sensor"].keys()).issubset(sensor_keys)
    assert set(icon_entities["binary_sensor"].keys()).issubset(binary_keys)
    assert set(icon_entities["number"].keys()).issubset(number_keys)
    assert set(icon_entities["select"].keys()).issubset(select_keys)
    assert set(icon_entities["switch"].keys()).issubset(switch_keys)


def _read_png_info(path: Path) -> tuple[int, int, int]:
    """Return ``(width, height, color_type)`` from a PNG IHDR chunk."""
    raw = path.read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"{path.name} is not a valid PNG"
    assert raw[12:16] == b"IHDR", f"{path.name} missing IHDR chunk"
    width, height = struct.unpack(">II", raw[16:24])
    color_type = raw[25]
    return width, height, color_type


def test_brand_assets() -> None:
    """Verify local brand/ icons and logos comply with HA 2026.3+ specs."""
    assert not (REPO_ROOT / "custom_components" / "brand").exists()
    brand_dir = COMPONENT_DIR / "brand"
    assert brand_dir.is_dir()

    for name, expected_size in (
        ("icon.png", 256),
        ("dark_icon.png", 256),
        ("icon@2x.png", 512),
        ("dark_icon@2x.png", 512),
    ):
        w, h, color_type = _read_png_info(brand_dir / name)
        assert (w, h) == (expected_size, expected_size)
        assert color_type == 6  # RGBA (transparent background)

    logo_w, logo_h, logo_ct = _read_png_info(brand_dir / "logo.png")
    assert logo_ct == 6
    assert logo_w > logo_h
    assert 128 <= min(logo_w, logo_h) <= 256

    assert _read_png_info(brand_dir / "dark_logo.png") == (logo_w, logo_h, 6)

    for name in ("logo@2x.png", "dark_logo@2x.png"):
        w2, h2, ct2 = _read_png_info(brand_dir / name)
        assert ct2 == 6
        assert (w2, h2) == (logo_w * 2, logo_h * 2)
        assert 256 <= min(w2, h2) <= 512


def test_platforms_declare_parallel_updates() -> None:
    read_only = {Platform.BINARY_SENSOR, Platform.SENSOR}
    for platform in PLATFORMS:
        module = importlib.import_module(f"custom_components.ventik.{platform.value}")
        expected = 0 if platform in read_only else 1
        assert getattr(module, "PARALLEL_UPDATES", None) == expected
