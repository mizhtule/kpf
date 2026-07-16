# Shell out to `kubectl port-forward` instead of using a Kubernetes client library

Each Forward is implemented by spawning a `kubectl port-forward` subprocess (one per Forward, targeting its own `context`), rather than using the Kubernetes Python client's native port-forward support (e.g. SPDY/WebSocket streaming via the `portforward` library). We chose this because the target clusters use exec-based auth plugins (e.g. `gke-gcloud-auth-plugin`) that `kubectl` already handles correctly; re-implementing that auth flow through a client library risks subtle incompatibilities kubectl doesn't have. The trade-off is that `kpf` must manage subprocess lifecycles (spawn, detect death, parse stdout for "ready" confirmation) instead of getting exceptions and async tasks for free from a library.

## Considered Options

- Kubernetes Python client's native port-forward (rejected: extra dependency, auth-plugin compatibility risk, lags behind kubectl on edge cases)
