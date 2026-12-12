#!/usr/bin/env bash
# Runs inside the TDX VM, from the copied client/ directory. The workload key is born here and never leaves.
#   vm-enrol.sh raw-quote          test quote for the policy (step 5)
#   vm-enrol.sh keygen             create the workload key, print its public key (fund it with ~0.05 SOL)
#   vm-enrol.sh enrol ALT          challenge, quote, QE step, quote step
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv sync -q
PY="$(pwd)/.venv/bin/python"
KEY=/root/paidmodel/workload.json
case "${1:?raw-quote|keygen|enrol ALT}" in
  raw-quote) sudo "$PY" cc.py raw-quote --out /tmp/raw-quote.bin && sudo chmod 644 /tmp/raw-quote.bin ;;
  keygen)    sudo "$PY" cc.py keygen "$KEY" ;;
  enrol)     sudo env CC_PROGRAM="${CC_PROGRAM:-}" "$PY" cc.py enrol --workload "$KEY" --alt "${2:?ALT address}" --quote-out /tmp/enrol-quote.bin ;;
esac
