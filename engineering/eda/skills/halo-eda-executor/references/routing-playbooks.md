# High-Density Escape, Power Pour & DRC Repair Playbooks

## Playbook A — High-Density Fine-Pitch Region (e.g., U1 QFN + 0.30 mm FPCs)
1. Inspect region unconnected ratlines and existing copper density:
   `halo_eda_exec.py inspect <pcb> --region "5.0,0.0,17.5,7.8" --with-drc`
2. Keep `ANT1` RF radiation keepout (`X=[0.0, 5.25], Y=[0.0, 4.10]`) strictly free of non-RF copper/vias/zones.
3. Add a bounded `In2.Cu` `GND` reference plane (`X >= 5.30`, `Y in [0.25, 7.55]`, clearance `0.15 mm`, `ISLAND_REMOVAL_MODE_ALWAYS`) so outer-layer `GND` pads stitch directly downward via POFV vias without consuming outer routing channels.
4. Run 6-layer A* routing with off-grid escape stubs (`grid_step=0.05 mm`, `max_states=65000`), using `In1/In3` for horizontal bias and `In2/In4` for vertical bias.
5. Refill all copper zones via `pcbnew.ZONE_FILLER` AFTER routing so clearances auto-update around new vias/tracks.
6. Gate with `check-drc` (Agent 1 `zyd_qa` + KiCad 9.0.9 native DRC) and `check-mech`.

## Playbook B — Power Connection & `hole_clearance` Repair Region (e.g., PMIC/Chargers/Protection)
1. Enable `--repair-hole-clearance` to micro-relocate DRC-violating vias (`0.02 mm` fine spiral search + stretched/bridged track reconnection) BEFORE routing new nets.
2. Add a bounded `In2.Cu` `GND` copper pour across the power region (`clearance=0.15 mm`, thermal relief spokes `0.18 mm`) and stitch unconnected `GND` islands via short L-stubs + POFV vias.
3. Route power trunks (`SW_3V3`, `3V3`, `VSYS`, `VBUS_5V`, `VBAT_SW_*`, `VCC_CMP_*`) FIRST at `0.18 mm` (falling back to `0.12 mm` only on non-`VBUS_5V_MAIN`/`VSYS_TRUNK` congested pins), then route gate-drive and analog feedback signals.
4. Verify zero regressions across the `PCB1_FRONT_30MM` (3.10 mm stack) to `PCB1_REAR_12MM` (2.40 mm stack) mechanical boundary.

## Playbook C — Selective Patch Application onto Agent 0's R5-R6-R2
1. Run `apply-patch --dry-run` against R5-R6-R2 to preview accepted vs conflict-skipped primitives.
2. Optionally filter to specific nets (`--nets "SW_3V3,3V3,GND"`) or disable relocations/zones (`--no-relocations`, `--no-zones`).
3. Apply to a candidate copy (`--out`), inspect the emitted JSON + Agent 1 `zyd_qa diff` report, and adopt only verified improvements.
