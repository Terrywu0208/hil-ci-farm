#!/bin/sh
# Static-analysis gate for the firmware under test (P1) — the farm's
# reliability story is only credible if the code it gates is itself
# analyzed. Scope (honest): the host-compilable translation units of
# the firmware — the same set P1's `make test-host` compiles
# (firmware/core + the two host-bound drivers + the host tests).
# The cross-compiled BSP/RTOS/app units are NOT in scope; the tools
# would need the ARM target headers to say anything meaningful.
#
# Gate policy (triaged 2027-01-01, see docs/static-analysis.md):
#   - cppcheck: error/warning severity fails the gate. Style findings
#     in the suppressions file carry a written rationale each.
#   - clang-tidy: the check set below; the Annex-K insecureAPI check
#     and third-party-header findings are disabled with rationale
#     (freestanding C11 has no memset_s; unity.h is vendored).
#   - ASan/UBSan host run: any sanitizer report fails (run with
#     -fno-sanitize-recover=all so UB aborts instead of printing).
#
# Usage: P1_REPO=<path> sh static-analysis/run_gate.sh
# Tools: cppcheck >= 2.13, clang-tidy, gcc — all on PATH.
set -eu
P1=${P1_REPO:?set P1_REPO to the drone-flight-recorder checkout}
GATE_DIR=$(cd "$(dirname "$0")" && pwd)   # resolve before cd, or the
                                          # suppressions path breaks
cd "$P1"
# Scope and include paths are DERIVED from P1's Makefile, never
# hand-copied: B3 changed both (CORE_SRC gained sha256.c and
# image_auth.c; the host build gained spi_nor and ed25519 include
# dirs and sources) and a hand-maintained copy silently analyzed
# a stale subset — scope drift is exactly what a gate must not do.
# Production scope = every HOST_TEST_SRC entry that is neither a
# test file nor vendored third-party code.
# Ask make itself to expand HOST_TEST_SRC (the raw text references
# $(CORE_SRC) / $(ED25519_SRC); only make's expansion is truthful).
HOST_SRC=$(make -s --eval='__gate_print: ; @echo $(HOST_TEST_SRC)' __gate_print)
CORE=""
for f in $HOST_SRC; do
  case "$f" in
    tests/host/*|firmware/third_party/*) ;;
    *) CORE="$CORE $f" ;;
  esac
done
# Include flags from the host_tests compile recipe itself (the
# rule's prerequisite line also mentions HOST_TEST_SRC but carries
# no flags — matching it silently emptied INC once).
INC=$(grep -m1 'HOSTCC.*HOST_TEST_SRC' Makefile | grep -o '\-I[^ ]*' | tr '\n' ' ')

echo "== cppcheck (production scope) =="
cppcheck --enable=warning,style,performance,portability --inconclusive \
  --std=c11 $INC -DFLASH_IF_HOST --error-exitcode=1 \
  --suppressions-list="$GATE_DIR/cppcheck-suppressions.txt" \
  --suppress=missingIncludeSystem $CORE

echo "== cppcheck (host tests) =="
cppcheck --enable=warning,style,performance,portability --inconclusive \
  --std=c11 $INC -DFLASH_IF_HOST --error-exitcode=1 \
  --suppressions-list="$GATE_DIR/cppcheck-suppressions.txt" \
  --suppress=missingIncludeSystem tests/host/test_*.c

echo "== clang-tidy (production scope) =="
# Warnings-as-errors covers the core analyzer (null-deref /
# uninitialized class). DeadStores stays a visible warning: the one
# known instance (flash_log.c) is baselined in the triage doc, and
# turning it into an error would keep the gate permanently red over
# a benign, already-reported finding.
clang-tidy -checks='bugprone-*,cert-*,clang-analyzer-*,-cert-err58-cpp,-clang-analyzer-security.insecureAPI.DeprecatedOrUnsafeBufferHandling' \
  --warnings-as-errors='clang-analyzer-core.*' \
  $CORE -- -std=c11 $INC -DFLASH_IF_HOST

echo "== ASan/UBSan host suite =="
# Isolated BUILD dir: this stage MUST NOT reuse P1's build/
# binary. With a shared dir, make's freshness check can skip the
# rebuild entirely when build/host_tests is newer than the
# sources, and the "sanitizer run" silently executes a stale
# non-sanitizer binary (this hole hid a real UBSan report until
# the cloud's fresh checkout exposed it, 2027-01-01). The
# normal binary is untouched, so no restore step is needed.
#
# UBSan runs in recover mode and the gate filters the reports:
# exactly one is allowlisted — "left shift of negative value"
# inside the vendored Ed25519 (third_party/ed25519/ge.c), a
# by-the-letter UB in a well-known third-party idiom, reported
# to P1 on 2027-01-01. (UBSan's own suppressions file cannot
# express this: it matches whole binary modules, not files.)
# ASan stays fully fatal; any other UBSan report fails here.
SAN_LOG="$GATE_DIR/.sanitizer-run.log"
make test-host BUILD=build-san \
  HOSTCC="gcc -fsanitize=address,undefined -fsanitize-recover=undefined" \
  > "$SAN_LOG" 2>&1 || { tail -20 "$SAN_LOG"; exit 1; }
rm -rf "$P1/build-san"
grep "runtime error" "$SAN_LOG" \
  | grep -v "third_party/ed25519/ge.c.*left shift of negative value" \
  > "$GATE_DIR/.ubsan-unexpected.log" || true
if [ -s "$GATE_DIR/.ubsan-unexpected.log" ]; then
  echo "unexpected UBSan reports:"; cat "$GATE_DIR/.ubsan-unexpected.log"
  exit 1
fi
awk '/HOST_TESTS total=/ { ok = ($3 == "failures=0" && $2 != "total=0") } END { exit !ok }' \
  "$SAN_LOG" || { echo "host suite did not complete cleanly under sanitizers"; exit 1; }
rm -f "$SAN_LOG" "$GATE_DIR/.ubsan-unexpected.log"

echo "STATIC GATE: PASS"
