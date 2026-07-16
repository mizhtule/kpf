import argparse
import sys
import time
from pathlib import Path
from typing import Callable, Optional, TextIO

from kpf.config import ConfigError, Forward, load_forwards, resolve_config_path
from kpf.session import DEFAULT_MAX_RETRIES, ForwardState, Launcher, Session, default_backoff


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kpf")
    subparsers = parser.add_subparsers(dest="command", required=True)
    up_parser = subparsers.add_parser("up")
    up_parser.add_argument("-f", "--config", default=None)
    return parser


def run(
    argv: list[str],
    *,
    launcher: Launcher,
    stdout: Optional[TextIO] = None,
    sleep: Callable[[float], None] = time.sleep,
    tick_interval: float = 0.5,
    clock: Callable[[], float] = time.monotonic,
    backoff: Callable[[int], float] = default_backoff,
    max_retries: int = DEFAULT_MAX_RETRIES,
    cwd: Path | None = None,
    home: Path | None = None,
) -> int:
    stdout = stdout or sys.stdout
    args = _build_parser().parse_args(argv)

    try:
        config_path = resolve_config_path(explicit=args.config, cwd=cwd, home=home)
    except FileNotFoundError as exc:
        print(f"kpf: {exc}", file=stdout)
        return 1

    try:
        forwards = load_forwards(config_path)
    except ConfigError as exc:
        print("kpf: invalid config:", file=stdout)
        for violation in exc.violations:
            print(f"  - {violation}", file=stdout)
        return 1

    session = Session(forwards, launcher, max_retries=max_retries, backoff=backoff, clock=clock)
    last_state: dict[str, ForwardState] = {}

    try:
        session.start()
        _announce_changes(session, forwards, last_state, stdout)

        while True:
            session.tick()
            _announce_changes(session, forwards, last_state, stdout)
            sleep(tick_interval)
    except KeyboardInterrupt:
        pass
    finally:
        session.stop()

    return 0


def _announce_changes(
    session: Session,
    forwards: list[Forward],
    last_state: dict[str, ForwardState],
    stdout: TextIO,
) -> None:
    for forward in forwards:
        state = session.state_of(forward.alias)
        if last_state.get(forward.alias) != state:
            print(f"[{forward.alias}] {state.name}", file=stdout, flush=True)
            last_state[forward.alias] = state
