from __future__ import annotations

import csv
import ipaddress
import json
import unittest
import sys
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class HardwareContractTests(unittest.TestCase):
    def test_virtual_input_provider_reads_the_same_canonical_lines(self):
        sys.path.insert(0, str(REPOSITORY_ROOT / 'sources/gar-tools/targets/linux-device/runtime/web-bridge'))
        from hardware_config import load_hardware_config
        configuration = load_hardware_config(REPOSITORY_ROOT/'hardware')
        with (REPOSITORY_ROOT/'hardware/gpio.csv').open(newline='') as stream:
            lines={row['name']:int(row['line']) for row in csv.DictReader(stream)}
        self.assertEqual(lines['encoder_a'],configuration.rotary.clock)
        self.assertEqual(lines['encoder_b'],configuration.rotary.data)
        self.assertEqual(lines['encoder_sw'],configuration.rotary.switch)
        self.assertEqual(lines['lcd_dc'],configuration.display_dc_line)

    def test_requirements_and_luckfox_binding_are_complete_and_neutral(self) -> None:
        hardware = REPOSITORY_ROOT / "hardware"
        sys.path.insert(0, str(REPOSITORY_ROOT / 'sources/gar-tools/composition'))
        from hardware_contract import from_manifest, derive
        capabilities = json.loads((REPOSITORY_ROOT / 'sources/gar-tools/targets/luckfox-rk3506/hardware/capabilities.json').read_text())
        requirements, binding = derive(from_manifest(REPOSITORY_ROOT), capabilities)
        self.assertFalse((hardware / 'binding.json').exists())
        self.assertFalse((hardware / 'requirements.json').exists())

        self.assertEqual({"schema_version", "product", "requirements"}, set(requirements))
        self.assertEqual(1, requirements["schema_version"])
        self.assertEqual("gar-stream-rx", requirements["product"])
        by_id = {requirement["id"]: requirement for requirement in requirements["requirements"]}
        self.assertEqual(
            {"display", "lcd-dc", "lcd-rst", "encoder-a", "encoder-b", "encoder-switch", "network"},
            set(by_id),
        )
        self.assertEqual(10000000, by_id["display"]["min_speed_hz"])
        self.assertEqual("ili9341_lcd", by_id["display"]["component"])
        self.assertEqual(
            {"ky040_encoder"},
            {by_id[name]["component"] for name in ("encoder-a", "encoder-b", "encoder-switch")},
        )
        self.assertTrue(all(item["required_drivers"] for item in by_id.values()))

        self.assertEqual(1, binding["schema_version"])
        self.assertEqual("gar-stream-rx", binding["product"])
        self.assertEqual("luckfox-rk3506", binding["target_id"])
        self.assertEqual(set(by_id), {item["requirement"] for item in binding["mappings"]})
        lines = {item["requirement"]: item["line"] for item in binding["mappings"] if "line" in item}
        self.assertEqual(
            {"lcd-dc": 3, "lcd-rst": 2, "encoder-a": 8, "encoder-b": 9, "encoder-switch": 10},
            lines,
        )
        self.assertEqual(
            ["15:RM_IO6:MOSI", "16:RM_IO5:MISO", "14:RM_IO7:SCLK", "17:RM_IO4:CS0"],
            binding["mappings"][0]["physical_pins"],
        )
        self.assertEqual("spi0", binding["mappings"][0]["pinmux"])

        def assert_no_machine_ip(value: object) -> None:
            if isinstance(value, str):
                with self.assertRaises(ValueError):
                    ipaddress.ip_address(value)
            elif isinstance(value, dict):
                for nested in value.values():
                    assert_no_machine_ip(nested)
            elif isinstance(value, list):
                for nested in value:
                    assert_no_machine_ip(nested)

        assert_no_machine_ip(binding)

    def test_common_csv_uses_the_documented_physical_lines_in_both_environments(self) -> None:
        with (REPOSITORY_ROOT / "hardware" / "gpio.csv").open(encoding="utf-8", newline="") as handle:
            gpio = {row["name"]: int(row["line"]) for row in csv.DictReader(handle)}

        self.assertEqual(
            {"encoder_a": 8, "encoder_b": 9, "encoder_sw": 10, "lcd_dc": 3, "lcd_rst": 2},
            gpio,
        )


if __name__ == "__main__":
    unittest.main()
