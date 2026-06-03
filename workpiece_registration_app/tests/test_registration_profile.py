from __future__ import annotations

from registration_app.services.point_cloud_filter import PointCloudFilterConfig
from registration_app.services.registration_profile import (
    RegistrationProfile,
    load_profile,
    save_profile,
)


def test_profile_json_roundtrip(tmp_path) -> None:
    profile = RegistrationProfile.default()
    profile.name = "rvc_bracket"
    profile.stl_sampling.point_count = 12345
    profile.registration.fine_max_correspondence_distance_mm = 6.5
    profile.target_filter.voxel_size_mm = 0.8
    path = tmp_path / "profile.json"

    save_profile(profile, path)
    loaded = load_profile(path)

    assert loaded.name == "rvc_bracket"
    assert loaded.stl_sampling.point_count == 12345
    assert loaded.registration.fine_max_correspondence_distance_mm == 6.5
    assert loaded.target_filter.voxel_size_mm == 0.8


def test_profile_builds_point_cloud_filter_configs() -> None:
    profile = RegistrationProfile.default()
    profile.target_filter.remove_dominant_plane = True
    profile.target_filter.top_layer_grid_mm = 2.5
    profile.stl_filter.max_points = 50000

    target = profile.target_filter_config()
    stl = profile.stl_filter_config()

    assert isinstance(target, PointCloudFilterConfig)
    assert target.remove_dominant_plane is True
    assert target.top_layer_grid_mm == 2.5
    assert stl.max_points == 50000
