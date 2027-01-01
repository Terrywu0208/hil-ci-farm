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

## Rerun against P1 B3 / contract v0.7 (2027-01-01)

The gate was re-run when P1 landed B3 (signed OTA, commit
bc1bee9). Four things changed:

- **The cloud caught a real format bug first.** The hosted
  ci-hosted job runs apt's cppcheck 2.13.0, and it aborted with
  `Failed to add suppression. No id.` — root cause: a bare `#`
  line in the suppressions file. 2.13 strips the hash and parses
  the empty remainder as a suppression; 2.16 tolerates it.
  Reproduced locally with a from-source 2.13.0 build, fixed by
  removing the bare-`#` line, and the file now carries a warning
  comment. The gate was then verified green under **both**
  cppcheck 2.13.0 and 2.16.0.
- **The first finding is closed.** P1 deleted the flash_log.c
  dead assignment; its baseline suppression was removed and the
  gate stays green — the baseline mechanism working as designed.
  (P1 also zero-initialized the `seqs[]` arrays behind the
  test_flash.c analyzer note.)
- **Scope is now derived, not copied.** B3 changed the analyzed
  set (CORE_SRC gained sha256.c and image_auth.c; the host build
  gained the spi_nor driver and ed25519 include paths). The gate
  now expands `HOST_TEST_SRC` through make itself and reads the
  include flags from the host compile recipe, after a hand-kept
  list was caught silently analyzing a stale subset.
- **Three B3-new advisories baselined** (all const/redundancy
  style, verified by reading the code): a const-parameter
  suggestion in ota_core.c's verify path, const-array
  suggestions in spi_nor.c, and a redundant initialization in
  test_ota.c. Reported to P1 with this rerun. The host suite is
  now 47 tests; ASan/UBSan still report nothing.

## Gate policy

`static-analysis/run_gate.sh` exits non-zero on: any cppcheck
error/warning, any unsuppressed cppcheck finding outside the
baselined list, any clang-analyzer-core finding, or any
sanitizer report. Everything else prints and is counted. A gate
that is permanently red over baselined findings would be ignored
within a week; a gate that hides them would be lying. This one
documents them and goes red on anything new.

## Correction and second rerun (2027-01-01, evening)

The first cloud run of this gate after the 2.13 fix still
failed, and chasing it found two more things — one of them
ours.

**Farm defect (fixed): the sanitizer stage could silently test
a stale binary.** The stage ran `make test-host` in P1's own
build directory; when `build/host_tests` was newer than the
sources, make skipped the rebuild and the "sanitizer run"
executed whatever binary was already there. The cloud's fresh
checkout was the first environment guaranteed to rebuild — and
it failed. The stage now builds in an isolated `BUILD=build-san`
directory and removes it afterwards. Honest consequence: the
B1-era "ASan/UBSan 35/35, zero reports" record may itself have
run on a stale binary and cannot be retro-verified; treat the
v0.6 sanitizer claim as unverified. The cppcheck and clang-tidy
stages were never affected (they analyse sources directly).

**P1 finding (the failure the cloud actually hit):** with a
real sanitizer build, the host suite aborts on a UBSan report
in the vendored Ed25519 — `third_party/ed25519/ge.c:359`,
"left shift of negative value". It fires on the B3 tree and on
P1's current head alike, whenever the suite is genuinely built
with `-fsanitize=undefined`. Benign on gcc/clang in practice,
UB by the letter, third-party code. The gate now runs UBSan in
recover mode and fails on ANY report except that exact one
(file + check), which is allowlisted and reported here; ASan
stays fully fatal. P1's options: patch the vendored shift to
unsigned, or scope their own sanitizer runs the same way.
With the forced rebuild and the filter, the gate is green on
both the B3 tree and P1's current head (9584ed4).
