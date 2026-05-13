"""Hardware layer errors (robots, cameras, and future peripherals)."""


class HardwareError(RuntimeError):
    """Base class for hardware / driver failures."""


class BackendNotRegisteredError(HardwareError):
    def __init__(self, kind: str, *, family: str) -> None:
        super().__init__(f"未注册的{family}后端: {kind!r}")


class NotConnectedError(HardwareError):
    """Raised when an operation requires an active connection."""


class SDKNotIntegratedError(HardwareError):
    """Vendor SDK binaries or Python bindings are not wired for this backend yet."""
