"""The paper against its journal's rules (V), the skeleton's leftovers (W), and lc numbers. Run:
python -m unittest -v tests.test_venue"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
sys.path.insert(0, HERE)
from lc import numbers, state, venue  # noqa: E402
from lc.util import Study, write_json  # noqa: E402
from test_checks import Base, wtxt  # noqa: E402


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()

RULES = {
    "main_words": {"value": 40, "quote": "at most 40 words"},
    "abstract_words": {"value": 12, "quote": "abstract of at most 12 words"},
    "title_words": {"value": 8, "quote": "titles of at most 8 words"},
    "display_items": {"value": 2, "quote": "two display items"},
    "keywords": {"value": 3, "quote": "up to 3 keywords"},
    "references": {"value": 2, "quote": "no more than 2 references"},
    "sections": {"value": ["Introduction", "Methods", "Results", "Discussion"], "quote": "sections in this order"},
    "statements": {"value": ["Data availability"], "quote": "a data availability statement is required"},
    "supplement": {"value": True, "quote": "supplements are welcome"},
    "supplement_display_items": {"value": 1, "quote": "one supplementary item"},
    "reference_style": {"value": "elsarticle-harv", "quote": "use elsarticle-harv"},
    "extras": {"value": ["Highlights"], "quote": "highlights are required"},
    "title_chars": {"value": None, "quote": ""},
}

TEX = r"""\documentclass{article}
\input{lcskel}
\title{Spatial holdouts and smallholder crop maps}
\begin{document}
\begin{abstract}
Random holdouts overstate how well crop maps transfer.
\end{abstract}
\begin{keyword} crops \sep holdout \end{keyword}
\begin{highlights} Spatial holdouts lower accuracy. \end{highlights}
\section{Introduction}
Crop maps are scored on random holdouts \citep{a2020}.
\section{Methods}
We held out whole districts.
\section{Results}
Accuracy fell from \nRandAcc{} to \nSpatialAcc{} (Fig.~\ref{fig:scores}).
\begin{figure}\caption{Scores fall.}\label{fig:scores}\end{figure}
\section{Discussion}
Leakage explains the gap \citep{b2021}.
\section{Data availability}
Code and data are in the archive.
\bibliographystyle{elsarticle-harv}
\end{document}
"""

QMD = """---
title: "Spatial holdouts and smallholder crop maps"
abstract: "Random holdouts overstate how well crop maps transfer."
keywords: [crops, holdout]
highlights: "Spatial holdouts lower accuracy."
csl: elsarticle-harv.csl
---

# Introduction

Crop maps are scored on random holdouts [@a2020].

# Methods

We held out whole districts.

# Results

Accuracy fell from {{RandAcc}} to {{SpatialAcc}} (@fig-scores).

![Scores fall.](figures/fig.pdf){#fig-scores}

# Discussion

Leakage explains the gap [@b2021].

# Data availability

Code and data are in the archive.
"""


class VenueBase(Base):
    def setUp(self):
        super().setUp()
        write_json(self.st.p("numbers.json"), {
            "SpatialAcc": {"value": "0.842", "kind": "cell", "source": "t1", "selector": "x",
                           "label": "accuracy under the spatial holdout"},
            "RandAcc": {"value": "0.871", "kind": "cell", "source": "t1", "selector": "y",
                        "label": "accuracy under the random holdout"},
            "SameA": {"value": "0.500", "kind": "derived", "how": "h"},
            "SameB": {"value": "0.500", "kind": "derived", "how": "h"}})
        write_json(self.st.p("venue.json"), {"journal": "J", "url": "https://example.org", "fetched": "2026-12-10",
                                             "rules": RULES})

    def use(self, body, ext=".tex", supp=None):
        rel = "paper/article" + ext
        files = [rel] + (["paper/supplement" + ext] if supp is not None else [])
        write_json(self.st.p("config.json"), dict(self.st.config, manuscript=files))
        self.st = Study(self.tmp)
        wtxt(os.path.join(self.tmp, rel), body)
        if supp is not None:
            wtxt(os.path.join(self.tmp, "paper", "supplement" + ext), supp)
        return os.path.join(self.tmp, rel)

    def msgs(self, code, **kw):
        return [m for _s, c, m in venue.check(self.st, **kw).items if c == code]

    def codes(self, **kw):
        return set(venue.check(self.st, **kw).codes())


class TestVenue(VenueBase):
    def test_clean_tex_and_qmd(self):
        self.use(TEX)
        self.assertEqual(self.codes(), set(), venue.check(self.st).render("v"))
        self.use(QMD, ".qmd")
        self.assertEqual(self.codes(), set(), venue.check(self.st).render("v"))

    def test_missing_venue_and_unquoted_rule_V0(self):
        self.use(TEX)
        os.remove(self.st.p("venue.json"))
        self.assertIn("V0", self.codes())
        rules = dict(RULES, keywords={"value": 3, "quote": ""})
        write_json(self.st.p("venue.json"), {"journal": "J", "rules": rules})
        self.assertTrue(any("keywords" in m for m in self.msgs("V0")))

    def test_lengths_and_counts_V1(self):
        long_text = "We held out whole districts. " + "Word " * 60
        self.use(TEX.replace("We held out whole districts.", long_text)
                 .replace("transfer.", "transfer to new districts in every country we studied.")
                 .replace("crops \\sep holdout", "a \\sep b \\sep c \\sep d")
                 .replace("\\citep{b2021}", "\\citep{b2021,c2022}")
                 .replace("\\section{Discussion}", "\\begin{table}x\\end{table}\\begin{table}y\\end{table}\n"
                                                    "\\section{Discussion}"))
        got = " ".join(self.msgs("V1"))
        for what in ("main text", "abstract", "keywords", "figures + tables", "works cited"):
            self.assertIn(what, got)

    def test_words_skip_comments_floats_math_and_statements(self):
        self.use(TEX.replace("We held out whole districts.",
                             "We held out districts. % " + "x " * 80 + "\n$" + "a+" * 80 + "b$\n"
                             "\\begin{figure}" + "caption " * 80 + "\\end{figure}")
                 .replace("Code and data are in the archive.", "Words " * 80))
        self.assertEqual(self.msgs("V1"), [])

    def test_sections_and_statements_V2(self):
        self.use(TEX.replace("\\section{Methods}\nWe held out whole districts.\n", "")
                 .replace("\\section{Results}", "\\section{Discussion first}\n\\section{Results}")
                 .replace("Code and data are in the archive.", "\\lcskel{Where the code lives.}"))
        got = " ".join(self.msgs("V2"))
        self.assertIn("'Methods' is missing", got)
        self.assertIn("still a skeleton box", got)

    def test_supplement_V3(self):
        self.use(TEX.replace("(Fig.~\\ref{fig:scores})", "(Fig.~\\ref{fig:scores}, Fig.~\\ref{fig:s1}, "
                                                          "Table~\\ref{tab:none})"),
                 supp="\\begin{figure}\\label{fig:s1}\\end{figure}\\begin{figure}\\end{figure}\n")
        got = " ".join(self.msgs("V3"))
        self.assertIn("tab:none", got)
        self.assertNotIn("fig:s1", got)  # defined in the supplement
        self.assertIn("over the limit of 1", got)
        write_json(self.st.p("venue.json"), {"journal": "J", "rules": dict(RULES, supplement={"value": False,
                                                                                             "quote": "none"})})
        self.assertTrue(any("does not allow" in m for m in self.msgs("V3")))

    def test_extras_and_style_V4(self):
        self.use(TEX.replace("\\begin{highlights} Spatial holdouts lower accuracy. \\end{highlights}\n", "")
                 .replace("elsarticle-harv", "plain"))
        got = " ".join(self.msgs("V4"))
        self.assertIn("Highlights", got)
        self.assertIn("plain", got)
        self.use(QMD.replace('highlights: "Spatial holdouts lower accuracy."\n', ""), ".qmd")
        self.assertTrue(any("Highlights" in m for m in self.msgs("V4")))

    def test_null_rules_are_skipped(self):
        write_json(self.st.p("venue.json"), {"journal": "J", "rules": {k: {"value": None, "quote": ""} for k in RULES}})
        self.use("\\section{Anything}\n" + "Word " * 500 + "\n")
        self.assertEqual(self.codes(), set())


class TestSkeleton(VenueBase):
    def test_markers_W1_and_bare_ids_W2(self):
        self.use(TEX.replace("\\section{Results}\n", "\\section{Results}\n% lc:frame Lead with F-003 (finding: "
                                                     "accuracy drops) and G-01.\n\\lcskel{Topic sentence.}\n"))
        w1 = self.msgs("W1")
        self.assertEqual(len(w1), 1)
        self.assertIn("2 skeleton marker line(s)", w1[0])
        w2 = self.msgs("W2")
        self.assertEqual(len(w2), 1)
        self.assertIn("G-01", w2[0])
        self.assertEqual(venue.unwritten_sections(self.st), ["Results"])
        rep = venue.check(self.st, level="strict")
        self.assertIn("W1", [c for _s, c, _m in rep.errors])

    def test_markdown_markers(self):
        self.use(QMD.replace("# Results\n", "# Results\n\n<!-- lc:frame Lead with the drop -->\n\n"
                                            "[Topic sentence.]{.lcskel}\n"), ".qmd")
        self.assertIn("W1", self.codes())
        self.assertEqual(venue.unwritten_sections(self.st), ["Results"])

    def test_values_lines_may_stay(self):
        path = self.use(TEX)
        numbers.annotate(self.st, [path])
        self.assertIn("% lc:values \\nRandAcc = 0.871 (accuracy under the random holdout)", _read(path))
        self.assertEqual(self.codes(), set())

    def test_gate6_runs_venue_strict(self):
        self.use(TEX.replace("Leakage explains", "\\lcskel{Discussion.} Leakage explains"))
        rep = state.gate_checks(self.st, 6)
        self.assertIn("W1", [c for _s, c, _m in rep.errors])


class TestNumbersCmd(VenueBase):
    def test_annotate_tex_and_qmd(self):
        for body, ext, line in ((TEX, ".tex", "% lc:values \\nRandAcc = 0.871 (accuracy under the random holdout); "
                                              "\\nSpatialAcc = 0.842 (accuracy under the spatial holdout)"),
                                (QMD, ".qmd", "<!-- lc:values {{RandAcc}} = 0.871 (accuracy under the random holdout); "
                                              "{{SpatialAcc}} = 0.842 (accuracy under the spatial holdout) -->")):
            path = self.use(body, ext)
            self.assertEqual(numbers.annotate(self.st, [path]), [path])
            text = _read(path)
            self.assertEqual(text.count("lc:values"), 1)
            self.assertIn(line + "\nAccuracy fell from", text)
            self.assertEqual(numbers.annotate(self.st, [path]), [])  # idempotent

    def test_stale_and_orphan_values_W3(self):
        path = self.use(TEX)
        numbers.annotate(self.st, [path])
        nums = json.loads(_read(self.st.p("numbers.json")))
        nums["SpatialAcc"]["value"] = "0.850"
        write_json(self.st.p("numbers.json"), nums)
        self.assertTrue(any("stale" in m for m in self.msgs("W3")))
        numbers.annotate(self.st, [path])
        self.assertEqual(self.msgs("W3"), [])
        self.assertIn("0.850", _read(path))
        text = _read(path).replace("Accuracy fell from \\nRandAcc{} to \\nSpatialAcc{}", "Accuracy fell")
        wtxt(path, text)
        self.assertTrue(any("no number macros" in m for m in self.msgs("W3")))
        numbers.annotate(self.st, [path])
        self.assertNotIn("lc:values", _read(path))

    def test_replace_unique_and_report_ambiguous(self):
        path = self.use(TEX.replace("Leakage explains the gap", "Leakage (0.871 versus 0.500) explains the gap")
                        .replace("We held out whole districts.", "We held out whole districts. % was 0.842"))
        done, amb = numbers.replace(self.st, [path])
        self.assertEqual([(lit, key) for _f, _n, lit, key in done], [("0.871", "RandAcc")])
        self.assertEqual([(lit, keys) for _f, _n, lit, keys in amb], [("0.500", ["SameA", "SameB"])])
        text = _read(path)
        self.assertIn("Leakage (\\nRandAcc versus 0.500)", text)
        self.assertIn("% was 0.842", text)  # comments are left alone
        path = self.use(QMD.replace("Leakage explains", "Leakage (0.842) explains"), ".qmd")
        numbers.replace(self.st, [path])
        self.assertIn("Leakage ({{SpatialAcc}}) explains", _read(path))

    def test_input_files_count_V1_V3(self):
        self.use(TEX.replace("\\begin{figure}\\caption{Scores fall.}\\label{fig:scores}\\end{figure}",
                             "\\input{tables/t1}\n\\input{tables/t2}\nSee Table~\\ref{tab:one}."))
        wtxt(os.path.join(self.tmp, "paper", "tables", "t1.tex"), "\\begin{table}\\label{tab:one}\\end{table}\n"
                                                                  "\\input{tables/t2}\n")
        wtxt(os.path.join(self.tmp, "paper", "tables", "t2.tex"), "\\begin{figure}\\label{fig:scores}\\end{figure}"
                                                                  "\\begin{table}\\end{table}\n")
        self.assertEqual(self.msgs("V3"), [])  # labels inside \input files resolve
        self.assertTrue(any("(1 + 2) is 3" in m for m in self.msgs("V1")), self.msgs("V1"))

    def test_numbers_file_without_numbers_json(self):
        os.remove(self.st.p("numbers.json"))
        write_json(self.st.p("config.json"), dict(self.st.config, numbers_file="paper/numbers.tex"))
        self.st = Study(self.tmp)
        wtxt(os.path.join(self.tmp, "paper", "numbers.tex"),
             "\\newcommand{\\nRandAcc}{0.871\\xspace}\n\\newcommand{\\nSpatialAcc}{$-0.842$\\xspace}\n")
        nums = numbers.items(self.st)
        self.assertEqual(nums["SpatialAcc"]["value"], "-0.842")
        self.assertTrue(any("no label yet" in l for l in numbers.listing(self.st)))
        path = self.use(TEX)
        numbers.annotate(self.st, [path])
        self.assertIn("% lc:values \\nRandAcc = 0.871; \\nSpatialAcc = -0.842\n", _read(path))
        wtxt(path, _read(path).replace("Leakage explains", "Leakage (0.871) explains"))
        from lc import numcheck
        self.assertTrue(any("0.871 is \\nRandAcc" in m for _s, c, m in numcheck.check(self.st).items if c == "N4"))

    def test_listing(self):
        self.use(TEX)
        lines = numbers.listing(self.st)
        self.assertTrue(any(l.startswith("\\nSpatialAcc") and "accuracy under the spatial holdout" in l for l in lines))
        self.assertTrue(any(l.startswith("{{SpatialAcc}}") for l in numbers.listing(self.st, md=True)))


if __name__ == "__main__":
    unittest.main()
