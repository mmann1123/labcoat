"""N-rules: every figure, table and number in the manuscript traces to a locked source through a script."""
import os
import re
import sys

from . import numbers
from .util import (Report, read_json, sha256, today, write_json, read_text, read_lines, md_prose)

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor"))
import prov  # noqa: E402


def lock(study):
    src = read_json(study.p("sources.json"), {})
    missing = [k for k, v in src.items() if not os.path.exists(study.r(v["path"]))]
    if missing:
        raise SystemExit(f"cannot lock, missing sources: {missing}")
    old = (read_json(study.p("sources.lock"), {}) or {}).get("sources", {})
    new = {k: sha256(study.r(v["path"])) for k, v in src.items()}
    write_json(study.p("sources.lock"), {"written": today(), "sources": new})
    return {k: (old.get(k, "")[:12] or "new", h[:12]) for k, h in new.items() if old.get(k) != h}


def _strip_comment(line):
    return re.sub(r"(?<!\\)%.*", "", line)


def manuscript_files(study, only=None):
    files = [study.r(p) for p in study.config.get("manuscript", [])]
    if only:
        only = {os.path.abspath(f) for f in only}
        files = [f for f in files if os.path.abspath(f) in only]
    return [f for f in files if os.path.exists(f)]


def check(study, files=None, level=None, fast=False):
    rep = Report(level or study.level)
    cfg = study.config
    src = read_json(study.p("sources.json"), {})
    lockd = (read_json(study.p("sources.lock"), {}) or {}).get("sources", {})
    man = (read_json(study.p("manifest.json"), {}) or {}).get("outputs", {})
    nums = read_json(study.p("numbers.json"), {}) or {}
    texs = manuscript_files(study, files)

    # N3 lock matches disk (computed once; used by N2 and N6)
    cur = {}
    for k, v in src.items():
        p = study.r(v["path"])
        if not os.path.exists(p):
            rep.err("N3", f"allowlisted source {k} missing: {v['path']}")
            continue
        cur[k] = sha256(p)
        if not fast:
            if k not in lockd:
                rep.err("N3", f"source {k} is not in sources.lock; review it, then lc lock")
            elif lockd[k] != cur[k]:
                rep.err("N3", f"{v['path']} changed since sources.lock; review the change, then lc lock")

    figdir = study.r(cfg.get("figures_dir", "paper/figures"))
    by_base = {os.path.basename(k): k for k in man}
    defined = _defined_macros(study)
    every = numbers.items(study)  # numbers.json, else the numbers file
    by_val = numbers.by_value(every)
    pre = cfg.get("numbers_prefix", "n")
    lit = re.compile(cfg["literal_regex"])
    wl = [re.compile(w) for w in cfg.get("literal_whitelist", [])]
    blocks = [(re.compile(p), why) for p, why in cfg.get("block", [])]

    for t in texs:
        name = study.rel(t)
        in_tab = 0
        md = not t.endswith(".tex")
        lines = read_lines(t)
        for i, (raw, orig) in enumerate(zip(md_prose(lines) if md else lines, lines), 1):
            line = raw if md else _strip_comment(raw)
            # N8 blocklisted sources (code chunks included)
            for pat, why in blocks:
                if pat.search(orig):
                    rep.err("N8", f"{name}:{i} references a blocklisted source ({pat.pattern}): {why}")
            # N1 figures and tables in the manifest with matching hash
            for m in re.finditer(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}|!\[[^\]]*\]\(([^)\s]+)", line):
                ref = m.group(1) or m.group(2)
                cand = [ref, os.path.join(os.path.dirname(study.rel(t)), ref),
                        os.path.join(study.rel(figdir), os.path.basename(ref))]
                hit = None
                for c in cand:
                    for ext in ("", ".pdf", ".png", ".jpg", ".svg"):
                        c2 = os.path.normpath(c + ext) if not os.path.splitext(c)[1] else os.path.normpath(c)
                        if c2 in man:
                            hit = c2
                            break
                    if hit:
                        break
                hit = hit or by_base.get(os.path.basename(ref)) or by_base.get(os.path.basename(ref) + ".pdf")
                if not hit:
                    rep.err("N1", f"{name}:{i} figure {ref} is not in labcoat/manifest.json (write it with prov.record_output)")
                elif os.path.exists(study.r(hit)) and sha256(study.r(hit)) != man[hit]["sha256"]:
                    rep.err("N1", f"{name}:{i} {hit} differs from its manifest hash; regenerate it with {man[hit].get('script')}")
            for m in re.finditer(r"\\input\{([^}]+)\}", line):
                ref = m.group(1) if m.group(1).endswith(".tex") else m.group(1) + ".tex"
                rel = os.path.normpath(os.path.join(os.path.dirname(study.rel(t)), ref))
                if os.path.normpath(study.rel(study.r(cfg.get("numbers_file", "")))) in (rel, os.path.normpath(ref)):
                    continue
                if rel not in man and os.path.normpath(ref) not in man:
                    if os.path.basename(os.path.dirname(rel)) == os.path.basename(cfg.get("tables_dir", "tables")):
                        rep.err("N1", f"{name}:{i} table {ref} is not in labcoat/manifest.json")
            # N5 macros defined
            for m in re.finditer(r"\\(" + re.escape(pre) + r"[A-Z][A-Za-z]*)\b", line):
                if m.group(1) not in defined:
                    rep.err("N5", f"{name}:{i} macro \\{m.group(1)} is not defined in {cfg.get('numbers_file')}")
            for m in re.finditer(r"\{\{([A-Za-z]+)\}\}", line):
                if m.group(1) not in nums:
                    rep.err("N5", f"{name}:{i} placeholder {{{{{m.group(1)}}}}} not in labcoat/numbers.json")
            # N4 literals in prose (tables and lit-ok lines exempt)
            if "lit-ok" in orig:  # the marker is a comment, which md_prose blanks: read the original line
                if not re.search(r"lit-ok:\s*\S", orig):
                    rep.warn("N4", f"{name}:{i} lit-ok needs a reason (% lit-ok: <why this number is not a result>)")
                continue
            if re.search(r"\\begin\{(tabular|longtable|tabularx)\}", line):
                in_tab += 1
            if in_tab:
                if re.search(r"\\end\{(tabular|longtable|tabularx)\}", line):
                    in_tab -= 1
                continue
            # layout commands carry numbers that are settings, not results
            s = re.sub(r"\\(includegraphics|vspace|hspace|setlength|addtolength|begin|resizebox|scalebox|renewcommand|"
                       r"newcommand|providecommand|rule|parbox|minipage|linewidth|textwidth|columnwidth)\*?"
                       r"(\[[^\]]*\]|\{(?:[^{}]|\{[^{}]*\})*\})+", "", line)
            s = re.sub(r"\bp\{[^}]*\}|[\d.]+\\(linewidth|textwidth|columnwidth|hsize)", "", s)
            s = re.sub(r"\\" + re.escape(pre) + r"[A-Za-z]+", "", s)
            s = re.sub(r"\]\([^)]*\)", "]", s)  # markdown link targets
            if md:
                # inline R or Python (`r x`, `{r} x`) computes a number outside labcoat's trace
                for m in re.finditer(r"`(?:r|\{r\}|\{python\})\s+([^`]+)`", s):
                    rep.warn("N4", f"{name}:{i} inline code `{m.group(1).strip()[:40]}` puts an untraced number in prose; "
                                   "emit it with prov and write {{Key}}")
                s = re.sub(r"`[^`]*`", "", s)  # inline code spans are not prose
            for w in wl:
                s = w.sub("", s)
            hits = [h for h in lit.findall(s) if h.strip()]
            if hits:
                known = [f"{h.strip()} is {numbers.token(study, ks[0], md)}{numbers.gloss(every[ks[0]])}"
                         for h in hits for ks in [numbers.matches(every, h, by_val)] if len(ks) == 1]
                tip = f"; {'; '.join(known)}: lc numbers --replace puts it in" if known else ""
                rep.warn("N4", f"{name}:{i} result-looking literal(s) {hits} in prose; use a macro, or % lit-ok: <reason>"
                               f"{tip}")

    if fast:
        return rep
    # N2 stale outputs
    for out, rec in man.items():
        for n, h in (rec.get("inputs") or {}).items():
            if n in cur and cur[n][:12] != h:
                rep.err("N2", f"{out} was generated from an older {n} ({h} -> {cur[n][:12]}); re-run {rec.get('script')}")
            if n not in src:
                rep.err("N2", f"{out} input {n} is not an allowlisted source")
        if not os.path.exists(study.r(out)):
            rep.err("N2", f"{out} is in the manifest but missing on disk")
    # N6 recompute every number
    nf = study.r(cfg.get("numbers_file", "paper/numbers.tex"))
    file_vals = _macro_values(nf, pre) if nf.endswith(".tex") else (read_json(nf, {}) or {})
    for k, it in nums.items():
        fv = file_vals.get(k)
        if fv is not None and fv.replace(r"\%", "%") != it["value"]:
            rep.err("N6", f"{k}: numbers file says {fv} but labcoat/numbers.json says {it['value']}; regenerate")
        if it.get("kind") == "cell":
            s = it.get("source")
            if s not in src or s not in cur:
                rep.err("N6", f"{k}: source {s} is not an allowlisted, present file")
                continue
            if cur[s][:12] != it.get("sha"):
                rep.err("N6", f"{k} was computed from an older {s} ({it.get('sha')} -> {cur[s][:12]}); re-run {it.get('script')}")
            try:
                import csv
                with open(study.r(src[s]["path"]), newline="", encoding="utf-8") as f:
                    v = prov.select(list(csv.DictReader(f)), it["selector"])
                again = prov.fmt_value(v, it.get("fmt", "{:.3f}"), it.get("scale", 1))
            except Exception as e:  # noqa: BLE001
                rep.err("N6", f"{k}: selector {it.get('selector')!r} fails on {s}: {e}")
                continue
            if again != it["value"]:
                rep.err("N6", f"{k}: recomputed {again} from {s} but the paper uses {it['value']}")
        else:
            for s, h in (it.get("shas") or {}).items():
                if s in cur and cur[s][:12] != h:
                    rep.err("N6", f"{k} (derived: {it.get('how')}) used an older {s}; re-run {it.get('script')}")
    if os.path.exists(nf) and not nums:
        rep.warn("N6", f"{cfg.get('numbers_file')} exists but labcoat/numbers.json is empty; "
                       "write numbers through prov.Numbers so they can be recomputed")
    return rep


def _defined_macros(study):
    nf = study.r(study.config.get("numbers_file", "paper/numbers.tex"))
    if not os.path.exists(nf) or not nf.endswith(".tex"):
        return set()
    return set(re.findall(r"\\(?:newcommand|renewcommand|providecommand|def)\{?\\([A-Za-z]+)", read_text(nf)))


def _macro_values(nf, pre):
    if not os.path.exists(nf):
        return {}
    out = {}
    for m in re.finditer(r"\\newcommand\{\\" + re.escape(pre) + r"([A-Za-z]+)\}\{(.*?)(?:\\xspace)?\}", read_text(nf)):
        out[m.group(1)] = m.group(2)
    return out
