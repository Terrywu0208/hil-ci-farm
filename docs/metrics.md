# Farm metrics (measured 2027-01-01 unless a run is cited)

"Green" is not a metric. These are the farm's numbers, each tied to
the run that produced it. Times marked (sim) are simulated time
(Renode virtual time / QEMU icount); wall times are real seconds on
the stated runner.

## Test inventory

| Layer | Count | What |
|---|---|---|
| Firmware host unit tests (P1) | 47 | Unity suite via `make test-host`; also the ASan/UBSan run (47/47, 0 reports). 35 at contract v0.6; B3's signed-OTA and SPI-NOR tests brought it to 47 |
| Farm unit tests (pytest) | 6 | report converter ×2, quarantine ×3, P1 boot integration ×1 (env-gated) |
| Rust tool tests (cargo) | 5 | uart-anomaly unit tests; clippy 0 warnings |
| Fault-injection cases | 6 | freeze, absent, stall, log-commit cut, OTA bad-CRC, OTA erase cut |
| OTA wire scenarios | 2 | mid-program power cut; clean transfer + confirm |
| Power-cut scenarios | 2 | 2-cut recovery; 8-cut soak (recovered 0 → 163, monotonic) |
| Corrupt-image cases | 3 types | bitflip, header damage, CRC zeroing (CI runs 2 per push) |
| Bisect scenarios | 3 | A planted regression, B skip path, C real-history fix boundary |
| Boot gates | 2 targets | P1 Renode boot (8 markers); P2 QEMU chain (4 stages to BOOT_OK) |
| Static-analysis gate | 4 stages | cppcheck ×2 scopes, clang-tidy, ASan/UBSan (docs/static-analysis.md) |

Unit-test total: **58**. Scenario/case layer: **19** distinct
scenarios above, each with its own manifest in `results/`.

## Suite runtimes

Cloud, hil-sim run #18 (commit ad5c8b5, GitHub-hosted runners,
jobs in parallel; total wall 105 s):

| Job | Wall | Core step |
|---|---|---|
| renode-smoke | 28 s | smoke boot 22 s |
| p1-boot | 76 s | farm run (build → host tests → Renode boot) 30 s |
| p1-corrupt | 86 s | two corrupt cases 35 s |
| sim | 7 s | skeleton job (echo-level; the real P2 chain runs locally) |

Cloud, ci-hosted run #19 (same commit): 20 s total.

Local reference runs (this sandbox, shared CPU — expect variance):
the P1 boot gate's first full run took 87.6 s wall for 10 s (sim);
the P2 QEMU chain took 240.3 s wall for 243.68 s (sim, icount).
From 2027-01-01 every `run_p1` meta.json carries its own
`wall_seconds`, so future runtime numbers come from the runs
themselves, not from log archaeology.

## Reporting

Every farm run emits JUnit XML (`junit.xml` next to its meta.json)
and a Markdown summary; the hosted p1-boot/p1-corrupt jobs upload
their run directories (logs, meta, JUnit) as artifacts with
`if: always()`. The farm's own pytest suite emits JUnit in CI via
ci-hosted (test_report) and locally with `--junitxml`
(see results/metrics-2027-01-01/).

## v0.7 addendum (2027-01-01)

P1's B3 release (contract v0.7) changed the counts above: host
tests 35 → 47, unit total 46 → 58. The OTA scenario family was
restructured around staging + signing: the mid-transfer cut and
the four session fault cases pass on v0.7; the three verify-path
cases (clean confirm, bad CRC, bad signature) are implemented on
the Robot harness but currently blocked by a platform finding
handed to P1 (the verify path does not complete in this sandbox
under any harness, P1's own suite included — full evidence in
docs/fault-injection.md). They are counted as implemented, not
as passing.
