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

## Step-by-Step Workflow

1. Load a captured point cloud (`.pcd` or `.ply`) — raw points only.
2. **Preprocess point cloud** — voxel downsample, plane removal, top layer extraction, outlier filter.
3. Load a workpiece STL model — path only, mesh preview.
4. **Sample STL** — surface points (top-face biased in top-down mode).
5. **Preprocess STL points** — downsample and outlier filter.
6. **Prepare registration data** — final alignment-ready point sets for both sides.
7. **Coarse registration** — feature matching / centroid alignment.
8. **Fine ICP registration** — multi-scale point-to-plane ICP.
9. Review the transform and metrics.
10. Export `runtime/workpiece_registration/latest_workpiece_pose.json`.

Heavy steps run in a background thread so the UI stays responsive. Complete each step in order before moving to the next.

The current welding simulation app should only consume the exported JSON result. Registration algorithms stay in this folder.
