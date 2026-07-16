import time
from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable, Optional, Protocol

from kpf.config import Forward

DEFAULT_MAX_RETRIES = 5


def default_backoff(retry_count: int) -> float:
    return min(2.0 ** (retry_count - 1), 30.0)


class ForwardState(Enum):
    STARTING = auto()
    ACTIVE = auto()
    RETRYING = auto()
    FAILED = auto()


class LaunchStatus(Enum):
    PENDING = auto()
    LISTENING = auto()
    DEAD = auto()


class ProcessHandle(Protocol):
    def poll(self) -> LaunchStatus: ...
    def stop(self) -> None: ...


class Launcher(Protocol):
    def start(self, forward: Forward) -> ProcessHandle: ...


@dataclass
class _ForwardRuntime:
    forward: Forward
    state: ForwardState
    handle: Optional[ProcessHandle]
    retry_count: int = 0
    retry_at: Optional[float] = None

    def tick(
        self,
        launcher: Launcher,
        clock: Callable[[], float],
        backoff: Callable[[int], float],
        max_retries: int,
    ) -> None:
        if self.state == ForwardState.FAILED:
            return

        if self.state == ForwardState.RETRYING and self.handle is None:
            if self.retry_at is None or clock() < self.retry_at:
                return
            self.handle = launcher.start(self.forward)

        if self.handle is None:
            raise RuntimeError(f"forward {self.forward.alias!r} has no handle to poll in state {self.state}")

        status = self.handle.poll()
        if status == LaunchStatus.LISTENING:
            self.state = ForwardState.ACTIVE
        elif status == LaunchStatus.DEAD:
            self._handle_death(clock, backoff, max_retries)

    def _handle_death(
        self, clock: Callable[[], float], backoff: Callable[[int], float], max_retries: int
    ) -> None:
        self.handle = None
        self.retry_count += 1
        if self.retry_count > max_retries:
            self.state = ForwardState.FAILED
        else:
            self.state = ForwardState.RETRYING
            self.retry_at = clock() + backoff(self.retry_count)

    def stop(self) -> None:
        if self.handle is not None:
            self.handle.stop()


class Session:
    def __init__(
        self,
        forwards: list[Forward],
        launcher: Launcher,
        *,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff: Callable[[int], float] = default_backoff,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._launcher = launcher
        self._max_retries = max_retries
        self._backoff = backoff
        self._clock = clock
        self._runtimes: dict[str, _ForwardRuntime] = {
            forward.alias: _ForwardRuntime(forward=forward, state=ForwardState.STARTING, handle=None)
            for forward in forwards
        }

    def start(self) -> None:
        for runtime in self._runtimes.values():
            runtime.handle = self._launcher.start(runtime.forward)

    def tick(self) -> None:
        for runtime in self._runtimes.values():
            runtime.tick(self._launcher, self._clock, self._backoff, self._max_retries)

    def stop(self) -> None:
        for runtime in self._runtimes.values():
            runtime.stop()

    def state_of(self, alias: str) -> ForwardState:
        return self._runtimes[alias].state
