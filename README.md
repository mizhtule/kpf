# kpf (Kubernetes Port Forward)

`kpf` runs a declared list of `kubectl port-forward` tunnels concurrently, and
auto-restarts any that die.

## Installation

```
uv tool install .
```

This installs the `kpf` command, backed by your local `kubectl`.

## Config file

`kpf` reads a JSON array of forwards. Each entry declares one port-forward:

```json
[
  {
    "service": "common-shared-rw",
    "namespace": "postgres",
    "local_port": 5432,
    "remote_port": 5432,
    "context": "gke_onenexus-ndp-np_asia-east1_ndp-np-ctrl",
    "workload_type": "service",
    "alias": "postgres"
  }
]
```

Fields:

| Field           | Description                                          |
|-----------------|-------------------------------------------------------|
| `service`       | Name of the service or pod to forward to              |
| `namespace`     | Kubernetes namespace                                   |
| `local_port`    | Port to bind on your machine                           |
| `remote_port`   | Port on the target workload                            |
| `context`       | `kubectl` context to use                               |
| `workload_type` | `service` or `pod`                                     |
| `alias`         | Unique name used for display and targeting             |

`local_port` and `alias` must each be unique across the whole config.

`kpf` looks for the config in this order:

1. The path passed via `-f`/`--config`
2. `./kpf.json` in the current directory
3. `~/.config/kpf/config.json`

## Usage

Start all forwards from the default config location:

```
kpf up
```

Start all forwards from a specific config file:

```
kpf up -f path/to/config.json
```

While running, `kpf` prints a line whenever a forward's state changes, e.g.:

```
[postgres] STARTING
[postgres] ACTIVE
[spark-connect] STARTING
[spark-connect] ACTIVE
```

Press `Ctrl+C` to stop all forwards and exit.

## Forward states

Each forward moves independently through:

- **STARTING** – the `kubectl port-forward` process has been spawned but isn't confirmed listening yet
- **ACTIVE** – the tunnel is up and passing traffic
- **RETRYING** – the process died; `kpf` is restarting it with exponential backoff (capped at 30s)
- **FAILED** – the retry cap (5 attempts) was exhausted; this forward stops retrying but the rest of the session is unaffected
