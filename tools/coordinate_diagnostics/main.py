from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.coordinate_diagnostics.diagnostics import (
    diagnose_coordinate_chain,
    load_handeye_matrix,
    load_xyz_csv,
    parse_tcp,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Diagnose camera -> robot base coordinate chains.")
    parser.add_argument("--handeye", required=True, help="Path to EHMatrix.txt or a 4x4 hand-eye matrix.")
    parser.add_argument("--tcp", required=True, help="TCP pose: x,y,z,rx,ry,rz. Position mm.")
    parser.add_argument("--camera-points", required=True, help="CSV Nx3 points in camera coordinates, mm.")
    parser.add_argument("--base-points", required=True, help="CSV Nx3 reference points in robot base, mm.")
    parser.add_argument("--output-json", help="Optional JSON report path.")
    parser.add_argument("--top", type=int, default=8, help="Number of candidate rows to print.")
    args = parser.parse_args()

    report = diagnose_coordinate_chain(
        camera_points=load_xyz_csv(args.camera_points),
        base_points=load_xyz_csv(args.base_points),
        tcp_xyzrpy=parse_tcp(args.tcp),
        handeye_matrix=load_handeye_matrix(args.handeye),
    )

    if args.output_json:
        output = Path(args.output_json)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    print("Coordinate chain diagnosis")
    print(f"Best: {report.best.name}")
    print(f"RMSE: {report.best.rmse_mm:.6f} mm")
    print("")
    print("Top candidates:")
    print(f"{'rank':>4}  {'rmse_mm':>12}  {'max_mm':>12}  name")
    for index, candidate in enumerate(report.candidates[: max(1, int(args.top))], start=1):
        print(
            f"{index:>4}  {candidate.rmse_mm:>12.6f}  "
            f"{candidate.max_error_mm:>12.6f}  {candidate.name}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
