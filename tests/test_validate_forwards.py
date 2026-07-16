import json
from pathlib import Path

import pytest

from kpf.config import ConfigError, load_forwards


def _write_config(tmp_path: Path, entries: list[dict]) -> Path:
    config_path = tmp_path / "kpf.json"
    config_path.write_text(json.dumps(entries))
    return config_path


def _entry(**overrides: object) -> dict:
    base = {
        "service": "common-shared-rw",
        "namespace": "postgres",
        "local_port": 5432,
        "remote_port": 5432,
        "context": "ctx-a",
        "workload_type": "service",
        "alias": "postgres",
    }
    base.update(overrides)
    return base


def test_load_forwards_rejects_invalid_workload_type(tmp_path: Path) -> None:
    config_path = _write_config(tmp_path, [_entry(workload_type="deployment")])

    with pytest.raises(ConfigError) as exc_info:
        load_forwards(config_path)

    assert any("workload_type" in violation for violation in exc_info.value.violations)


def test_load_forwards_rejects_duplicate_local_port(tmp_path: Path) -> None:
    config_path = _write_config(
        tmp_path,
        [
            _entry(alias="postgres", local_port=5432),
            _entry(alias="spark-connect", local_port=5432),
        ],
    )

    with pytest.raises(ConfigError) as exc_info:
        load_forwards(config_path)

    assert any("local_port" in violation and "5432" in violation for violation in exc_info.value.violations)


def test_load_forwards_rejects_duplicate_alias(tmp_path: Path) -> None:
    config_path = _write_config(
        tmp_path,
        [
            _entry(alias="postgres", local_port=5432),
            _entry(alias="postgres", local_port=5433),
        ],
    )

    with pytest.raises(ConfigError) as exc_info:
        load_forwards(config_path)

    assert any("alias" in violation and "postgres" in violation for violation in exc_info.value.violations)


def test_load_forwards_reports_all_violations_together(tmp_path: Path) -> None:
    config_path = _write_config(
        tmp_path,
        [
            _entry(alias="postgres", local_port=5432, workload_type="deployment"),
            _entry(alias="postgres", local_port=5432),
        ],
    )

    with pytest.raises(ConfigError) as exc_info:
        load_forwards(config_path)

    violations = exc_info.value.violations
    assert any("workload_type" in v for v in violations)
    assert any("local_port" in v for v in violations)
    assert any("alias" in v for v in violations)
