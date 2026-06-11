import math

from welding_app.backend.hardware.backends.rceshi_jaka_robot import RceshiJakaRobotBackend


class FakeJakaRobot:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def linear_move(self, *args):
        self.calls.append(("linear_move", args))
        return (0,)

    def motion_abort(self):
        self.calls.append(("motion_abort", ()))
        return (0,)


def test_move_tcp_pose_mm_deg_uses_linear_move_with_radian_orientation() -> None:
    backend = RceshiJakaRobotBackend()
    fake = FakeJakaRobot()
    backend._robot = fake

    backend.move_tcp_pose_mm_deg(
        (92.194, -532.580, 346.372, -178.192, 0.398, -91.758),
        speed_mm_s=50.0,
    )

    assert len(fake.calls) == 1
    method, args = fake.calls[0]
    assert method == "linear_move"
    pose, move_mode, is_block, speed = args
    assert pose[:3] == [92.194, -532.580, 346.372]
    assert pose[3:] == [
        math.radians(-178.192),
        math.radians(0.398),
        math.radians(-91.758),
    ]
    assert move_mode == 0
    assert is_block is False
    assert speed == 50.0


def test_emergency_stop_uses_motion_abort_first() -> None:
    backend = RceshiJakaRobotBackend()
    fake = FakeJakaRobot()
    backend._robot = fake

    backend.emergency_stop()

    assert fake.calls == [("motion_abort", ())]


def test_joint_command_limits_match_teach_pendant_values() -> None:
    backend = RceshiJakaRobotBackend()

    limits = backend.joint_command_limits_radians()

    assert limits is not None
    assert [(round(math.degrees(lo), 3), round(math.degrees(hi), 3)) for lo, hi in limits] == [
        (-360.0, 360.0),
        (-85.0, 265.0),
        (-175.0, 175.0),
        (-85.0, 265.0),
        (-360.0, 360.0),
        (-190.0, 10.0),
    ]
