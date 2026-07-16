# 04 — `kpf up` CLI command

**What to build:** The end-to-end command a developer runs day to day. `kpf up [--config <path>]` resolves and validates the config (ticket 01), starts a Session (ticket 02) using the real kubectl launcher (ticket 03), and runs in the foreground, streaming per-Forward status to the console labeled by each Forward's `alias` (state transitions: `Starting`/`Active`/`Retrying`/`Failed`). On `Ctrl-C`, the Session is torn down cleanly (every underlying `kubectl` subprocess stopped) before the process exits. Config validation errors are reported in full and nothing starts if the config is invalid.

**Blocked by:** 01, 02, 03

**Status:** ready-for-agent

- [ ] `kpf up` with no flags resolves config via the standard order and starts a Session
- [ ] `kpf up --config <path>` overrides config resolution and uses that path
- [ ] An invalid config prints the full set of validation errors and starts no Forwards
- [ ] Console output is streamed live and labels each Forward by its `alias`, reflecting lifecycle state changes as they happen
- [ ] `Ctrl-C` stops every Forward's underlying `kubectl` subprocess before the process exits (no orphans)
- [ ] One Forward reaching `Failed` is visible in the output but does not stop `kpf up` or other Forwards
- [ ] Manually verified end-to-end against a real config file and real cluster(s)
