# Data

- `raw/`: inputs exactly as received. Never edit; add a row to `raw/MANIFEST.csv` (file, source URL or path, date, sha256, licence). External inputs that cannot be copied (too large, licensed) get a manifest row with their absolute path and checksum.
- `interim/`: intermediate products of `pipeline/`.
- `processed/`: model-ready tables. Profile each split with `python labcoat/lcprofile.py <file> --out <experiment>/profile_<split>.csv`.

Everything except `raw/MANIFEST.csv` and this README is git-ignored; it is rebuilt by `pipeline/`.
