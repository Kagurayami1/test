"""Non-interactive checks for hardware probe bundle shape."""

from __future__ import annotations

import unittest

from welding_app.backend.hardware.status_probe import (
    HardwareProbeBundle,
    probe_hardware_bundle,
)
from welding_app.config import DEFAULT_HARDWARE_CAMERA_BACKEND, DEFAULT_HARDWARE_ROBOT_BACKEND


class StatusProbeTests(unittest.TestCase):
    def test_probe_bundle_shape(self) -> None:
        bundle = probe_hardware_bundle(
            robot_backend=DEFAULT_HARDWARE_ROBOT_BACKEND,
            camera_backend=DEFAULT_HARDWARE_CAMERA_BACKEND,
            robot_ip="192.168.254.254",
            camera_device_index=0,
        )
        self.assertIsInstance(bundle, HardwareProbeBundle)
        self.assertEqual(bundle.robot_backend, DEFAULT_HARDWARE_ROBOT_BACKEND)
        self.assertEqual(bundle.camera_backend, DEFAULT_HARDWARE_CAMERA_BACKEND)
        self.assertEqual(bundle.robot_ip, "192.168.254.254")
        self.assertEqual(bundle.camera_device_index, 0)
        self.assertIsInstance(bundle.robot.ok, bool)
        self.assertIsInstance(bundle.camera.ok, bool)
        self.assertIsInstance(bundle.bus_ok, bool)
        self.assertIsInstance(bundle.robot.endpoint, str)
        self.assertIsInstance(bundle.camera.endpoint, str)


if __name__ == "__main__":
    unittest.main()
