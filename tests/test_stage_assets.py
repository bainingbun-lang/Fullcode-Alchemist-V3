import pytest

from fca.engine.sdlapk import stage_assets


def test_assets_follow_data_folder(tmp_path):
    source = tmp_path / "assets"
    source.mkdir()
    (source / "icon").write_bytes(b"new")
    stage = tmp_path / "stage"
    target = stage / "share/games/app"
    target.mkdir(parents=True)
    stage_assets(tmp_path, stage)
    assert (target / "assets/icon").read_bytes() == b"new"
    (source / "icon").write_bytes(b"changed")
    stage_assets(tmp_path, stage)
    assert (target / "assets/icon").read_bytes() == b"new"


def test_assets_reject_links(tmp_path):
    source = tmp_path / "assets"
    source.mkdir()
    (source / "outside").symlink_to(tmp_path)
    with pytest.raises(ValueError):
        stage_assets(tmp_path, tmp_path / "stage")


def test_installed_asset_link(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "assets").symlink_to(tmp_path)
    with pytest.raises(ValueError):
        stage_assets(tmp_path, stage)
