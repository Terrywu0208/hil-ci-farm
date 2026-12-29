#!/bin/sh
# run_smoke.sh — headless Renode smoke for the STM32F746 target.
#
# Loads Renode's stock STM32F7 Discovery board + the official Dartino
# example ELF, runs 5 virtual seconds, quits. Success = exit 0, the
# machine reached "paused" after RunFor, and no unhandled exception.
# Model-coverage WARNINGs (ltdc/usart1) are expected and not failures.
#
# Usage: RENODE_DIR=/path/to/renode_portable sh run_smoke.sh
# The same script runs locally and in the hil-sim GitHub workflow, so a
# green CI means the local flow works too (and vice versa).
set -u
RENODE_DIR="${RENODE_DIR:?set RENODE_DIR to the Renode portable directory}"
HERE="$(cd "$(dirname "$0")" && pwd)"
LOG="${TMPDIR:-/tmp}/renode-smoke.log"

timeout 300 "$RENODE_DIR/renode" --disable-xwt --console --plain \
  -e "include @$HERE/stm32f746_smoke.resc" \
  -e "emulation RunFor '00:00:05'" \
  -e 'quit' >"$LOG" 2>&1
rc=$?
tail -5 "$LOG"
if [ "$rc" -ne 0 ]; then echo "SMOKE_FAIL renode exit $rc"; exit 1; fi
if grep -q "Unhandled Exception" "$LOG"; then echo "SMOKE_FAIL unhandled exception"; exit 1; fi
if ! grep -q "Machine paused" "$LOG"; then echo "SMOKE_FAIL emulation did not run to RunFor end"; exit 1; fi
echo "SMOKE_PASS stm32f746 dartino (simulated)"
