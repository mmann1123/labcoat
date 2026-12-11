"""R users and R Markdown / Quarto manuscripts get the same provenance as Python and LaTeX.
Run: python -m unittest -v tests.test_r_and_rmd   (the R tests skip when Rscript is not installed)"""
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
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(SCRIPTS, "vendor"))

from lc import cites, numcheck, state  # noqa: E402
from lc.util import Study, write_json  # noqa: E402

from test_checks import wcsv, wtxt  # noqa: E402

RSCRIPT = shutil.which("Rscript")


class Study_(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q"], cwd=self.tmp)
        state.init(self.tmp, level="full")
        self.st = Study(self.tmp)
        wcsv(os.path.join(self.tmp, "results", "t1.csv"), [{"model": "A", "f1": "0.6561"}, {"model": "B", "f1": "0.6042"}])
        write_json(self.st.p("sources.json"), {"t1": {"path": "results/t1.csv", "script": "x.R", "feeds": "Table 1"}})
        numcheck.lock(self.st)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def numbers(self):
        with open(self.st.p("numbers.json")) as f:
            return json.load(f)

    def use_manuscript(self, rel, body):
        cfg = dict(self.st.config, manuscript=[rel])
        write_json(self.st.p("config.json"), cfg)
        self.st = Study(self.tmp)
        wtxt(os.path.join(self.tmp, rel), body)

    def rscript(self, body):
        wtxt(os.path.join(self.tmp, "make_numbers.R"), body)
        return subprocess.run([RSCRIPT, "make_numbers.R"], cwd=self.tmp, capture_output=True, text=True,
                              env=dict(os.environ, LABCOAT_PYTHON=sys.executable))


R_OK = '''source("labcoat/prov.R")
t1 <- prov_load("t1")
n <- prov_numbers()
n$emit("BestF", source = "t1", selector = "col=f1; where model==A", label = "F1 of model A")
n$emit("GapF", value = max(t1$f1) - min(t1$f1), sources = "t1", how = "A minus B")
v <- n$write()
dir.create("paper/figures", recursive = TRUE, showWarnings = FALSE)
writeLines("pdf", "paper/figures/fig.pdf")
prov_record_output("paper/figures/fig.pdf", inputs = "t1")
cat(v[["BestF"]], v[["GapF"]], "\\n")
'''


@unittest.skipUnless(RSCRIPT, "Rscript not installed")
class TestRProv(Study_):
    def test_r_numbers_match_python_and_pass_the_checks(self):
        r = self.rscript(R_OK)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split(), ["0.656", "0.052"])
        nums = self.numbers()
        self.assertEqual(nums["BestF"]["value"], "0.656")
        self.assertEqual(nums["BestF"]["script"], "make_numbers.R")
        self.assertEqual(nums["BestF"]["label"], "F1 of model A")
        self.assertEqual(nums["GapF"]["kind"], "derived")
        with open(self.st.p("manifest.json")) as f:
            man = json.load(f)["outputs"]
        self.assertEqual(man["paper/figures/fig.pdf"]["script"], "make_numbers.R")
        self.use_manuscript("paper/article.tex", "Best is \\nBestF{} and the gap \\nGapF.\n"
                                                 "\\includegraphics{figures/fig.pdf}\n")
        self.assertEqual(set(numcheck.check(self.st, level="full").codes()), set())

    def test_r_refuses_unlisted_and_changed_sources(self):
        r = self.rscript('source("labcoat/prov.R"); prov_load("t9")\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not in labcoat/sources.json", r.stderr)
        wcsv(os.path.join(self.tmp, "results", "t1.csv"), [{"model": "A", "f1": "0.9"}])
        r = self.rscript('source("labcoat/prov.R"); prov_load("t1")\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("changed since sources.lock", r.stderr)

    def test_r_render_fills_placeholders(self):
        self.assertEqual(self.rscript(R_OK).returncode, 0)
        wtxt(os.path.join(self.tmp, "paper", "article.Rmd"), "F1 was {{BestF}}.\n")
        r = self.rscript('source("labcoat/prov.R"); prov_render("paper/article.Rmd", "paper/out.Rmd")\n')
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.tmp, "paper", "out.Rmd")) as f:
            self.assertEqual(f.read(), "F1 was 0.656.\n")


RMD = '''---
title: "A study"
date: "2024-01-01"
params:
  alpha: 0.25
---

```{r setup}
set.seed(42)
x <- round(rnorm(10), 0.75)   # numbers in code are settings, not results
s <- obj@slot
knitr::include_graphics("figures/fig.pdf")
```

# Results

F1 reached {{BestF}}, a gap of {{GapF}} [@smith2021].
'''


class TestRmd(Study_):
    def setUp(self):
        super().setUp()
        import importlib
        import prov
        importlib.reload(prov)
        prov.ROOT = self.tmp
        n = prov.Numbers(script=os.path.join(self.tmp, "make_numbers.py"))
        n.emit("BestF", source="t1", selector="col=f1; where model==A")
        n.emit("GapF", value=0.0519, sources=["t1"], how="A minus B")
        n.write()
        wtxt(os.path.join(self.tmp, "paper", "figures", "fig.pdf"), "pdf")
        prov.record_output(os.path.join(self.tmp, "paper", "figures", "fig.pdf"), script=None, inputs=["t1"])

    def check(self, body, ext=".Rmd"):
        self.use_manuscript("paper/article" + ext, body)
        return set(numcheck.check(self.st, level="full").codes())

    def test_clean_rmd_and_qmd(self):
        self.assertEqual(self.check(RMD), set())
        self.assertEqual(self.check(RMD, ".qmd"), set())

    def test_chunk_figure_is_checked(self):
        self.assertIn("N1", self.check(RMD.replace("figures/fig.pdf", "figures/other.pdf")))

    def test_prose_literal_and_inline_code_are_flagged(self):
        self.assertIn("N4", self.check(RMD + "\nAccuracy was 0.73.\n"))
        self.assertIn("N4", self.check(RMD + "\nAccuracy was `r round(acc, 2)`.\n"))
        self.assertIn("N4", self.check(RMD + "\nAccuracy was `{r} acc`.\n"))
        self.assertNotIn("N4", self.check(RMD + "\nThe column is `f1_0.73`.\n"))

    def test_html_comments_are_not_prose_and_lit_ok_still_works(self):
        self.assertNotIn("N4", self.check(RMD + "\n<!-- lc:frame the drop from 0.871 to 0.842 leads -->\n"))
        self.assertNotIn("N4", self.check(RMD + "\n<!-- lc:outline\n  numbers 0.73 and 0.81\n-->\nText.\n"))
        self.assertNotIn("N4", self.check(RMD + "\nWe used a rate of 0.01. <!-- lit-ok: learning rate -->\n"))
        self.assertIn("N4", self.check(RMD + "\n<!-- note --> Accuracy was 0.73.\n"))

    def test_undefined_placeholder(self):
        self.assertIn("N5", self.check(RMD + "\n{{WorstF}}\n"))

    def test_citations_outside_code(self):
        self.use_manuscript("paper/article.Rmd", RMD)
        keys = [k for _, k, _, _ in cites.occurrences(os.path.join(self.tmp, "paper", "article.Rmd"))]
        self.assertEqual(keys, ["smith2021"])


if __name__ == "__main__":
    unittest.main()
