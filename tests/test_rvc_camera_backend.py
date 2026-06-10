from __future__ import annotations

from pathlib import Path

from welding_app.backend.hardware.backends.rvc_camera import RvcCameraBackend


class FakeDeviceInfo:
    name = "Fake RVC-M"
    serialNumber = "RVC001"


class FakeDevice:
    def GetDeviceInfo(self):
        return True, FakeDeviceInfo()


class FakeSize:
    width = 2
    height = 2


class FakePointMap:
    def IsValid(self):
        return True

    def Save(self, filename, unit, _is_binary):
        Path(filename).write_text(
            "\n".join(
                (
                    "ply",
                    "format ascii 1.0",
                    "element vertex 2",
                    "property float x",
                    "property float y",
                    "property float z",
                    "property uchar red",
                    "property uchar green",
                    "property uchar blue",
                    "end_header",
                    "1 2 3 255 0 0",
                    "4 5 6 0 255 0",
                )
            ),
            encoding="utf-8",
        )
        return True

    def GetSize(self):
        return FakeSize()


class FakeDepthMap:
    def IsValid(self):
        return True

    def SaveDepthMap(self, filename, _normalize):
        Path(filename).write_text("depth", encoding="utf-8")
        return True


class FakeImage:
    def __init__(self, name="image"):
        self.name = name

    def IsValid(self):
        return True

    def SaveImage(self, filename):
        Path(filename).write_text(self.name, encoding="utf-8")
        return True


class FakeOptions:
    def __init__(self):
        self.capture_mode = "normal"
        self.exposure_time_3d = 11
        self.exposure_time_2d = 11
        self.projector_brightness = 240
        self.projector_color = "blue"
        self.hdr_exposure_times = 0
        self.gamma_3d = 1.0
        self.gamma_2d = 1.0
        self.light_contrast_threshold = 3
        self.use_projector_capturing_2d_image = True
        self.transform_to_camera = "left"
        self.correspond2d = False
        self.noise_removal_distance = 0.0
        self.noise_removal_point_number = 40
        self.use_auto_noise_removal = True
        self.use_auto_bilateral_filter = True
        self.bilateral_filter_kernal_size = 0
        self.bilateral_filter_depth_sigma = 0.0
        self.bilateral_filter_space_sigma = 0.0
        self.smoothness = "off"
        self.calc_normal = False
        self.calc_normal_radius = 5
        self.pointcloud_completion = False
        self.reflection_filter_threshold = 0
        self.edge_noise_reduction_threshold = 2
        self.line_scanner_min_distance = 0
        self.line_scanner_max_distance = 0
        self.line_scanner_brightness_threshold = 5
        self.loaded_profile = False


class FakeX2:
    instances = []

    @classmethod
    def Create(cls, device):
        return cls(device)

    def __init__(self, device):
        self.device = device
        self.opened = False
        self.cover_status = "closed"
        self.open_cover_calls = 0
        self.close_cover_calls = 0
        self.reset_cover_calls = 0
        self.capture_calls = 0
        FakeX2.instances.append(self)

    def IsValid(self):
        return True

    def Open(self):
        self.opened = True
        return True

    def Close(self):
        self.opened = False

    def IsOpen(self):
        return self.opened

    def LoadCaptureOptionParameters(self):
        opts = FakeOptions()
        opts.capture_mode = "robust"
        opts.loaded_profile = True
        return True, opts

    def OpenProtectiveCover(self):
        self.open_cover_calls += 1
        self.cover_status = "open"
        return True

    def CloseProtectiveCover(self):
        self.close_cover_calls += 1
        self.cover_status = "closed"
        return True

    def ResetProtectiveCover(self):
        self.reset_cover_calls += 1
        self.cover_status = "closed"
        return True

    def GetProtectiveCoverStatus(self):
        return True, self.cover_status

    def Capture(self, options):
        self.capture_calls += 1
        return True

    def Capture2D(self, camera_id, options=None):
        return True

    def GetImage(self, camera_id):
        return FakeImage(str(camera_id))

    def GetPointMap(self):
        return FakePointMap()

    def GetDepthMap(self):
        return FakeDepthMap()


class FakeRvcSdk:
    All = object()
    Millimeter = object()
    CaptureMode_Fast = "fast"
    CaptureMode_Normal = "normal"
    CaptureMode_Ultra = "ultra"
    CaptureMode_Robust = "robust"
    CaptureMode_AntiInterReflection = "anti"
    CaptureMode_SwingLineScan = "swing"
    CaptureMode_FixedLineScan = "fixed"
    CaptureMode_LineArrayShift = "line_shift"
    ProjectorColor_None = "none"
    ProjectorColor_Red = "red"
    ProjectorColor_Green = "green"
    ProjectorColor_Blue = "blue"
    ProjectorColor_White = "white"
    SmoothnessLevel_Off = "off"
    SmoothnessLevel_Weak = "weak"
    SmoothnessLevel_Normal = "smooth_normal"
    SmoothnessLevel_Strong = "strong"
    CameraID_Left = "left"
    CameraID_Right = "right"
    CameraID_Both = "both"
    X2 = FakeX2
    X2_CaptureOptions = FakeOptions

    def __init__(self):
        self.inited = False
        self.shutdown = False
        self.devices = [FakeDevice()]

    def SystemInit(self):
        self.inited = True
        return True

    def SystemIsInited(self):
        return self.inited

    def SystemShutdown(self):
        self.shutdown = True
        self.inited = False

    def SystemListDevices(self, _device_type):
        return len(self.devices), self.devices

    def GetLastError(self):
        return 0

    def GetLastErrorMessage(self):
        return ""


def test_rvc_backend_connects_captures_pcd_and_disconnects_cleanly(tmp_path):
    sdk = FakeRvcSdk()
    backend = RvcCameraBackend(sdk=sdk)

    backend.connect()
    assert backend.is_connected()
    assert "Fake RVC-M" in backend.last_connected_endpoint
    camera = FakeX2.instances[-1]
    assert camera.open_cover_calls == 1

    backend.set_parameter_values({"projector_brightness": 128, "capture_mode": "robust"})
    out = backend.capture_point_cloud_pcd(tmp_path / "capture.pcd")

    text = out.read_text(encoding="utf-8")
    assert "FIELDS x y z rgb" in text
    assert "POINTS 2" in text
    assert camera.capture_calls == 1

    backend.disconnect()
    assert not backend.is_connected()
    assert camera.close_cover_calls == 1
    assert not camera.opened
    assert sdk.shutdown


def test_rvc_backend_coerces_integer_sdk_options() -> None:
    sdk = FakeRvcSdk()
    backend = RvcCameraBackend(sdk=sdk)
    backend.connect()

    backend.set_parameter_values({"exposure_time_3d": 11.0, "exposure_time_2d": 12.0})

    camera_options = backend._options
    assert isinstance(camera_options.exposure_time_3d, int)
    assert isinstance(camera_options.exposure_time_2d, int)


def test_rvc_backend_exposes_extended_rvc_capture_options() -> None:
    backend = RvcCameraBackend(sdk=FakeRvcSdk())
    backend.connect()

    keys = {spec.key for spec in backend.parameter_specs()}

    for key in (
        "capture_mode",
        "projector_color",
        "hdr_exposure_times",
        "gamma_3d",
        "gamma_2d",
        "light_contrast_threshold",
        "use_projector_capturing_2d_image",
        "transform_to_camera",
        "correspond2d",
        "noise_removal_distance",
        "noise_removal_point_number",
        "use_auto_noise_removal",
        "use_auto_bilateral_filter",
        "bilateral_filter_kernal_size",
        "bilateral_filter_depth_sigma",
        "bilateral_filter_space_sigma",
        "smoothness",
        "calc_normal",
        "calc_normal_radius",
        "pointcloud_completion",
        "reflection_filter_threshold",
        "edge_noise_reduction_threshold",
        "line_scanner_min_distance",
        "line_scanner_max_distance",
        "line_scanner_brightness_threshold",
    ):
        assert key in keys


def test_rvc_backend_exposes_and_runs_protective_cover_actions() -> None:
    backend = RvcCameraBackend(sdk=FakeRvcSdk())
    backend.connect()
    camera = FakeX2.instances[-1]

    actions = {action.key: action for action in backend.action_specs()}

    assert set(actions) == {
        "toggle_protective_cover",
        "reset_protective_cover",
    }
    backend.run_action("toggle_protective_cover")
    backend.run_action("toggle_protective_cover")
    backend.run_action("reset_protective_cover")

    assert camera.close_cover_calls == 1
    assert camera.open_cover_calls == 2
    assert camera.reset_cover_calls == 1


def test_rvc_backend_uses_ultra_as_legacy_default_mode() -> None:
    class DefaultNormalOptions(FakeOptions):
        def __init__(self):
            super().__init__()
            self.capture_mode = "normal"

    class DefaultNormalX2(FakeX2):
        @classmethod
        def Create(cls, device):
            return cls(device)

        def LoadCaptureOptionParameters(self):
            return True, DefaultNormalOptions()

    class DefaultNormalSdk(FakeRvcSdk):
        X2 = DefaultNormalX2

    backend = RvcCameraBackend(sdk=DefaultNormalSdk())

    backend.connect()

    assert backend._options.capture_mode == "ultra"


def test_rvc_backend_uses_legacy_fallback_when_initial_capture_fails(tmp_path) -> None:
    class ModeSensitiveX2(FakeX2):
        @classmethod
        def Create(cls, device):
            return cls(device)

        def Capture(self, options):
            self.capture_calls += 1
            if self.capture_calls == 1:
                raise RuntimeError("capture_mode[4] not support!")
            return options.capture_mode == "ultra"

    class ModeSensitiveSdk(FakeRvcSdk):
        X2 = ModeSensitiveX2

    sdk = ModeSensitiveSdk()
    backend = RvcCameraBackend(sdk=sdk)
    backend.connect()
    backend.set_parameter_values({"capture_mode": "ultra"})

    out = backend.capture_point_cloud_pcd(tmp_path / "capture.pcd")

    assert out.is_file()
    assert ModeSensitiveX2.instances[-1].capture_calls == 2
    assert backend._options.capture_mode == "ultra"


def test_rvc_backend_uses_clean_options_for_mode_retry(tmp_path) -> None:
    class LoadedOptionsSensitiveX2(FakeX2):
        @classmethod
        def Create(cls, device):
            return cls(device)

        def Capture(self, options):
            self.capture_calls += 1
            if getattr(options, "loaded_profile", False):
                raise RuntimeError("capture_mode[4] not support!")
            return options.capture_mode == "ultra"

    class LoadedOptionsSensitiveSdk(FakeRvcSdk):
        X2 = LoadedOptionsSensitiveX2

    sdk = LoadedOptionsSensitiveSdk()
    backend = RvcCameraBackend(sdk=sdk)
    backend.connect()
    backend.set_parameter_values({"capture_mode": "ultra", "projector_brightness": 180})

    out = backend.capture_point_cloud_pcd(tmp_path / "capture.pcd")

    assert out.is_file()
    assert LoadedOptionsSensitiveX2.instances[-1].capture_calls == 2
    assert backend._options.capture_mode == "ultra"
    assert backend._options.projector_brightness == 240


def test_rvc_backend_clean_retry_uses_safe_projector_color(tmp_path) -> None:
    class UnknownProjectorOptions(FakeOptions):
        def __init__(self):
            super().__init__()
            self.projector_color = "unknown"

    class ProjectorSensitiveX2(FakeX2):
        @classmethod
        def Create(cls, device):
            return cls(device)

        def LoadCaptureOptionParameters(self):
            opts = UnknownProjectorOptions()
            opts.capture_mode = "ultra"
            opts.loaded_profile = True
            return True, opts

        def Capture(self, options):
            self.capture_calls += 1
            if options.projector_color == "unknown":
                raise RuntimeError("UmcProjectorColor_Unknown")
            return options.capture_mode == "ultra" and options.projector_color == "blue"

    class ProjectorSensitiveSdk(FakeRvcSdk):
        CaptureMode_Robust = "robust"
        X2 = ProjectorSensitiveX2

    sdk = ProjectorSensitiveSdk()
    backend = RvcCameraBackend(sdk=sdk)
    backend.connect()

    out = backend.capture_point_cloud_pcd(tmp_path / "capture.pcd")

    assert out.is_file()
    assert backend._options.capture_mode == "ultra"
    assert backend._options.projector_color == "blue"


def test_rvc_backend_does_not_pollute_loaded_options_after_all_capture_attempts_fail(tmp_path) -> None:
    class FailingX2(FakeX2):
        @classmethod
        def Create(cls, device):
            return cls(device)

        def Capture(self, options):
            self.capture_calls += 1
            return False

    class FailingSdk(FakeRvcSdk):
        X2 = FailingX2

    sdk = FailingSdk()
    backend = RvcCameraBackend(sdk=sdk)
    backend.connect()
    original_options = backend._options
    original_mode = backend._options.capture_mode

    try:
        backend.capture_point_cloud_pcd(tmp_path / "capture.pcd")
    except Exception:
        pass

    assert backend._options is original_options
    assert backend._options.capture_mode == original_mode
