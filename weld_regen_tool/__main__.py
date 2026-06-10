"""CLI: python -m weld_regen_tool --stl ... --welds ... --out ..."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from weld_regen_tool.regenerate import write_regenerated_outputs


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="从 STL 网格边邻接重新推断焊缝两侧面法向，生成新的 .welds.json",
    )
    parser.add_argument("--stl", type=Path, required=True, help="输入 STL 路径")
    parser.add_argument("--welds", type=Path, required=True, help="输入 .welds.json 路径")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("weld_regen_output"),
        help="输出目录（默认：项目根目录下 weld_regen_output）",
    )
    parser.add_argument(
        "--distance-tol-mm",
        type=float,
        default=2.0,
        help="焊缝折线与网格边匹配距离容差（mm）",
    )
    parser.add_argument(
        "--no-copy-stl",
        action="store_true",
        help="不复制 STL 到输出目录",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    stl_path = args.stl.resolve()
    welds_path = args.welds.resolve()
    out_dir = args.out.resolve()

    if not stl_path.is_file():
        print(f"STL 不存在：{stl_path}", file=sys.stderr)
        return 1
    if not welds_path.is_file():
        print(f"welds.json 不存在：{welds_path}", file=sys.stderr)
        return 1

    out_welds, out_report, summaries = write_regenerated_outputs(
        stl_path,
        welds_path,
        out_dir,
        distance_tol_mm=float(args.distance_tol_mm),
        copy_stl=not args.no_copy_stl,
    )

    accepted = sum(1 for s in summaries if s.status == "accepted")
    review = sum(1 for s in summaries if s.status == "needs_review")
    fixed = sum(1 for s in summaries if s.had_invalid_bisector and s.status == "accepted")

    print(f"已写入：{out_welds}")
    print(f"报告：{out_report}")
    print(f"焊缝 {len(summaries)} 条：accepted={accepted} needs_review={review} 修复原无效={fixed}")
    for summary in summaries:
        if summary.status != "accepted":
            print(f"  [{summary.weld_id}] {summary.status}: {summary.reason} (matches={summary.match_count})")
    return 0 if review == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
