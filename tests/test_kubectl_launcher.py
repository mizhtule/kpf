import sys
import time
from pathlib import Path

import pytest

from kpf.config import Forward
from kpf.kubectl_launcher import KubectlLauncher
from kpf.session import LaunchStatus

FAKE_KUBECTL = [sys.executable, str(Path(__file__).parent / "fixtures" / "fake_kubectl.py")]


def make_forward() -> Forward:
    return Forward(
        service="common-shared-rw",
        namespace="postgres",
        local_port=5432,
        remote_port=5432,
        context="gke_onenexus-ndp-np_asia-east1_ndp-np-ctrl",
        workload_type="service",
        alias="postgres",
    )


def wait_until(predicate, timeout: float = 2.0, interval: float = 0.02) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(interval)
    raise AssertionError("condition was not met within timeout")


def test_start_invokes_kubectl_with_expected_argv(tmp_path, monkeypatch) -> None:
    args_file = tmp_path / "argv.txt"
    monkeypatch.setenv("FAKE_KUBECTL_ARGS_FILE", str(args_file))
    launcher = KubectlLauncher(kubectl_argv=FAKE_KUBECTL)
    forward = make_forward()

    handle = launcher.start(forward)
    try:
        wait_until(lambda: args_file.exists() and args_file.read_text() != "")
        argv = args_file.read_text().splitlines()
        assert argv == [
            "--context",
            "gke_onenexus-ndp-np_asia-east1_ndp-np-ctrl",
            "port-forward",
            "service/common-shared-rw",
            "5432:5432",
            "-n",
            "postgres",
        ]
    finally:
        handle.stop()


def test_poll_transitions_from_pending_to_listening() -> None:
    launcher = KubectlLauncher(kubectl_argv=FAKE_KUBECTL)
    forward = make_forward()

    handle = launcher.start(forward)
    try:
        assert handle.poll() == LaunchStatus.PENDING
        wait_until(lambda: handle.poll() == LaunchStatus.LISTENING)
    finally:
        handle.stop()


def test_poll_reports_dead_when_process_exits_unexpectedly(monkeypatch) -> None:
    monkeypatch.setenv("FAKE_KUBECTL_MODE", "fail")
    launcher = KubectlLauncher(kubectl_argv=FAKE_KUBECTL)
    forward = make_forward()

    handle = launcher.start(forward)
    try:
        wait_until(lambda: handle.poll() == LaunchStatus.DEAD)
    finally:
        handle.stop()


def test_stop_terminates_the_underlying_process() -> None:
    launcher = KubectlLauncher(kubectl_argv=FAKE_KUBECTL)
    forward = make_forward()

    handle = launcher.start(forward)
    wait_until(lambda: handle.poll() == LaunchStatus.LISTENING)

    handle.stop()

    assert handle.poll() == LaunchStatus.DEAD, "process is still running after stop()"


def test_stop_kills_a_process_that_ignores_sigterm(monkeypatch) -> None:
    monkeypatch.setenv("FAKE_KUBECTL_MODE", "ignore-sigterm")
    launcher = KubectlLauncher(kubectl_argv=FAKE_KUBECTL)
    forward = make_forward()

    handle = launcher.start(forward)
    wait_until(lambda: handle.poll() == LaunchStatus.LISTENING)

    started = time.monotonic()
    handle.stop(kill_timeout=0.5)
    elapsed = time.monotonic() - started

    assert handle.poll() == LaunchStatus.DEAD
    assert elapsed < 5, "stop() should not hang waiting on a SIGTERM-ignoring process"
