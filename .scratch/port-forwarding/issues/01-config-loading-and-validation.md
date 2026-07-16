# 01 — Config loading & validation

**What to build:** Given a config path — resolved via `--config` flag → `./kpf.json` (cwd) → `~/.config/kpf/config.json`, in that priority order, erroring if none resolve — parse the JSON into a list of `Forward` objects (`service`, `namespace`, `local_port`, `remote_port`, `context`, `workload_type`, `alias`; no `protocol` field) and validate the whole set together. Validation must reject: any `workload_type` outside `{service, pod}`, any duplicate `local_port` across entries, and any duplicate `alias` across entries — collecting *every* violation and reporting them all at once, not stopping at the first. Successful validation produces a list of `Forward` objects ready for the Session orchestrator; a failing validation produces a complete, readable error report and starts nothing.

**Blocked by:** None — can start immediately

**Status:** ready-for-agent

- [ ] Config path resolution follows the order `--config` → `./kpf.json` → `~/.config/kpf/config.json`, erroring clearly if none exist
- [ ] Valid config produces a list of `Forward` objects matching the schema (no `protocol` field)
- [ ] A config with an invalid `workload_type` (anything other than `service`/`pod`) is rejected
- [ ] A config with two entries sharing the same `local_port` is rejected
- [ ] A config with two entries sharing the same `alias` is rejected
- [ ] A config with multiple simultaneous violations reports all of them together, not just the first
- [ ] Tests cover valid configs, each individual violation type, and a config with multiple simultaneous violations — no real filesystem-path surprises (use temp dirs/files, not the developer's real home directory)
