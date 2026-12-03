"""Offline tests for the reading list: DOI normalisation, file naming, and picking up hand-downloaded PDFs."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from lc import lit, state  # noqa: E402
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
        state.init(self.tmp)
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
        self.assertIn("10.1/b", todo)
        self.assertNotIn("10.1/a)", todo)


if __name__ == "__main__":
    unittest.main()
