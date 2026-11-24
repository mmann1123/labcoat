"""The preprocessing contract: fitted on training only, identical at prediction, fills inside the training range."""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PKG.preprocess import Preprocessor  # noqa: E402


class TestPreprocess(unittest.TestCase):
    def test_holdout_gap_gets_training_value(self):
        train = pd.DataFrame({"a": [0.1, 0.2, 0.3], "b": [1.0, 2.0, 3.0]})
        hold = pd.DataFrame({"a": [np.nan, 0.2], "b": [2.0, np.nan]})
        p = Preprocessor(["a", "b"]).fit(train)
        out = p.transform(hold)
        self.assertEqual(out.loc[0, "a"], p.transform(pd.DataFrame({"a": [0.2], "b": [2.0]})).loc[0, "a"])
        self.assertEqual(out["a__missing"].tolist(), [1, 0])

    def test_statistics_come_from_training_only(self):
        train = pd.DataFrame({"a": [0.1, 0.2, 0.3]})
        p = Preprocessor(["a"]).fit(train)
        before = p.median_.copy()
        p.transform(pd.DataFrame({"a": [9.0, np.nan]}))
        pd.testing.assert_series_equal(before, p.median_)


    def test_contract_comes_from_the_code(self):
        import json
        import tempfile
        train = pd.DataFrame({"a": [0.1, 0.2, 0.3]})
        p = Preprocessor(["a"]).fit(train)
        path = Path(tempfile.mkdtemp()) / "contract.json"
        p.write_contract(path, name="model A")
        p.write_contract(path, name="model A")  # idempotent: replaced, not appended
        c = json.loads(path.read_text())
        self.assertEqual(len(c["pipelines"]), 1)
        steps = c["pipelines"][0]["steps"]
        self.assertTrue(all(s["fit_on"] in ("train", "none") for s in steps))
        self.assertEqual({s["path"] for s in steps}, {"train", "inference"})


if __name__ == "__main__":
    unittest.main()
