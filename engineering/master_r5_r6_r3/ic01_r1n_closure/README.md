# ZYD HALO｜IC01-R1-N-00｜Integrated Power Verification (`00_MASTER`)

- **Governance**: `NOT FROZEN / NOT FOR FAB`｜`verdict = CONDITIONAL`｜`final_architecture_selected = false`｜`formal_routing_authorized = false`
- **Branch**: `agent/master-r5-r6-r3` (PR `#14` stays `OPEN`)
- **Starting HEAD**: `933497ba0889f18acfa2218e6972ef8284c436fc` (`SIGNOFF.json` blob `736c9242ff56e65234acb905bd5a36d94fa8a824`)
- **Write Scope**: Strictly isolated inside `engineering/master_r5_r6_r3/ic01_r1n_closure/`.

## Key Native `ngspice-42` Results (`N01`–`N04`)

| Item | Result | Status |
|---|---|---|
| **N01 Route A (100 mW, `M01-A2` + `N02-C1` + `N03`)** | `t_switch=30ms`, `t_end=550ms` (**`520.0 ms` dwell >= 500 ms**): `v_min = 3.108496 V` (`20 µs`), **`3.108496 V`** (`5 µs` full `520 ms` dwell), `I_rb = 35.614 mA < 38.1 mA`, residual `0.0 mW`; `120 / 180 mW` FAIL | `CONDITIONAL_MODEL_PASS` |
| **N01 Route B (80 mW, `M01-B` + `N02-C1` + `N03`)** | **`520.0 ms` dwell**: `v_min = 3.11099 V` (`20 µs`), **`3.11099 V`** (`5 µs` full `520 ms` dwell), `I_rb = 32.734 mA < 38.1 mA`; `100 / 120 / 180 mW` FAIL | `CONDITIONAL_MODEL_PASS` |
| **N01 Baseline (`M01-A2` 100 mW + `M02-B2` + `N03`)** | `v_min = 3.111111 V`, `I_rb = 36.234 mA` (direct `R1M-GPT-HW-01` comparison) | `COMPARISON_BASELINE` |
| **N02 Unified `N02-C1` (`178k/189k/15M`)** | `0.0 kHz` DC chatter, `0.0002 V` step settle, `-0.46 / -4.49 mA` (`40/80 ns` @ `24 mV/µs`), `-5.91 mA` (`40 ns` @ `50 mV/µs`), `0–60 °C` 4-branch `-4.21..-4.59 mA`, 4-branch `I_Q` cut `-62%` vs `M02-B2` (`2.22 mW @ 3.15 V` / `3.17 mW @ 3.80 V`) | Chatter & `HW-05` CLOSED in model; low-OD `TPD-01` **`BLOCKED`** |
| **N03 Slow Droop + POR + VPOR (`U41 TLV333`)** | `10u / 100u / 1m / 5m / 50m / DC` all **`<= 0.0293 V`** (`0.0000 ms` dangerous release, zero pulse-width waivers); healthy `3.80 V` = `3.0919 V`; async `VPOR` <= `0.7169 V` (`0.0324 V` settled); `U39 SBVS050` `12..28 ms` guaranteed, `U40 SLVSB08` typ-only **`BLOCKED`** | `HW-03` CLOSED in model; `U40` POR **`BLOCKED`** |

## Independent Verification

```bash
python engineering/master_r5_r6_r3/ic01_r1n_closure/run_all_ic01_r1n_verify.py
python engineering/master_r5_r6_r3/ic01_r1n_closure/run_all_ic01_r1n_verify.py --run-spice
```
