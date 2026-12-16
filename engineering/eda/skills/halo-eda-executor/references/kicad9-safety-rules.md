# KiCad 9 Safety & Compatibility Rules (ZYD HALO)

## 1. File-Format Version Lock
- **Baseline Official Toolchain**: KiCad `9.0.9` (`/usr/bin/kicad-cli` and `/usr/bin/python3` `pcbnew` in WSL Ubuntu-24.04).
- **Verified Hazard**: Saving any `.kicad_pcb` with Windows KiCad `10.0.7` upgrades the file header from `(version 20240108)` / `(version 20241229)` to `(version 20260206)`. KiCad `9.0.9` fails to load `(version 20260206)` with exit code `3`.
- **Rule**: Always execute writes with KiCad `9.0.9`. KiCad `9.0.9` outputs `(version 20241229)` which passes BOTH KiCad `9.0.9` (`rc=0`) and KiCad `10.0.7` (`rc=0`).

## 2. Manufacturing Rule Immutability
- `.kicad_dru` and `.kicad_pro` MUST stay byte-identical before and after any routing, placement, or repair action.
- Current JLCPCB 6L Free-POFV Candidate Rules (`PCB1_Right_Main_r6r1.kicad_dru`):
  - General clearance: `>= 0.09 mm` (router enforces `>= 0.105 mm` with margin)
  - RF clearance (`RF_50OHM`, `RF_ANT`): `>= 0.12 mm` (router enforces `>= 0.135 mm`)
  - Power bus (`VBUS_5V_MAIN`, `VSYS_TRUNK`): width `>= 0.18 mm`, clearance `>= 0.15 mm`
  - General track width: `>= 0.09 mm`
  - Through-via: OD `>= 0.35 mm`, drill `>= 0.20 mm`, annular width `>= 0.075 mm`
  - Hole clearance: `>= 0.20 mm` (drill edge to any different-net copper on ALL 6 copper layers)
  - Hole-to-hole clearance: `>= 0.25 mm` (between ANY two vias, including same-net!)
  - Copper-to-edge clearance: `>= 0.20 mm`

## 3. Zero-Deletion & Preservation Invariants
- Never delete valid pre-existing traces or vias to improve metrics.
- Surgical relocation of a DRC-violating via is allowed ONLY when:
  1. The via is explicitly flagged by native KiCad DRC (`hole_clearance`).
  2. All attached traces are re-terminated with continuous clearance verification.
  3. Zero net disconnection or dangling tracks are introduced.
  4. The exact old/new coordinates and reconnected segments are logged in the patch JSON.

## 4. EasyEDA Pro / Format Conversion Gate
- LCEDA-Pro desktop (`v41.2.1`) + `easyeda-agent` (`v1.17.0`/`v1.20.0`) require an interactive GUI/Web window with manually enabled external interaction; all 202 live actions have `needsWindow: true`.
- Offline `easyeda pcb route solve` is restricted to 2-layer TOP/BOTTOM single-layer zero-via hops.
- Zero verified lossless KiCad 9 ↔ EasyEDA Pro round-trip path exists.
- Therefore, EasyEDA Pro converted files MUST NOT be used as a formal ZYD HALO engineering baseline.
