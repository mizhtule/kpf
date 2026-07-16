# kpf (Kubernetes Port Forward)

A CLI tool that reads a declared list of Kubernetes port-forwards from a config file and runs them concurrently against your local machine, auto-restarting any that die.

## Language

**Forward**:
One declared entry in the config: a service or pod, its namespace/context, a local/remote port pair, and an alias. Describes intent, not a running process.
_Avoid_: Tunnel, rule, entry, mapping

**Session**:
The live, running collection of Forwards started together by one `kpf up` invocation. Holds runtime state (subprocess handles, retry counters) that a Forward itself doesn't have.
_Avoid_: Fleet, run

**Alias**:
The unique, human-chosen name for a Forward, used both as its display label in logs/status and as the key for targeting it from the CLI (e.g. `kpf restart <alias>`). Must be unique across the whole config.
_Avoid_: Name, label, id

### Forward lifecycle

A Forward moves through one of these states during a Session, independent of every other Forward in the same Session:

- **Starting**: The `kubectl port-forward` subprocess has been spawned but hasn't yet confirmed the tunnel is listening.
- **Active**: The tunnel is confirmed up and passing traffic.
- **Retrying**: The subprocess died; `kpf` is auto-restarting it with backoff, counting against the retry cap.
- **Failed**: The retry cap was exhausted. Terminal — no further auto-restart for this Forward, but the rest of the Session is unaffected.
