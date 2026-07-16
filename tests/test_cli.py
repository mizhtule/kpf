import json
from pathlib import Path

from kpf.config import Forward
from kpf.session import LaunchStatus
from kpf import cli


class ScriptedHandle:
    def __init__(self, statuses: list[LaunchStatus]) -> None:
        self._statuses = list(statuses)
        self.stopped = False

    def poll(self) -> LaunchStatus:
        if len(self._statuses) > 1:
            return self._statuses.pop(0)
        return self._statuses[0]

    def stop(self) -> None:
        self.stopped = True


class ScriptedLauncher:
    def __init__(self, scripts: dict[str, list[list[LaunchStatus]]]) -> None:
        self._scripts = scripts
        self._attempt_index: dict[str, int] = {}
        self.handles: list[ScriptedHandle] = []
        self.started_aliases: list[str] = []

    def start(self, forward: Forward) -> ScriptedHandle:
        self.started_aliases.append(forward.alias)
        idx = self._attempt_index.get(forward.alias, 0)
        attempt_script = self._scripts[forward.alias][idx]
        self._attempt_index[forward.alias] = idx + 1
        handle = ScriptedHandle(attempt_script)
        self.handles.append(handle)
        return handle


class NeverCalledLauncher:
    def start(self, forward: Forward) -> ScriptedHandle:
        raise AssertionError("launcher.start should never be called for an invalid config")


def make_sleep_that_interrupts_after(n: int):
    calls = {"count": 0}

    def sleep(seconds: float) -> None:
        calls["count"] += 1
        if calls["count"] >= n:
            raise KeyboardInterrupt

    return sleep


def write_config(tmp_path: Path, entries: list[dict]) -> Path:
    config_path = tmp_path / "kpf.json"
    config_path.write_text(json.dumps(entries))
    return config_path


def postgres_entry(**overrides: object) -> dict:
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


def test_run_rejects_invalid_config_without_starting_anything(tmp_path, capsys) -> None:
    config_path = write_config(
        tmp_path,
        [postgres_entry(alias="postgres"), postgres_entry(alias="postgres")],
    )
    launcher = NeverCalledLauncher()

    exit_code = cli.run(["up", "--config", str(config_path)], launcher=launcher)

    assert exit_code != 0
    assert "duplicate alias" in capsys.readouterr().out


def test_run_streams_alias_labeled_state_changes_and_stops_on_interrupt(tmp_path, capsys) -> None:
    config_path = write_config(tmp_path, [postgres_entry()])
    launcher = ScriptedLauncher({"postgres": [[LaunchStatus.PENDING, LaunchStatus.LISTENING]]})
    sleep = make_sleep_that_interrupts_after(3)

    exit_code = cli.run(
        ["up", "--config", str(config_path)],
        launcher=launcher,
        sleep=sleep,
        tick_interval=0.0,
    )

    assert exit_code == 0
    out = capsys.readouterr().out
    assert "postgres" in out and "STARTING" in out
    assert "postgres" in out and "ACTIVE" in out
    assert launcher.handles[0].stopped is True


def test_run_one_failed_forward_does_not_stop_others_or_the_loop(tmp_path, capsys) -> None:
    config_path = write_config(
        tmp_path,
        [
            postgres_entry(alias="postgres"),
            postgres_entry(alias="spark-connect", local_port=15002),
        ],
    )
    launcher = ScriptedLauncher(
        {
            "postgres": [[LaunchStatus.DEAD]],
            "spark-connect": [[LaunchStatus.LISTENING]],
        }
    )
    sleep = make_sleep_that_interrupts_after(3)

    exit_code = cli.run(
        ["up", "--config", str(config_path)],
        launcher=launcher,
        sleep=sleep,
        tick_interval=0.0,
        max_retries=0,
        clock=lambda: 0.0,
    )

    assert exit_code == 0
    out = capsys.readouterr().out
    assert "[postgres] FAILED" in out
    assert "[spark-connect] ACTIVE" in out
    assert launcher.started_aliases.count("spark-connect") == 1


def test_run_with_no_config_flag_resolves_via_cwd_kpf_json(tmp_path, capsys) -> None:
    cwd = tmp_path / "project"
    cwd.mkdir()
    (cwd / "kpf.json").write_text(json.dumps([postgres_entry()]))
    home = tmp_path / "home"
    home.mkdir()
    launcher = ScriptedLauncher({"postgres": [[LaunchStatus.LISTENING]]})
    sleep = make_sleep_that_interrupts_after(1)

    exit_code = cli.run(
        ["up"], launcher=launcher, sleep=sleep, tick_interval=0.0, cwd=cwd, home=home
    )

    assert exit_code == 0
    assert launcher.started_aliases == ["postgres"]


def test_run_accepts_short_f_flag_as_alias_for_config(tmp_path, capsys) -> None:
    config_path = write_config(tmp_path, [postgres_entry()])
    launcher = ScriptedLauncher({"postgres": [[LaunchStatus.LISTENING]]})
    sleep = make_sleep_that_interrupts_after(1)

    exit_code = cli.run(
        ["up", "-f", str(config_path)], launcher=launcher, sleep=sleep, tick_interval=0.0
    )

    assert exit_code == 0
    assert launcher.started_aliases == ["postgres"]


def test_run_config_flag_overrides_cwd_kpf_json(tmp_path, capsys) -> None:
    cwd = tmp_path / "project"
    cwd.mkdir()
    (cwd / "kpf.json").write_text(json.dumps([postgres_entry(alias="from-cwd")]))
    home = tmp_path / "home"
    home.mkdir()
    explicit_config = write_config(tmp_path, [postgres_entry(alias="from-flag")])
    launcher = ScriptedLauncher({"from-flag": [[LaunchStatus.LISTENING]]})
    sleep = make_sleep_that_interrupts_after(1)

    exit_code = cli.run(
        ["up", "--config", str(explicit_config)],
        launcher=launcher,
        sleep=sleep,
        tick_interval=0.0,
        cwd=cwd,
        home=home,
    )

    assert exit_code == 0
    assert launcher.started_aliases == ["from-flag"]
