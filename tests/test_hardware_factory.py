"""Factory registration and stub hardware backends."""

import unittest

from welding_app.backend.hardware import (
    HardwareSession,
    create_camera,
    create_robot,
    list_camera_backends,
    list_robot_backends,
)


class HardwareFactoryTests(unittest.TestCase):
    def test_builtin_backends_registered(self) -> None:
        keys = [k for k, _ in list_robot_backends()]
        self.assertIn("stub_robot", keys)
        self.assertIn("rceshi_jaka", keys)
        ckeys = [k for k, _ in list_camera_backends()]
        self.assertIn("stub_camera", ckeys)
        self.assertIn("rceshi_vsensor", ckeys)
        self.assertIn("rvc", ckeys)

    def test_hardware_session_lifecycle(self) -> None:
        session = HardwareSession.create(robot_backend="stub_robot", camera_backend="stub_camera")
        session.connect_all()
        self.assertTrue(session.robot.is_connected())
        self.assertTrue(session.camera.is_connected())
        session.disconnect_all()
        self.assertFalse(session.robot.is_connected())
        self.assertFalse(session.camera.is_connected())

    def test_create_robot_camera_directly(self) -> None:
        r = create_robot("stub_robot")
        c = create_camera("stub_camera")
        r.connect()
        self.assertEqual(r.get_tcp_pose().x, 0.0)
        r.disconnect()
        c.connect()
        c.disconnect()


if __name__ == "__main__":
    unittest.main()
