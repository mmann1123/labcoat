"""One preprocessing path for training and prediction.

Fit on training data only. Save the fitted object with the model. Prediction calls the same transform() with that
object, so imputation, scaling and their order can never differ between training and inference (labcoat D1, D2, D3).
Missing values are filled with a training statistic, never a constant outside the training range, and a missing
indicator is kept so the model can tell a filled value from an observed one.

The object documents itself: fit() records what it was fitted on, contract_steps() writes the pipeline section of an
experiment's contract.json from what the code did (not from what anyone remembers), and transform(..., capture=)
profiles the exact matrix handed to the model so labcoat can compare training and prediction inputs (M-rules).
"""
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "labcoat"))


class Preprocessor:
    def __init__(self, columns, add_indicators=True):
        self.columns = list(columns)
        self.add_indicators = add_indicators
        self.median_ = self.mean_ = self.std_ = None
        self.fit_info_ = {}

    def fit(self, train: pd.DataFrame, split="train"):
        if split != "train":
            raise ValueError("fit only on training data")
        x = train[self.columns]
        self.median_ = x.median()
        filled = x.fillna(self.median_)
        self.mean_ = filled.mean()
        self.std_ = filled.std().replace(0, 1)
        self.fit_info_ = {"split": split, "rows": int(len(train)), "date": str(date.today()),
                          "missing_share": {c: float(v) for c, v in x.isna().mean().items() if v > 0}}
        return self

    def transform(self, df: pd.DataFrame, capture=None) -> pd.DataFrame:
        """capture=("experiment_tag", "train" | "holdout" | ...) profiles the output for labcoat."""
        if self.median_ is None:
            raise RuntimeError("fit on training data first")
        x = df[self.columns]
        miss = x.isna()
        out = (x.fillna(self.median_) - self.mean_) / self.std_
        if self.add_indicators:
            out = pd.concat([out, miss.astype(np.int8).add_suffix("__missing")], axis=1)
        if capture:
            import prov  # labcoat/prov.py
            prov.capture(capture[0], capture[1], out)
        return out

    def contract_steps(self):
        """The 'pipelines' entry of contract.json, generated from this object."""
        steps = []
        for path in ("train", "inference"):
            steps += [{"op": "impute", "path": path, "operator": "median", "fit_on": "train", "order": 1, "columns": "*"},
                      {"op": "scale", "path": path, "operator": "standard", "fit_on": "train", "order": 2, "columns": "*"}]
            if self.add_indicators:
                steps.append({"op": "encode", "path": path, "operator": "missing_indicator", "fit_on": "none",
                              "order": 3, "columns": "*"})
        return {"name": type(self).__name__, "fitted": self.fit_info_, "steps": steps}

    def write_contract(self, path, name=None):
        """Put this object's steps into an experiment's contract.json (replacing an entry of the same name), so the
        contract describes the code that ran, not what anyone remembers. Call it after fit()."""
        p = Path(path)
        c = json.loads(p.read_text()) if p.exists() else {}
        entry = self.contract_steps()
        entry["name"] = name or entry["name"]
        c["pipelines"] = [x for x in c.get("pipelines", []) if x.get("name") != entry["name"]] + [entry]
        p.write_text(json.dumps(c, indent=1) + "\n")
        return p

    def to_json(self, path):
        with open(path, "w") as f:
            json.dump({"columns": self.columns, "add_indicators": self.add_indicators, "fit_info": self.fit_info_,
                       "median": self.median_.to_dict(), "mean": self.mean_.to_dict(), "std": self.std_.to_dict()}, f)

    @classmethod
    def from_json(cls, path):
        with open(path) as f:
            d = json.load(f)
        p = cls(d["columns"], d["add_indicators"])
        p.fit_info_ = d.get("fit_info", {})
        p.median_, p.mean_, p.std_ = (pd.Series(d[k]) for k in ("median", "mean", "std"))
        return p
