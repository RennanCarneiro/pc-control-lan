"""Testes determinísticos do monitoramento; não leem processos reais."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import monitoring


class FakeProcess:
    def __init__(self, name, cpu, mem_bytes):
        self.info = {"name": name, "memory_info": SimpleNamespace(rss=mem_bytes)}
        self._cpu = cpu

    def cpu_percent(self, interval=None):
        return self._cpu


class MonitoringTests(unittest.TestCase):
    def setUp(self):
        monitoring._NETWORK_LAST = None

    def tearDown(self):
        monitoring._NETWORK_LAST = None

    def test_network_delta_uses_elapsed_time_and_never_negative(self):
        counters = [
            SimpleNamespace(bytes_sent=1024, bytes_recv=2048),
            SimpleNamespace(bytes_sent=3072, bytes_recv=6144),
        ]
        with patch("monitoring.psutil.net_io_counters", side_effect=counters):
            with patch("monitoring.time.monotonic", side_effect=[10.0, 12.0]):
                first = monitoring._network_rates()
                second = monitoring._network_rates()
        self.assertIsNone(first["upload_kbps"])
        self.assertEqual(second, {"upload_kbps": 1.0, "download_kbps": 2.0})

    def test_top_processes_never_expose_pids_or_paths(self):
        processes = [
            FakeProcess("editor.exe", 28.5, 400 * 1024**2),
            FakeProcess("browser.exe", 13.0, 800 * 1024**2),
        ]
        with patch("monitoring.psutil.process_iter", return_value=processes):
            top = monitoring._top_processes()
        self.assertEqual(top["top_cpu"][0]["name"], "editor.exe")
        self.assertEqual(top["top_memory"][0]["name"], "browser.exe")
        self.assertEqual(set(top["top_cpu"][0]), {"name", "cpu_percent", "memory_mb"})

    def test_gpu_without_nvidia_smi_is_optional(self):
        with patch("monitoring.shutil.which", return_value=None):
            with patch("monitoring.Path.is_file", return_value=False):
                self.assertIsNone(monitoring._gpu_snapshot())

    def test_gpu_csv_snapshot(self):
        fake = SimpleNamespace(
            returncode=0, stdout="NVIDIA GPU, 45, 1024, 8192, 58\n"
        )
        with patch("monitoring.shutil.which", return_value="nvidia-smi"):
            with patch("monitoring.subprocess.run", return_value=fake) as run:
                result = monitoring._gpu_snapshot()
        self.assertEqual(result["name"], "NVIDIA GPU")
        self.assertEqual(result["utilization_percent"], 45.0)
        self.assertEqual(result["memory_used_mb"], 1024.0)
        self.assertEqual(result["temperature_c"], 58.0)
        self.assertEqual(run.call_args.kwargs["timeout"], 2.5)
        self.assertFalse(run.call_args.kwargs["shell"])

    def test_advanced_snapshot_prefers_libre_hardware_monitor(self):
        reading = {"temperature_c": 56.8, "sensor": "Core (Tctl/Tdie)",
                   "source": "Libre Hardware Monitor"}
        with patch("monitoring.read_cpu_temperature", return_value=reading):
            with patch("monitoring._system_temperature") as fallback:
                with patch("monitoring._network_rates", return_value={}):
                    with patch("monitoring._top_processes", return_value={}):
                        with patch("monitoring._gpu_snapshot", return_value=None):
                            snapshot = monitoring.advanced_snapshot()
        self.assertEqual(snapshot["cpu_temperature_c"], 56.8)
        self.assertEqual(snapshot["cpu_temperature_source"], "Libre Hardware Monitor")
        self.assertEqual(snapshot["cpu_temperature_sensor"], "Core (Tctl/Tdie)")
        fallback.assert_not_called()

    def test_advanced_snapshot_falls_back_without_lhm(self):
        with patch("monitoring.read_cpu_temperature", return_value=None):
            with patch("monitoring._system_temperature", return_value=47.1):
                with patch("monitoring._network_rates", return_value={}):
                    with patch("monitoring._top_processes", return_value={}):
                        with patch("monitoring._gpu_snapshot", return_value=None):
                            snapshot = monitoring.advanced_snapshot()
        self.assertEqual(snapshot["cpu_temperature_c"], 47.1)
        self.assertEqual(snapshot["cpu_temperature_source"], "Sistema")
        self.assertIsNone(snapshot["cpu_temperature_sensor"])

    def test_missing_cpu_temperature_is_reported_as_none(self):
        with patch.object(monitoring.psutil, "sensors_temperatures",
                          create=True, return_value={}):
            self.assertIsNone(monitoring._system_temperature())


if __name__ == "__main__":
    unittest.main()
