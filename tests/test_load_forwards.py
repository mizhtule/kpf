import json
from pathlib import Path

from kpf.config import Forward, load_forwards


def test_load_forwards_parses_valid_config(tmp_path: Path) -> None:
    config_path = tmp_path / "kpf.json"
    config_path.write_text(
        json.dumps(
            [
                {
                    "service": "common-shared-rw",
                    "namespace": "postgres",
                    "local_port": 5432,
                    "remote_port": 5432,
                    "context": "gke_onenexus-ndp-np_asia-east1_ndp-np-ctrl",
                    "workload_type": "service",
                    "alias": "postgres",
                }
            ]
        )
    )

    forwards = load_forwards(config_path)

    assert forwards == [
        Forward(
            service="common-shared-rw",
            namespace="postgres",
            local_port=5432,
            remote_port=5432,
            context="gke_onenexus-ndp-np_asia-east1_ndp-np-ctrl",
            workload_type="service",
            alias="postgres",
        )
    ]
