from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, TypeVar

from registration_app.services.point_cloud_filter import PointCloudFilterConfig


@dataclass
class FilterProfile:
    voxel_size_mm: float = 0.5
    nb_neighbors: int = 24
    std_ratio: float = 2.0
    max_points: int = 160_000
    remove_dominant_plane: bool = False
    plane_distance_mm: float = 0.8
    min_plane_points: int = 120
    max_plane_removal_ratio: float = 0.985
    extract_top_visible_layer: bool = False
    top_layer_grid_mm: float = 3.0
    top_layer_z_band_mm: float = 4.0
    filter_camera_facing_normals: bool = False
    camera_facing_normal_z_max: float = -0.35

    def to_config(self) -> PointCloudFilterConfig:
        return PointCloudFilterConfig(**asdict(self))


@dataclass
class StlSamplingProfile:
    point_count: int = 80_000
    top_down_enabled: bool = True
    top_min_normal_z: float = 0.2


@dataclass
class RegistrationAlgorithmProfile:
    top_down_registration: bool = True
    top_layer_grid_mm: float = 3.0
    top_layer_z_band_mm: float = 4.0
    fine_max_correspondence_distance_mm: float = 5.0
    fine_use_point_to_plane: bool = True
    coarse_use_feature_registration: bool = True
    coarse_feature_voxel_ratio: float = 0.022
    coarse_ransac_iterations: int = 120_000
    coarse_ransac_confidence_checks: int = 800
    icp_max_iteration: int = 80
    local_roi_distance_mm: float = 10.0
    local_roi_correspondence_distance_mm: float = 2.0
    local_roi_icp_iteration: int = 120
    second_local_roi_distance_mm: float = 5.0
    second_local_roi_correspondence_distance_mm: float = 1.2
    second_local_roi_icp_iteration: int = 120


@dataclass
class DisplayProfile:
    max_display_points: int = 120_000
    target_point_size: float = 3.0
    stl_point_size: float = 4.0
    mesh_opacity: float = 0.45


@dataclass
class RegistrationProfile:
    name: str = "default"
    target_filter: FilterProfile = field(default_factory=lambda: FilterProfile(
        remove_dominant_plane=True,
        min_plane_points=80,
        extract_top_visible_layer=True,
        filter_camera_facing_normals=False,
    ))
    stl_filter: FilterProfile = field(default_factory=FilterProfile)
    stl_sampling: StlSamplingProfile = field(default_factory=StlSamplingProfile)
    registration: RegistrationAlgorithmProfile = field(default_factory=RegistrationAlgorithmProfile)
    display: DisplayProfile = field(default_factory=DisplayProfile)

    @classmethod
    def default(cls) -> RegistrationProfile:
        return cls()

    def target_filter_config(self) -> PointCloudFilterConfig:
        return self.target_filter.to_config()

    def stl_filter_config(self) -> PointCloudFilterConfig:
        return self.stl_filter.to_config()


def load_profile(path: Path) -> RegistrationProfile:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("registration profile must be a JSON object.")
    return RegistrationProfile(
        name=str(data.get("name", "default")),
        target_filter=_dataclass_from_dict(FilterProfile, _dict_value(data, "target_filter")),
        stl_filter=_dataclass_from_dict(FilterProfile, _dict_value(data, "stl_filter")),
        stl_sampling=_dataclass_from_dict(StlSamplingProfile, _dict_value(data, "stl_sampling")),
        registration=_dataclass_from_dict(
            RegistrationAlgorithmProfile,
            _dict_value(data, "registration"),
        ),
        display=_dataclass_from_dict(DisplayProfile, _dict_value(data, "display")),
    )


def save_profile(profile: RegistrationProfile, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(asdict(profile), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


T = TypeVar("T")


def _dataclass_from_dict(cls: type[T], data: dict[str, Any]) -> T:
    kwargs: dict[str, Any] = {}
    for item in fields(cls):
        if item.name in data:
            kwargs[item.name] = data[item.name]
    return cls(**kwargs)


def _dict_value(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key, {})
    return value if isinstance(value, dict) else {}
