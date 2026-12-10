"""C-rules: every citation resolves to a verified .bib entry, a briefer, and a PDF on disk, and every cited
sentence has a claim row in labcoat/claims.csv, checked against the PDF (quote, page, verdict). At gate 6 every
section counts, and each row also needs a blind second check (blind_verdict) with any disagreement adjudicated."""
import csv
import os
import re

from . import bib as B
from .util import (Report, read_json, sha256, text_sha, read_text, read_lines, read_csv, md_prose)

CLAIM_COLS = ["file", "line", "key", "sentence_sha", "sentence", "briefer", "quote", "page", "verdict",
              "checked_against", "blind_verdict", "blind_quote", "blind_page", "adjudication"]
BLIND_COLS = ["id", "file", "line", "key", "sentence", "pdf", "blind_verdict", "blind_quote", "blind_page"]
VERDICTS = ("supports", "partial", "contradicts", "not-found")
BUNDLE_OK = re.compile(r"(?:%|<!--)\s*bundle-ok:\s*\S")
MIN_QUOTE_WORDS = 4
TEX_CITE = re.compile(r"\\(?:[a-zA-Z]*cite[a-zA-Z]*)\*?(?:\[[^\]]*\]){0,2}\{([^}]+)\}")
MD_CITE = re.compile(r"\[(?:[^\]@]*?)(@[^\]]+)\]")
MD_KEY = re.compile(r"@([A-Za-z0-9_](?:[A-Za-z0-9_:\-.]*[A-Za-z0-9_])?)")


def _keys_in(segment, md):
    if md:
        out = []
        for m in MD_CITE.finditer(segment):
            out += MD_KEY.findall(m.group(1))
        return out
    out = []
    for m in TEX_CITE.finditer(segment):
        out += [k.strip() for k in m.group(1).split(",") if k.strip()]
    return out


TEX_HEAD = re.compile(r"^\\((?:sub)*)section\*?\{([^}]*)\}")
MD_HEAD = re.compile(r"^(#{1,6})\s+(.+)$")


def occurrences(path):
    """(line, key, sentence, section) for every citation; sentence = the sentence that carries it."""
    md = not path.endswith(".tex")
    paras, cur = [], []
    stack = []  # (level, title) of the enclosing headings
    section = prev_section = ""
    headed = False
    lines = read_lines(path)
    for i, raw in enumerate(md_prose(lines) if md else lines, 1):
        line = raw.rstrip("\n") if md else re.sub(r"(?<!\\)%.*", "", raw.rstrip("\n"))
        hm = (MD_HEAD if md else TEX_HEAD).match(line.strip())
        if hm:
            level = len(hm.group(1)) if md else len(hm.group(1)) // 3
            stack = [h for h in stack if h[0] < level] + [(level, hm.group(2).strip())]
            section = " / ".join(t for _, t in stack)
            headed = True
            if cur:  # a heading ends the paragraph before it and is not part of any sentence
                paras.append((prev_section, cur))
            cur = []
            prev_section = section
            continue
        if line.strip() == "":
            if cur:
                paras.append((section, cur))
            cur = []
        else:
            cur.append((i, line))
    if cur:
        paras.append((section, cur))
    if not headed:  # no headings at all: every citation counts
        paras = [(None, p) for _, p in paras]
    out = []
    for sec, para in paras:
        text = " ".join(l for _, l in para)
        starts = []
        pos = 0
        for i, l in para:
            starts.append((pos, i))
            pos += len(l) + 1
        for sent_m in re.finditer(r".+?(?:[.!?](?=\s+[A-Z\\(\[])|$)", text):
            s = sent_m.group(0).strip()
            keys = _keys_in(s, md)
            if not keys:
                continue
            line = max(ln for p, ln in starts if p <= sent_m.start())
            for k in keys:
                out.append((line, k, s, sec))
    return out


def needs_claim(study, section, all_sections=False):
    """Claim rows are required in every section, unless config claim_sections names some (gate 6: always all)."""
    want = [w.lower() for w in study.config.get("claim_sections", [])]
    return all_sections or section is None or not want or any(w in section.lower() for w in want)


def row_id(r):
    return f"{r['file']}|{r['key']}|{r['sentence_sha']}"


def _bundles(rep, study, f, occ):
    """C8: a sentence carrying several citation keys usually hides which claim each key supports."""
    most = int(study.config.get("bundle_max", 2))
    raw = read_lines(f)
    seen = {}
    for line, key, sent, _sec in occ:
        seen.setdefault((line, sent), [])
        if key not in seen[(line, sent)]:
            seen[(line, sent)].append(key)
    for (line, sent), keys in seen.items():
        if len(keys) <= most:
            continue
        para = []  # the marker may sit on any line of the sentence's paragraph
        for l in raw[line - 1:]:
            if not l.strip():
                break
            para.append(l)
        if any(BUNDLE_OK.search(l) for l in para):
            continue
        rep.warn("C8", f"{study.rel(f)}:{line} {len(keys)} keys behind one sentence ({', '.join(keys)}); split it so "
                       f"each clause carries the keys that support it, or mark the paragraph % bundle-ok: <reason>")


def _bib_titles(path):
    if not os.path.exists(path):
        return {}
    return {m.group(1): re.sub(r"[{}]", "", m.group(2)) for m in re.finditer(
        r"@\w+\s*\{\s*([^,\s]+)\s*,.*?\btitle\s*=\s*\{((?:[^{}]|\{[^{}]*\})*)\}", read_text(path), re.S)}


def _resolve(bidx, bkeys, btitles, key):
    """Briefer for a cite key: same key, then same DOI, then a near-identical title."""
    if key in bidx:
        return bidx[key]
    if bkeys.get(key) and "doi:" + bkeys[key] in bidx:
        return bidx["doi:" + bkeys[key]]
    t = btitles.get(key)
    if t:
        best = max(((B.overlap(t, h["title"] or "") + B.overlap(h["title"] or "x", t)) / 2, p, h)
                   for k2, (p, h) in bidx.items() if k2.startswith("path:")) if bidx else None
        if best and best[0] >= 0.8:
            return best[1], best[2]
    return None


def _bib_entries(path):
    """{key: doi or ''} from a .bib file."""
    if not os.path.exists(path):
        return {}
    out = {}
    for m in re.finditer(r"@\w+\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n@|\Z)", read_text(path), re.S):
        d = re.search(r"\bdoi\s*=\s*[{\"]\s*(?:https?://(?:dx\.)?doi\.org/)?([^}\"\s]+)", m.group(2), re.I)
        out[m.group(1)] = d.group(1).lower() if d else ""
    return out


def _briefer_index(study):
    lit = study.r(study.config["lit_dir"])
    idx = {}
    for p in B.briefers(lit):
        h = B.header(p)
        if h["key"]:
            idx[h["key"]] = (p, h)
        if h["doi"]:
            idx["doi:" + h["doi"].lower()] = (p, h)
        idx["path:" + p] = (p, h)  # every briefer is reachable by title
    return idx


def read_claims(study):
    p = study.p("claims.csv")
    if not os.path.exists(p):
        return []
    return read_csv(p)


def check(study, files=None, level=None, claims=True, fast=False, all_sections=False, blind=False):
    rep = Report(level or study.level)
    files = files or [study.r(f) for f in study.config.get("manuscript", [])]
    files = [f for f in files if os.path.exists(f)]
    bkeys = _bib_entries(study.r(study.config["bib"]))
    btitles = _bib_titles(study.r(study.config["bib"]))
    exempt = study.config.get("cite_exempt", {})  # {key: reason}: datasets, software, standards; never papers
    blog = {v.get("key"): v for v in (read_json(study.p("bib.json"), {}) or {}).values() if v.get("key")}
    status = {k: v.get("status") for k, v in blog.items()}
    bidx = _briefer_index(study)
    rows = read_claims(study) if claims else []
    by_occ = {(r["file"], r["key"], r["sentence_sha"]): r for r in rows}
    by_fk = {}
    for r in rows:
        by_fk.setdefault((r["file"], r["key"]), []).append(r)
    lit = study.r(study.config["lit_dir"])
    checked_keys = set()
    for f in files:
        name = study.rel(f)
        occ = occurrences(f)
        if claims:
            _bundles(rep, study, f, occ)
        for line, key, sent, sec in occ:
            where = f"{name}:{line}"
            if key in exempt:
                if key not in checked_keys:
                    checked_keys.add(key)
                    if not str(exempt[key]).strip():
                        rep.err("C3", f"{where} {key}: cite_exempt needs a reason (dataset, software, ...)")
                continue
            if key not in checked_keys:
                checked_keys.add(key)
                if key not in bkeys:
                    rep.err("C1", f"{where} cite key {key} is not in {study.config['bib']}")
                elif status.get(key) == "pdf-verified":
                    rep.disclose("C2", f"{key}: no online record; verified against its PDF only "
                                       f"({blog[key].get('checked')}, {blog[key].get('decision')})")
                elif status.get(key) not in ("verified", None):
                    rep.err("C2", f"{where} {key}: bibliography entry is {status.get(key)}, not verified (see labcoat/bib.json)")
                elif status.get(key) is None:
                    rep.warn("C2", f"{where} {key}: manual .bib entry, never verified against Crossref")
                hit = _resolve(bidx, bkeys, btitles, key)
                if hit is None:
                    rep.err("C3", f"{where} {key} has no briefer in {study.config['lit_dir']}; brief the PDF before citing it")
                else:
                    bp, h = hit
                    if h["stub"]:
                        rep.err("C5", f"{where} {key}: briefer {os.path.basename(bp)} is a stub (PDF not read)")
                    if not h["pdf"]:
                        rep.warn("C4", f"{where} {key}: briefer {os.path.basename(bp)} names no **PDF:**")
                    else:
                        pdf = h["pdf"] if os.path.isabs(h["pdf"]) else os.path.join(lit, h["pdf"])
                        if not os.path.exists(pdf):
                            rep.err("C4", f"{where} {key}: PDF {h['pdf']} not found")
                        elif h["pdf_sha"] and not fast and not sha256(pdf).startswith(h["pdf_sha"]):
                            rep.err("C4", f"{where} {key}: PDF {h['pdf']} differs from the one briefed (sha)")
            if not claims or not needs_claim(study, sec, all_sections):
                continue
            ss = text_sha(sent)
            r = by_occ.get((name, key, ss))
            if r is None:
                if by_fk.get((name, key)):
                    rep.warn("C7", f"{where} {key}: the cited sentence changed since its claim was checked; re-check (lc claims)")
                else:
                    rep.warn("C6", f"{where} {key}: no claim row; run lc claims and check it against the PDF")
                continue
            v = (r.get("verdict") or "").strip()
            if v in ("contradicts", "not-found"):
                rep.err("C6", f"{where} {key}: claim check says {v}: {r.get('quote', '')[:80]}")
            elif v not in ("supports", "partial"):
                rep.warn("C6", f"{where} {key}: claim row verdict is {v or 'empty'}")
            else:
                q = (r.get("quote") or "").strip().strip("\"“”")
                if len(q.split()) < MIN_QUOTE_WORDS or not (r.get("page") or "").strip():
                    rep.err("C6", f"{where} {key}: verdict {v} needs a verbatim quote of {MIN_QUOTE_WORDS}+ words "
                                  f"from the PDF and its page")
                src = (r.get("checked_against") or "").strip().lower()
                if src != "pdf":
                    rep.warn("C6", f"{where} {key}: verdict {v} was checked against {src or 'an unrecorded source'}, "
                                   f"not the PDF; read the PDF page, then set checked_against to pdf")
            if blind and v != "todo":
                bv = (r.get("blind_verdict") or "").strip()
                if not bv:
                    rep.warn("C9", f"{where} {key}: no blind second check (lc claims --blind-sheet)")
                elif bv != v and not (r.get("adjudication") or "").strip():
                    rep.err("C9", f"{where} {key}: first check says {v}, blind check says {bv}; re-read the PDF, "
                                  f"set the final verdict and write the reason in adjudication")
    return rep


def _briefer_name(bidx, bkeys, btitles, key):
    hit = _resolve(bidx, bkeys, btitles, key)
    return os.path.basename(hit[0]) if hit else ""


def sync_claims(study, all_sections=None):
    """Add rows (verdict todo) for cite occurrences without one. Keep checked rows, drop rows for vanished text.
    From stage 6 every section gets rows, as gate 6 checks them all."""
    if all_sections is None:
        all_sections = study.state.get("stage", 1) >= 6
    files = [study.r(f) for f in study.config.get("manuscript", []) if os.path.exists(study.r(f))]
    old = {(r["file"], r["key"], r["sentence_sha"]): r for r in read_claims(study)}
    bidx = _briefer_index(study)
    bkeys = _bib_entries(study.r(study.config["bib"]))
    btitles = _bib_titles(study.r(study.config["bib"]))
    new, added = [], 0
    for f in files:
        name = study.rel(f)
        for line, key, sent, sec in occurrences(f):
            if not needs_claim(study, sec, all_sections):
                continue
            k = (name, key, text_sha(sent))
            if k in old:
                r = dict(old[k])
                r["line"] = line
            else:
                r = {"file": name, "line": line, "key": key, "sentence_sha": k[2], "sentence": " ".join(sent.split()),
                     "briefer": _briefer_name(bidx, bkeys, btitles, key), "quote": "", "page": "",
                     "verdict": "todo", "checked_against": "", "blind_verdict": "", "blind_quote": "",
                     "blind_page": "", "adjudication": ""}
                added += 1
            new.append(r)
    write_claims(study, new)
    return added, len(new)


def write_claims(study, rows):
    with open(study.p("claims.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CLAIM_COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows([{c: r.get(c, "") or "" for c in CLAIM_COLS} for r in rows])


def blind_sheet(study):
    """Write labcoat/claims_blind.csv for a second, blind checker: each checked row's sentence, key and PDF, with
    no verdict, quote, page or briefer. Returns the number of rows."""
    lit = study.r(study.config["lit_dir"])
    briefers = {os.path.basename(p): p for p in B.briefers(lit)}
    out = []
    for r in read_claims(study):
        if (r.get("verdict") or "todo") == "todo" or (r.get("blind_verdict") or "").strip():
            continue
        pdf = ""
        bp = briefers.get(os.path.basename(r.get("briefer") or ""))
        if bp:
            h = B.header(bp)
            if h["pdf"]:
                pdf = study.rel(h["pdf"] if os.path.isabs(h["pdf"]) else os.path.join(lit, h["pdf"]))
        out.append({"id": row_id(r), "file": r["file"], "line": r["line"], "key": r["key"], "sentence": r["sentence"],
                    "pdf": pdf, "blind_verdict": "", "blind_quote": "", "blind_page": ""})
    with open(study.p("claims_blind.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=BLIND_COLS)
        w.writeheader()
        w.writerows(out)
    return len(out)


def merge_blind(study):
    """Copy the blind verdicts from labcoat/claims_blind.csv into claims.csv. Returns (merged, disagreements)."""
    p = study.p("claims_blind.csv")
    if not os.path.exists(p):
        raise SystemExit("no labcoat/claims_blind.csv; run lc claims --blind-sheet first")
    sheet = {r["id"]: r for r in read_csv(p) if (r.get("blind_verdict") or "").strip()}
    bad = [i for i, r in sheet.items() if r["blind_verdict"].strip() not in VERDICTS]
    if bad:
        raise SystemExit(f"blind_verdict must be one of {', '.join(VERDICTS)}: {', '.join(bad[:5])}")
    rows, merged, disagree = read_claims(study), 0, []
    for r in rows:
        b = sheet.get(row_id(r))
        if not b:
            continue
        for c in ("blind_verdict", "blind_quote", "blind_page"):
            r[c] = b[c].strip()
        merged += 1
        if r["blind_verdict"] != (r.get("verdict") or "").strip():
            disagree.append(r)
    write_claims(study, rows)
    return merged, disagree
