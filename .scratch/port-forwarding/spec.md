Status: ready-for-agent

# kpf: Automatic Kubernetes Port Forwarding

## Problem Statement

Developers working against Kubernetes-hosted services (databases, internal APIs, data platforms) need several `kubectl port-forward` processes running locally at once, often against more than one cluster/context simultaneously. Running and babysitting these by hand is tedious: each one is a separate terminal command, none of them recover automatically when a pod restarts or the connection drops, and there's no single place that declares "this is what my local dev environment needs forwarded."

## Solution

`kpf` reads a declarative config file listing the Forwards a developer needs, and starts all of them concurrently — regardless of how many different Kubernetes contexts/clusters they span — as one Session. It runs in the foreground of a terminal, self-heals any Forward that dies (with backoff and a retry cap), and reports the status of every Forward independently, so one failing Forward never takes down the rest of the Session.

## User Stories

01. As a developer, I want to declare all the port-forwards my local environment needs in a single config file, so that I don't have to remember and re-type `kubectl port-forward` commands for every service.
02. As a developer, I want `kpf up` to start every Forward in my config concurrently, so that I get my whole local dev environment up with one command.
03. As a developer, I want Forwards to be started even when their entries target different Kubernetes contexts/clusters, so that I can forward services that live on entirely separate clusters in a single Session.
04. As a developer, I want `kpf` to run in the foreground of my terminal and stream status/log output, so that I can see what's happening without managing a background daemon.
05. As a developer, I want `Ctrl-C` to cleanly tear down every Forward in the Session, so that I don't leave orphaned `kubectl` subprocesses behind.
06. As a developer, I want to point `kpf` at a specific config file with a `--config` flag, so that I can override the default when I need a different set of Forwards.
07. As a developer, I want `kpf` to fall back to `./kpf.json` in my current directory when I don't pass `--config`, so that per-project configs load automatically just by being in that project's directory.
08. As a developer, I want `kpf` to fall back further to `~/.config/kpf/config.json` when no project-local config exists, so that I can keep a global default list of Forwards for services I always need.
09. As a developer, I want each Forward to declare its `service` or `pod` name, `namespace`, `context`, `local_port`, `remote_port`, and `alias`, so that I have full control over exactly what gets forwarded and where.
10. As a developer, I want `kpf` to reject a config where `workload_type` is anything other than `service` or `pod`, so that I get a clear error instead of a confusing runtime failure for an unsupported target type.
11. As a developer, I want `kpf` to reject a config where two Forwards declare the same `local_port`, so that I find out about a port collision before anything starts, not as a mysterious failing Forward.
12. As a developer, I want `kpf` to reject a config where two Forwards share the same `alias`, so that alias-based targeting is always unambiguous.
13. As a developer, I want each Forward's `alias` to appear in `kpf`'s log/status output, so that I can tell at a glance which service a given line of output belongs to.
14. As a developer, I want to eventually target a single Forward by its `alias` from the CLI (e.g. restart or filter by alias), so that I don't have to restart my whole Session to fix one Forward. (Design the Session/Forward model to support this; the CLI surface for it is out of scope for this spec — see Out of Scope.)
15. As a developer, I want a Forward that fails to connect to auto-restart with backoff, so that transient issues (a pod restarting, a brief network blip) resolve themselves without my intervention.
16. As a developer, I want a Forward's auto-restart attempts to be capped, so that a genuinely broken Forward (bad service name, cluster unreachable) doesn't retry forever and spam logs or hammer the API server.
17. As a developer, I want to see when a Forward is `Starting`, `Active`, `Retrying`, or `Failed`, so that I always know the real state of every service I'm depending on.
18. As a developer, I want a Forward that reaches `Failed` to not affect any other Forward in the Session, so that an outage in one cluster doesn't take down services I'm forwarding from an unrelated, healthy cluster.
19. As a developer, I want `kpf` to use my existing kubeconfig contexts (including exec-based auth plugins like `gke-gcloud-auth-plugin`) exactly as `kubectl` already does, so that I don't need to reconfigure auth just to use `kpf`.
20. As a developer, I want config validation errors (duplicate ports, duplicate aliases, invalid `workload_type`) to be reported all at once before anything starts, so that I can fix every problem in one pass instead of one-at-a-time trial and error.

## Implementation Decisions

- **Forwarding mechanism**: Each Forward is realized by spawning a `kubectl port-forward` subprocess scoped to that Forward's `context` (`kubectl --context <context> port-forward <workload_type>/<service> <local_port>:<remote_port> -n <namespace>`), per ADR-0001. No Kubernetes client library is used.
- **Config schema** (JSON): each entry has `service`, `namespace`, `local_port`, `remote_port`, `context`, `workload_type`, `alias`. The `protocol` field is removed from the schema (kubectl only ever forwards TCP).
- **Config validation** happens once, before any Session starts, and must check, across the whole file: `workload_type` ∈ {`service`, `pod`}; no duplicate `local_port` values; no duplicate `alias` values. All violations are collected and reported together, not one at a time.
- **Config resolution order**: `--config <path>` CLI flag, else `./kpf.json` in the current working directory, else `~/.config/kpf/config.json`. If none resolve, error out.
- **Session orchestrator**: a module that accepts an already-validated list of Forward objects and an injected process-launcher (responsible for starting/stopping a `kubectl port-forward` subprocess and exposing whether it's alive and its output). The Session starts one Forward per config entry concurrently and owns the lifecycle/retry logic for each, independent of the others. This is the seam the CLI is built on top of and the seam tests are written against (see Testing Decisions).
- **Forward lifecycle**: `Starting → Active → Retrying → Failed`, per state definitions in `CONTEXT.md`. Transition triggers:
  - `Starting → Active`: process launcher confirms the tunnel is listening (kubectl's "Forwarding from ..." output, or launcher-equivalent signal).
  - `Active → Retrying`: the subprocess dies unexpectedly.
  - `Retrying → Active`: a restart attempt succeeds.
  - `Retrying → Failed`: the retry cap is exhausted without a successful restart.
  - `Failed` is terminal for that Forward for the remainder of the Session; other Forwards are unaffected.
- **Retry policy**: exponential backoff between restart attempts, with a maximum retry count after which the Forward moves to `Failed`. Exact backoff base/multiplier and retry cap are implementation-level tuning, not fixed by this spec — pick sane defaults (e.g. capped exponential backoff, single-digit retry cap) and make them easy to find/adjust in code.
- **CLI**: foreground/blocking `kpf up` (or equivalent primary command) that loads config (per resolution order above), validates it, starts a Session, and streams per-Forward status to the console until `Ctrl-C`, at which point every subprocess in the Session is terminated before exit.
- **Terminology**: use `Forward`, `Session`, and `Alias` exactly as defined in `CONTEXT.md` throughout code, logs, and CLI output — avoid synonyms like "tunnel," "rule," or "fleet."

## Testing Decisions

- Tests target the **Session orchestrator** seam described above: validated `Forward` objects in, an injected fake process launcher standing in for real `kubectl` subprocesses, observable per-Forward state out. No test spawns a real `kubectl` process or requires a real cluster/kubeconfig.
- Good tests here assert on externally observable behavior — the sequence/final value of each Forward's lifecycle state, and which Forwards are running — not on internals like specific backoff timings or private data structures.
- Cases to cover via this seam:
  - All Forwards in a config start concurrently, including ones targeting different `context` values.
  - A Forward whose launcher reports failure transitions `Starting`/`Active` → `Retrying`, then recovers to `Active` on a subsequent successful relaunch.
  - A Forward that never recovers exhausts its retry cap and lands on `Failed`, while sibling Forwards remain `Active`.
  - Session-level teardown (equivalent of `Ctrl-C`) stops every underlying launcher process regardless of each Forward's individual state.
- Config validation is tested separately, one layer below the Session: given a raw parsed config, invalid `workload_type`, duplicate `local_port`, and duplicate `alias` each produce a validation error, and multiple simultaneous violations are all reported together rather than stopping at the first one.
- Config resolution order (`--config` → `./kpf.json` → `~/.config/kpf/config.json`) is tested as thin, isolated logic (given a set of "which paths exist" inputs, assert which path is chosen) rather than through the full CLI.
- No existing tests or test infrastructure exist in this repo yet (`src/kpf/__init__.py` is currently a stub); this feature establishes the first test suite, so there's no prior art to follow beyond standard Python testing conventions (e.g. `pytest`, dependency injection via plain function/callable parameters for the process launcher rather than a mocking framework reaching into internals).

## Out of Scope

- A background daemon mode (`kpf status` / `kpf down` against a detached process) — v1 is foreground-only.
- CLI targeting of a single Forward by alias (`kpf restart <alias>`, `kpf up --only <alias>`) — the domain model (unique `Alias` as addressable key) is designed to support this later, but no CLI surface for it ships in this spec.
- UDP or any non-TCP forwarding.
- Support for `workload_type` values beyond `service` and `pod` (e.g. `deployment`, `statefulset`, `replicaset`).
- Config formats other than JSON (e.g. YAML).
- Any all-or-nothing Session teardown behavior — a `Failed` Forward never stops the rest of the Session in this spec.

## Further Notes

- Full domain vocabulary (`Forward`, `Session`, `Alias`, Forward lifecycle states) is recorded in `CONTEXT.md` at the repo root; keep it in sync if terminology evolves during implementation.
- ADR-0001 (`docs/adr/0001-shell-out-to-kubectl.md`) records why `kubectl port-forward` subprocesses were chosen over a Kubernetes client library — read it before considering that alternative.
- The example config at `_example_config.json` predates the `protocol`-field-removal decision; it should be updated (or replaced by a canonical example) once the schema lands.
