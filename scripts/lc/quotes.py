"""Q-rules: every quote a briefer (or a claim row) attributes to a paper is in that paper's PDF, on the page given.

A quote is the text between double quotes ("..." or curly quotes) of at least four words. It is paired with the
first page reference after it on the same line, "(p. 9)", "(pp. 9-10)", "(PDF p. 9)", unless another quote comes in
between. Matching ignores case, punctuation, spacing, ligatures and line-break hyphenation; an ellipsis or a bracketed
insertion splits the quote into parts that must each be found. Text comes from `pdftotext` (poppler) or PyMuPDF.

  Q1  ERROR    quote not in the PDF; the closest PDF text and the changed words are shown:
               [w] = in the PDF but dropped from the quote, {+w} = added, {a -> b} = changed
  Q2  WARNING  quote is in the PDF but not on the page given (printed page numbering is detected and allowed)
  Q4  WARNING  text in double quotes with no page reference is not in the PDF (a label, a paraphrase, or a misquote)
  Q3  WARNING  could not check: no PDF, no text layer, or no extraction tool installed

A line can carry `<!-- quote-ok: reason -->` to accept its quotes (e.g. text inside a figure the extractor misses)."""
import csv
import difflib
import os
import re
import shutil
import subprocess
import unicodedata
from collections import Counter

from . import bib as B
from .util import Report, read_lines

QUOTE = re.compile(r"[\"“]([^\"“”\n]+?)[\"”]")
PAGE = re.compile(r"\((?:PDF\s+)?(?:pp?\.|pages?)\s*(\d+)(?:\s*[-–—]\s*(\d+))?", re.I)
SPLIT = re.compile(r"\s*(?:\.\s*\.\s*\.|…|\[[^\]]*\])\s*")
OK_MARK = re.compile(r"<!--\s*quote-ok:\s*\S")
MIN_WORDS = 4
_TEXT_CACHE = {}


def _tool():
    if shutil.which("pdftotext"):
        return "pdftotext"
    return "pymupdf" if _mupdf() else None


def pdf_pages(path):
    """List of page texts (index 0 = PDF page 1), or None if no text could be extracted."""
    if path in _TEXT_CACHE:
        return _TEXT_CACHE[path]
    pages = None
    tool = _tool()
    if tool == "pdftotext":
        r = subprocess.run(["pdftotext", "-enc", "UTF-8", path, "-"], capture_output=True, timeout=120)
        if r.returncode == 0:
            pages = r.stdout.decode("utf-8", "replace").split("\f")
            if pages and not pages[-1].strip():
                pages = pages[:-1]
    elif tool == "pymupdf":
        with _mupdf().open(path) as doc:
            pages = [pg.get_text() for pg in doc]
    if pages is not None and sum(len(p.strip()) for p in pages) < 200:
        pages = None  # scanned image, no text layer
    _TEXT_CACHE[path] = pages
    return pages


def _mupdf():
    try:
        import pymupdf
        return pymupdf
    except ImportError:
        try:
            import fitz
            return fitz
        except ImportError:
            return None


def alt_pages(path):
    """Other readings of the same PDF, tried only for quotes the first reading misses: pdftotext -layout (keeps
    table rows on one line) and PyMuPDF (often orders two-column text better)."""
    key = ("alt", path)
    if key not in _TEXT_CACHE:
        alts = []
        if shutil.which("pdftotext"):
            r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", path, "-"], capture_output=True, timeout=120)
            if r.returncode == 0:
                alts.append(r.stdout.decode("utf-8", "replace").split("\f"))
            fz = _mupdf()
            if fz:
                try:
                    with fz.open(path) as doc:
                        alts.append([pg.get_text() for pg in doc])
                except Exception:  # noqa: BLE001
                    pass
        _TEXT_CACHE[key] = alts
    return _TEXT_CACHE[key]


CAPTION = re.compile(r"^\s*(?:fig\.?|figure|table|tab\.)\s*[A-Z]?\d+[.:]", re.I)


def clean_pages(pages):
    """Pages without running headers and footers (lines repeated on several pages, numbers aside), figure and table
    captions (from the caption line to the next blank line), and URL or DOI lines."""
    key = ("clean", id(pages))
    if key in _TEXT_CACHE:
        return _TEXT_CACHE[key]
    sig = lambda l: re.sub(r"\d+", "#", " ".join(l.split()).lower())
    seen = Counter()
    for t in pages:
        seen.update({sig(l) for l in t.splitlines() if l.strip()})
    rep = {k for k, v in seen.items() if v >= max(3, len(pages) // 3)}
    out = []
    for t in pages:
        keep, skip = [], False
        for l in t.splitlines():
            if not l.strip():
                skip = False
                continue
            if CAPTION.match(l):
                skip = True
            if skip or sig(l) in rep or re.search(r"https?://|doi\.org/", l):
                continue
            keep.append(l)
        out.append("\n".join(keep))
    _TEXT_CACHE[key] = out
    return out


def _find_lenient(text, pages):
    """Like _find on cleaned pages, also ignoring bare numbers the quote does not contain (line numbers, superscript
    references, '=' extracted as a digit). A number the quote does contain must still match."""
    parts = [p for p in SPLIT.split(text) if _words(p)]
    qnums = {w for w in _words(text) if w.isdigit()}
    sq = [_squash(_words(p)) for p in parts]
    flat = []
    for t in clean_pages(pages):
        flat.append(_squash([w for w in _words(t, pdf=True) if not w.isdigit() or w in qnums]))
    hits = []
    for k in range(len(flat)):
        window = flat[k] + (flat[k + 1] if k + 1 < len(flat) else "")
        if all(p in window for p in sq):
            if k + 1 < len(flat) and all(p in flat[k + 1] for p in sq) and not all(p in flat[k] for p in sq):
                continue
            hits.append(k + 1)
    return hits


def _words(s, pdf=False):
    s = re.sub(r"­\s*", "", unicodedata.normalize("NFKC", s))  # soft hyphens, even before a line break
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))  # naïve -> naive
    s = re.sub(r"(?<=\d)\s*[x×]\s*(?=\d)", " ", s)  # 3 x 3 and 3 × 3 read alike
    if pdf:
        s = re.sub(r"(\w)[-‐‑]\s*\n\s*(\w)", r"\1\2", s)  # line-break hyphenation
    return re.sub(r"[^\w]+", " ", s.lower()).split()


def _squash(words):
    return "".join(words)


def extract(path):
    """(line, quote, first_page, last_page or None, accepted) for every quote of MIN_WORDS+ words in a file."""
    out = []
    for i, line in enumerate(read_lines(path), 1):
        quotes = list(QUOTE.finditer(line))
        accepted = bool(OK_MARK.search(line))
        for j, q in enumerate(quotes):
            text = q.group(1).strip()
            if len(_words(text)) < MIN_WORDS:
                continue
            nxt = quotes[j + 1].start() if j + 1 < len(quotes) else len(line)
            pm = PAGE.search(line, q.end(), nxt)
            first = int(pm.group(1)) if pm else None
            last = int(pm.group(2)) if pm and pm.group(2) else first
            out.append((i, text, first, last, accepted))
    return out


def _find(parts, pages):
    """Pages (1-based) on which every part of the quote occurs; a quote may run over a page break."""
    sq = [_squash(_words(p)) for p in parts if len(_words(p)) > 0]
    sq = [p for p in sq if len(p) >= 4] or sq
    flat = [_squash(_words(t, pdf=True)) for t in pages]
    hits = []
    for k in range(len(flat)):
        window = flat[k] + (flat[k + 1] if k + 1 < len(flat) else "")
        if all(p in window for p in sq):
            if not all(p in flat[k] for p in sq) and k + 1 < len(flat) and all(p in flat[k + 1] for p in sq):
                continue  # wholly on the next page; that page reports it
            hits.append(k + 1)
    return hits


def closest(quote, pages):
    """(similarity 0-1, page, PDF text) of the passage most like the quote, compared word by word."""
    qw = _words(quote)
    n = len(qw)
    best = (0.0, None, "")
    for k, t in enumerate(pages):
        raw = re.sub(r"(\w)[-‐‑]\s*\n\s*(\w)", r"\1\2", unicodedata.normalize("NFKC", t))
        toks = raw.split()
        words = [_words(x) for x in toks]
        flat, owner = [], []
        for idx, ws in enumerate(words):
            flat += ws
            owner += [idx] * len(ws)
        if not flat:
            continue
        step = max(1, n // 4)
        sm = difflib.SequenceMatcher(autojunk=False)
        sm.set_seq2(qw)
        cands = []
        for s in range(0, max(1, len(flat) - n + 1), step):
            sm.set_seq1(flat[s:s + n])
            cands.append((sm.quick_ratio(), s))
        for _, s in sorted(cands, reverse=True)[:5]:
            for s2 in range(max(0, s - step), min(len(flat), s + step + 1)):
                for ln in (n - 2, n, n + 2):
                    seg = flat[s2:s2 + max(1, ln)]
                    sm.set_seq1(seg)
                    r = sm.ratio()
                    if r > best[0]:
                        a, b = owner[s2], owner[min(s2 + len(seg), len(owner)) - 1]
                        best = (r, k + 1, " ".join(toks[max(0, a - 3):b + 6]))  # a little context either side
    return best


def _pdf_of(lit, h):
    if not h or not h.get("pdf"):
        return None
    p = h["pdf"] if os.path.isabs(h["pdf"]) else os.path.join(lit, h["pdf"])
    return p if os.path.exists(p) else None


def _check_file(rep, study, src, quotes, pdf, label):
    """Check one briefer's (or claim rows') quotes against one PDF."""
    if not quotes:
        return 0
    if pdf is None:
        rep.warn("Q3", f"{label}: {len(quotes)} quote(s) not checked: no PDF on disk")
        return 0
    if _tool() is None:
        rep.warn("Q3", f"{label}: quotes not checked: install poppler (pdftotext) or PyMuPDF")
        return 0
    pages = pdf_pages(pdf)
    if pages is None:
        rep.warn("Q3", f"{label}: {len(quotes)} quote(s) not checked: {os.path.basename(pdf)} has no text layer")
        return 0
    found, missing = [], []
    for where, text, first, last, accepted in quotes:
        if accepted:
            continue
        hits = _find(SPLIT.split(text), pages) or _find_lenient(text, pages)
        for alt in ([] if hits else alt_pages(pdf)):
            hits = _find(SPLIT.split(text), alt) or _find_lenient(text, alt)
            if hits:
                break
        (found if hits else missing).append((where, text, first, last, hits))
    # printed page numbers (journal pagination) show up as one constant offset; learn it from the quotes themselves
    offs = Counter()
    for _, _, first, last, hits in found:
        if first is not None:
            offs[min((h - first for h in hits), key=abs)] += 1
    offset = 0
    if offs:
        top, cnt = offs.most_common(1)[0]
        if top != 0 and cnt >= max(2, 0.6 * sum(offs.values())):
            offset = top
            rep.info("Q2", f"{label}: page numbers read as printed pages (PDF page = cited page {offset:+d})")
    for where, text, first, last, hits in found:
        if first is None:
            continue
        lo, hi = first + offset, last + offset
        if not any(lo - 1 <= h <= hi + 1 for h in hits):  # one page of slack: quotes that start near a page break
            got = ", ".join(f"p. {h - offset}" for h in hits[:3])
            rep.warn("Q2", f"{where} quote is on {got}, not p. {first}{'-' + str(last) if last != first else ''}: "
                           f"\"{_short(text)}\"")
    for where, text, first, last, hits in missing:
        sim, pg, near = closest(text, pages)
        msg = f"{where} quote not in {os.path.basename(pdf)}:\n      quoted: \"{_short(text, 160)}\""
        if sim >= 0.5:
            msg += f"\n      PDF p. {pg - offset if pg else '?'} ({sim:.0%} alike): \"{_short(near, 160)}\""
            d = _differences(text, near)
            if d:
                msg += "\n      differs: " + "; ".join(d)
        if first is None:
            rep.warn("Q4", msg + "\n      (no page given: if this is a quotation add (p. N); if it is a label or a "
                                 "paraphrase, drop the double quotes)")
        else:
            rep.err("Q1", msg)
    return len(found) + len(missing)


def _differences(quote, near, most=3):
    """Word changes from the PDF text to the quote, e.g. 'overall [classification] accuracies' (PDF word dropped),
    'perform {better than argmin CV -> the same}'. Edges are trimmed: the PDF text carries extra context."""
    q, n = _words(quote), _words(near)
    ops = [o for o in difflib.SequenceMatcher(None, n, q, autojunk=False).get_opcodes()]
    for edge in (0, -1):  # extra PDF words at either end are context; words only the quote has are not
        if ops and ops[edge][0] == "delete":
            ops.pop(edge)
        elif ops and ops[edge][0] == "replace":
            t, a1, a2, b1, b2 = ops[edge]
            ops[edge] = ("insert", a2 if edge == 0 else a1, a2 if edge == 0 else a1, b1, b2)
    out = []
    for i, (tag, a1, a2, b1, b2) in enumerate(ops):
        if tag == "equal":
            continue
        before = n[a1 - 1] if a1 else ""
        after = n[a2] if a2 < len(n) else ""
        pdf_w, q_w = " ".join(n[a1:a2]), " ".join(q[b1:b2])
        mid = f"[{pdf_w}]" if tag == "delete" else f"{{+{q_w}}}" if tag == "insert" else f"{{{pdf_w} -> {q_w}}}"
        out.append(f"'{before} {mid} {after}'".replace("' ", "'").replace(" '", "'"))
    return out[:most] + ([f"... {len(out) - most} more"] if len(out) > most else [])


def _short(s, n=90):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 3] + "..."


def check(study, level=None, files=None):
    rep = Report(level or study.level)
    lit = study.r(study.config["lit_dir"])
    paths = files or B.briefers(lit)
    n_quotes = n_unpaged = 0
    for bp in paths:
        h = B.header(bp)
        if h["stub"]:
            continue
        qs = [(f"{study.rel(bp)}:{ln}", t, a, b, ok) for ln, t, a, b, ok in extract(bp)]
        n_unpaged += sum(1 for q in qs if q[2] is None)
        n_quotes += _check_file(rep, study, bp, qs, _pdf_of(lit, h), study.rel(bp))
    # claim rows carry a quote copied from the briefer; check it against the same PDF
    cp = study.p("claims.csv")
    if not files and os.path.exists(cp):
        idx = {os.path.basename(p): p for p in B.briefers(lit)}
        with open(cp, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        by_pdf = {}
        for i, r in enumerate(rows, 2):
            if not r.get("briefer") or r.get("verdict") == "todo":
                continue
            bp = idx.get(os.path.basename(r["briefer"]))
            pdf = _pdf_of(lit, B.header(bp)) if bp else None
            # the first check's quote, and the blind second check's when there is one
            for qcol, pcol, tag in (("quote", "page", ""), ("blind_quote", "blind_page", " blind")):
                q = (r.get(qcol) or "").strip().strip("\"“”")
                q = q.replace("; ", " ... ")  # a claim quote may join two passages with a semicolon
                if len(_words(q)) < MIN_WORDS:
                    continue
                pg = re.match(r"\D*(\d+)(?:\s*[-–]\s*(\d+))?", r.get(pcol) or "")
                first = int(pg.group(1)) if pg else None
                last = int(pg.group(2)) if pg and pg.group(2) else first
                by_pdf.setdefault((pdf, r["briefer"]), []).append(
                    (f"labcoat/claims.csv:{i} ({r.get('key', '')}{tag})", q, first, last, False))
        for (pdf, name), qs in by_pdf.items():
            n_quotes += _check_file(rep, study, cp, qs, pdf, f"labcoat/claims.csv ({name})")
    rep.info("Q0", f"{n_quotes} quote(s) checked against their PDFs"
                   + (f"; {n_unpaged} have no page reference" if n_unpaged else ""))
    return rep
