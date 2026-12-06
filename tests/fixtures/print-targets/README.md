These are rendered pages of the calibration PDF produced by `make_targets.py`. The vision tests exercise the printed marker and checkerboard. Both pages are synthetic and require no camera or captured images.

To regenerate, create `output/pdf/`, run `.venv/bin/python make_targets.py` from the repository root, then run `pdftoppm -scale-to 1000 -png output/pdf/gimbal-tracking-targets.pdf tests/fixtures/print-targets/target`.
