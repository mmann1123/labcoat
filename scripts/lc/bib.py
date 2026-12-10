"""Build the study's .bib from briefer headers: Crossref (then doi.org, then arXiv) BibTeX, validated against the
briefer title, keyed stably, with a per-briefer status log in labcoat/bib.json. Network use is limited to this
module. Set LABCOAT_MAILTO to join Crossref's polite pool; nothing personal is sent otherwise."""
import glob
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from .util import (parse_entries, read_json, sha256, write_json, read_text, write_text, today)

UA = "labcoat-bibliography/0.1" + (f" (mailto:{os.environ['LABCOAT_MAILTO']})" if os.environ.get("LABCOAT_MAILTO") else "")
MANUAL = "% ===== MANUAL ENTRIES BELOW: preserved by lc bib ====="
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)", re.I)
OPENALEX_RE = re.compile(r"(?:openalex\.org/|\*\*OpenAlex:\*\*\s*`?)(W\d{5,})", re.I)
ARXIV_RE = re.compile(r"arXiv\s*[:.]?\s*(\d{4}\.\d{4,5})(?:v\d+)?", re.I)
KEY_RE = re.compile(r"^\*\*(?:Key|BibTeX key):\*\*\s*`?([^`\s]+)`?", re.M)
KEY_LINE = re.compile(r"^\*\*(?:Key|BibTeX key):\*\*.*$", re.M)  # the whole line, placeholder included
VALID_KEY = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_:\-.]*$")  # a template placeholder like {filled by lc bib} is not a key
STOP = {"a", "an", "the", "of", "in", "on", "for", "and", "with", "using", "via", "from", "to", "by", "at", "into",
        "through", "based", "across", "over", "under", "is", "are", "be", "as"}
SKIP_PREFIX = ("0_", "_")
SKIP_NAMES = {"README.md", "general_literature_review.md"}


def briefers(lit_dir):
    out = []
    for p in sorted(glob.glob(os.path.join(lit_dir, "*.md"))):
        n = os.path.basename(p)
        if n in SKIP_NAMES or n.startswith(SKIP_PREFIX) or n.endswith("_prompt.md"):
            continue
        out.append(p)
    return out


def header(path):
    """Title, DOI, arXiv id, key, pdf, pdf sha, status from a briefer."""
    text = read_text(path)
    h = {"title": None, "doi": None, "arxiv": None, "openalex": None, "key": None, "pdf": None, "pdf_sha": None,
         "stub": False}
    m = re.search(r"^# (.+)$", text, re.M)
    h["title"] = m.group(1).strip() if m else None
    h["citation"] = ""
    cit = re.search(r"^\*\*Citation:\*\*(.*(?:\n(?!\s*\n|\*\*|#).*)*)", text, re.M)  # the wrapped paragraph
    doi_line = re.search(r"^\*\*DOI:\*\*(.*)$", text, re.M)
    if cit:
        h["citation"] = " ".join(cit.group(1).split())
    for src in (doi_line.group(1) if doi_line else "", h["citation"]):
        if not h["doi"]:
            d = DOI_RE.search(src)
            h["doi"] = d.group(1).rstrip(").,;:]>`") if d else None
        if not h["arxiv"]:
            a = ARXIV_RE.search(src)
            h["arxiv"] = a.group(1) if a else None
    o = OPENALEX_RE.search(text)
    h["openalex"] = o.group(1).upper() if o else None
    k = KEY_RE.search(text)
    h["key"] = k.group(1) if k and VALID_KEY.match(k.group(1)) else None
    p = re.search(r"^\*\*PDF:\*\*\s*`?([^`\n]+?)`?\s*$", text, re.M)
    h["pdf"] = p.group(1).strip() if p else None
    s = re.search(r"^\*\*PDF sha256:\*\*\s*`?([0-9a-f]{12,64})`?", text, re.M)
    h["pdf_sha"] = s.group(1) if s else None
    h["stub"] = bool(re.search(r"^(##\s*)?\**Status:?\**:?\s*(stub|could not extract)", text, re.M | re.I))
    return h


def _get(url, accept, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def fetch_doi(doi):
    enc = urllib.parse.quote(doi, safe="/")
    last = None
    for label, url in (("crossref", f"https://api.crossref.org/works/{enc}/transform/application/x-bibtex"),
                       ("doi.org", f"https://doi.org/{enc}")):
        try:
            data = _get(url, "application/x-bibtex").strip()
            if data.startswith("@"):
                return data, label
            last = f"{label}: not BibTeX"
        except (urllib.error.URLError, TimeoutError) as e:
            last = f"{label}: {getattr(e, 'code', '') or e}"
        time.sleep(0.5)
    raise RuntimeError(last)


def fetch_arxiv(aid):
    xml = _get(f"http://export.arxiv.org/api/query?id_list={urllib.parse.quote(aid)}", "application/atom+xml")
    ns = {"a": "http://www.w3.org/2005/Atom"}
    e = ET.fromstring(xml).find("a:entry", ns)
    if e is None:
        raise RuntimeError("no arXiv entry")
    title = re.sub(r"\s+", " ", e.findtext("a:title", "", ns)).strip()
    year = (e.findtext("a:published", "", ns) or "")[:4]
    auth = " and ".join(a.findtext("a:name", "", ns).strip() for a in e.findall("a:author", ns))
    if not (title and year and auth):
        raise RuntimeError("arXiv entry incomplete")
    return (f"@misc{{x,\n  title = {{{title}}},\n  author = {{{auth}}},\n  year = {{{year}}},\n"
            f"  eprint = {{{aid}}},\n  archivePrefix = {{arXiv}},\n}}"), "arxiv"


class NoRecord(RuntimeError):
    """No online record matches the paper: reported as no-identifier, not as a failed fetch."""


def _fold(s):
    """Lower case, accents and ligatures folded, so 'Müller' matches 'Muller' and 'ﬁ' matches 'fi'."""
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def _openalex(url):
    mailto = os.environ.get("LABCOAT_MAILTO")
    if mailto:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode({"mailto": mailto})
    return json.loads(_get(url, "application/json"))


def _surname(name):
    name = re.sub(r"[{}]", "", name or "").strip()
    return name.split(",")[0].strip() if "," in name else (name.split() or [""])[-1]


def match_openalex(h, works):
    """The first OpenAlex work that is this briefer's paper: titles match both ways (>= 0.9), and the briefer's
    citation has the work's year (when it names one) and its first author's surname. None when none does; a near
    title alone is not enough, since many papers reuse a famous paper's title."""
    cit = _fold(h.get("citation") or "")
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", cit))
    for w in works:
        t = w.get("title") or ""
        if overlap(h.get("title") or "", t) < 0.9 or overlap(t, h.get("title") or "") < 0.9:
            continue
        if years and str(w.get("publication_year")) not in years:
            continue
        first = ((w.get("authorships") or [{}])[0].get("author") or {}).get("display_name") or ""
        if not first or _fold(_surname(first)) not in cit:
            continue
        return w
    return None


def fetch_openalex(h):
    """BibTeX for a paper with no DOI or arXiv id (a NeurIPS or ICML paper, say), from OpenAlex: the briefer's
    **OpenAlex:** W-id if it gives one, else a title search held to match_openalex. A work that has a DOI goes
    through Crossref instead."""
    sel = "id,title,publication_year,doi,type,primary_location,authorships,biblio"
    if h.get("openalex"):
        works = [_openalex(f"https://api.openalex.org/works/{h['openalex']}?select={sel}")]
        w = works[0] if overlap(h.get("title") or "", works[0].get("title") or "") >= 0.4 else None
    else:
        if not h.get("title") or not h.get("citation"):
            raise NoRecord("no title or citation to match an OpenAlex record against")
        q = urllib.parse.quote(re.sub(r"[,:|]", " ", h["title"]))
        works = _openalex(f"https://api.openalex.org/works?filter=title.search:{q}&per-page=10&select={sel}")
        w = match_openalex(h, works.get("results") or [])
    if w is None:
        raise NoRecord("no OpenAlex record matches the title, year and first author; add the paper's DOI, arXiv "
                           "id or **OpenAlex:** W-id to the briefer, or lc bib --verify-pdf")
    doi = (w.get("doi") or "").replace("https://doi.org/", "")
    if doi:
        return fetch_doi(doi)
    loc = w.get("primary_location") or {}
    venue = (loc.get("source") or {}).get("display_name") or ""
    b = w.get("biblio") or {}
    kind = w.get("type") or ""
    etype, where = (("inproceedings", "booktitle") if kind in ("conference-paper", "proceedings-article")
                    else ("article", "journal") if kind == "article" and venue else ("misc", "howpublished"))
    f = {"title": re.sub(r"[{}]", "", w.get("title") or ""),
         "author": " and ".join(a["author"]["display_name"] for a in w.get("authorships") or []
                                if (a.get("author") or {}).get("display_name")),
         "year": str(w.get("publication_year") or "")}
    if venue:
        f[where] = venue
    if b.get("volume"):
        f["volume"] = b["volume"]
    if b.get("first_page"):
        f["pages"] = b["first_page"] + (f"--{b['last_page']}" if b.get("last_page") else "")
    f["url"] = loc.get("landing_page_url") or w.get("id") or ""
    f["openalex"] = (w.get("id") or "").rsplit("/", 1)[-1]
    return fmt(etype, "x", {k: v for k, v in f.items() if v}), "openalex"


def parse(bib):
    head = re.match(r"\s*@(\w+)\s*\{\s*([^,]+),", bib)
    if not head:
        raise ValueError("not BibTeX")
    body, fields, i = bib[head.end():], {}, 0
    while i < len(body):
        m = re.match(r"[\s,]*(\w+)\s*=\s*", body[i:])
        if not m:
            break
        name, i = m.group(1).lower(), i + m.end()
        if i < len(body) and body[i] == "{":
            depth, j = 1, i + 1
            while j < len(body) and depth:
                depth += {"{": 1, "}": -1}.get(body[j], 0)
                j += 1
            fields[name], i = body[i + 1:j - 1], j
        elif i < len(body) and body[i] == '"':
            j = body.index('"', i + 1)
            fields[name], i = body[i + 1:j], j + 1
        else:
            m2 = re.match(r"[^,}\s]+", body[i:])
            fields[name], i = (m2.group(0) if m2 else ""), i + (m2.end() if m2 else 1)
    return head.group(1).lower(), fields


def _tok(s):
    return {re.sub(r"[^a-z0-9]", "", t.lower()) for t in re.split(r"[\s\-:/]+", s or "")} - STOP - {""}


def overlap(a, b):
    ta = _tok(a)
    return len(ta & _tok(re.sub(r"[{}]", "", b))) / len(ta) if ta else 0.0


def make_key(f):
    first = (f.get("author") or "anon").split(" and ")[0]
    last = first.split(",")[0] if "," in first else (re.sub(r"[{}]", "", first).split() or ["anon"])[-1]
    year = (re.search(r"\d{4}", f.get("year", "") or f.get("date", "")) or [""])[0]
    word = next((w for w in (re.sub(r"[^a-z0-9]", "", t.lower()) for t in re.split(r"[\s\-:]+", f.get("title", "")))
                 if w and w not in STOP and len(w) > 2), "paper")
    return re.sub(r"[^a-z0-9]", "", last.lower()) + year + word


ORDER = ["author", "title", "year", "journal", "booktitle", "publisher", "volume", "number", "pages", "doi", "url",
         "eprint", "archiveprefix"]


def fmt(etype, key, f):
    names = [n for n in ORDER if n in f] + sorted(n for n in f if n not in ORDER and n != "abstract")
    body = ["    %s = {%s}," % (n, " ".join(f[n].split())) for n in names]
    return "\n".join(["@%s{%s," % (etype, key)] + body + ["}"])


def set_key(path, key):
    text = read_text(path)
    if KEY_LINE.search(text):
        new = KEY_LINE.sub(lambda m: f"**Key:** `{key}`", text, count=1)
    else:
        # After the whole wrapped Citation paragraph (the same span header() reads), never inside it.
        new = re.sub(r"^(\*\*Citation:\*\*.*(?:\n(?!\s*\n|\*\*|#).*)*)", lambda m: m.group(1) + f"\n**Key:** `{key}`",
                     text, count=1, flags=re.M)
    if new != text:
        write_text(path, new)


GENERATED = "% generated by lc bib from briefer headers"
ENTRY_RE = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n\s*@|\Z)", re.S)
BIB_DOI = re.compile(r"\bdoi\s*=\s*[{\"]\s*(?:https?://(?:dx\.)?doi\.org/)?([^}\"\s]+)", re.I)


def existing_entries(text):
    """{key: doi or ''} for the entries in a .bib text (comments and @string/@preamble skipped)."""
    out = {}
    for m in ENTRY_RE.finditer(text):
        if m.group(1).lower() in ("comment", "string", "preamble"):
            continue
        d = BIB_DOI.search(m.group(3))
        out[m.group(2)] = d.group(1).lower() if d else ""
    return out


def build(study, offline=False, sleep=0.2, append=False):
    """Write the .bib from the briefers. A file lc bib did not write is refused unless append is set; with append,
    every entry already in it is kept as written and only papers it lacks are added at the end."""
    lit = study.r(study.config["lit_dir"])
    out = study.r(study.config["bib"])
    log = read_json(study.p("bib.json"), {}) or {}
    old_text = read_text(out) if os.path.exists(out) else ""
    have = existing_entries(old_text.split(MANUAL, 1)[0]) if old_text else {}
    if have and not append and not old_text.lstrip().startswith(GENERATED):
        raise SystemExit(f"{study.rel(out)} was not written by lc bib and has {len(have)} entries; lc bib would "
                         f"replace them. Run lc bib --append to keep them and add only the missing papers.")
    append = append and bool(old_text)
    by_doi = {d: k for k, d in have.items() if d}
    entries, used = {}, set(have) if append else set()
    for p in briefers(lit):
        name = os.path.basename(p)
        h = header(p)
        rec = {"title": h["title"], "doi": h["doi"], "arxiv": h["arxiv"]}
        prev = log.get(name, {})
        try:
            if offline and prev.get("bibtex"):
                bib, src = prev["bibtex"], prev.get("source", "cache")
            elif h["doi"]:
                bib, src = fetch_doi(h["doi"])
            elif h["arxiv"]:
                bib, src = fetch_arxiv(h["arxiv"])
            elif prev.get("status") == "pdf-verified" and _pdf_unchanged(lit, h, prev):
                log[name] = prev  # checked against its PDF by lc bib --verify-pdf; the entry is a manual one
                continue
            elif offline:
                log[name] = {**rec, "status": "no-identifier", "key": h["key"]}
                continue
            else:
                bib, src = fetch_openalex(h)
            etype, f = parse(bib)
            ov = overlap(h["title"] or "", f.get("title", ""))
            ok = ov >= 0.4 and f.get("author") and f.get("title") and (f.get("year") or f.get("date"))
            if h["doi"] and f.get("doi") and f["doi"].lower() != h["doi"].lower():
                ok = False
            doi = (f.get("doi") or h["doi"] or "").lower()
            kept = append and (by_doi.get(doi) if doi else None)
            if append and not kept and h["key"] in have and (not have[h["key"]] or have[h["key"]] == doi):
                kept = h["key"]
            if kept:  # already in the hand-curated file: keep that entry and its key
                key = kept
            else:
                key = h["key"] or make_key(f)
                base, n = key, 2
                while key in used:
                    key, n = f"{base}{chr(96 + n)}", n + 1
                used.add(key)
            log[name] = {**rec, "status": "verified" if ok else "title-mismatch", "overlap": round(ov, 2),
                         "key": key, "source": src, "bibtex": bib}
            if ok:
                if not kept:
                    entries[key] = fmt(etype, key, f)
                set_key(p, key)
        except NoRecord as e:
            log[name] = {**rec, "status": "no-identifier", "error": str(e)[:200], "key": h["key"]}
        except Exception as e:  # noqa: BLE001
            log[name] = {**rec, "status": "fetch-failed", "error": str(e)[:200], "key": h["key"]}
        time.sleep(sleep)
    if append:
        if entries:
            with open(out, "a", encoding="utf-8") as fh:
                fh.write(f"\n\n% added by lc bib --append on {today()}; verified against Crossref, arXiv or OpenAlex\n\n")
                fh.write("\n\n".join(entries[k] for k in sorted(entries)) + "\n")
        write_json(study.p("bib.json"), log)
        return log
    manual = ""
    if MANUAL in old_text:
        manual = old_text.split(MANUAL, 1)[1]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(f"{GENERATED}; verified entries only. Status: labcoat/bib.json\n\n")
        fh.write("\n\n".join(entries[k] for k in sorted(entries)))
        fh.write(f"\n\n{MANUAL}{manual or chr(10)}")
    write_json(study.p("bib.json"), log)
    return log


def _pdf_path(lit, h):
    return (h["pdf"] if os.path.isabs(h["pdf"]) else os.path.join(lit, h["pdf"])) if h.get("pdf") else None


def _pdf_unchanged(lit, h, prev):
    p = _pdf_path(lit, h)
    return bool(p and os.path.exists(p) and sha256(p) == prev.get("pdf_sha256"))


def verify_pdf(study, key, decision):
    """Check a manual .bib entry for a paper with no online record against the first page of its briefed PDF: the
    title (overlap >= 0.8), every author's surname and the year must be there. On success bib.json records it as
    pdf-verified with the decision and the PDF's hash; lc bib keeps that until the PDF changes. Returns the problems
    (empty on success)."""
    from . import quotes
    if decision not in {e["id"] for e in parse_entries(study.p("decisions.md"))}:
        raise SystemExit(f"{decision} is not in labcoat/decisions.md; write down why this paper has no DOI, arXiv id "
                         "or OpenAlex record first")
    out = study.r(study.config["bib"])
    text = read_text(out) if os.path.exists(out) else ""
    m = next((m for m in ENTRY_RE.finditer(text) if m.group(2) == key), None)
    if m is None:
        raise SystemExit(f"{key} is not in {study.rel(out)}; add its entry under the MANUAL ENTRIES line first")
    _etype, f = parse(m.group(0))
    lit = study.r(study.config["lit_dir"])
    found = [(p, header(p)) for p in briefers(lit)]
    hit = [(p, h) for p, h in found if h["key"] == key] or \
          [(p, h) for p, h in found if overlap(f.get("title", ""), h["title"] or "") >= 0.8
           and overlap(h["title"] or "", f.get("title", "")) >= 0.8]
    if len(hit) != 1:
        raise SystemExit(f"{key}: {'no briefer' if not hit else 'more than one briefer'} matches it by key or title; "
                         "brief the PDF first, or set its **Key:** line")
    p, h = hit[0]
    if h["doi"] or h["arxiv"] or h["openalex"]:
        raise SystemExit(f"{os.path.basename(p)} has an identifier; lc bib verifies it against that record instead")
    log = read_json(study.p("bib.json"), {}) or {}
    if (log.get(os.path.basename(p)) or {}).get("status") == "verified":
        raise SystemExit(f"{os.path.basename(p)} is already verified against {log[os.path.basename(p)].get('source')}; "
                         "cite that entry")
    pdf = _pdf_path(lit, h)
    if not pdf or not os.path.exists(pdf):
        raise SystemExit(f"{os.path.basename(p)}: no PDF found ({h['pdf'] or 'no **PDF:** line'})")
    pages = quotes.pdf_pages(pdf)
    if not pages:
        raise SystemExit(f"{study.rel(pdf)}: no text layer could be read (pdftotext or PyMuPDF needed)")
    first = _fold(pages[0])
    flat = re.sub(r"\s+", " ", first)
    problems = []
    ov = overlap(f.get("title", ""), flat)
    if ov < 0.8:
        problems.append(f"title: only {ov:.0%} of its words are on page 1")
    authors = [a for a in re.split(r"\s+and\s+", f.get("author", "")) if a.strip()]
    if not authors:
        problems.append("the entry has no authors")
    for a in authors:
        sn = _fold(_surname(a))
        if sn and sn not in flat:
            problems.append(f"author {a.strip()}: {sn!r} is not on page 1")
    year = (re.search(r"\d{4}", f.get("year", "") or f.get("date", "")) or [""])[0]
    if not year or year not in flat:
        problems.append(f"year {year or '(none)'} is not on page 1")
    if problems:
        return problems
    log[os.path.basename(p)] = {"title": h["title"], "doi": None, "arxiv": None, "status": "pdf-verified",
                                "key": key, "decision": decision, "pdf": h["pdf"], "pdf_sha256": sha256(pdf),
                                "date": today(), "checked": f"title, {len(authors)} author(s), year"}
    write_json(study.p("bib.json"), log)
    if h["key"] != key:
        set_key(p, key)
    return []
