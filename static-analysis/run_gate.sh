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
make test-host HOSTCC="gcc -fsanitize=address,undefined -fno-sanitize-recover=all"
make test-host   # restore the normal binary

echo "STATIC GATE: PASS"
