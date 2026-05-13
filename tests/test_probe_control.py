import unittest

from welding_app.backend.hardware.probe_control import (
    pause_periodic_hardware_probe,
    periodic_hardware_probe_paused,
    resume_periodic_hardware_probe,
    suppress_periodic_hardware_probe,
)


class ProbeControlTests(unittest.TestCase):
    def tearDown(self) -> None:
        while periodic_hardware_probe_paused():
            resume_periodic_hardware_probe()

    def test_pause_depth(self) -> None:
        self.assertFalse(periodic_hardware_probe_paused())
        pause_periodic_hardware_probe()
        self.assertTrue(periodic_hardware_probe_paused())
        pause_periodic_hardware_probe()
        self.assertTrue(periodic_hardware_probe_paused())
        resume_periodic_hardware_probe()
        self.assertTrue(periodic_hardware_probe_paused())
        resume_periodic_hardware_probe()
        self.assertFalse(periodic_hardware_probe_paused())

    def test_context_manager_restores(self) -> None:
        with suppress_periodic_hardware_probe():
            self.assertTrue(periodic_hardware_probe_paused())
        self.assertFalse(periodic_hardware_probe_paused())


if __name__ == "__main__":
    unittest.main()
