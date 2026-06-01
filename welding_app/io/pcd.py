from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class PcdCloud:
    points: np.ndarray
    colors: np.ndarray | None = None


def _parse_header(lines: list[str]) -> dict[str, list[str]]:
    header: dict[str, list[str]] = {}
    for line in lines:
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if parts:
            header[parts[0].upper()] = parts[1:]
    return header


def _dtype_from_header(fields: list[str], sizes: list[int], types: list[str]) -> np.dtype:
    dtypes = []
    for field, size, typ in zip(fields, sizes, types):
        if typ == "F":
            dt = {4: "f4", 8: "f8"}.get(size)
        elif typ == "I":
            dt = {1: "i1", 2: "i2", 4: "i4", 8: "i8"}.get(size)
        elif typ == "U":
            dt = {1: "u1", 2: "u2", 4: "u4", 8: "u8"}.get(size)
        else:
            dt = None
        if dt is None:
            raise ValueError(f"Unsupported PCD field type: {field} {typ}{size}")
        dtypes.append((field, np.dtype(dt)))
    return np.dtype(dtypes)


def _decode_rgb(values: np.ndarray) -> np.ndarray:
    if values.dtype.kind == "f":
        packed = values.view(np.uint32)
    else:
        packed = values.astype(np.uint32, copy=False)
    r = (packed >> 16) & 255
    g = (packed >> 8) & 255
    b = packed & 255
    return np.column_stack([r, g, b]).astype(np.uint8)


def read_pcd(path: str | Path, *, max_points: int = 600_000) -> PcdCloud:
    cap = int(max_points)
    data = Path(path).read_bytes()
    marker = b"\nDATA "
    idx = data.find(marker)
    if idx < 0:
        if data.startswith(b"DATA "):
            idx = 0
        else:
            raise ValueError("Invalid PCD: DATA line not found")

    header_end = data.find(b"\n", idx + 1)
    if header_end < 0:
        raise ValueError("Invalid PCD: truncated DATA line")

    header_text = data[: header_end + 1].decode("utf-8", errors="ignore")
    header_lines = [line.strip() for line in header_text.splitlines()]
    header = _parse_header(header_lines)

    fields = header.get("FIELDS") or header.get("FIELD")
    if not fields:
        raise ValueError("Invalid PCD: missing FIELDS")
    sizes = [int(v) for v in header.get("SIZE", ["4"] * len(fields))]
    types = header.get("TYPE", ["F"] * len(fields))
    points_count = int(header.get("POINTS", header.get("WIDTH", ["0"]))[0])
    data_kind = header.get("DATA", ["ascii"])[0].lower()
    payload = data[header_end + 1 :]

    if data_kind == "ascii":
        lines = payload.decode("utf-8", errors="ignore").splitlines()
        if cap > 0 and len(lines) > cap:
            step = max(1, len(lines) // cap)
            lines = lines[::step]
        arr = np.loadtxt(lines, dtype=np.float64)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        field_index = {name: i for i, name in enumerate(fields)}
        points = arr[:, [field_index["x"], field_index["y"], field_index["z"]]].astype(np.float64)
        colors = None
        if "rgb" in field_index:
            rgb_index = field_index["rgb"]
            rgb_type = types[rgb_index] if rgb_index < len(types) else "F"
            if rgb_type in ("U", "I"):
                colors = _decode_rgb(arr[:, rgb_index].astype(np.uint32))
            else:
                colors = _decode_rgb(arr[:, rgb_index].astype(np.float32))
    elif data_kind == "binary":
        dtype = _dtype_from_header(fields, sizes, types)
        arr = np.frombuffer(payload, dtype=dtype, count=points_count)
        points = np.column_stack([arr["x"], arr["y"], arr["z"]]).astype(np.float64)
        colors = _decode_rgb(arr["rgb"]) if "rgb" in fields else None
    else:
        raise ValueError(f"Unsupported PCD DATA type: {data_kind}")

    if cap > 0 and len(points) > cap:
        step = int(np.ceil(len(points) / cap))
        points = points[::step]
        if colors is not None:
            colors = colors[::step]
    return PcdCloud(points=points, colors=colors)


def subsample_pcd_cloud(
    cloud: PcdCloud,
    max_points: int,
    *,
    seed: int | None = None,
) -> PcdCloud:
    """Uniformly subsample a cloud (random, better coverage than stride for display)."""
    n = int(len(cloud.points))
    cap = int(max_points)
    if cap <= 0 or n <= cap:
        return cloud
    rng = np.random.default_rng(seed)
    idx = np.sort(rng.choice(n, size=cap, replace=False))
    points = cloud.points[idx]
    colors = None
    if cloud.colors is not None and len(cloud.colors) == n:
        colors = cloud.colors[idx]
    return PcdCloud(points=points, colors=colors)
