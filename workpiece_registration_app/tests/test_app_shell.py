from __future__ import annotations

from registration_app.config import DEFAULT_RESULT_PATH


def test_default_result_path_is_runtime_registration_file() -> None:
    assert DEFAULT_RESULT_PATH.parts[-3:] == (
        "runtime",
        "workpiece_registration",
        "latest_workpiece_pose.json",
    )
