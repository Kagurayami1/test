"""Hardware abstraction: robots, cameras, factory registration, session helpers."""

from .app_runtime import (
    disconnect_persistent_camera,
    disconnect_persistent_robot,
    disconnect_persistent,
    get_persistent_camera,
    get_persistent_robot,
    peek_persistent_status,
    persistent_connect,
    persistent_connect_camera,
    persistent_connect_robot,
)
from .backends import register_builtin_backends
from .exceptions import (
    BackendNotRegisteredError,
    HardwareError,
    NotConnectedError,
    SDKNotIntegratedError,
)
from .factories import (
    create_camera,
    create_robot,
    list_camera_backends,
    list_robot_backends,
    register_camera_backend,
    register_robot_backend,
)
from .native_env import prepend_bundle_search_path
from .probe_control import (
    periodic_hardware_probe_paused,
    pause_periodic_hardware_probe,
    resume_periodic_hardware_probe,
    suppress_periodic_hardware_probe,
)
from .service import HardwareSession
from .types import CameraConnectSpec, DeviceParameterSpec, Pose6, RobotConnectSpec

register_builtin_backends()

__all__ = [
    "persistent_connect",
    "persistent_connect_robot",
    "persistent_connect_camera",
    "disconnect_persistent",
    "disconnect_persistent_robot",
    "disconnect_persistent_camera",
    "get_persistent_robot",
    "get_persistent_camera",
    "peek_persistent_status",
    "HardwareError",
    "BackendNotRegisteredError",
    "NotConnectedError",
    "SDKNotIntegratedError",
    "RobotConnectSpec",
    "CameraConnectSpec",
    "Pose6",
    "DeviceParameterSpec",
    "create_robot",
    "create_camera",
    "register_robot_backend",
    "register_camera_backend",
    "list_robot_backends",
    "list_camera_backends",
    "HardwareSession",
    "register_builtin_backends",
    "prepend_bundle_search_path",
    "periodic_hardware_probe_paused",
    "pause_periodic_hardware_probe",
    "resume_periodic_hardware_probe",
    "suppress_periodic_hardware_probe",
]
