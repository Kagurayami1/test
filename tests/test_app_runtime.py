import unittest

from welding_app.backend.hardware.app_runtime import (
    disconnect_persistent,
    peek_persistent_status,
)


class AppRuntimeTests(unittest.TestCase):
    def tearDown(self) -> None:
        disconnect_persistent()

    def test_peek_when_disconnected(self) -> None:
        disconnect_persistent()
        bundle = peek_persistent_status()
        self.assertFalse(bundle.robot.ok)
        self.assertFalse(bundle.camera.ok)


if __name__ == "__main__":
    unittest.main()
