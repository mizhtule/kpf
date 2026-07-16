# 03 — Real kubectl process launcher

**What to build:** A concrete implementation of the Session's process-launcher interface (from ticket 02) that spawns a real `kubectl port-forward` subprocess per Forward — scoped to that Forward's `context`, targeting `<workload_type>/<service>` in its `namespace`, mapping `local_port:remote_port` — per ADR-0001. The launcher detects kubectl's "Forwarding from ..." output to signal the tunnel is `Active`, detects unexpected subprocess death to signal failure back to the Session, and exposes a stop operation that terminates the subprocess. It relies entirely on the developer's existing kubeconfig contexts and auth (including exec-based auth plugins like `gke-gcloud-auth-plugin`) exactly as invoking `kubectl` directly would.

**Blocked by:** 02 (needs the launcher interface Session defines)

**Status:** ready-for-agent

- [ ] Launcher spawns `kubectl port-forward` scoped to the Forward's `context`, `namespace`, `workload_type`/`service`, and port mapping
- [ ] Launcher signals "listening/Active" only after observing kubectl's "Forwarding from" confirmation, not merely on process spawn
- [ ] Launcher signals failure when the subprocess exits unexpectedly
- [ ] Launcher's stop operation terminates the subprocess (no orphaned kubectl processes left behind)
- [ ] Launcher conforms to the interface defined in ticket 02, so it can be substituted for the fake launcher in Session without any Session-side changes
- [ ] Manually verified against a real cluster/context (this ticket's behavior can't be fully covered by unit tests alone; document how it was hand-verified)
