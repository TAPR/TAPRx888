#!/usr/bin/env bash
# Copper DRC gate: DRC a board's copper exactly as saved, errors only.
#
# kicad-cli / KiBot exporters plot the zone fill SAVED in the .kicad_pcb; they
# never refill. So the board that is DRC'd must be the very file that is plotted:
#   - scripts/build_release.sh refills zones into its ephemeral checkout, saves,
#     then runs this on that file as a HARD gate before generating any output.
#   - scripts/run_checks.sh runs this on the same kind of refilled copy so the
#     dev-checks artifacts and verdict match what a release would ship.
# No --refill-zones here on purpose: refilling is the caller's explicit step, and
# this check verifies the result. Only error-severity violations fail it.
#
# Usage: scripts/check_fab_copper.sh [PCB] [REPORT]
# Exit:  0 = clean, 1 = error violations, 2 = DRC could not run.
set -uo pipefail

PCB="${1:-TAPRX-888.kicad_pcb}"
RPT="${2:-reports/drc_copper.rpt}"
mkdir -p "$(dirname "$RPT")"
rm -f "$RPT"

kicad-cli pcb drc "$PCB" -o "$RPT" --severity-error --exit-code-violations
rc=$?

if [ "$rc" -eq 0 ]; then
  echo "Copper DRC: no errors ($PCB)"
  exit 0
fi
if [ ! -s "$RPT" ]; then
  echo "ERROR: kicad-cli DRC did not run on $PCB (exit $rc, no report)" >&2
  exit 2
fi

{
  echo "ERROR: copper DRC found error violations in $PCB -- this copper must not"
  echo "be fabricated. Violations ($RPT):"
  grep -E '^\[|^ +@\(' "$RPT" | head -60
} >&2
exit 1
