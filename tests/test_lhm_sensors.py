"""Testes do leitor local LHM: nenhum servidor/porta real é acessado."""
import json
import unittest
from unittest.mock import MagicMock, patch

import lhm_sensors


def cpu_tree():
    return {
        "Text": "ECHO",
        "Children": [
            {"Text": "NVIDIA GPU", "ImageURL": "images_icon/nvidia.png", "Children": [
                {"Type": "Temperature", "Text": "GPU Core",
                 "SensorId": "/gpu-nvidia/0/temperature/0", "Value": "83.0 °C"}
            ]},
            {"Text": "AMD Ryzen", "ImageURL": "images_icon/cpu.png",
             "HardwareId": "/amdcpu/0", "Children": [
                {"Text": "Temperatures", "Children": [
                    {"Type": "Temperature", "Text": "Core #1",
                     "SensorId": "/amdcpu/0/temperature/1", "Value": "61.2 °C"},
                    {"Type": "Temperature", "Text": "Core (Tctl/Tdie)",
                     "SensorId": "/amdcpu/0/temperature/2", "Value": "56,8 °C"},
                    {"Type": "Temperature", "Text": "CPU Package",
                     "SensorId": "/amdcpu/0/temperature/3", "Value": "57.4 °C"},
                ]}
            ]}
        ],
    }


class LibreHardwareMonitorTests(unittest.TestCase):
    def test_cpu_package_preferred_over_gpu_and_cores(self):
        sample = lhm_sensors.select_cpu_sensor(cpu_tree())
        self.assertEqual(sample, {
            "temperature_c": 57.4,
            "sensor": "CPU Package",
            "source": "Libre Hardware Monitor",
        })

    def test_amd_tctl_used_without_package(self):
        tree = cpu_tree()
        tree["Children"][1]["Children"][0]["Children"].pop()
        sample = lhm_sensors.select_cpu_sensor(tree)
        self.assertEqual(sample["temperature_c"], 56.8)
        self.assertEqual(sample["sensor"], "Core (Tctl/Tdie)")

    def test_gpu_only_never_masquerades_as_cpu(self):
        self.assertIsNone(lhm_sensors.select_cpu_sensor({
            "Children": [
                {"ImageURL": "images_icon/gpu.png", "Children": [
                    {"Type": "Temperature", "Text": "CPU Package",
                     "SensorId": "/gpu-nvidia/0/temperature/0", "Value": "80.0 °C"}
                ]}
            ]
        }))

    def test_raw_value_fallback_and_parent_cpu_icon(self):
        tree = {"Children": [
            {"ImageURL": "images_icon/cpu.png",
             "Text": "CPU", "Children": [
                 {"Type": "Temperature", "Text": "Core 1",
                  "Value": "N/A", "RawValue": 45.2}
             ]}
        ]}
        self.assertEqual(
            lhm_sensors.select_cpu_sensor(tree)["temperature_c"], 45.2
        )

    def test_fahrenheit_comma_and_invalid_temperature(self):
        self.assertEqual(lhm_sensors._temperature_c("122 °F"), 50.0)
        self.assertEqual(lhm_sensors._temperature_c("58,5 °C"), 58.5)
        for bad in ["70 °K", "N/A", -500, 400, float("inf"), True]:
            self.assertIsNone(lhm_sensors._temperature_c(bad))

    def test_corrupt_json_tree_does_not_crash(self):
        for data in [None, 5, [], "", {"Children": "not a list"}]:
            self.assertIsNone(lhm_sensors.select_cpu_sensor(data))

    def test_port_cannot_change_host_or_escape_range(self):
        with patch.dict(lhm_sensors.os.environ, {"PC_CONTROL_LHM_PORT": "8086"}):
            self.assertEqual(lhm_sensors._port(), 8086)
        for setting in ["localhost:8085", "0", "-1", "99999", "bad"]:
            with patch.dict(lhm_sensors.os.environ, {"PC_CONTROL_LHM_PORT": setting}):
                self.assertEqual(lhm_sensors._port(), 8085)

    def test_http_reads_only_fixed_loopback_json_path(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = json.dumps(cpu_tree()).encode("utf-8")
        connection = MagicMock()
        connection.getresponse.return_value = response
        with patch.object(lhm_sensors.sys, "platform", "win32"):
            with patch.dict(lhm_sensors.os.environ, {"PC_CONTROL_LHM_PORT": "8085"}):
                with patch("lhm_sensors.http.client.HTTPConnection",
                           return_value=connection) as factory:
                    sample = lhm_sensors.read_cpu_temperature()

        self.assertEqual(sample["temperature_c"], 57.4)
        factory.assert_called_once_with("127.0.0.1", 8085, timeout=1.8)
        connection.request.assert_called_once_with(
            "GET", "/data.json", headers={"Accept": "application/json"}
        )
        connection.close.assert_called_once()

    def test_http_errors_and_too_large_responses_are_unavailable(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"x" * (1024 * 1024 + 1)
        connection = MagicMock()
        connection.getresponse.return_value = response
        with patch.object(lhm_sensors.sys, "platform", "win32"):
            with patch("lhm_sensors.http.client.HTTPConnection",
                       return_value=connection):
                self.assertIsNone(lhm_sensors.read_cpu_temperature())
        connection.close.assert_called_once()

    def test_non_windows_does_not_connect(self):
        with patch.object(lhm_sensors.sys, "platform", "linux"):
            with patch("lhm_sensors.http.client.HTTPConnection") as factory:
                self.assertIsNone(lhm_sensors.read_cpu_temperature())
                factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
