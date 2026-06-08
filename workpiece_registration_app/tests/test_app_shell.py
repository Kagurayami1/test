from __future__ import annotations

from registration_app.config import (
    DEFAULT_INITIAL_COARSE_MATRIX_DIR,
    DEFAULT_RESULT_PATH,
    DEFAULT_STL_DIR,
)


def test_default_result_path_is_runtime_registration_file() -> None:
    assert DEFAULT_RESULT_PATH.parts[-3:] == (
        "runtime",
        "workpiece_registration",
        "latest_workpiece_pose.json",
    )


def test_default_resource_selection_dirs_are_repository_relative() -> None:
    assert DEFAULT_STL_DIR.parts[-2:] == ("resources", "stl")
    assert DEFAULT_INITIAL_COARSE_MATRIX_DIR.parts[-2:] == ("resources", "recgtl")


def test_main_window_close_releases_persistent_hardware(monkeypatch) -> None:
    from registration_app import main_window as main_window_module
    from registration_app.main_window import MainWindow

    calls: list[str] = []
    monkeypatch.setattr(main_window_module, "shutdown_hardware", lambda: calls.append("released"))

    MainWindow._release_hardware_for_shutdown()

    assert calls == ["released"]
