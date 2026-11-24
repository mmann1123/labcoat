# Pipeline

Numbered steps, run in order by `00_run_all.py`: `01_build_data.py`, `02_train.py`, `03_predict.py`, `04_evaluate.py`.
Every step takes `--dry-run`, skips work whose outputs exist, and redoes it with `--force`. Training and prediction
both import `src/PKG/preprocess.py`; there is no separate inference preprocessing.
