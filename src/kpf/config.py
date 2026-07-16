import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Forward:
    service: str
    namespace: str
    local_port: int
    remote_port: int
    context: str
    workload_type: str
    alias: str


VALID_WORKLOAD_TYPES = {"service", "pod"}


class ConfigError(Exception):
    def __init__(self, violations: list[str]) -> None:
        super().__init__("\n".join(violations))
        self.violations = violations


def load_forwards(path: Path) -> list[Forward]:
    raw = json.loads(Path(path).read_text())
    forwards = [Forward(**entry) for entry in raw]

    violations = [
        f"invalid workload_type {forward.workload_type!r} for alias {forward.alias!r}"
        f" (must be one of {sorted(VALID_WORKLOAD_TYPES)})"
        for forward in forwards
        if forward.workload_type not in VALID_WORKLOAD_TYPES
    ]
    violations += _duplicate_violations(forwards, "local_port")
    violations += _duplicate_violations(forwards, "alias")
    if violations:
        raise ConfigError(violations)

    return forwards


def _duplicate_violations(forwards: list[Forward], field: str) -> list[str]:
    counts = Counter(getattr(forward, field) for forward in forwards)
    return [
        f"duplicate {field} {value!r} used by more than one forward"
        for value, count in counts.items()
        if count > 1
    ]


def resolve_config_path(
    explicit: Path | str | None = None,
    *,
    cwd: Path | None = None,
    home: Path | None = None,
) -> Path:
    if explicit is not None:
        explicit_path = Path(explicit)
        if not explicit_path.exists():
            raise FileNotFoundError(f"--config path {explicit_path} does not exist")
        return explicit_path

    cwd_candidate = (cwd or Path.cwd()) / "kpf.json"
    if cwd_candidate.exists():
        return cwd_candidate

    home_candidate = (home or Path.home()) / ".config" / "kpf" / "config.json"
    if home_candidate.exists():
        return home_candidate

    raise FileNotFoundError("no kpf config found in --config, ./kpf.json, or ~/.config/kpf/config.json")
