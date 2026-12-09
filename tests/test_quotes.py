"""Offline tests for lc check quotes: page text is injected, so no PDF tool is needed."""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from lc import quotes, state  # noqa: E402
from lc.util import Study  # noqa: E402

PAGES = [
    "Journal of Tests 12 (2024) 1-3\nIntroduction. Commonly, CV is avoided in applications involving correlated data.",
    "Journal of Tests 12 (2024) 1-3\nIn the simulation, when GLS is implemented both criteria perform better than\n"
    "argmin CV. The macro-F1 was 0.60 on the holdout tile.\n12 Augmenting the training data did not signi-\n"
    "ficantly reduce optimism for",
    "Journal of Tests 12 (2024) 1-3\nFigure 2. A caption that sits between the two halves.\n\n"
    "any number of sites.23 Naïve transfer led to a 3 × 3 grid of results.",
]


class TestQuotes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q"], cwd=self.tmp)
        state.init(self.tmp, level="full")
        self.st = Study(self.tmp)
        self.lit = self.st.r(self.st.config["lit_dir"])
        os.makedirs(self.lit, exist_ok=True)
        self.pdf = os.path.join(self.lit, "paper.pdf")
        with open(self.pdf, "wb") as f:
            f.write(b"%PDF-1.7 stand-in")
        quotes._TEXT_CACHE.clear()
        quotes._TEXT_CACHE[self.pdf] = PAGES
        quotes._TEXT_CACHE[("alt", self.pdf)] = []
        self._tool = quotes._tool
        quotes._tool = lambda: "pdftotext"

    def tearDown(self):
        quotes._tool = self._tool
        quotes._TEXT_CACHE.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def brief(self, *lines, pdf="paper.pdf"):
        p = os.path.join(self.lit, "paper.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write("# A paper\n**Key:** `a2024`\n" + (f"**PDF:** `{pdf}`\n" if pdf else "") + "**Status:** complete\n\n"
                    + "\n".join(lines) + "\n")
        return quotes.check(self.st)

    def codes(self, rep):
        return [(sev, code) for sev, code, _ in rep.items if code != "Q0"]

    def test_exact_quote_on_its_page_passes(self):
        rep = self.brief('- CV is avoided. > "CV is avoided in applications involving correlated data" (p. 1)')
        self.assertEqual(self.codes(rep), [])

    def test_changed_words_are_an_error_with_the_pdf_text_shown(self):
        rep = self.brief('- > "when GLS is implemented both criteria perform the same" (p. 2)')
        self.assertEqual(self.codes(rep), [("ERROR", "Q1")])
        self.assertIn("better than", rep.items[0][2])

    def test_changed_number_and_dropped_not_are_errors(self):
        rep = self.brief('- > "The macro-F1 was 0.61 on the holdout tile" (p. 2)',
                         '- > "Augmenting the training data did significantly reduce optimism" (p. 2)')
        self.assertEqual(self.codes(rep), [("ERROR", "Q1"), ("ERROR", "Q1")])

    def test_wrong_page_is_a_warning(self):
        rep = self.brief('- > "CV is avoided in applications involving correlated data" (p. 3)')
        self.assertEqual(self.codes(rep), [("WARNING", "Q2")])

    def test_printed_page_numbers_are_learned_not_flagged(self):
        rep = self.brief('- > "CV is avoided in applications involving correlated data" (p. 101)',
                         '- > "both criteria perform better than argmin CV" (p. 102)',
                         '- > "led to a 3 x 3 grid of results" (p. 103)')
        self.assertEqual(self.codes(rep), [("INFO", "Q2")])

    def test_hyphenation_line_numbers_headers_captions_superscripts_and_accents(self):
        rep = self.brief('- > "Augmenting the training data did not significantly reduce optimism for any number of '
                         'sites. Naive transfer led to a 3 x 3 grid" (p. 2-3)')
        self.assertEqual(self.codes(rep), [])

    def test_ellipsis_joins_parts(self):
        rep = self.brief('- > "Commonly, CV is avoided ... involving correlated data" (p. 1)')
        self.assertEqual(self.codes(rep), [])

    def test_quote_ok_marker_accepts_the_line(self):
        rep = self.brief('- > "text inside a figure the extractor cannot see" (p. 2) <!-- quote-ok: in Fig. 3 -->')
        self.assertEqual(self.codes(rep), [])

    def test_unpaged_text_in_quotes_is_a_warning_and_short_quotes_are_skipped(self):
        rep = self.brief('- Supports "spatial CV is not automatically required" here.', '- Wrote "silent" there.')
        self.assertEqual(self.codes(rep), [("WARNING", "Q4")])

    def test_missing_pdf_is_reported(self):
        rep = self.brief('- > "CV is avoided in applications involving correlated data" (p. 1)', pdf=None)
        self.assertEqual(self.codes(rep), [("WARNING", "Q3")])

    def test_claim_row_quotes_are_checked(self):
        self.brief('- > "CV is avoided in applications involving correlated data" (p. 1)')
        with open(self.st.p("claims.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["file", "line", "key", "sentence_sha", "sentence", "briefer", "quote", "page", "verdict"])
            w.writerow(["paper/a.md", "3", "a2024", "x", "s", "paper.md", "the macro-F1 was 0.65 on the holdout", "2",
                        "supports"])
        rep = quotes.check(self.st)
        self.assertEqual(self.codes(rep), [("ERROR", "Q1")])
        self.assertIn("claims.csv", rep.items[0][2])


if __name__ == "__main__":
    unittest.main()
