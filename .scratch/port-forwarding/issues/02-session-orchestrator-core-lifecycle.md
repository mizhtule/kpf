# 02 — Session orchestrator (core lifecycle, fake launcher)

**What to build:** A Session orchestrator that accepts a validated list of `Forward` objects (from ticket 01) and an injected process-launcher interface, then starts one Forward per entry concurrently — including entries targeting different `context`s — and drives each through its lifecycle (`Starting → Active → Retrying → Failed`) independently of the others, per `CONTEXT.md`. On launcher-reported death, a Forward auto-restarts with exponential backoff, up to a retry cap; exhausting the cap moves it to `Failed`, which has no effect on any other Forward in the Session. The Session also supports a clean teardown (stop every underlying launcher for every Forward, regardless of individual Forward state). This ticket is verified entirely against a fake/in-memory launcher — no real `kubectl` subprocess involved.

**Blocked by:** 01 (needs the `Forward` type)

**Status:** ready-for-agent

- [ ] Session starts all Forwards from a validated list concurrently, including ones with different `context` values
- [ ] A Forward transitions `Starting → Active` when the launcher signals the tunnel is listening
- [ ] A Forward transitions to `Retrying` when the launcher reports it died, and back to `Active` on a successful relaunch
- [ ] A Forward that keeps failing exhausts a capped number of retries (with exponential backoff between attempts) and lands on `Failed`
- [ ] A Forward reaching `Failed` does not affect the state or operation of any other Forward in the Session
- [ ] Session-level teardown stops every Forward's launcher regardless of that Forward's individual state (`Starting`/`Active`/`Retrying`/`Failed`)
- [ ] All tests use a fake/in-memory launcher — no real subprocess or cluster access
