# ZYD HALO — IC01-R1-P-04 (`engineering/me/ic01_r1p/`)

Isolated native FreeCAD 1.1.3 incremental mechanical, spatial, thermal, and whole-glasses mass verification for fixed `R1-O` (`de4ac840`) `O04` Option 1 (`Route A +30 / Route B +26`) and Option 2 (`Route A +32 / Route B +28`) relative to the `R1-L` isolated study (`351 FPs`).

* **Status**: `REWORK` (`FAIL_ALL_FOUR_OPTIONS_ON_EXISTING_OUTLINES`) — `NOT FROZEN / NOT FOR FAB`
* **Formal 338-FP PCB Baseline (`1db37ef3`)**: 100% UNMODIFIED & READ-ONLY
* **Reproduce natively in WSL2 FreeCAD 1.1.3**:
  ```bash
  export PYTHONDONTWRITEBYTECODE=1
  export PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib
  export LD_LIBRARY_PATH=/mnt/d/ZYD-Toolchain/freecad/lib
  /mnt/d/ZYD-Toolchain/freecad/bin/python -u -B run_me_ic01_r1p_verify.py
  ```
