from __future__ import annotations

from welding_app.config import (
    DEFAULT_DEVICE_MANAGEMENT_CAMERA_BACKEND,
    DEFAULT_HARDWARE_CAMERA_BACKEND,
)


def test_rvc_is_default_camera_backend() -> None:
    assert DEFAULT_HARDWARE_CAMERA_BACKEND == "rvc"
    assert DEFAULT_DEVICE_MANAGEMENT_CAMERA_BACKEND == "rvc"
