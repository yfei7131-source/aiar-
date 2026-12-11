#!/usr/bin/env bash
set -euo pipefail

# ZYD HALO IC01-R1-W-02 (W1) Read-Only Host & Xtensa Static Audit Runner
# GOVERNANCE:
# - ZERO edits to production firmware/src, firmware/include, configs, images, or prior ic01_r1* dirs!
# - Exports fixed 0ca5e6a92f374685f47fc159b5b1de563b187904 strictly to /tmp/zyd_halo_r1w_readonly/.
# - Captures raw stdout/stderr/exit_code into firmware/docs/ic01_r1w/logs/.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
R1W_DIR="${REPO_ROOT}/firmware/docs/ic01_r1w"
TOOLS_DIR="${R1W_DIR}/research_tools"
LOG_DIR="${R1W_DIR}/logs"
PROD_COMMIT="0ca5e6a92f374685f47fc159b5b1de563b187904"

WORK_BASE="/tmp/zyd_halo_r1w_readonly"
rm -rf "${WORK_BASE}"
mkdir -p "${WORK_BASE}/prod" "${WORK_BASE}/xt_obj" "${LOG_DIR}"

# Export clean read-only production firmware snapshot from fixed commit 0ca5e6a9
git -C "${REPO_ROOT}" archive "${PROD_COMMIT}" firmware | tar -x -C "${WORK_BASE}/prod"

CFLAGS_HOST="-std=c11 -Wall -Wextra -Werror -Wpedantic -O2"
CORE_SRCS="src/bsp/bsp_profiles.c src/core/sha256_hmac.c src/core/event_queue.c src/core/scheduler.c src/core/battery_mgr.c src/core/power_mgr.c src/core/state_machine.c src/core/dfu_mgr.c src/core/protocol_engine.c src/core/fw_app.c src/drivers/i2c/i2c_router.c src/drivers/mock/hal_mock.c src/drivers/esp32s3_stub/esp32s3_hal_adapter.c"

# 1. Host Read-Only Fast-Shed Path Audit
{
  echo "=== COMMAND: gcc ${CFLAGS_HOST} -Iinclude <0ca5e6a9 CORE_SRCS> test_w1_fast_shed_path_audit.c ==="
  echo "Date UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Compiler: $(gcc --version | head -n 1)"
  echo "Fixed Production Commit: ${PROD_COMMIT}"
  cd "${WORK_BASE}/prod/firmware"
  gcc ${CFLAGS_HOST} -Iinclude ${CORE_SRCS} "${TOOLS_DIR}/test_w1_fast_shed_path_audit.c" -o "${WORK_BASE}/w1_host_audit_bin"
  "${WORK_BASE}/w1_host_audit_bin"
  RC_HOST=$?
  echo "W1_HOST_SHED_AUDIT_EXIT_CODE=${RC_HOST}"
} > "${LOG_DIR}/w1_host_shed_audit.log" 2>&1

# 2. Read-Only Xtensa LX7 Static Code-Size & Instruction Audit on Unmodified 0ca5e6a9 Fast-Shed Path
TOOLCHAIN_BIN="/home/zyd/esp-toolchain/xtensa-esp-elf/bin"
{
  echo "=== READ-ONLY XTENSA LX7 STATIC INSTRUCTION & SYMBOL AUDIT ON UNMODIFIED 0ca5e6a9 ==="
  echo "Date UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Honesty Boundary: TARGET_CORE_ELF_COMPILE static inspection ONLY; idf.py ABSENT (full ESP-IDF image BLOCKED); physical silicon t0..t5 NOT_RUN."
  export PATH="${TOOLCHAIN_BIN}:${PATH}"
  which xtensa-esp32s3-elf-gcc
  xtensa-esp32s3-elf-gcc --version | head -n 1
  which idf.py || echo "IDF_PY=ABSENT"

  XT_CFLAGS="-std=c11 -Wall -Wextra -Werror -Wpedantic -Os -mlongcalls -ffunction-sections -fdata-sections -Iinclude"
  cd "${WORK_BASE}/prod/firmware"
  for src in src/core/fw_app.c src/core/battery_mgr.c src/core/power_mgr.c src/drivers/esp32s3_stub/esp32s3_hal_adapter.c; do
    base="$(basename "${src}" .c)"
    xtensa-esp32s3-elf-gcc ${XT_CFLAGS} -c "${src}" -o "${WORK_BASE}/xt_obj/${base}.o"
  done
  echo "XTENSA_READONLY_COMPILE_EXIT_CODE=$?"

  echo ""
  echo "--- Section Sizes (.text/.data/.bss) of Unmodified 0ca5e6a9 Fast-Shed Objects ---"
  xtensa-esp32s3-elf-size "${WORK_BASE}/xt_obj/"*.o

  echo ""
  echo "--- Symbol Sizes & Instruction Counts for Fast-Shed Functions ---"
  for spec in \
    "fw_app.o:halo_fw_app_on_hw_shed_n_irq" \
    "fw_app.o:halo_fw_app_on_rt_safety_irq" \
    "fw_app.o:halo_fw_app_latch_rtc_emergency_isr" \
    "battery_mgr.o:halo_bat_on_hw_shed_n_irq" \
    "battery_mgr.o:halo_bat_evaluate_safe_recovery" \
    "power_mgr.o:halo_pwr_enforce_rt_safety" \
    "esp32s3_hal_adapter.o:halo_esp32s3_r1d_execute_fast_shed" \
    "esp32s3_hal_adapter.o:halo_esp32s3_tca6408a_set_opt_en"; do
    obj="${spec%%:*}"
    fn="${spec##*:}"
    sym_line="$(xtensa-esp32s3-elf-nm -S --size-sort "${WORK_BASE}/xt_obj/${obj}" | { grep -E " [Tt] ${fn}$" || true; })"
    ins_cnt="$(xtensa-esp32s3-elf-objdump -d "${WORK_BASE}/xt_obj/${obj}" | awk -v fn="<${fn}>:" '$0 ~ fn {p=1; next} p && /^$/ {p=0} p && /^[[:space:]]*[0-9a-f]+:/ {c++} END {print c+0}')"
    has_heap="$(xtensa-esp32s3-elf-objdump -d "${WORK_BASE}/xt_obj/${obj}" | awk -v fn="<${fn}>:" '$0 ~ fn {p=1; next} p && /^$/ {p=0} p' | { grep -cE "malloc|calloc|realloc|free" || true; })"
    has_fpu="$(xtensa-esp32s3-elf-objdump -d "${WORK_BASE}/xt_obj/${obj}" | awk -v fn="<${fn}>:" '$0 ~ fn {p=1; next} p && /^$/ {p=0} p' | { grep -cE "\.(s|d)[[:space:]]" || true; })"
    echo "  ${obj}::${fn} | insns=${ins_cnt} | heap_refs=${has_heap} | fpu_ops=${has_fpu} | nm=[${sym_line}]"
  done
  echo "W1_READONLY_TARGET_STATIC_AUDIT_EXIT_CODE=0"
} > "${LOG_DIR}/w1_readonly_target_static_audit.log" 2>&1

# 3. Analytical & 00 R1-V V0/V1 Cross-Check Script
{
  echo "=== COMMAND: python3 research_tools/w1_shed_latency_budget_calc.py ==="
  echo "Date UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  python3 "${TOOLS_DIR}/w1_shed_latency_budget_calc.py"
  echo "W1_LATENCY_MODEL_CALC_EXIT_CODE=$?"
} > "${LOG_DIR}/w1_latency_model_calc.log" 2>&1

echo "ALL_W1_READONLY_AUDITS_COMPLETE"
