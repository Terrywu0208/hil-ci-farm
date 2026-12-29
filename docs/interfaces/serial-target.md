# SerialTarget — real-board interface (specification, not yet built)

Status: **interface frozen, implementation deferred** until a real
board joins the farm (post-trial hardware decision). The farm's
orchestrator only ever talks to `targets/base.py:Target`, so a real
board slots in without touching tests, injection, or reporting.

## What a SerialTarget must provide

| Capability | Contract |
|---|---|
| `build()` | Same artefact contract as the sim targets: fixed paths, hashes in meta.json. Cross-build happens on the farm host, never on the board. |
| `flash(image)` | SWD/JTAG via the farm host (OpenOCD or vendor CLI). Must verify by read-back hash, not by tool exit code — the same lesson as QEMU's sentinel rule: trust the evidence channel, not the launcher. |
| `capture_serial()` | USB-UART capture to a file, byte-identical role to Renode's file backend / QEMU's `-serial file:`. Marker protocol is firmware-side and unchanged. |
| `power_cycle()` | Programmable relay / smart PDU on the farm host. This is where REAL power-cut injection lives; timing source is the host clock and results are labelled `hardware`, never `simulated`. |
| `run_boot()` | flash -> power on -> capture until sentinel or timeout -> same RunResult shape as sim targets. |

## Farm-host rules (from the 2026-12-29 all-cloud decision)

- The farm host is a dedicated small always-on machine at the bench.
  The user's laptop is NEVER a farm node and never a runner.
- The board, its debugger, and its power relay wire to the farm host
  only. CI (GitHub-hosted) dispatches to it via a self-hosted runner
  registered ONLY when the board exists — that runner is disabled by
  default and is not part of the current cloud setup.
- Safety interlock: relay control requires the target's config to
  declare `power_control: true`; the orchestrator refuses to power
  cycle a target that did not opt in.

## What does NOT change when hardware arrives

- Marker protocol, JUnit reporting, quarantine, bisect wrapper: all
  target-agnostic already.
- Honesty labels: sim results keep `simulated (Renode|QEMU, ...)`
  forever; hardware results get their own label and the two are
  never averaged together.
