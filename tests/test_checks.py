"""Each planted fault must fire its exact rule code, and the clean study must pass. Run: python -m unittest -v"""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, os.path.join(SCRIPTS, "vendor"))

from lc import cites, data, leakage, numcheck, state  # noqa: E402
from lc.util import Study, read_csv, read_text  # noqa: E402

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
    cols = cols or list(rows[0].keys())
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def wtxt(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def prof(col, n=100, miss=0, lo=0.02, hi=0.6, med=0.2, zero=0, sent=0):
    return {"column": col, "n": n, "n_missing": miss, "min": lo, "max": hi, "median": med, "n_zero": zero, "n_sentinel": sent}


STEPS_OK = [
    {"op": "impute", "path": "train", "operator": "median", "fit_on": "train", "order": 1, "columns": "*"},
    {"op": "impute", "path": "inference", "operator": "median", "fit_on": "train", "order": 1, "columns": "*"},
    {"op": "scale", "path": "train", "operator": "standard", "fit_on": "train", "order": 2},
    {"op": "scale", "path": "inference", "operator": "standard", "fit_on": "train", "order": 2},
]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q"], cwd=self.tmp)
        state.init(self.tmp, level="full")
        self.st = Study(self.tmp)
        self.exp = os.path.join(self.tmp, "experiments", "e001")
        os.makedirs(self.exp)
        self.contract = {"train_splits": ["train"], "test_splits": ["holdout"],
                         "profiles": {"train": "profile_train.csv", "holdout": "profile_holdout.csv"},
                         "pipelines": [{"name": "m", "steps": [dict(s) for s in STEPS_OK]}],
                         "holdout": {"type": "random"}, "ack": {}}
        self.ptrain = [prof("b1"), prof("b2")]
        self.phold = [prof("b1"), prof("b2")]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_contract(self):
        wcsv(os.path.join(self.exp, "profile_train.csv"), self.ptrain)
        wcsv(os.path.join(self.exp, "profile_holdout.csv"), self.phold)
        p = os.path.join(self.exp, "contract.json")
        _jdump(self.contract, p)
        return p

    def codes(self, rep):
        return set(rep.codes())

    def data(self):
        return self.codes(data.check(self.st, self.write_contract()))

    def leak(self):
        return self.codes(leakage.check(self.st, self.write_contract()))


class TestData(Base):
    def test_clean(self):
        self.assertEqual(self.data(), set())
        self.assertEqual(self.leak(), set())

    def test_zero_fill_at_inference_only(self):
        # the published failure: training never misses b2, holdout misses it, inference fills a constant 0
        steps = self.contract["pipelines"][0]["steps"]
        steps[1].update(operator="const", value=0, fit_on="none")
        self.phold[1] = prof("b2", miss=41, zero=0)
        c = self.data()
        self.assertTrue({"D2", "D3", "D4"} <= c, c)

    def test_holdout_fit(self):
        self.contract["pipelines"][0]["steps"][3]["fit_on"] = "holdout"
        self.assertIn("D1", self.data())
        self.assertIn("K5", self.leak())

    def test_unhandled_gap(self):
        self.contract["pipelines"][0]["steps"] = [s for s in STEPS_OK if s["op"] == "scale"]
        self.phold[0] = prof("b1", miss=10)
        self.assertIn("D4", self.data())

    def test_unit_mismatch(self):
        self.phold[0] = prof("b1", lo=200, hi=6000, med=2000)
        self.assertIn("D6", self.data())

    def test_undeclared_nodata(self):
        self.phold[0] = prof("b1", lo=0, zero=7)
        self.assertIn("D7", self.data())

    def test_dictionary_range(self):
        wcsv(self.st.p("data_dictionary.csv"), [{"column": "b1", "unit": "reflectance", "min": 0, "max": 1,
                                                 "missing_codes": "", "description": ""}])
        self.phold[0] = prof("b1", hi=1.7)
        self.assertIn("D5", self.data())

    def test_missingness_ack(self):
        self.phold[0] = prof("b1", miss=30)
        self.assertIn("D4", self.data())
        with open(self.st.p("decisions.md"), "a") as f:
            f.write("\n## D-001 2026-01-01 accept b1 gap\n- decision: scored on subsets\n- revisit-if: never\n")
        self.contract["ack"] = {"D4:b1": "D-001"}
        self.assertNotIn("D4", self.data())



class TestLeakage(Base):
    def split_rows(self, **kw):
        rows = [{"id": f"tr{i}", "split": "train", "group": f"g{i % 5}", "x": i * 5000.0, "y": 0.0, "t": 2018}
                for i in range(30)]
        rows += [{"id": f"te{i}", "split": "holdout", "group": f"h{i}", "x": 500000.0 + i * 5000, "y": 0.0, "t": 2020}
                 for i in range(10)]
        return rows

    def test_group(self):
        rows = self.split_rows()
        rows[-1]["group"] = "g1"
        wcsv(os.path.join(self.exp, "splits.csv"), rows)
        self.contract.update(splits="splits.csv", holdout={"type": "group"})
        self.assertIn("K1", self.leak())

    def test_spatial(self):
        rows = self.split_rows()
        rows[-1]["x"], rows[-1]["y"] = 5050.0, 0.0  # 50 m from a training point, 1 km buffer
        wcsv(os.path.join(self.exp, "splits.csv"), rows)
        self.contract.update(splits="splits.csv", holdout={"type": "spatial", "buffer": 1000})
        self.assertIn("K3", self.leak())

    def test_spatial_clean(self):
        wcsv(os.path.join(self.exp, "splits.csv"), self.split_rows())
        self.contract.update(splits="splits.csv", holdout={"type": "spatial", "buffer": 1000})
        self.assertNotIn("K3", self.leak())

    def test_temporal(self):
        rows = self.split_rows()
        rows[-1]["t"] = 2017
        wcsv(os.path.join(self.exp, "splits.csv"), rows)
        self.contract.update(splits="splits.csv", holdout={"type": "temporal"})
        self.assertIn("K4", self.leak())

    def test_duplicates_and_target(self):
        rows = self.split_rows()
        wcsv(os.path.join(self.exp, "splits.csv"), rows)
        feats = []
        for i, r in enumerate(rows):
            lab = ["a", "b", "c"][i % 3]
            feats.append({"id": r["id"], "f1": str(i % 7), "leak": {"a": 1, "b": 2, "c": 3}[lab] + 0.001 * i, "label": lab})
        feats[-1].update(f1=feats[0]["f1"], leak=feats[0]["leak"], label=feats[0]["label"])  # duplicate of a train row
        wcsv(os.path.join(self.exp, "features.csv"), feats)
        self.contract.update(splits="splits.csv", features="features.csv", target="label")
        c = self.leak()
        self.assertIn("K2", c)
        self.assertIn("K6", c)

    def test_missing_splits(self):
        self.contract.update(holdout={"type": "spatial", "buffer": 100})
        self.assertIn("K7", self.leak())


class TestNumbers(Base):
    def setUp(self):
        super().setUp()
        wcsv(os.path.join(self.tmp, "results", "t1.csv"), [{"model": "A", "f1": "0.6561"}, {"model": "B", "f1": "0.6042"}])
        _jdump({"t1": {"path": "results/t1.csv", "script": "x.py", "feeds": "Table 1"}}, self.st.p("sources.json"))
        numcheck.lock(self.st)
        cwd = os.getcwd()
        os.chdir(self.tmp)
        try:
            import importlib
            import prov
            importlib.reload(prov)
            prov.ROOT = self.tmp
            n = prov.Numbers(script=os.path.join(self.tmp, "make_numbers.py"))
            n.emit("BestF", source="t1", selector="col=f1; where model==A", label="F1 of model A")
            n.emit("GapF", value=0.6561 - 0.6042, sources=["t1"], how="A minus B")
            n.write()
            wtxt(os.path.join(self.tmp, "paper", "figures", "fig.pdf"), "pdf")
            prov.record_output(os.path.join(self.tmp, "paper", "figures", "fig.pdf"), script=None, inputs=["t1"])
        finally:
            os.chdir(cwd)
        self.tex = os.path.join(self.tmp, "paper", "article.tex")

    def check(self, body, level="full"):
        wtxt(self.tex, body)
        return self.codes(numcheck.check(self.st, level=level))

    def test_clean(self):
        c = self.check("Best is \\nBestF{} and the gap \\nGapF.\n\\includegraphics{figures/fig.pdf}\n")
        self.assertEqual(c, set(), c)

    def test_label_and_n4_names_the_matching_number(self):
        with open(self.st.p("numbers.json")) as f:
            self.assertEqual(json.load(f)["BestF"]["label"], "F1 of model A")
        rep = numcheck.check(self.st)
        wtxt(self.tex, "Model A reaches 0.656 macro-F1.\n")
        msgs = [m for _s, c, m in numcheck.check(self.st).items if c == "N4"]
        self.assertTrue(any("\\nBestF (F1 of model A)" in m and "lc numbers --replace" in m for m in msgs), msgs)
        del rep

    def test_untraced_literal(self):
        self.assertIn("N4", self.check("The model reaches 0.73 macro-F1.\n"))
        self.assertNotIn("N4", self.check("We use a rate of 0.01. % lit-ok: learning rate, a setting\n"))

    def test_wide_literals_are_flagged(self):
        for body in ["RMSE fell to 12.34 mm.", "The effect was 1.5 points.", "Recall was 0.5.",
                     "The coefficient was -0.32.", "The coefficient was $-0.32$.", "The coefficient was −0.32.",
                     "Accuracy rose by 73\\%.", "Accuracy rose by 73 percent.", "We labelled 12,345 pixels.",
                     "We labelled 12{,}345 pixels.", "The gap is 4.2\\% wide.", "AUC of .81 overall."]:
            self.assertIn("N4", self.check(body + "\n"), body)

    def test_reference_numbers_are_not_results(self):
        for body in ["See Section 2.1 and Fig. 3.2.", "As in Table~4.1 and Eq. 2.3.", "Built with Python 3.11 and R 4.3.1.",
                     "Using version 1.2.3 of the tool.", "Significant at p < .05 and p<0.001.", "Data from 2024.01.15 on.",
                     "In 2021 we visited 3 sites.", "See \\cite{smith.2021} and \\ref{fig:1.2}."]:
            self.assertNotIn("N4", self.check(body + "\n"), body)

    def test_old_default_regex_is_upgraded(self):
        from lc.util import DEFAULT_CONFIG, PAST_DEFAULTS
        cfg = dict(self.st.config, literal_regex=PAST_DEFAULTS["literal_regex"][0],
                   literal_whitelist=PAST_DEFAULTS["literal_whitelist"][0])
        _jdump(cfg, self.st.p("config.json"))
        self.st = Study(self.tmp)
        self.assertEqual(self.st.config["literal_regex"], DEFAULT_CONFIG["literal_regex"])
        self.assertIn("N4", self.check("The coefficient was -0.32.\n"))
        cfg["literal_regex"] = r"XYZ\d"
        _jdump(cfg, self.st.p("config.json"))
        self.assertEqual(Study(self.tmp).config["literal_regex"], r"XYZ\d")

    def test_undefined_macro(self):
        self.assertIn("N5", self.check("\\nWorstF\n"))

    def test_stale_number(self):
        wcsv(os.path.join(self.tmp, "results", "t1.csv"), [{"model": "A", "f1": "0.7000"}, {"model": "B", "f1": "0.6042"}])
        c = self.check("\\nBestF\n")
        self.assertTrue({"N3", "N6", "N2"} <= c, c)

    def test_figure_not_in_manifest(self):
        self.assertIn("N1", self.check("\\includegraphics{figures/other.pdf}\n"))

    def test_figure_changed(self):
        wtxt(os.path.join(self.tmp, "paper", "figures", "fig.pdf"), "edited by hand")
        self.assertIn("N1", self.check("\\includegraphics{figures/fig.pdf}\n"))

    def test_strict_turns_warning_into_error(self):
        rep = numcheck.check(self.st, level="strict") if self.check("0.73\n", level="strict") else None
        self.assertTrue(any(c == "N4" for _, c, _ in rep.errors))


class TestCites(Base):
    def setUp(self):
        super().setUp()
        lit = os.path.join(self.tmp, "literature")
        wtxt(os.path.join(lit, "paper.pdf"), "%PDF fake")
        with open(os.path.join(lit, "paper.pdf"), "rb") as fh:
            sha = hashlib.sha256(fh.read()).hexdigest()[:16]
        wtxt(os.path.join(lit, "paper.md"), f"# A paper\n**Citation:** X (2020). A paper. DOI: 10.1/abc\n**Key:** `x2020paper`\n"
                                            f"**PDF:** `paper.pdf`\n**PDF sha256:** `{sha}`\n**Status:** complete\n")
        wtxt(os.path.join(lit, "references.bib"), "@article{x2020paper,\n title={A paper}}\n@article{nobrief2020,\n title={B}}\n")
        _jdump({"paper.md": {"key": "x2020paper", "status": "verified"},
                   "other.md": {"key": "bad2020", "status": "title-mismatch"}}, self.st.p("bib.json"))
        self.tex = os.path.join(self.tmp, "paper", "article.tex")

    def check(self, body, claims=False):
        wtxt(self.tex, body)
        return self.codes(cites.check(self.st, claims=claims))

    def test_clean(self):
        self.assertEqual(self.check("Shown before \\citep{x2020paper}.\n"), set())

    def test_missing_key(self):
        self.assertIn("C1", self.check("See \\cite{ghost2021}.\n"))

    def test_no_briefer(self):
        self.assertIn("C3", self.check("See \\cite{nobrief2020}.\n"))

    def test_unverified(self):
        with open(os.path.join(self.tmp, "literature", "references.bib"), "a") as f:
            f.write("@article{bad2020,\n title={C}}\n")
        self.assertIn("C2", self.check("See \\cite{bad2020}.\n"))

    def test_pdf_changed(self):
        wtxt(os.path.join(self.tmp, "literature", "paper.pdf"), "%PDF another file")
        self.assertIn("C4", self.check("See \\cite{x2020paper}.\n"))

    def test_claims_cycle(self):
        self.assertIn("C6", self.check("Trees transfer well \\citep{x2020paper}.\n", claims=True))
        cites.sync_claims(self.st)
        rows = read_csv(self.st.p("claims.csv"))
        rows[0].update(verdict="supports", quote="trees transfer well across regions", page="3",
                       checked_against="pdf")
        wcsv(self.st.p("claims.csv"), rows, cites.CLAIM_COLS)
        self.assertNotIn("C6", self.check("Trees transfer well \\citep{x2020paper}.\n", claims=True))
        self.assertIn("C7", self.check("Trees transfer very well \\citep{x2020paper}.\n", claims=True))

    def test_match_by_doi_and_title_and_exempt(self):
        lit = os.path.join(self.tmp, "literature")
        wtxt(os.path.join(lit, "p2.pdf"), "%PDF b")
        wtxt(os.path.join(lit, "p2.md"), "# Domain Adaptation under Missingness Shift\n**Citation:** Zhou et al. (2023).\n"
                                         "Wrapped line. DOI: 10.1234/zz\n**PDF:** `p2.pdf`\n")
        wtxt(os.path.join(lit, "p3.md"), "# LightGBM: A Highly Efficient Gradient Boosting Decision Tree\n**PDF:** `p2.pdf`\n")
        with open(os.path.join(lit, "references.bib"), "a") as f:
            f.write("@article{myzhou,\n title={Other words},\n doi={10.1234/ZZ}}\n"
                    "@inproceedings{ke2017,\n title={{LightGBM}: A highly efficient gradient boosting decision tree}}\n"
                    "@misc{dataset1,\n title={Some data}}\n")
        cfg = json.loads(_get(self.st.p("config.json")))
        cfg["cite_exempt"] = {"dataset1": "dataset, not a paper"}
        _jdump(cfg, self.st.p("config.json"))
        self.st = Study(self.tmp)
        self.assertNotIn("C3", self.check("A \\cite{myzhou}. B \\cite{ke2017}. C \\cite{dataset1}.\n"))

    def _set_cfg(self, **kw):
        cfg = json.loads(_get(self.st.p("config.json")))
        cfg.update(kw)
        _jdump(cfg, self.st.p("config.json"))
        self.st = Study(self.tmp)

    def _claim(self, body, **row):
        self.check(body, claims=True)
        cites.sync_claims(self.st)
        rows = read_csv(self.st.p("claims.csv"))
        for r in rows:
            r.update(row)
        wcsv(self.st.p("claims.csv"), rows, cites.CLAIM_COLS)
        return cites.check(self.st, claims=True)

    def test_claims_in_every_section_by_default(self):
        body = "\\section{Introduction}\nTrees transfer well \\citep{x2020paper}.\n"
        self.assertIn("C6", self.check(body, claims=True))

    def test_claims_only_in_results_and_discussion(self):
        self._set_cfg(claim_sections=["Results", "Discussion"])
        body = ("\\section{Introduction}\nTrees transfer well \\citep{x2020paper}.\n\n"
                "\\section{Results}\n\\subsection{Accuracy}\nWe agree with \\citep{x2020paper}.\n")
        wtxt(self.tex, body)
        hits = [m for _, c, m in cites.check(self.st, claims=True).items if c == "C6"]
        self.assertEqual(len(hits), 1)
        self.assertIn(":6 ", hits[0])  # the Results line, not the Introduction one

    def test_gate6_checks_every_section_whatever_the_config(self):
        self._set_cfg(claim_sections=["Results"])
        wtxt(self.tex, "\\section{Introduction}\nTrees transfer well \\citep{x2020paper}.\n")
        self.assertNotIn("C6", self.codes(cites.check(self.st, claims=True)))
        self.assertIn("C6", self.codes(cites.check(self.st, claims=True, all_sections=True)))
        cites.sync_claims(self.st, all_sections=True)
        self.assertEqual(len(read_csv(self.st.p("claims.csv"))), 1)

    def test_verdict_needs_quote_and_page(self):
        rep = self._claim("Trees transfer well \\citep{x2020paper}.\n", verdict="supports", quote="transfer",
                          page="", checked_against="pdf")
        self.assertTrue(any(c == "C6" and "verbatim quote" in m for _, c, m in rep.errors))

    def test_briefer_only_check_does_not_count(self):
        body = "Trees transfer well \\citep{x2020paper}.\n"
        rep = self._claim(body, verdict="supports", quote="trees transfer well across regions", page="3",
                          checked_against="briefer")
        self.assertTrue(any(c == "C6" and "not the PDF" in m for _, c, m in rep.items))
        self.assertTrue(any(c == "C6" for _, c, _ in cites.check(self.st, claims=True, level="strict").errors))
        rep = self._claim(body, checked_against="pdf")
        self.assertNotIn("C6", self.codes(rep))

    def test_citation_bundle(self):
        lit = os.path.join(self.tmp, "literature")
        with open(os.path.join(lit, "references.bib"), "a") as f:
            f.write("@article{y2021,\n title={Y}}\n@article{z2022,\n title={Z}}\n")
        self.assertIn("C8", self.check("Many things hold \\citep{x2020paper,y2021,z2022}.\n", claims=True))
        self.assertIn("C8", self.check("A holds \\citep{x2020paper}, B \\citep{y2021} and C \\citep{z2022}.\n",
                                       claims=True))
        self.assertNotIn("C8", self.check("A holds \\citep{x2020paper,y2021}.\n", claims=True))
        self.assertNotIn("C8", self.check("Reviews exist \\citep{x2020paper,y2021,z2022}. % bundle-ok: list of reviews\n",
                                          claims=True))
        self.assertNotIn("C8", self.check("Many things hold \\citep{x2020paper,y2021,z2022}.\n", claims=False))

    def test_blind_second_check(self):
        body = "Trees transfer well \\citep{x2020paper}.\n"
        self._claim(body, verdict="supports", quote="trees transfer well across regions", page="3",
                    checked_against="pdf")
        self.assertIn("C9", self.codes(cites.check(self.st, claims=True, blind=True)))
        self.assertNotIn("C9", self.codes(cites.check(self.st, claims=True)))
        self.assertEqual(cites.blind_sheet(self.st), 1)
        sheet = read_csv(self.st.p("claims_blind.csv"))
        self.assertEqual(list(sheet[0].keys()), cites.BLIND_COLS)  # no verdict, quote, page or briefer
        self.assertTrue(sheet[0]["pdf"].endswith("paper.pdf"))
        sheet[0].update(blind_verdict="partial", blind_quote="trees transfer well in some regions", blind_page="4")
        wcsv(self.st.p("claims_blind.csv"), sheet, cites.BLIND_COLS)
        merged, disagree = cites.merge_blind(self.st)
        self.assertEqual((merged, len(disagree)), (1, 1))
        rep = cites.check(self.st, claims=True, blind=True)
        self.assertTrue(any(c == "C9" for _, c, _ in rep.errors))
        rows = read_csv(self.st.p("claims.csv"))
        rows[0].update(verdict="partial", adjudication="p. 4 limits it to two regions")
        wcsv(self.st.p("claims.csv"), rows, cites.CLAIM_COLS)
        self.assertNotIn("C9", self.codes(cites.check(self.st, claims=True, blind=True)))
        self.assertEqual(cites.blind_sheet(self.st), 0)  # already checked rows are not sent again

    def test_old_claims_csv_without_new_columns(self):
        self.check("Trees transfer well \\citep{x2020paper}.\n", claims=True)
        wcsv(self.st.p("claims.csv"), [{"file": "paper/article.tex", "line": "1", "key": "x2020paper",
              "sentence_sha": "x", "sentence": "s", "briefer": "paper.md", "quote": "", "page": "",
              "verdict": "todo"}], cites.CLAIM_COLS[:9])
        cites.sync_claims(self.st)
        self.assertEqual(list(read_csv(self.st.p("claims.csv"))[0].keys()), cites.CLAIM_COLS)

    def test_contradicted_claim_is_error(self):
        self.check("Trees transfer well \\citep{x2020paper}.\n", claims=True)
        cites.sync_claims(self.st)
        rows = read_csv(self.st.p("claims.csv"))
        rows[0].update(verdict="contradicts")
        wcsv(self.st.p("claims.csv"), rows, cites.CLAIM_COLS)
        rep = cites.check(self.st, claims=True)
        self.assertTrue(any(c == "C6" for _, c, _ in rep.errors))


class TestState(Base):
    def test_clean_init(self):
        self.assertEqual(self.codes(state.check_state(self.st)), set())

    def test_default_level_is_lite(self):
        tmp = tempfile.mkdtemp()
        try:
            state.init(tmp)
            with open(os.path.join(tmp, "labcoat", "state.json")) as f:
                self.assertEqual(json.load(f)["level"], "lite")
        finally:
            shutil.rmtree(tmp)

    def test_stage_jump(self):
        s = self.st.state
        s["stage"] = 3
        self.st.save_state(s)
        self.assertIn("S5", self.codes(state.check_state(self.st)))

    def test_decision_without_trigger(self):
        with open(self.st.p("decisions.md"), "a") as f:
            f.write("\n## D-001 2026-01-01 pick\n- decision: x\n")
        self.assertIn("S3", self.codes(state.check_state(self.st)))

    def test_confirmed_without_audit(self):
        with open(self.st.p("findings.md"), "a") as f:
            f.write("\n## F-001 claim\n- status: confirmed\n")
        self.assertIn("S4", self.codes(state.check_state(self.st)))

    def test_spec_changed_after_registration(self):
        wtxt(os.path.join(self.exp, "spec.md"), "v1")
        with open(self.st.p("experiments.md"), "a") as f:
            f.write("\n## E-001 test\n- status: done\n- spec: experiments/e001/spec.md\n")
        state.register(self.st, "E-001")
        wtxt(os.path.join(self.exp, "spec.md"), "v2, edited after the results")
        self.assertIn("S6", self.codes(state.check_state(self.st)))

    def _registered_with_brief(self, status):
        wtxt(os.path.join(self.exp, "spec.md"), "v1")
        wtxt(self.st.p("design.md"), "# Design brief\n\n## Hypotheses\n- H1: x. Refuted if: F1 < 0.5\n")
        with open(self.st.p("experiments.md"), "a") as f:
            f.write(f"\n## E-001 test\n- status: {status}\n- spec: experiments/e001/spec.md\n")
        state.register(self.st, "E-001")

    def test_register_records_design_sha(self):
        self._registered_with_brief("planned")
        self.assertIn("- design_sha: ", read_text(self.st.p("experiments.md")))
        self.assertNotIn("S6", self.codes(state.check_state(self.st)))

    def test_design_changed_after_registration(self):
        self._registered_with_brief("done")
        wtxt(self.st.p("design.md"), "# Design brief\n\n## Hypotheses\n- H1: x. Refuted if: F1 < 0.4\n")
        rep = state.check_state(self.st)
        self.assertTrue(any(i[1] == "S6" and "design.md" in i[2] for i in rep.items))

    def test_template_brief_is_not_written(self):
        self.assertTrue(os.path.exists(self.st.p("design.md")))  # init copies the template
        self.assertFalse(state.design_written(self.st))
        wtxt(os.path.join(self.exp, "spec.md"), "v1")
        with open(self.st.p("experiments.md"), "a") as f:
            f.write("\n## E-001 test\n- status: planned\n- spec: experiments/e001/spec.md\n")
        state.register(self.st, "E-001")
        self.assertNotIn("- design_sha: ", read_text(self.st.p("experiments.md")))
        rep = state.gate_checks(self.st, 3)
        self.assertTrue(any(i[1] == "G3" and "design.md" in i[2] for i in rep.items))

    def test_gate_one_is_a_self_check(self):
        rep, ok = state.gate(self.st, 1)
        self.assertFalse(ok)
        self.assertIn("G1", rep.codes())
        self.assertNotIn("REV", rep.codes())  # no review needed at gate 1

    def test_gate_five_needs_a_search_since_gate_two(self):
        with open(self.st.p("novelty.md"), "a") as f:
            f.write("| 2026-01-02 | OpenAlex | crop transfer | 40 | 6 |\n")
        s = self.st.state
        s.update(stage=5, gates=[{"n": 1}, {"n": 2, "novelty_rows": 1}, {"n": 3}, {"n": 4}])
        self.st.save_state(s)
        wtxt(self.st.p("scope.md"), "# Scope\n")
        wtxt(self.st.p("reviews", "R-009-G5.md"), "verdict: PASS\n")
        rep, ok = state.gate(self.st, 5, dry=True)
        self.assertIn("G5", rep.codes())
        with open(self.st.p("novelty.md"), "a") as f:
            f.write("| 2026-03-01 | OpenAlex | crop transfer missing data | 55 | 3 |\n")
        rep, ok = state.gate(self.st, 5, dry=True)
        self.assertNotIn("G5", rep.codes())

    def test_gates_end_at_six(self):
        s = self.st.state
        s.update(stage=7, gates=[{"n": i} for i in range(1, 7)])
        self.st.save_state(s)
        with self.assertRaises(SystemExit):
            state.gate(self.st, 7)

    def test_gate_one_passes(self):
        wtxt(self.st.p("question.md"), "**Q:** Does X transfer?\n**Holdout type:** spatial\n## Hypotheses\n"
                                       "- H1: it does\n  - wrong if: F1 drops by more than 0.1\n")
        wtxt(self.st.p("reviews", "R-001-G1.md"), "verdict: REVISE\n### O-1 [BLOCK] data too small\n- case: n=20\n")
        rep, ok = state.gate(self.st, 1)
        self.assertFalse(ok)
        wtxt(self.st.p("reviews", "R-001-G1.md"), "verdict: REVISE\n### O-1 [BLOCK] data too small\n- case: n=20\n"
                                                   "- answer: refuted (n=2400 fields; data/README.md)\n")
        rep, ok = state.gate(self.st, 1)
        self.assertTrue(ok, rep.render("g1"))
        self.assertEqual(self.st.state["stage"], 2)


class TestScaffold(unittest.TestCase):
    def test_adds_missing_never_overwrites(self):
        tmp = tempfile.mkdtemp()
        try:
            _put(os.path.join(tmp, "README.md"), "w", "mine")
            _put(os.path.join(tmp, ".gitignore"), "w", "secret.txt\n")
            created, kept = state.scaffold(tmp, "cropmap")
            self.assertEqual(_get(os.path.join(tmp, "README.md")), "mine")
            self.assertIn("README.md", kept)
            self.assertTrue(os.path.exists(os.path.join(tmp, "src", "cropmap", "preprocess.py")))
            gi = _get(os.path.join(tmp, ".gitignore"))
            self.assertIn("secret.txt", gi)
            self.assertIn("literature/*.pdf", gi)
            again, _ = state.scaffold(tmp, "cropmap")
            self.assertEqual(again, [])
            with self.assertRaises(SystemExit):
                state.scaffold(tmp, "Bad-Name")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestProvSelect(unittest.TestCase):
    def test_select(self):
        import prov
        rows = [{"m": "A", "l": "pixel", "f": "0.5"}, {"m": "A", "l": "field", "f": "0.4"}, {"m": "B", "l": "pixel", "f": "0.7"}]
        self.assertEqual(prov.select(rows, "col=f; where m==A && l==field"), 0.4)
        self.assertEqual(prov.select(rows, "col=f; where l==pixel; agg=max"), 0.7)
        with self.assertRaises(ValueError):
            prov.select(rows, "col=f; where m==A")


if __name__ == "__main__":
    unittest.main()


class TestRef(Base):
    """lc ref links each study id to the line that defines it."""

    def test_lookup(self):
        from lc import ref
        wtxt(self.st.p("findings.md"), "# Findings\n\n## F-001 first\n- status: candidate\n\n## F-007 spatial drop\n- status: confirmed\n")
        wtxt(self.st.p("gaps.md"), "# Gaps\n<!--\n## G-99 example\n-->\n## G-01 no transfer test\n- gap: x\n")
        wtxt(self.st.p("question.md"), "**Q:** q\n\n- SQ1: does it transfer?\n- H1: it drops\n  - wrong if: no drop\n")
        os.makedirs(self.st.p("reviews"), exist_ok=True)
        wtxt(self.st.p("reviews", "R-002-G5.md"), "verdict: REVISE\n\n### O-1 [BLOCK] overclaims\n- answer:\n")
        out = ref.lookup(self.st, ["f-007", "G-01", "H1", "SQ1", "O-1", "R-002", "G-99"], base=self.st.root)
        self.assertEqual(out[0], "[F-007](labcoat/findings.md#L6) spatial drop (confirmed)")
        self.assertEqual(out[1], "[G-01](labcoat/gaps.md#L5) no transfer test")
        self.assertEqual(out[2], "[H1](labcoat/question.md#L4) it drops")
        self.assertEqual(out[3], "[SQ1](labcoat/question.md#L3) does it transfer?")
        self.assertEqual(out[4], "[O-1](labcoat/reviews/R-002-G5.md#L3) overclaims (BLOCK)")
        self.assertEqual(out[5], "[R-002](labcoat/reviews/R-002-G5.md#L1) R-002-G5 (REVISE)")
        self.assertEqual(out[6], "G-99: not found in this study")
        every = ref.lookup(self.st, base=self.st.root)
        self.assertIn("[R-002/O-1](labcoat/reviews/R-002-G5.md#L3) overclaims (BLOCK)", every)
        self.assertFalse([l for l in every if l.startswith("[O-")])
        self.assertLess(every.index(next(l for l in every if l.startswith("[F-001]"))),
                        every.index(next(l for l in every if l.startswith("[F-007]"))))
