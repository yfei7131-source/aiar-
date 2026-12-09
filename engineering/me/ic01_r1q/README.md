# ZYD HALO — IC01-R1-Q-04 (`engineering/me/ic01_r1q/`)

Isolated native FreeCAD 1.1.3 independent mechanical, spatial, thermal, and whole-glasses mass verification for fixed `R1-P` (`13c8d364`) `P01` four high-integration candidates (`Opt1-A`, `Opt1-B`, `Opt2-A`, `Opt2-B`) relative to the `R1-L` isolated study (`351 FPs`).

* **Verdict**: `REWORK` (`Option 1 PCB2 = 13/13 PASS`, ALL 4 options `FAIL` on `PCB1`) — `NOT FROZEN / NOT FOR FAB`
* **Formal 338-FP PCB Baseline (`1db37ef3`)**: 100% UNMODIFIED & READ-ONLY
* **Reproduce natively in WSL2 FreeCAD 1.1.3**:
  ```bash
  export PYTHONDONTWRITEBYTECODE=1
  export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib
  export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
  /mnt/d/ZYD-Toolchain/freecad/bin/python -u -B run_me_ic01_r1q_verify.py
  ```
