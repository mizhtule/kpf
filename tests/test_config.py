from pathlib import Path

import pytest

from kpf.config import resolve_config_path


def test_resolve_config_path_uses_explicit_path_when_given(tmp_path: Path) -> None:
    explicit = tmp_path / "somewhere" / "kpf.json"
    explicit.parent.mkdir()
    explicit.write_text("[]")

    resolved = resolve_config_path(explicit=explicit, cwd=tmp_path, home=tmp_path)

    assert resolved == explicit


def test_resolve_config_path_falls_back_to_cwd_kpf_json(tmp_path: Path) -> None:
    cwd = tmp_path / "project"
    cwd.mkdir()
    (cwd / "kpf.json").write_text("[]")
    home = tmp_path / "home"
    home.mkdir()

    resolved = resolve_config_path(explicit=None, cwd=cwd, home=home)

    assert resolved == cwd / "kpf.json"


def test_resolve_config_path_falls_back_to_home_config(tmp_path: Path) -> None:
    cwd = tmp_path / "project"
    cwd.mkdir()
    home = tmp_path / "home"
    home_config = home / ".config" / "kpf" / "config.json"
    home_config.parent.mkdir(parents=True)
    home_config.write_text("[]")

    resolved = resolve_config_path(explicit=None, cwd=cwd, home=home)

    assert resolved == home_config


def test_resolve_config_path_raises_when_nothing_found(tmp_path: Path) -> None:
    cwd = tmp_path / "project"
    cwd.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    with pytest.raises(FileNotFoundError):
        resolve_config_path(explicit=None, cwd=cwd, home=home)


def test_resolve_config_path_raises_when_explicit_path_does_not_exist(tmp_path: Path) -> None:
    explicit = tmp_path / "does-not-exist.json"

    with pytest.raises(FileNotFoundError):
        resolve_config_path(explicit=explicit, cwd=tmp_path, home=tmp_path)
