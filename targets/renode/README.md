# Renode target (P1)

Status: the smoke is live (`smoke/` — Renode 1.16.1 + STM32F746 + the
official Dartino example; SMOKE_PASS locally and in cloud CI), and the
full target is implemented in `p1_target.py` against the delivered P1
contract (see docs/interfaces/p1-contract.md): build via P1's Makefile,
host tests from P1's JUnit, boot driven by the farm's own monitor
commands, verdict from the contract marker sequence.
Design points (approved plan, section 2.1): renode-test (Robot) is the
test entry, one .resc per scenario, the load macro is named `load`
never `reset`, AdvanceImmediately on, all waits in virtual time, UART
archived with CreateFileBackend for immediate flushing, the version is
pinned and written into meta.json.
`session.py` adds an interactive monitor session (stdin-pipe) for
mid-run injection: pause -> change the world -> resume.
