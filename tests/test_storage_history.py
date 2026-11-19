"""Discos e histórico local: nenhuma leitura de conteúdo de arquivos."""
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import storage_status
import telemetry_history


class StorageTests(unittest.TestCase):
    def test_disks_return_only_sizes_and_bounded_labels(self):
        partitions=[SimpleNamespace(mountpoint="/",device="/dev/sda1")]
        usage=SimpleNamespace(total=100*1024**3, free=5*1024**3,
                              used=95*1024**3, percent=95)
        with patch("storage_status.psutil.disk_partitions", return_value=partitions):
            with patch("storage_status.psutil.disk_usage", return_value=usage):
                with patch.object(storage_status.os, "name", "posix"):
                    drives=storage_status.storage_snapshot()
        self.assertEqual(len(drives),1)
        self.assertTrue(drives[0]["warning"])
        self.assertEqual(drives[0]["free_gb"],5.0)
        self.assertNotIn("device",drives[0])


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.history=telemetry_history.TelemetryHistory(
            Path(self.dir.name)/"telemetry.sqlite3"
        )
        self.history.initialize()

    def tearDown(self):
        self.history.stop()
        self.dir.cleanup()

    def test_collects_only_bounded_numeric_metrics(self):
        gpu={"utilization_percent":47}
        temperature={"temperature_c":53.0}
        with patch("telemetry_history.psutil.cpu_percent",return_value=22.5):
            with patch("telemetry_history.psutil.virtual_memory",
                       return_value=SimpleNamespace(percent=62.1)):
                with patch("telemetry_history._gpu_snapshot",return_value=gpu):
                    with patch("telemetry_history.read_cpu_temperature",
                               return_value=temperature):
                        result=self.history.sample_once()
        self.assertEqual(set(result), {"timestamp","cpu","ram","gpu","cpu_temp"})
        self.assertEqual(result["cpu_temp"],53.0)
        points=self.history.history(6)
        self.assertEqual(len(points),1)
        self.assertEqual(points[0]["gpu"],47.0)

    def test_history_rejects_outside_24_hour_window(self):
        for hours in [-1,0,25,100]:
            with self.assertRaises(ValueError):
                self.history.history(hours)

    def test_history_limits_number_of_points(self):
        now=int(time.time())
        with self.history._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO telemetry VALUES (?,?,?,?,?)",
                [(now-400+i,float(i%100),40.0,None,None) for i in range(400)]
            )
        points=self.history.history(1)
        self.assertEqual(len(points),300)
        self.assertLessEqual(points[0]["timestamp"],points[-1]["timestamp"])


if __name__ == "__main__":
    unittest.main()
