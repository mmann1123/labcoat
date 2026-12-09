"""Literature search (OpenAlex) and PDF retrieval for stage 2.

lc search "query" logs the search in novelty.md and saves the hits to labcoat/search/.
lc fetch DOI ... adds papers to labcoat/reading_list.csv and downloads every legal open-access PDF it can find
(OpenAlex locations, Semantic Scholar openAccessPdf, arXiv, Unpaywall when LABCOAT_MAILTO is set). A file counts as
a PDF only if it starts with %PDF and is larger than 20 kB, so publisher landing pages are rejected. Whatever it
cannot get goes to labcoat/to_download.md with a DOI link and the exact file name to save it under; `lc fetch --scan`
then picks up the files the user dropped into the literature folder."""
import csv
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from .util import read_text, today, write_text

MAILTO = os.environ.get("LABCOAT_MAILTO", "")
UA = "labcoat-literature/0.1" + (f" (mailto:{MAILTO})" if MAILTO else "")
RL_COLS = ["doi", "title", "year", "status", "pdf", "source", "why", "url"]


def _get(url, accept="application/json", timeout=30, raw=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
        return (data, r.headers.get("Content-Type", "")) if raw else json.loads(data.decode("utf-8", "replace"))


def _norm_doi(d):
    d = (d or "").strip()
    d = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", d, flags=re.I)
    return d.lower()


def _slug(title, year, doi):
    words = [w for w in re.findall(r"[A-Za-z0-9]+", title or "") if len(w) > 2][:6]
    base = "_".join(words) or re.sub(r"[^A-Za-z0-9]+", "_", doi)
    return f"{year or 'nd'}_{base}"[:90]


def search(study, query, limit=25, since=None):
    params = {"search": query, "per-page": str(min(limit, 200)),
              "select": "id,doi,title,publication_year,primary_location,cited_by_count,open_access,best_oa_location,abstract_inverted_index,type"}
    if since:
        params["filter"] = f"from_publication_date:{since}-01-01"
    if MAILTO:
        params["mailto"] = MAILTO
    res = _get("https://api.openalex.org/works?" + urllib.parse.urlencode(params))
    rows = []
    for w in res.get("results", []):
        src = ((w.get("primary_location") or {}).get("source") or {})
        oa = w.get("open_access") or {}
        rows.append({"doi": _norm_doi(w.get("doi")), "title": w.get("title") or "", "year": w.get("publication_year") or "",
                     "venue": src.get("display_name") or "", "cited_by": w.get("cited_by_count") or 0,
                     "oa": oa.get("oa_status") or "closed",
                     "pdf_url": ((w.get("best_oa_location") or {}).get("pdf_url")) or "",
                     "type": w.get("type") or "", "openalex": w.get("id") or "",
                     "abstract": _abstract(w.get("abstract_inverted_index"))[:2000]})
    os.makedirs(study.p("search"), exist_ok=True)
    out = study.p("search", f"{today()}_{re.sub(r'[^A-Za-z0-9]+', '_', query)[:50]}.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["doi", "title", "year", "venue", "cited_by", "oa", "pdf_url", "type",
                                          "openalex", "abstract"])
        w.writeheader()
        w.writerows(rows)
    _log_search(study, "OpenAlex", query, res.get("meta", {}).get("count", len(rows)), study.rel(out))
    return rows, out


def _abstract(inv):
    """OpenAlex stores abstracts as an inverted index {word: [positions]}."""
    if not inv:
        return ""
    pos = sorted((p, w) for w, ps in inv.items() for p in ps)
    return " ".join(w for _, w in pos)


def _log_search(study, source, query, hits, path):
    p = study.p("novelty.md")
    text = read_text(p)
    row = f"| {today()} | {source} | {query.replace('|', '/')} | {hits} | see {path} |"
    lines = text.splitlines()
    idx = max((i for i, l in enumerate(lines) if l.startswith("|")), default=None)
    if idx is None:
        lines += ["", "| date | source | query | hits | kept |", "|---|---|---|---|---|", row]
    else:
        lines.insert(idx + 1, row)
    write_text(p, "\n".join(lines) + "\n")


def read_list(study):
    p = study.p("reading_list.csv")
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_list(study, rows):
    with open(study.p("reading_list.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RL_COLS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in RL_COLS} for r in rows)


def _candidates(doi):
    """(label, url) pairs of legal open-access PDF locations for a DOI, best first."""
    out, meta = [], {}
    try:
        q = urllib.parse.quote(doi, safe="")
        w = _get(f"https://api.openalex.org/works/https://doi.org/{q}" + (f"?mailto={MAILTO}" if MAILTO else ""))
        meta = {"title": w.get("title") or "", "year": w.get("publication_year") or ""}
        locs = [w.get("best_oa_location")] + list(w.get("locations") or [])
        for loc in locs:
            if loc and loc.get("pdf_url"):
                out.append(("openalex", loc["pdf_url"]))
        ids = w.get("ids") or {}
        for v in (ids.get("arxiv") or "",):
            m = re.search(r"(\d{4}\.\d{4,5})", v)
            if m:
                out.append(("arxiv", f"https://arxiv.org/pdf/{m.group(1)}"))
    except Exception:  # noqa: BLE001
        pass
    try:
        s2 = _get(f"https://api.semanticscholar.org/graph/v1/paper/DOI:{urllib.parse.quote(doi, safe='/')}"
                  "?fields=title,year,openAccessPdf,externalIds")
        if (s2.get("openAccessPdf") or {}).get("url"):
            out.append(("semanticscholar", s2["openAccessPdf"]["url"]))
        ax = (s2.get("externalIds") or {}).get("ArXiv")
        if ax:
            out.append(("arxiv", f"https://arxiv.org/pdf/{ax}"))
        meta.setdefault("title", s2.get("title") or "")
        meta.setdefault("year", s2.get("year") or "")
    except Exception:  # noqa: BLE001
        pass
    if MAILTO:
        try:
            u = _get(f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi, safe='/')}?email={urllib.parse.quote(MAILTO)}")
            for loc in [u.get("best_oa_location")] + list(u.get("oa_locations") or []):
                if loc and loc.get("url_for_pdf"):
                    out.append(("unpaywall", loc["url_for_pdf"]))
        except Exception:  # noqa: BLE001
            pass
    seen, uniq = set(), []
    for lab, url in out:
        if url not in seen:
            seen.add(url)
            uniq.append((lab, url))
    return uniq, meta


def _download(url, dest):
    data, ctype = _get(url, accept="application/pdf,*/*;q=0.8", timeout=60, raw=True)
    if not data.startswith(b"%PDF") or len(data) < 20_000:
        return False, f"not a PDF ({ctype or 'unknown type'}, {len(data)} bytes)"
    with open(dest, "wb") as f:
        f.write(data)
    return True, ""


def fetch(study, dois=(), why="", scan=False, sleep=1.0):
    lit = study.r(study.config["lit_dir"])
    os.makedirs(lit, exist_ok=True)
    rows = read_list(study)
    by = {_norm_doi(r["doi"]): r for r in rows}
    for d in dois:
        d = _norm_doi(d)
        if d and d not in by:
            by[d] = {"doi": d, "status": "todo", "why": why}
            rows.append(by[d])
    report = []
    for r in rows:
        if r.get("status") == "skip":
            continue
        name = r.get("pdf") or ""
        if r.get("status") in ("downloaded", "manual-done", "briefed") and name and os.path.exists(os.path.join(lit, name)):
            continue
        if scan or r.get("status") == "needs-manual":
            target = r.get("pdf") or (_slug(r.get("title"), r.get("year"), r["doi"]) + ".pdf")
            p = os.path.join(lit, target)
            if os.path.exists(p):
                with open(p, "rb") as fh:
                    ok = fh.read(4) == b"%PDF"
                r.update(status="manual-done" if ok else "needs-manual", pdf=target)
                report.append((r["doi"], r["status"], "found in literature folder" if ok else "file is not a PDF"))
                continue
            if scan:
                continue
        cands, meta = _candidates(r["doi"])
        r["title"] = r.get("title") or meta.get("title", "")
        r["year"] = r.get("year") or meta.get("year", "")
        target = r.get("pdf") or (_slug(r["title"], r["year"], r["doi"]) + ".pdf")
        last = "no open-access copy found"
        tried = ""
        for lab, url in cands:
            try:
                ok, msg = _download(url, os.path.join(lit, target))
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                ok, msg = False, str(getattr(e, "code", "") or e)[:80]
            if ok:
                r.update(status="downloaded", pdf=target, source=url)
                break
            last = f"{lab}: {msg}"
            tried = tried or url
        else:
            # A copy a script could not fetch (bot check, cookie wall) often opens in a browser: offer it first.
            r.update(status="needs-manual", pdf=target, source=last, url=tried or doi_url(r["doi"]))
        report.append((r["doi"], r["status"], r.get("source", "")))
        time.sleep(sleep)
    write_list(study, rows)
    _write_todo(study, rows, lit)
    return report


def doi_url(doi):
    return f"https://doi.org/{doi}"


def link(r):
    """The URL to give the user for a paper they must download: a known open-access copy, else the DOI."""
    return r.get("url") or doi_url(r["doi"])


def _write_todo(study, rows, lit):
    need = [r for r in rows if r.get("status") == "needs-manual"]
    lines = ["# PDFs to download by hand", "",
             f"labcoat could not find a legal open-access copy of these. Download each through your library and save it "
             f"in `{study.rel(lit)}/` under the file name shown, then run `lc fetch --scan`. Where the link is not a doi.org "
             f"link, it is an open-access copy that a script could not fetch; open it in a browser first.", "",
             "| # | paper | link | DOI | save as | why it is on the list |", "|---|---|---|---|---|---|"]
    for i, r in enumerate(need, 1):
        lines.append(f"| {i} | {r.get('title', '')} ({r.get('year', '')}) | {link(r)} | {r['doi']} | "
                     f"`{r.get('pdf')}` | {r.get('why', '')} |")
    if not need:
        lines.append("| | nothing outstanding | | | | |")
    write_text(study.p("to_download.md"), "\n".join(lines) + "\n")
