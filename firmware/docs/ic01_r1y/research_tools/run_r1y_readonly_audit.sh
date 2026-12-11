#!/usr/bin/env bash
set -euo pipefail

# ZYD HALO IC01-R1-Y-02 (Y1) Read-Only Pre-Fault 155 mW Host Counterexample & Model Runner
# GOVERNANCE:
# - ZERO edits to production firmware/src, firmware/include, configs, images, or prior ic01_r1* dirs!
# - Exports fixed 0ca5e6a92f374685f47fc159b5b1de563b187904 strictly to /tmp/zyd_halo_r1y_readonly/.
# - Does NOT repeat R1-W's 6 latency regimes or Xtensa static dump (inherited by reference from 6bc91a2e).
# - Captures raw stdout/stderr/exit_code into firmware/docs/ic01_r1y/logs/.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
R1Y_DIR="${REPO_ROOT}/firmware/docs/ic01_r1y"
TOOLS_DIR="${R1Y_DIR}/research_tools"
LOG_DIR="${R1Y_DIR}/logs"
PROD_COMMIT="0ca5e6a92f374685f47fc159b5b1de563b187904"

WORK_BASE="/tmp/zyd_halo_r1y_readonly"
rm -rf "${WORK_BASE}"
mkdir -p "${WORK_BASE}/prod" "${LOG_DIR}"

git -C "${REPO_ROOT}" archive "${PROD_COMMIT}" firmware | tar -x -C "${WORK_BASE}/prod"

CFLAGS_HOST="-std=c11 -Wall -Wextra -Werror -Wpedantic -O2"
CORE_SRCS="src/bsp/bsp_profiles.c src/core/sha256_hmac.c src/core/event_queue.c src/core/scheduler.c src/core/battery_mgr.c src/core/power_mgr.c src/core/state_machine.c src/core/dfu_mgr.c src/core/protocol_engine.c src/core/fw_app.c src/drivers/i2c/i2c_router.c src/drivers/mock/hal_mock.c src/drivers/esp32s3_stub/esp32s3_hal_adapter.c"

# 1. Host Read-Only Pre-Fault Counterexample Audit (Y1-CE-01..05)
{
  echo "=== COMMAND: gcc ${CFLAGS_HOST} -Iinclude <0ca5e6a9 CORE_SRCS> test_y1_prefault_power_audit.c ==="
  echo "Date UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Compiler: $(gcc --version | head -n 1)"
  echo "Fixed Production Commit: ${PROD_COMMIT}"
  cd "${WORK_BASE}/prod/firmware"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} "${TOOLS_DIR}/test_y1_prefault_power_audit.c" -o "${WORK_BASE}/y1_host_audit_bin"
  "${WORK_BASE}/y1_host_audit_bin"
  RC_HOST=$?
  echo "Y1_HOST_PREFAULT_AUDIT_EXIT_CODE=${RC_HOST}"
} > "${LOG_DIR}/y1_host_prefault_audit.log" 2>&1

# 2. Independent Analytical Power Domain, Burst Fallacy & Static Source Audit (Y1-CE-06 + X1 cross-check)
{
  echo "=== COMMAND: python3 research_tools/y1_prefault_power_model_calc.py ==="
  echo "Date UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  python3 "${TOOLS_DIR}/y1_prefault_power_model_calc.py"
  echo "Y1_POWER_FEASIBILITY_MODEL_EXIT_CODE=$?"
} > "${LOG_DIR}/y1_power_feasibility_model.log" 2>&1

echo "ALL_Y1_READONLY_AUDITS_COMPLETE"
