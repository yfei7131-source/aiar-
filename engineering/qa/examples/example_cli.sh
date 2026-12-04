#!/usr/bin/env bash
# Runnable CLI usage examples for Agent 0, Agent 4, and Agent 6
set -euo pipefail

QA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$QA_DIR"

# 1. Detect local native / WSL2 tools
python3 -m zyd_qa detect-tools

# 2. Validate an Agent 6 JLCEDA export sample (exits 0 on PASS)
python3 -m zyd_qa jlceda --input "$QA_DIR/examples/sample_agent6_jlceda_export.json"

# 3. Example one-click validation (uncomment & set PKG_ROOT to your local package)
# python3 -m zyd_qa validate --package /mnt/d/ZYD-Toolchain/ZYD_HALO_INT-02-CR01-R5-R6-R1_MASTER_Package --out-dir /tmp/qa_run
