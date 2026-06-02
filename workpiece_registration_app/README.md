# Workpiece Registration App

This is a standalone point-cloud-to-STL workpiece registration tool. It is intentionally isolated from the main welding simulation application.

## Run

```powershell
conda create -n workpiece-registration python=3.11
conda activate workpiece-registration
pip install -r workpiece_registration_app\requirements.txt
python workpiece_registration_app\main.py
```

The main `robot-planning-sim` environment is not changed by this app.

## First Version Workflow

1. Load a captured point cloud (`.pcd` or `.ply`).
2. Load a workpiece STL model.
3. Sample points from the STL surface.
4. Run coarse registration.
5. Run fine ICP registration.
6. Review the transform and metrics.
7. Export `runtime/workpiece_registration/latest_workpiece_pose.json`.

The current welding simulation app should only consume the exported JSON result. Registration algorithms stay in this folder.
