"""Build the study's .bib from briefer headers: Crossref (then doi.org, then arXiv) BibTeX, validated against the
briefer title, keyed stably, with a per-briefer status log in labcoat/bib.json. Network use is limited to this
module. Set LABCOAT_MAILTO to join Crossref's polite pool; nothing personal is sent otherwise."""
import glob
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from .util import (read_json, write_json, read_text, write_text, today)

UA = "labcoat-bibliography/0.1" + (f" (mailto:{os.environ['LABCOAT_MAILTO']})" if os.environ.get("LABCOAT_MAILTO") else "")
MANUAL = "% ===== MANUAL ENTRIES BELOW: preserved by lc bib ====="
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)", re.I)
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
    h = {"title": None, "doi": None, "arxiv": None, "key": None, "pdf": None, "pdf_sha": None, "stub": False}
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
            else:
                log[name] = {**rec, "status": "no-identifier", "key": h["key"]}
                continue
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
        except Exception as e:  # noqa: BLE001
            log[name] = {**rec, "status": "fetch-failed", "error": str(e)[:200], "key": h["key"]}
        time.sleep(sleep)
    if append:
        if entries:
            with open(out, "a", encoding="utf-8") as fh:
                fh.write(f"\n\n% added by lc bib --append on {today()}; verified against Crossref or arXiv\n\n")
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
