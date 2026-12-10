"""Offline tests for the reading list: DOI normalisation, file naming, and picking up hand-downloaded PDFs."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from lc import bib, lit, state  # noqa: E402
from lc.util import Study  # noqa: E402

def _put(path, mode, data):
    with open(path, mode) as f:
        f.write(data)


def _jdump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f)


def _get(path):
    with open(path) as f:
        return f.read()



class TestLit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q"], cwd=self.tmp)
        state.init(self.tmp, level="full")
        self.st = Study(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bib_ignores_template_key_placeholder(self):
        from lc import bib
        p = os.path.join(self.tmp, "b.md")
        _put(p, "w", "# T\n**Citation:** A (2020). T. DOI: 10.1/x\n**Key:** `{filled by lc bib}`\n**Status:** complete\n")
        self.assertIsNone(bib.header(p)["key"])
        bib.set_key(p, "smith2020t")
        self.assertIn("**Key:** `smith2020t`\n", _get(p))
        self.assertNotIn("filled", _get(p))
        self.assertEqual(bib.header(p)["key"], "smith2020t")

    def test_set_key_goes_after_a_wrapped_citation(self):
        from lc import bib
        p = os.path.join(self.tmp, "w.md")
        _put(p, "w", "# T\n**Citation:** A, B and C (2020). A long title that\nwraps here. J. Remote Sens.\n"
                     "DOI: 10.1234/wrapped\n**Status:** complete\n")
        self.assertEqual(bib.header(p)["doi"], "10.1234/wrapped")
        bib.set_key(p, "a2020long")
        self.assertIn("DOI: 10.1234/wrapped\n**Key:** `a2020long`\n", _get(p))
        self.assertEqual((bib.header(p)["doi"], bib.header(p)["key"]), ("10.1234/wrapped", "a2020long"))

    def test_fetch_never_retries_skip_rows(self):
        lit.write_list(self.st, [{"doi": "10.1/s", "title": "S", "year": "2024", "status": "skip"}])
        with mock.patch.object(lit, "_candidates", side_effect=AssertionError("fetched a skip row")):
            lit.fetch(self.st, sleep=0)
        self.assertEqual(lit.read_list(self.st)[0]["status"], "skip")

    def test_norm_doi(self):
        self.assertEqual(lit._norm_doi("https://doi.org/10.1016/J.RSE.2024.1"), "10.1016/j.rse.2024.1")
        self.assertEqual(lit._norm_doi("doi: 10.3390/rs15133414"), "10.3390/rs15133414")

    def test_slug(self):
        self.assertEqual(lit._slug("Domain Adaptation under Missingness Shift", 2023, "x"),
                         "2023_Domain_Adaptation_under_Missingness_Shift")

    def test_scan_picks_up_manual_pdf_and_rejects_html(self):
        lit.write_list(self.st, [{"doi": "10.1/a", "title": "Paper A", "year": "2024", "status": "needs-manual",
                                  "pdf": "2024_Paper.pdf", "why": "x"},
                                 {"doi": "10.1/b", "title": "Paper B", "year": "2024", "status": "needs-manual",
                                  "pdf": "2024_PaperB.pdf", "why": "y"}])
        litdir = self.st.r(self.st.config["lit_dir"])
        os.makedirs(litdir)
        _put(os.path.join(litdir, "2024_Paper.pdf"), "wb", b"%PDF-1.7 ...")
        _put(os.path.join(litdir, "2024_PaperB.pdf"), "wb", b"<html>login</html>")
        lit.fetch(self.st, scan=True, sleep=0)
        st = {r["doi"]: r["status"] for r in lit.read_list(self.st)}
        self.assertEqual(st, {"10.1/a": "manual-done", "10.1/b": "needs-manual"})
        todo = _get(self.st.p("to_download.md"))
        self.assertIn("https://doi.org/10.1/b", todo)
        self.assertNotIn("10.1/a ", todo)

    def test_failed_open_access_copy_is_the_link(self):
        lit.write_list(self.st, [{"doi": "10.1/c", "title": "Paper C", "year": "2024", "status": "todo"}])
        bad = "https://example.org/c.pdf"
        with mock.patch.object(lit, "_candidates", return_value=([("openalex", bad)], {})), \
             mock.patch.object(lit, "_download", return_value=(False, "not a PDF")):
            lit.fetch(self.st, sleep=0)
        row = lit.read_list(self.st)[0]
        self.assertEqual((row["status"], row["url"]), ("needs-manual", bad))
        self.assertIn(bad, _get(self.st.p("to_download.md")))
        with mock.patch.object(lit, "_candidates", return_value=([], {})):
            lit.write_list(self.st, [{"doi": "10.1/d", "title": "D", "year": "2024", "status": "todo"}])
            lit.fetch(self.st, sleep=0)
        self.assertEqual(lit.read_list(self.st)[0]["url"], "https://doi.org/10.1/d")


if __name__ == "__main__":
    unittest.main()


class TestBibAppend(unittest.TestCase):
    """lc bib --append keeps a hand-curated .bib and adds only the papers it lacks (offline, from the cache)."""

    def setUp(self):
        import json as _json
        self.tmp = tempfile.mkdtemp()
        state.init(self.tmp, level="full")
        self.st = Study(self.tmp)
        lit = self.st.r(self.st.config["lit_dir"])
        os.makedirs(lit, exist_ok=True)
        for name, doi in (("a.md", "10.1/aaa"), ("b.md", "10.1/bbb")):
            with open(os.path.join(lit, name), "w") as f:
                f.write(f"# Paper {name[0].upper()} about trees\n**Citation:** X (2020). DOI: {doi}\n**Status:** complete\n")
        cache = {n: {"bibtex": f"@article{{k{n[0]},\n title={{Paper {n[0].upper()} about trees}},\n author={{X, Y}},\n"
                               f" year={{2020}},\n doi={{{d}}}\n}}", "source": "crossref"}
                 for n, d in (("a.md", "10.1/aaa"), ("b.md", "10.1/bbb"))}
        with open(self.st.p("bib.json"), "w") as f:
            _json.dump(cache, f)
        self.bib = self.st.r(self.st.config["bib"])
        os.makedirs(os.path.dirname(self.bib), exist_ok=True)
        self.hand = "@article{mine_a,\n  title = {My careful entry for A},\n  doi = {10.1/AAA}\n}\n"
        with open(self.bib, "w") as f:
            f.write(self.hand)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_plain_build_refuses_hand_curated_bib(self):
        with self.assertRaises(SystemExit):
            bib.build(self.st, offline=True, sleep=0)
        with open(self.bib) as f:
            self.assertEqual(f.read(), self.hand)

    def test_append_keeps_entries_and_adds_missing(self):
        log = bib.build(self.st, offline=True, sleep=0, append=True)
        with open(self.bib) as f:
            text = f.read()
        self.assertTrue(text.startswith(self.hand))
        self.assertEqual(text.count("10.1/aaa") + text.count("10.1/AAA"), 1)  # A not added twice
        self.assertIn("10.1/bbb", text)
        lit = self.st.r(self.st.config["lit_dir"])
        self.assertEqual(bib.header(os.path.join(lit, "a.md"))["key"], "mine_a")
        self.assertEqual(log["a.md"]["status"], "verified")
        bib.build(self.st, offline=True, sleep=0, append=True)  # a second run adds nothing
        with open(self.bib) as f:
            self.assertEqual(f.read(), text)


class TestBibNoIdentifier(unittest.TestCase):
    """A paper with no DOI or arXiv id (a NeurIPS paper): matched on OpenAlex, or checked against its PDF."""

    CIT = "Ke, G., Meng, Q., Finley, T. (2017). LightGBM: A highly efficient gradient boosting decision tree. NeurIPS 30."

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        state.init(self.tmp, level="full")
        self.st = Study(self.tmp)
        self.lit = self.st.r(self.st.config["lit_dir"])
        os.makedirs(self.lit, exist_ok=True)
        _put(os.path.join(self.lit, "2017_LightGBM.pdf"), "wb", b"%PDF-1.4 lightgbm")
        self.brief = os.path.join(self.lit, "ke.md")
        _put(self.brief, "w", "# LightGBM: A Highly Efficient Gradient Boosting Decision Tree\n"
                              f"**Citation:** {self.CIT}\n**PDF:** `2017_LightGBM.pdf`\n**Status:** complete\n")
        self.bibp = self.st.r(self.st.config["bib"])
        os.makedirs(os.path.dirname(self.bibp), exist_ok=True)
        _put(self.st.p("decisions.md"), "w", "# Decision log\n\n## D-032 ke2017 has no DOI\n- decision: verify by PDF\n")
        self.page1 = ("LightGBM: A Highly Efficient Gradient Boosting Decision Tree\nGuolin Ke, Qi Meng, Thomas Finley\n"
                      "31st Conference on Neural Information Processing Systems (NIPS 2017), Long Beach, CA, USA.")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def work(self, title="LightGBM: A Highly Efficient Gradient Boosting Decision Tree", year=2017, first="Guolin Ke"):
        return {"id": "https://openalex.org/W2768348081", "title": title, "publication_year": year, "doi": None,
                "type": "conference-paper", "authorships": [{"author": {"display_name": first}}],
                "primary_location": {"source": {"display_name": "Neural Information Processing Systems"},
                                     "landing_page_url": "https://proceedings.neurips.cc/x"}, "biblio": {"volume": "30"}}

    def test_match_openalex_needs_title_year_and_first_author(self):
        h = bib.header(self.brief)
        self.assertIsNotNone(bib.match_openalex(h, [self.work()]))
        longer = "A Novel Scheme for Mapping: LightGBM, a Highly Efficient Gradient Boosting Decision Tree Algorithm"
        self.assertIsNone(bib.match_openalex(h, [self.work(title=longer)]))
        self.assertIsNone(bib.match_openalex(h, [self.work(year=2023)]))
        self.assertIsNone(bib.match_openalex(h, [self.work(first="Mahsa Hajihosseinlou")]))

    def test_build_uses_openalex_for_papers_without_identifiers(self):
        with mock.patch.object(bib, "_openalex", return_value={"results": [self.work()]}):
            log = bib.build(self.st, sleep=0)
        self.assertEqual((log["ke.md"]["status"], log["ke.md"]["source"]), ("verified", "openalex"))
        text = _get(self.bibp)
        self.assertIn("@inproceedings{ke2017lightgbm,", text)
        self.assertIn("booktitle = {Neural Information Processing Systems}", text)
        with mock.patch.object(bib, "_openalex", return_value={"results": [self.work(year=2023)]}):
            log = bib.build(self.st, sleep=0)
        self.assertEqual(log["ke.md"]["status"], "no-identifier")
        self.assertIn("verify-pdf", log["ke.md"]["error"])

    def add_manual(self, author="Ke, Guolin and Meng, Qi and Finley, Thomas"):
        bib.build(self.st, offline=True, sleep=0)
        with open(self.bibp, "a") as f:
            f.write(f"@inproceedings{{ke2017,\n  title = {{LightGBM: A Highly Efficient Gradient Boosting Decision "
                    f"Tree}},\n  author = {{{author}}},\n  year = {{2017}},\n  booktitle = {{NeurIPS}}\n}}\n")

    def test_verify_pdf_records_and_survives_rebuilds(self):
        from lc import cites, quotes
        self.add_manual()
        with mock.patch.object(quotes, "pdf_pages", return_value=[self.page1]):
            self.assertEqual(bib.verify_pdf(self.st, "ke2017", "D-032"), [])
        rec = json.loads(_get(self.st.p("bib.json")))["ke.md"]
        self.assertEqual((rec["status"], rec["decision"]), ("pdf-verified", "D-032"))
        self.assertEqual(bib.header(self.brief)["key"], "ke2017")
        self.assertEqual(bib.build(self.st, sleep=0)["ke.md"]["status"], "pdf-verified")  # no network call made
        self.assertIn("@inproceedings{ke2017,", _get(self.bibp))  # the manual entry is kept
        tex = os.path.join(self.tmp, "paper.tex")
        _put(tex, "w", "Boosting works \\citep{ke2017}.\n")
        rep = cites.check(self.st, files=[tex], level="strict", claims=False)
        self.assertNotIn("C2", rep.codes(), rep.render("c"))
        self.assertTrue(any("ke2017" in m and "D-032" in m for _s, c, m in rep.disclosures if c == "C2"))
        _put(os.path.join(self.lit, "2017_LightGBM.pdf"), "wb", b"%PDF-1.4 another file")
        self.assertEqual(bib.build(self.st, offline=True, sleep=0)["ke.md"]["status"], "no-identifier")

    def test_verify_pdf_refuses_mismatch_or_missing_decision(self):
        from lc import quotes
        self.add_manual(author="Ke, Guolin and Smith, Jane")
        with mock.patch.object(quotes, "pdf_pages", return_value=[self.page1]):
            problems = bib.verify_pdf(self.st, "ke2017", "D-032")
            self.assertTrue(any("Smith" in p for p in problems), problems)
            self.assertNotIn("pdf-verified", _get(self.st.p("bib.json")))
            with self.assertRaises(SystemExit):
                bib.verify_pdf(self.st, "ke2017", "D-999")
        _put(self.brief, "a", "DOI: 10.1234/ke\n")
        with self.assertRaises(SystemExit):
            bib.verify_pdf(self.st, "ke2017", "D-032")
