from kpf.config import Forward
from kpf.session import ForwardState, LaunchStatus, Session


def make_forward(
    alias: str = "postgres",
    *,
    service: str = "common-shared-rw",
    namespace: str = "postgres",
    local_port: int = 5432,
    remote_port: int = 5432,
    context: str = "ctx-a",
) -> Forward:
    return Forward(
        service=service,
        namespace=namespace,
        local_port=local_port,
        remote_port=remote_port,
        context=context,
        workload_type="service",
        alias=alias,
    )


def make_spark_forward(alias: str = "spark-connect") -> Forward:
    return make_forward(
        alias,
        service="spark-connect-mag-dev-server",
        namespace="spark-mag-dev",
        local_port=15002,
        remote_port=15002,
        context="ctx-b",
    )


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

    def start(self, forward: Forward) -> ScriptedHandle:
        idx = self._attempt_index.get(forward.alias, 0)
        attempt_script = self._scripts[forward.alias][idx]
        self._attempt_index[forward.alias] = idx + 1
        handle = ScriptedHandle(attempt_script)
        self.handles.append(handle)
        return handle


def test_session_transitions_forward_to_active_once_listening() -> None:
    forward = make_forward()
    launcher = ScriptedLauncher({"postgres": [[LaunchStatus.PENDING, LaunchStatus.LISTENING]]})
    session = Session([forward], launcher)

    session.start()
    assert session.state_of("postgres") == ForwardState.STARTING

    session.tick()
    assert session.state_of("postgres") == ForwardState.STARTING

    session.tick()
    assert session.state_of("postgres") == ForwardState.ACTIVE


def test_session_starts_forwards_across_different_contexts_independently() -> None:
    postgres = make_forward()
    spark = make_spark_forward()
    launcher = ScriptedLauncher(
        {
            "postgres": [[LaunchStatus.LISTENING]],
            "spark-connect": [[LaunchStatus.PENDING]],
        }
    )
    session = Session([postgres, spark], launcher)

    session.start()
    session.tick()

    assert session.state_of("postgres") == ForwardState.ACTIVE
    assert session.state_of("spark-connect") == ForwardState.STARTING


def test_session_moves_active_forward_to_retrying_on_death() -> None:
    forward = make_forward()
    launcher = ScriptedLauncher(
        {"postgres": [[LaunchStatus.LISTENING, LaunchStatus.DEAD], [LaunchStatus.PENDING]]}
    )
    session = Session([forward], launcher, clock=lambda: 0.0)

    session.start()
    session.tick()
    assert session.state_of("postgres") == ForwardState.ACTIVE

    session.tick()
    assert session.state_of("postgres") == ForwardState.RETRYING


def test_session_recovers_to_active_after_backoff_and_successful_relaunch() -> None:
    forward = make_forward()
    launcher = ScriptedLauncher(
        {
            "postgres": [
                [LaunchStatus.LISTENING, LaunchStatus.DEAD],
                [LaunchStatus.LISTENING],
            ]
        }
    )
    clock = {"now": 0.0}
    session = Session(
        [forward], launcher, clock=lambda: clock["now"], backoff=lambda retry_count: 5.0
    )

    session.start()
    session.tick()
    assert session.state_of("postgres") == ForwardState.ACTIVE

    session.tick()
    assert session.state_of("postgres") == ForwardState.RETRYING

    session.tick()
    assert session.state_of("postgres") == ForwardState.RETRYING, "backoff hasn't elapsed yet"

    clock["now"] = 5.0
    session.tick()
    assert session.state_of("postgres") == ForwardState.ACTIVE


def test_session_moves_to_failed_after_exhausting_retry_cap() -> None:
    forward = make_forward()
    # Initial attempt dies, then every retry attempt dies too.
    launcher = ScriptedLauncher(
        {
            "postgres": [
                [LaunchStatus.DEAD],
                [LaunchStatus.DEAD],
                [LaunchStatus.DEAD],
            ]
        }
    )
    clock = {"now": 0.0}
    session = Session(
        [forward],
        launcher,
        clock=lambda: clock["now"],
        backoff=lambda retry_count: 1.0,
        max_retries=2,
    )

    session.start()
    session.tick()
    assert session.state_of("postgres") == ForwardState.RETRYING

    clock["now"] = 1.0
    session.tick()
    assert session.state_of("postgres") == ForwardState.RETRYING

    clock["now"] = 2.0
    session.tick()
    assert session.state_of("postgres") == ForwardState.FAILED


def test_session_failed_forward_does_not_affect_sibling_forward() -> None:
    postgres = make_forward()
    spark = make_spark_forward()
    launcher = ScriptedLauncher(
        {
            "postgres": [[LaunchStatus.DEAD]],
            "spark-connect": [[LaunchStatus.LISTENING]],
        }
    )
    session = Session([postgres, spark], launcher, max_retries=0, clock=lambda: 0.0)

    session.start()
    session.tick()

    assert session.state_of("postgres") == ForwardState.FAILED
    assert session.state_of("spark-connect") == ForwardState.ACTIVE

    session.tick()
    assert session.state_of("postgres") == ForwardState.FAILED
    assert session.state_of("spark-connect") == ForwardState.ACTIVE


def test_session_stop_tears_down_active_and_starting_handles() -> None:
    postgres = make_forward()
    spark = make_spark_forward()
    launcher = ScriptedLauncher(
        {
            "postgres": [[LaunchStatus.LISTENING]],
            "spark-connect": [[LaunchStatus.PENDING]],
        }
    )
    session = Session([postgres, spark], launcher, max_retries=0, clock=lambda: 0.0)

    session.start()
    session.tick()
    assert session.state_of("postgres") == ForwardState.ACTIVE
    assert session.state_of("spark-connect") == ForwardState.STARTING

    session.stop()

    assert launcher.handles[0].stopped is True
    assert launcher.handles[1].stopped is True


def test_session_stop_is_safe_and_tears_down_retrying_handle() -> None:
    forward = make_forward()
    launcher = ScriptedLauncher(
        {"postgres": [[LaunchStatus.LISTENING, LaunchStatus.DEAD], [LaunchStatus.PENDING]]}
    )
    clock = {"now": 0.0}
    session = Session(
        [forward], launcher, clock=lambda: clock["now"], backoff=lambda retry_count: 5.0
    )

    session.start()
    session.tick()
    session.tick()
    assert session.state_of("postgres") == ForwardState.RETRYING

    # The dead handle from the first attempt was already discarded; nothing
    # live to stop yet since backoff hasn't elapsed and a relaunch hasn't
    # happened. stop() must not raise.
    session.stop()
    assert launcher.handles[0].stopped is False

    clock["now"] = 5.0
    session.tick()
    assert session.state_of("postgres") == ForwardState.RETRYING

    session.stop()
    assert launcher.handles[1].stopped is True


def test_session_stop_is_a_no_op_for_failed_forward() -> None:
    forward = make_forward()
    launcher = ScriptedLauncher({"postgres": [[LaunchStatus.DEAD]]})
    session = Session([forward], launcher, max_retries=0, clock=lambda: 0.0)

    session.start()
    session.tick()
    assert session.state_of("postgres") == ForwardState.FAILED

    session.stop()  # must not raise even though the handle is already gone
