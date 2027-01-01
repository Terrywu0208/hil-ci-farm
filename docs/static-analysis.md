# Static analysis gate — scope, first triage (2027-01-01)

A farm that sells firmware reliability has to analyze the firmware,
not just run it. This gate covers, with cppcheck 2.16.0 and
clang-tidy 23.1.8:

- **Production scope**: the firmware's host-compilable units — the
  exact set P1's `make test-host` compiles (firmware/core/*.c,
  drivers/bme280/bme280.c, drivers/flash_if/flash_if.c), with the
  host build's include paths and `-DFLASH_IF_HOST`.
- **Test scope**: P1's host tests (tests/host/test_*.c).
- **Sanitizers**: the same host suite rebuilt with
  `-fsanitize=address,undefined -fno-sanitize-recover=all`.
- **Farm side**: the farm has no C of its own (Python + Rust +
  YAML by design); its Rust component is gated with clippy
  (0 warnings) and cargo test (5/5).

Out of scope, stated plainly: the cross-compiled BSP/RTOS/app
translation units. The analyzers would need the ARM target headers
and the FreeRTOS configuration to say anything meaningful there;
pretending otherwise would inflate the finding counts with noise.

## First-run results (all runs reproduced by static-analysis/run_gate.sh)

| Tool / scope | Findings | Errors | Warnings |
|---|---|---|---|
| cppcheck, production | 33 | 0 | 0 |
| cppcheck, host tests | 2 | 0 | 0 |
| clang-tidy, production | 58 | 0 | 0 |
| clang-tidy, host tests | 45 | 0 | 0 |
| ASan+UBSan host suite | 35/35 tests pass | 0 reports | — |
| clippy (uart-anomaly) | 0 | — | 0 |

138 raw findings were triaged one by one. Disposition:

- **True defect (1, minor)** — `firmware/core/flash_log.c`: a store
  to `off` that is never read, flagged independently by both tools
  (clang-tidy DeadStores; cppcheck redundantAssignment). Benign
  today (the neighboring `last_end` carries the value the code
  needs), but it is dead weight in a scan loop and exactly the kind
  of thing a gate exists to catch. **Reported to the firmware
  project; not fixed from here** (the farm does not edit the
  firmware repo). Baselined in the suppressions file with a note
  to remove the line when the firmware side fixes it.
- **Test-robustness note (1)** — clang-tidy CallAndMessage ×2 in
  test_flash.c: the analyzer cannot prove the scan function fills
  the result array the test then asserts on. The suite passes with
  exactly those values, so today they are false positives — but
  the test would read uninitialized memory if the scan ever
  returned fewer entries. Reported with the triage.
- **False positives with rationale** — the 20
  insecureAPI.DeprecatedOrUnsafeBufferHandling hits are all
  memset/memcpy; the suggested Annex K replacements (memset_s)
  do not exist in this freestanding C11 toolchain. Disabled in
  the gate config with this rationale recorded in run_gate.sh.
- **Scope artifacts** — cppcheck's 29 unusedFunction hits are the
  library units analyzed without their (cross-compiled) callers;
  the 2 cert-int09-c hits are inside the vendored Unity headers.
  Suppressed with rationale.
- **Advisory style classes** — bugprone-signed-bitwise (59 across
  scopes; verified samples are unsigned register/CRC idioms whose
  operands promote through int — e.g. crc.c operates on uint16_t
  with unsigned literals throughout), bugprone-macro-parentheses
  (8), bugprone-easily-swappable-parameters (10), and two
  cppcheck style notes in P1's tests (a const suggestion, the
  test_ota.c dead store — the same line clang-tidy found).
  Kept visible as warnings; none gate.

## Gate policy

`static-analysis/run_gate.sh` exits non-zero on: any cppcheck
error/warning, any unsuppressed cppcheck finding outside the
baselined list, any clang-analyzer-core finding, or any
sanitizer report. Everything else prints and is counted. A gate
that is permanently red over baselined findings would be ignored
within a week; a gate that hides them would be lying. This one
documents them and goes red on anything new.
