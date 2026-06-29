from __future__ import annotations

from welding_app.main_window import WeldingMainWindow


class _FakeTaskPanel:
    def checked_seam_ids(self) -> list[str]:
        return ["W0001"]


class _FakeLogPanel:
    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    def append_log(self, message: str, level: str = "INFO") -> None:
        self.messages.append((message, level))


class _FakeSimulationPanel:
    def __init__(self) -> None:
        self.statuses: list[str] = []

    def set_scene_status(self, status: str) -> None:
        self.statuses.append(status)


class _FakeStatusMonitor:
    def __init__(self) -> None:
        self.programs: list[str] = []

    def set_program(self, program: str) -> None:
        self.programs.append(program)


class _FakeSimView:
    def run_weld_line_preview(self, *_args, **_kwargs) -> bool:
        raise AssertionError("path planning should not be called")


def test_simulation_run_does_not_start_removed_weld_path_planning() -> None:
    window = WeldingMainWindow.__new__(WeldingMainWindow)
    window.task_panel = _FakeTaskPanel()
    window.log_panel = _FakeLogPanel()
    window.simulation_panel = _FakeSimulationPanel()
    window.status_monitor = _FakeStatusMonitor()
    window.sim_view = _FakeSimView()

    window._run_simulation_preview()

    assert any("焊缝路径规划功能已移除" in msg for msg, _level in window.log_panel.messages)
    assert window.simulation_panel.statuses[-1] == "路径规划已移除"
