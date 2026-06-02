# Standalone Workpiece Registration App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a first offline version of an independent point-cloud-to-STL workpiece registration app under `workpiece_registration_app/`, plus a small result parser that lets the existing welding UI consume the exported pose JSON without importing registration dependencies.

**Architecture:** The new app is isolated in its own root-level folder with its own `requirements.txt`, package, widgets, services, and tests. Registration code stays out of `welding_app`; the existing welding UI only receives a validated result object from JSON and can later use that object to display the STL.

**Tech Stack:** Python 3.10+, NumPy, Open3D, PySide6, PyVista/PyVistaQt for the standalone app; current `welding_app` integration uses only standard library plus NumPy already present in the main environment.

---

## File Structure

Create:

- `workpiece_registration_app/README.md`: run instructions, dependency isolation notes, JSON export behavior.
- `workpiece_registration_app/requirements.txt`: standalone app dependencies only.
- `workpiece_registration_app/main.py`: entrypoint for the standalone app.
- `workpiece_registration_app/registration_app/__init__.py`: package marker.
- `workpiece_registration_app/registration_app/config.py`: app constants and default output path.
- `workpiece_registration_app/registration_app/models.py`: dataclasses for transforms, registration metrics, and exported workpiece pose.
- `workpiece_registration_app/registration_app/services/coordinate_transform.py`: matrix validation, Euler conversion, quaternion conversion, and point transform helpers.
- `workpiece_registration_app/registration_app/services/point_cloud_io.py`: point-cloud read/write helpers.
- `workpiece_registration_app/registration_app/services/stl_sampling.py`: STL mesh loading and surface sampling.
- `workpiece_registration_app/registration_app/services/registration_pipeline.py`: manual transform, FPFH coarse registration, ICP fine registration.
- `workpiece_registration_app/registration_app/services/result_exporter.py`: JSON serialization and validation.
- `workpiece_registration_app/registration_app/widgets/point_cloud_view.py`: PyVista widget for point cloud and STL display.
- `workpiece_registration_app/registration_app/widgets/registration_panel.py`: controls for imports, transforms, coarse/fine registration, export.
- `workpiece_registration_app/registration_app/widgets/result_panel.py`: metrics and matrix display.
- `workpiece_registration_app/registration_app/main_window.py`: standalone app window composition.
- `workpiece_registration_app/tests/test_coordinate_transform.py`: transform and quaternion tests.
- `workpiece_registration_app/tests/test_result_exporter.py`: JSON export/import tests.
- `workpiece_registration_app/tests/test_registration_pipeline_smoke.py`: synthetic point cloud registration smoke test.

Modify:

- `welding_app/io/workpiece_pose_result.py`: new lightweight parser for exported JSON.
- `tests/test_workpiece_pose_result.py`: tests for the existing app's parser.

Do not modify:

- `environment.yml`
- root `requirements.txt`
- root `pyproject.toml`
- root `main.py`
- existing `welding_app` launch path

## Task 1: Lightweight Result Schema

**Files:**

- Create: `workpiece_registration_app/registration_app/models.py`
- Create: `workpiece_registration_app/registration_app/services/coordinate_transform.py`
- Create: `workpiece_registration_app/registration_app/services/result_exporter.py`
- Create: `workpiece_registration_app/tests/test_coordinate_transform.py`
- Create: `workpiece_registration_app/tests/test_result_exporter.py`
- Create: `welding_app/io/workpiece_pose_result.py`
- Create: `tests/test_workpiece_pose_result.py`

- [ ] **Step 1: Write transform tests**

Create tests that verify 4x4 matrix validation, position extraction, and quaternion conversion:

```python
import numpy as np

from registration_app.services.coordinate_transform import (
    matrix_to_pos_quat_wxyz,
    validate_rigid_transform,
)


def test_validate_rigid_transform_accepts_identity():
    assert validate_rigid_transform(np.eye(4))


def test_validate_rigid_transform_rejects_bad_last_row():
    matrix = np.eye(4)
    matrix[3, 3] = 2.0
    assert not validate_rigid_transform(matrix)


def test_matrix_to_pos_quat_wxyz_identity():
    matrix = np.eye(4)
    matrix[:3, 3] = [1.0, 2.0, 3.0]
    pos, quat = matrix_to_pos_quat_wxyz(matrix)
    assert pos == [1.0, 2.0, 3.0]
    assert quat == [1.0, 0.0, 0.0, 0.0]
```

- [ ] **Step 2: Write JSON schema tests**

Create tests that export a pose result and verify the existing app can parse it without importing Open3D:

```python
from pathlib import Path

import numpy as np

from registration_app.models import RegistrationMetrics, WorkpiecePoseResult
from registration_app.services.result_exporter import save_pose_result
from welding_app.io.workpiece_pose_result import load_workpiece_pose_result


def test_save_and_load_pose_result(tmp_path: Path):
    stl = tmp_path / "part.stl"
    stl.write_text("solid part\nendsolid part\n", encoding="utf-8")
    result = WorkpiecePoseResult(
        workpiece_id="WPS-001",
        workpiece_name="part",
        stl_path=stl,
        transform_4x4=np.eye(4),
        metrics=RegistrationMetrics(
            coarse_method="manual",
            fine_method="icp_point_to_plane",
            fitness=1.0,
            rmse_mm=0.0,
            source_point_count=8,
            sampled_stl_point_count=8,
            duration_ms=10,
        ),
    )
    out = save_pose_result(result, tmp_path / "pose.json")
    loaded = load_workpiece_pose_result(out)
    assert loaded.workpiece_id == "WPS-001"
    assert loaded.frame == "robot_base"
    assert loaded.pos_mm == [0.0, 0.0, 0.0]
```

- [ ] **Step 3: Run tests and confirm failure**

Run:

```powershell
conda run -n robot-planning-sim python -m pytest workpiece_registration_app\tests\test_coordinate_transform.py workpiece_registration_app\tests\test_result_exporter.py tests\test_workpiece_pose_result.py -q
```

Expected: import errors because modules do not exist yet.

- [ ] **Step 4: Implement schema and parser**

Implement dataclasses, matrix validation, quaternion conversion, JSON writer, and the welding app parser.

- [ ] **Step 5: Run tests and confirm pass**

Run the same pytest command. Expected: all tests pass.

## Task 2: Standalone Service Layer

**Files:**

- Create: `workpiece_registration_app/registration_app/services/point_cloud_io.py`
- Create: `workpiece_registration_app/registration_app/services/stl_sampling.py`
- Create: `workpiece_registration_app/registration_app/services/registration_pipeline.py`
- Create: `workpiece_registration_app/tests/test_registration_pipeline_smoke.py`

- [ ] **Step 1: Write smoke test**

Create a synthetic cube point cloud, transform a copy, and verify ICP recovers a usable transform with low RMSE.

- [ ] **Step 2: Run smoke test and confirm failure**

Run:

```powershell
conda run -n robot-planning-sim python -m pytest workpiece_registration_app\tests\test_registration_pipeline_smoke.py -q
```

Expected: import errors because service modules do not exist yet.

- [ ] **Step 3: Implement services**

Use Open3D to read point clouds, load triangle meshes, sample STL surface points, estimate normals, and run ICP. Keep coarse registration optional and fall back to identity/manual seed when FPFH cannot find enough points.

- [ ] **Step 4: Run smoke test and confirm pass**

Run the same pytest command. Expected: smoke test passes.

## Task 3: Standalone UI Shell

**Files:**

- Create: `workpiece_registration_app/main.py`
- Create: `workpiece_registration_app/registration_app/config.py`
- Create: `workpiece_registration_app/registration_app/main_window.py`
- Create: `workpiece_registration_app/registration_app/widgets/point_cloud_view.py`
- Create: `workpiece_registration_app/registration_app/widgets/registration_panel.py`
- Create: `workpiece_registration_app/registration_app/widgets/result_panel.py`
- Create: `workpiece_registration_app/README.md`
- Create: `workpiece_registration_app/requirements.txt`

- [ ] **Step 1: Implement app shell**

Create a PySide6 main window with:

- Left panel: import point cloud, import STL, manual transform fields, run coarse registration, run fine registration, export result.
- Center: PyVista preview.
- Right/bottom panel: metrics, 4x4 matrix, export path.

- [ ] **Step 2: Connect service layer**

Wire buttons to the service modules. Long-running registration should run through a worker thread or a guarded synchronous path for first version. The UI must not write into `welding_app`.

- [ ] **Step 3: Add README and requirements**

Document:

```powershell
conda create -n workpiece-registration python=3.11
conda activate workpiece-registration
pip install -r workpiece_registration_app\requirements.txt
python workpiece_registration_app\main.py
```

- [ ] **Step 4: Run import verification**

Run:

```powershell
conda run -n robot-planning-sim python -m py_compile workpiece_registration_app\main.py workpiece_registration_app\registration_app\main_window.py
```

Expected: compile succeeds if dependencies are installed in the current env.

## Task 4: Existing UI Result Consumer

**Files:**

- Modify: `welding_app/views/simulation_view.py`
- Modify: `welding_app/widgets/simulation_panel.py`
- Modify: `welding_app/main_window.py`
- Test: `tests/test_workpiece_pose_result.py`

- [ ] **Step 1: Add minimal UI action**

Add a button or menu action named `加载配准工件` that reads a JSON result file.

- [ ] **Step 2: Load STL at runtime**

Use the existing STL/geometry display path if available. The existing app should only receive `stl_path`, `pos_mm`, `quat_wxyz`, and metrics from the parser.

- [ ] **Step 3: Add clear action**

Add `清除配准工件` if the existing 3D view can remove runtime STL actors safely.

- [ ] **Step 4: Verify no registration dependency entered `welding_app`**

Run:

```powershell
rg -n "open3d|registration_pipeline|FPFH|ICP|GICP|workpiece_registration_app" welding_app
```

Expected: no Open3D registration pipeline imports in `welding_app`; only parser/UI labels are allowed.

## Task 5: Full Verification

**Files:**

- All created and modified files.

- [ ] **Step 1: Run targeted tests**

```powershell
conda run -n robot-planning-sim python -m pytest workpiece_registration_app\tests tests\test_workpiece_pose_result.py tests\test_geometry_view.py -q
```

- [ ] **Step 2: Run parser isolation check**

```powershell
rg -n "open3d|registration_pipeline|FPFH|GICP" welding_app
```

Expected: no registration algorithm imports.

- [ ] **Step 3: Confirm root environment files unchanged**

```powershell
git diff -- environment.yml requirements.txt pyproject.toml main.py
```

Expected: empty diff.

- [ ] **Step 4: Commit**

```powershell
git add workpiece_registration_app welding_app\io\workpiece_pose_result.py tests\test_workpiece_pose_result.py
git commit -m "feat: add standalone workpiece registration app"
```
