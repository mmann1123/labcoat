"""Planted faults for the series (T), model-input (M), replication (R), screening (L) and workflow rules."""
import csv
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, os.path.join(SCRIPTS, "vendor"))

from lc import inputs, leakage, runs, screen, series, state  # noqa: E402
from lc.data import load_contract  # noqa: E402
from lc.util import Study  # noqa: E402

try:
    import numpy as np
except ImportError:  # the capture tests need numpy, like prov.capture itself
    np = None

def _put(path, mode, data):
    with open(path, mode) as f:
        f.write(data)


def _jdump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f)


def _get(path):
    with open(path) as f:
        return f.read()



def wcsv(path, rows, cols=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols or list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        git(self.tmp, "init", "-q")
        git(self.tmp, "config", "user.email", "t@example.org")
        git(self.tmp, "config", "user.name", "t")
        state.init(self.tmp, level="full")
        self.st = Study(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestSeries(Base):
    """A series must still be made of observations."""

    def make(self, proc_fn, n=60, months=12, raw_gaps=0.3):
        rng = random.Random(1)
        raw, proc = [], []
        for u in range(n):
            vals = [0.2 + 0.5 * max(0, 1 - abs(m - 6) / 4) + rng.gauss(0, 0.04) for m in range(months)]
            r = [None if rng.random() < raw_gaps and 0 < m < months - 1 else v for m, v in enumerate(vals)]
            raw.append({"id": f"u{u}", **{f"m{m}": ("" if v is None else round(v, 6)) for m, v in enumerate(r)}})
            proc.append({"id": f"u{u}", **{f"m{m}": round(v, 6) for m, v in enumerate(proc_fn(r, u))}})
        wcsv(os.path.join(self.tmp, "raw.csv"), raw)
        wcsv(os.path.join(self.tmp, "proc.csv"), proc)
        c = {"series": [{"file": "proc.csv", "id": "id", "columns": [f"m{m}" for m in range(months)],
                         "raw": {"file": "raw.csv"}}]}
        p = os.path.join(self.tmp, "contract.json")
        _jdump(c, p)
        return set(series.check(self.st, load_contract(self.st, p)).codes())

    @staticmethod
    def linear_fill(r, _u):
        out = list(r)
        for i, v in enumerate(out):
            if v is None:
                j = next(k for k in range(i + 1, len(out)) if r[k] is not None)
                k0 = i - 1
                out[i] = out[k0] + (r[j] - out[k0]) * (i - k0) / (j - k0)
        return out

    def test_clean_gap_fill_passes(self):
        self.assertNotIn("T5", self.make(self.linear_fill))
        self.assertNotIn("T1", self.make(self.linear_fill))

    def test_trend_line_replacing_data(self):
        # what went wrong in practice: a fitted trend written over every value, observations included
        def trend(r, _u):
            obs = [(i, v) for i, v in enumerate(r) if v is not None]
            n = len(obs)
            mx = sum(i for i, _ in obs) / n
            my = sum(v for _, v in obs) / n
            b = sum((i - mx) * (v - my) for i, v in obs) / sum((i - mx) ** 2 for i, _ in obs)
            return [my + b * (i - mx) for i in range(len(r))]
        c = self.make(trend)
        self.assertIn("T5", c)
        self.assertIn("T1", c)

    def test_forward_fill_runs(self):
        def ffill(r, _u):
            out, last = [], r[0]
            for i, v in enumerate(r):
                last = v if (v is not None and i < 3) else last
                out.append(last)
            return out
        self.assertIn("T3", self.make(ffill))

    def test_copied_series(self):
        first = {}

        def copy(r, u):
            f = self.linear_fill(r, u)
            first.setdefault("v", f)
            return first["v"] if u % 2 else f
        self.assertIn("T4", self.make(copy))


@unittest.skipIf(np is None, "numpy not installed")
class TestModelInputs(Base):
    def capture(self, X_train, X_hold, cols):
        import importlib
        import prov
        importlib.reload(prov)
        prov.ROOT = self.tmp
        prov.capture("m", "train", X_train, columns=cols)
        prov.capture("m", "holdout", X_hold, columns=cols)
        return set(inputs.check(self.st).codes())

    def dictionary(self, *rows):
        """Write labcoat/data_dictionary.csv: rows of (column, role)."""
        _put(self.st.p("data_dictionary.csv"), "w", "column,unit,min,max,missing_codes,description,role\n"
             + "".join(f"{c},,,,,,{r}\n" for c, r in rows))

    def error_codes(self, **kw):
        return {c for s, c, _m in inputs.check(self.st, **kw).items if s == "ERROR"}

    def msgs(self, code):
        return [m for _s, c, m in inputs.check(self.st).items if c == code]

    def test_clean(self):
        rng = np.random.default_rng(0)
        a = rng.normal(0, 1, (2000, 3))
        self.dictionary(("a", "feature"), ("b", "feature"), ("c", ""))
        self.assertEqual(self.capture(a, rng.normal(0, 1, (500, 3)), ["a", "b", "c"]) - {"M6"}, set())

    def test_empty_dictionary_warns_M8(self):
        rng = np.random.default_rng(0)
        self.capture(rng.normal(0, 1, (200, 2)), rng.normal(0, 1, (100, 2)), ["a", "b"])
        self.assertTrue(any("declares no columns" in m for m in self.msgs("M8")))
        self.assertIn("M8", self.error_codes(level="strict"))

    def warns(self, code, **kw):
        return [m for s, c, m in inputs.check(self.st, **kw).items if c == code and s == "WARNING"]

    def infos(self, code):
        return [m for s, c, m in inputs.check(self.st).items if c == code and s == "INFO"]

    def typed(self, name):
        _put(self.st.p("question.md"), "w", f"# Question\n\n**Study type:** {name}\n")

    def test_non_input_roles_block_undeclared_inputs_warn_M8(self):
        rng = np.random.default_rng(0)
        X = rng.uniform(0, 1, (300, 4))
        self.dictionary(("B*_*", "feature"), ("SHAPE_*", "geometry"))
        self.capture(X, X, ["B2_jan", "B2_feb", "SHAPE_AREA", "elev"])
        got = " ".join(self.msgs("M8"))
        self.assertIn("SHAPE_AREA: the data dictionary marks it geometry", got)
        self.assertNotIn("B2_jan", got)  # matched by the pattern
        self.assertIn("M8", self.error_codes())  # geometry in X blocks
        self.assertTrue(any("not in the data dictionary: elev" in m for m in self.warns("M8")))  # undeclared warns

    def test_split_and_weight_columns_outside_X_are_not_inputs(self):
        rng = np.random.default_rng(0)
        X = rng.uniform(0, 1, (300, 2))
        self.dictionary(("tile", "group"), ("w", "weight"), ("a", "feature"), ("b", "feature"))
        self.capture(X, X, ["a", "b"])  # tile goes to GroupKFold(groups=), w to sample_weight=
        self.assertEqual(self.error_codes(level="strict"), set())

    def test_dictionary_without_roles_is_not_an_input_list(self):
        rng = np.random.default_rng(0)
        X = rng.uniform(0, 1, (300, 2))
        self.dictionary(("a", ""))  # a units-and-ranges dictionary from before the role column
        self.capture(X, X, ["a", "b"])
        got = self.msgs("M8")
        self.assertFalse(any("not in the data dictionary" in m for m in got), got)
        self.assertTrue(any("gives no column a role" in m for m in self.warns("M8")), got)
        self.assertEqual(self.error_codes(), set())

    def test_unknown_role_warns(self):
        rng = np.random.default_rng(0)
        X = rng.uniform(0, 1, (300, 1))
        self.dictionary(("a", "feature"), ("w", "wieght"))
        self.capture(X, X, ["a"])
        self.assertTrue(any("does not know: wieght" in m for m in self.warns("M8")))

    def test_missing_indicator_follows_its_column_and_unused_features_are_info(self):
        rng = np.random.default_rng(0)
        X = rng.uniform(0, 1, (300, 2))
        self.dictionary(("sep", "feature"), ("slope", "feature"))
        self.capture(X, X, ["sep", "sep__missing"])
        self.assertEqual([m for m in self.msgs("M8") if "not in the data dictionary" in m], [])
        self.assertTrue(any("slope" in m for m in self.infos("M8")))

    def contract(self, body, typ=None):
        exp = os.path.join(self.tmp, "experiments", "e001")
        os.makedirs(exp, exist_ok=True)
        _jdump(body, os.path.join(exp, "contract.json"))
        t = f"- type: {typ}\n" if typ else ""
        _put(self.st.p("experiments.md"), "w",
             f"## E-001 x\n- status: done\n{t}- contract: experiments/e001/contract.json\n")

    def test_contract_id_and_target_are_never_inputs_M8(self):
        rng = np.random.default_rng(0)
        X = rng.normal(0, 1, (300, 3))
        self.contract({"id_col": "plot", "target": "yield", "ack": {}})
        self.capture(X, X, ["plot", "yield", "rain"])  # no dictionary at all
        got = " ".join(self.msgs("M8"))
        self.assertIn("plot: an experiment's contract names it as the id column", got)
        self.assertIn("yield: an experiment's contract names it as the target", got)
        self.assertNotIn("rain:", got)

    def test_unit_fixed_effects_in_a_causal_design(self):
        rng = np.random.default_rng(0)
        n = 400
        X = np.column_stack([np.repeat(np.arange(40), 10), rng.integers(0, 2, n), rng.normal(0, 1, n)])
        self.typed("Causal inference")
        self.contract({"id_col": "county_id", "inputs": "m", "ack": {}})
        self.dictionary(("treated", "treatment"), ("rain", "covariate"))
        self.capture(X, X, ["county_id", "treated", "rain"])
        self.assertIn("M8", self.error_codes())  # the contract's id in X still blocks until declared
        self.dictionary(("county_id", "fixed_effect"), ("treated", "treatment"), ("rain", "covariate"))
        self.assertEqual(self.error_codes(level="strict"), set())

    def test_soft_evidence_is_information_outside_prediction(self):
        rng = np.random.default_rng(0)
        X = rng.normal(0, 1, (300, 2))
        self.typed("Experiment")
        self.dictionary(("y", "outcome"))
        self.capture(X, X, ["block_id", "x"])  # an id-like name and an undeclared column
        self.assertEqual(self.warns("M8") + self.warns("M9"), [])
        self.assertTrue(self.infos("M9") and self.infos("M8"))
        self.typed("Prediction")
        self.assertTrue(self.warns("M9") and self.warns("M8"))

    def test_identifier_values_M9(self):
        rng = np.random.default_rng(0)
        n = 2000
        X = np.column_stack([rng.permutation(n) + 1000,            # shuffled row number: unique and dense
                             np.tile(np.arange(100), n // 100),    # a counter stepping by one
                             rng.choice(10**6, n, replace=False),  # unique but sparse: a count, an elevation
                             rng.integers(1, 366, n),              # a real integer feature (day of year)
                             rng.normal(0, 1, n)])
        cols = ["x_unique", "x_counter", "x_sparse", "doy", "evi"]
        self.dictionary(("x_*", "feature"), ("doy", "feature"), ("evi", "feature"))
        self.capture(X, X, cols)
        got = self.msgs("M9")
        self.assertTrue(any("x_unique" in m and "unique to every row" in m for m in got), got)
        self.assertTrue(any("x_counter" in m and "steps by one" in m for m in got), got)
        self.assertFalse(any("x_sparse" in m or "doy" in m or "evi" in m for m in got), got)
        self.assertIn("M9", self.error_codes())
        # a time trend declared on its own row stays in, reported as information
        self.dictionary(("x_*", "feature"), ("x_unique", "feature"), ("x_counter", "trend"), ("doy", "feature"),
                        ("evi", "feature"))
        self.assertNotIn("M9", self.error_codes())
        self.assertEqual(len(self.infos("M9")), 2)

    def test_identifier_needs_enough_rows(self):
        X = np.arange(30).reshape(-1, 1).astype(float)
        self.dictionary(("x", "feature"))
        self.capture(X, X, ["x"])
        self.assertEqual(self.msgs("M9"), [])

    def test_identifier_names_warn_and_clear_M9(self):
        rng = np.random.default_rng(0)
        X = rng.normal(0, 1, (300, 5))
        cols = ["FID", "plotId", "point", "dew_point", "ndvi_idx"]
        self.dictionary(("*", "feature"))
        self.capture(X, X, cols)
        got = self.warns("M9")
        self.assertEqual(sorted(m.split()[1].rstrip(":") for m in got), ["FID", "plotId", "point"], got)
        self.assertNotIn("M9", self.error_codes())  # a name alone warns
        self.assertIn("M9", self.error_codes(level="strict"))  # and must be resolved by gate 6
        self.dictionary(("*", "feature"), ("point", "feature"))  # declaring a column on its own row clears it
        _put(self.st.p("decisions.md"), "w", "# Decisions\n\n## D-001 plotId is a soil code\n- decision: keep\n")
        left = self.warns("M9", ack={"M9:m:plotId": "D-001"})
        self.assertEqual(len(left), 1, left)
        self.assertIn("FID", left[0])

    def shifted_and_acked(self):
        """Real covariate shift in column a (M6), acknowledged in the experiment's contract by D-001."""
        rng = np.random.default_rng(0)
        codes = self.capture(rng.normal(0, 1, (2000, 1)), rng.normal(3, 1, (500, 1)), ["a"])
        self.assertIn("M6", codes)
        _put(self.st.p("decisions.md"), "w", "# Decisions\n\n## D-001 tiles differ\n- decision: real shift\n")
        exp = os.path.join(self.tmp, "experiments", "e001")
        os.makedirs(exp)
        _jdump({"inputs": "m", "ack": {"M:m:a": "D-001"}}, os.path.join(exp, "contract.json"))
        _put(self.st.p("experiments.md"), "w", "## E-001 x\n- status: done\n- contract: experiments/e001/contract.json\n")
        return os.path.join(exp, "contract.json")

    def test_contract_acks_hold_in_the_study_wide_inputs_check(self):
        self.shifted_and_acked()
        self.assertNotIn("M6", inputs.check(self.st, ack=state.contract_acks(self.st)).codes())
        for n in (4, 6):  # gates 4 and 6 used to drop the contract's acks
            self.assertNotIn("M6", state.gate_checks(self.st, n).codes(), f"gate {n}")

    def test_all_findings_acked_is_not_no_captures(self):
        from unittest import mock
        from lc import data, util
        path = self.shifted_and_acked()
        empty = lambda *a, **k: util.Report()  # noqa: E731
        with mock.patch.object(data, "check", empty), mock.patch.object(leakage, "check", empty), \
                mock.patch.object(series, "check", empty):
            self.assertNotIn("M0", state.audit_contract(self.st, path).codes())
            _jdump({"inputs": "never_captured", "ack": {}}, path)
            self.assertIn("M0", state.audit_contract(self.st, path).codes())

    def test_zero_fill_at_the_model_boundary(self):
        rng = np.random.default_rng(0)
        tr = rng.uniform(0.02, 0.5, (2000, 2))
        ho = rng.uniform(0.02, 0.5, (1000, 2))
        ho[:400, 1] = 0.0  # 40% of a month zero-filled at prediction only
        c = self.capture(tr, ho, ["aug", "sep"])
        self.assertIn("M1", c)
        self.assertIn("M2", c)

    def test_in_range_fill_still_flagged_as_point_mass(self):
        rng = np.random.default_rng(0)
        tr = rng.uniform(-0.1, 0.9, (2000, 1))
        ho = rng.uniform(-0.1, 0.9, (1000, 1))
        ho[:400, 0] = 0.0  # zero is inside EVI's training range, so M1 cannot see it
        c = self.capture(tr, ho, ["evi_sep"])
        self.assertNotIn("M1", c)
        self.assertIn("M2", c)

    def test_column_order_and_nan(self):
        import importlib
        import prov
        importlib.reload(prov)
        prov.ROOT = self.tmp
        rng = np.random.default_rng(0)
        prov.capture("m", "train", rng.normal(0, 1, (100, 2)), columns=["a", "b"])
        ho = rng.normal(0, 1, (100, 2))
        ho[0, 0] = np.nan
        prov.capture("m", "holdout", ho, columns=["b", "a"])
        c = set(inputs.check(self.st).codes())
        self.assertIn("M5", c)
        self.assertIn("M4", c)


class TestRuns(Base):
    def commit_all(self):
        git(self.tmp, "add", "-A")
        git(self.tmp, "commit", "-q", "-m", "x")

    def write_script(self, body):
        p = os.path.join(self.tmp, "make.py")
        _put(p, "w", body)
        return p

    def test_run_record_and_replicate(self):
        self.write_script("import os\nos.makedirs('results', exist_ok=True)\n"
                          "s=int(os.environ['LABCOAT_SEED'])\nopen('results/r.csv','w').write(f'a,b\\n1,{s*2}\\n')\n")
        self.commit_all()
        rec = runs.run(self.st, [sys.executable, "make.py"], cwd=self.tmp, seed=7, outputs=["results"])
        self.assertEqual(rec["exit"], 0)
        self.assertIn("results/r.csv", rec["outputs"])
        snap = _get(self.st.p("envs", rec["env"] + ".txt"))
        self.assertIn("## pip freeze", snap)
        _jdump({"r": {"path": "results/r.csv"}}, self.st.p("sources.json"))
        self.assertNotIn("R1", runs.check(self.st).codes())
        ok, lines = runs.replicate(self.st, rec["id"])
        self.assertTrue(ok, lines)

    def test_replicate_reaches_ignored_data_inside_tracked_folder(self):
        # the scaffold tracks data/processed/.gitkeep and ignores the data itself
        os.makedirs(os.path.join(self.tmp, "data", "processed"))
        _put(os.path.join(self.tmp, "data", "processed", ".gitkeep"), "w", "")
        _put(os.path.join(self.tmp, ".gitignore"), "w", "data/processed/*\n!data/processed/.gitkeep\n")
        _put(os.path.join(self.tmp, "data", "processed", "fields.csv"), "w", "v\n3\n")
        self.write_script("import os\nos.makedirs('results', exist_ok=True)\n"
                          "v=open('data/processed/fields.csv').read().split()[1]\n"
                          "open('results/r.csv','w').write(f'a\\n{int(v)*2}\\n')\n")
        self.commit_all()
        rec = runs.run(self.st, [sys.executable, "make.py"], cwd=self.tmp, outputs=["results"])
        self.assertEqual(rec["exit"], 0)
        ok, lines = runs.replicate(self.st, rec["id"])
        self.assertTrue(ok, lines)
        self.assertEqual(_get(os.path.join(self.tmp, "data", "processed", "fields.csv")), "v\n3\n")

    def test_unrecorded_source_and_dirty_run(self):
        os.makedirs(os.path.join(self.tmp, "results"))
        _put(os.path.join(self.tmp, "results", "hand.csv"), "w", "a\n1\n")
        _jdump({"h": {"path": "results/hand.csv"}}, self.st.p("sources.json"))
        self.assertIn("R1", runs.check(self.st).codes())
        self.write_script("open('results/d.csv','w').write('a\\n2\\n')\n")
        self.commit_all()
        _put(os.path.join(self.tmp, "make.py"), "a", "# edited, not committed\n")
        with self.assertRaises(SystemExit):
            runs.run(self.st, [sys.executable, "make.py"], cwd=self.tmp, outputs=["results/d.csv"])
        runs.run(self.st, [sys.executable, "make.py"], cwd=self.tmp, outputs=["results/d.csv"], allow_dirty=True)
        _jdump({"d": {"path": "results/d.csv"}}, self.st.p("sources.json"))
        c = runs.check(self.st).codes()
        self.assertIn("R2", c)
        self.assertIn("R4", c)

    def test_replication_detects_nondeterminism(self):
        self.write_script("import os,random\nos.makedirs('results', exist_ok=True)\n"
                          "open('results/r.csv','w').write(f'a\\n{random.random()}\\n')\n")
        self.commit_all()
        rec = runs.run(self.st, [sys.executable, "make.py"], cwd=self.tmp, outputs=["results"])
        ok, lines = runs.replicate(self.st, rec["id"])
        self.assertFalse(ok)
        self.assertTrue(any(l.startswith("DIFFERS") for l in lines))

    def test_raw_manifest(self):
        raw = os.path.join(self.tmp, "data", "raw")
        os.makedirs(raw)
        _put(os.path.join(raw, "a.csv"), "w", "x\n1\n")
        runs.raw_add(self.st, os.path.join(raw, "a.csv"), "https://example.org/a")
        self.assertEqual(runs.check_raw(self.st).codes(), [])
        _put(os.path.join(raw, "b.csv"), "w", "y\n")
        self.assertIn("R8", runs.check_raw(self.st).codes())
        _put(os.path.join(raw, "a.csv"), "w", "x\n2\n")
        self.assertTrue(any("never change" in m for _, _, m in runs.check_raw(self.st).items))


class TestScreening(Base):
    def test_trail(self):
        os.makedirs(self.st.p("search"))
        wcsv(self.st.p("search", "s1.csv"), [{"doi": "10.1/a", "title": "A"}, {"doi": "10.1/b", "title": "B"}])
        wcsv(self.st.p("search", "s2.csv"), [{"doi": "10.1/a", "title": "A"}])
        seen, dup, todo = screen.import_searches(self.st)
        self.assertEqual((seen, dup, todo), (3, 1, 2))
        c = screen.check(self.st).codes()
        self.assertIn("L1", c)
        self.assertIn("L2", c)
        _put(self.st.p("screening.md"), "w", "## Include\n- I1: crop maps\n## Exclude\n- E1: not crops\n")
        rows = screen.read(self.st)
        rows[0].update(decision="include")
        rows[1].update(decision="exclude", criterion="E9")
        screen.write(self.st, rows)
        c = screen.check(self.st).codes()
        self.assertIn("L3", c)
        self.assertIn("L4", c)
        self.assertNotIn("L2", c)
        self.assertIn("excluded: 1", screen.summary(self.st))


class TestWorkflow(Base):
    def test_reopen_needs_a_decision(self):
        s = self.st.state
        s.update(stage=4, gates=[{"n": 1}, {"n": 2}, {"n": 3}])
        self.st.save_state(s)
        with self.assertRaises(SystemExit):
            state.reopen(self.st, 2, "D-009")
        with open(self.st.p("decisions.md"), "a") as f:
            f.write("\n## D-009 2026-01-01 new prior art\n- decision: re-search\n- revisit-if: n/a\n")
        state.reopen(self.st, 2, "D-009")
        self.assertEqual(self.st.state["stage"], 2)
        self.assertNotIn("S5", state.check_state(self.st).codes())

    def test_exploratory_cannot_confirm_or_feed_the_paper(self):
        with open(self.st.p("experiments.md"), "a") as f:
            f.write("\n## E-001 poke at data\n- status: exploratory\n")
        with open(self.st.p("findings.md"), "a") as f:
            f.write("\n## F-001 looks good\n- status: confirmed\n- experiment: E-001\n")
        self.assertIn("S4", state.check_state(self.st).codes())
        os.makedirs(os.path.join(self.tmp, "r"))
        _put(os.path.join(self.tmp, "r", "x.csv"), "w", "a\n1\n")
        _jdump({"x": {"path": "r/x.csv", "experiment": "E-001"}}, self.st.p("sources.json"))
        self.assertIn("R7", runs.check(self.st).codes())


class TestValidity(Base):
    def test_unseen_classes_and_bbox(self):
        exp = os.path.join(self.tmp, "e")
        rows = [{"id": f"t{i}", "split": "train", "group": f"g{i}", "x": 10 + i, "y": 50} for i in range(20)]
        rows += [{"id": f"h{i}", "split": "holdout", "group": f"h{i}", "x": 30 + i, "y": 50} for i in range(5)]
        rows[-1].update(x=50, y=12)  # x and y swapped
        wcsv(os.path.join(exp, "splits.csv"), rows)
        feats = [{"id": r["id"], "f": i, "label": "a" if r["split"] == "train" else ("b" if i % 2 else "a")}
                 for i, r in enumerate(rows)]
        wcsv(os.path.join(exp, "features.csv"), feats)
        _jdump({"splits": "splits.csv", "features": "features.csv", "target": "label",
                "holdout": {"type": "group", "bbox": [0, 40, 100, 60]}}, os.path.join(exp, "c.json"))
        c = leakage.check(self.st, os.path.join(exp, "c.json")).codes()
        self.assertIn("K8", c)
        self.assertIn("K9", c)


if __name__ == "__main__":
    unittest.main()
