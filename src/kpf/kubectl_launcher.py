import subprocess
import sys
import threading

from kpf.config import Forward
from kpf.session import LaunchStatus

LISTENING_MARKER = "Forwarding from"


class KubectlProcessHandle:
    def __init__(self, process: subprocess.Popen) -> None:
        self._process = process
        self._listening = threading.Event()
        self._reader = threading.Thread(target=self._read_output, daemon=True)
        self._reader.start()

    def _read_output(self) -> None:
        assert self._process.stdout is not None
        try:
            for line in self._process.stdout:
                if LISTENING_MARKER in line:
                    self._listening.set()
        except Exception as exc:
            print(f"kpf: error reading kubectl output: {exc}", file=sys.stderr)

    def poll(self) -> LaunchStatus:
        if self._process.poll() is not None:
            return LaunchStatus.DEAD
        if self._listening.is_set():
            return LaunchStatus.LISTENING
        return LaunchStatus.PENDING

    def stop(self, *, kill_timeout: float = 5.0) -> None:
        self._process.terminate()
        try:
            self._process.wait(timeout=kill_timeout)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()


class KubectlLauncher:
    def __init__(self, kubectl_argv: list[str] | None = None) -> None:
        self._kubectl_argv = kubectl_argv or ["kubectl"]

    def start(self, forward: Forward) -> KubectlProcessHandle:
        argv = self._kubectl_argv + [
            "--context",
            forward.context,
            "port-forward",
            f"{forward.workload_type}/{forward.service}",
            f"{forward.local_port}:{forward.remote_port}",
            "-n",
            forward.namespace,
        ]
        process = subprocess.Popen(
            argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        return KubectlProcessHandle(process)
