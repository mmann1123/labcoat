"""V-rules: the manuscript meets its journal's rules, as recorded in labcoat/venue.json. W-rules: the skeleton that
/labcoat-draft writes is finished and readable.

venue.json holds the journal, the author-guidelines URL and the date it was read, and one entry per rule:
  {"journal": "...", "url": "...", "fetched": "YYYY-MM-DD",
   "rules": {"main_words": {"value": 8000, "quote": "<verbatim from the guidelines>"}, ...}}
A rule the guidelines do not state is null (or left out), never guessed. Rules read here:
  main_words, abstract_words, title_chars, title_words, display_items (figures + tables), references, keywords,
  sections (in order), statements, supplement (true/false), supplement_display_items, reference_style, extras.

  V0  WARNING  venue.json missing, or a rule has no verbatim quote
  V1  WARNING  a length or count is over its limit
  V2  WARNING  a required section is missing or out of order; a required statement is missing or still a skeleton box
  V3  WARNING  a supplement the journal does not allow, over its limit, or a reference to a label that is not defined
  V4  WARNING  a required extra (highlights, significance statement, graphical abstract, ...) or the reference style
  W1  WARNING  skeleton markers left (\\lcskel, [..]{.lcskel}, lc: comments other than lc:values)
  W2  WARNING  a study id in the guidance with no plain-English meaning beside it (write "F-003 (finding: ...)")
  W3  WARNING  an lc:values comment that is stale (lc numbers --annotate rewrites them)
Every one is a warning while drafting, so section-by-section work is not blocked; gate 6 runs at strict."""
import os
import re

from . import numbers
from .util import Report, md_prose, read_json, read_lines

SKEL_TEX = re.compile(r"\\lcskel\b")
SKEL_MD = re.compile(r"\{\.lcskel\}")
LC_LINE = re.compile(r"^\s*(?:%\s*lc:(\w+)|<!--\s*lc:(\w+))")
BARE_ID = re.compile(r"\b(?:[FGEDRO]-\d+|SQ\d+|H\d+)\b(?!\s*\()")
TEX_SEC = re.compile(r"\\section\*?\{([^}]*)\}")
TEX_ANY_HEAD = re.compile(r"\\(?:sub)*section\*?\{([^}]*)\}|\\paragraph\*?\{([^}]*)\}")
MD_HEAD = re.compile(r"^(#{1,6})\s+(.+?)\s*(?:\{[^}]*\})?\s*$")
DROP_ENVS = ("figure", "figure*", "table", "table*", "equation", "equation*", "align", "align*", "abstract",
             "thebibliography", "keyword", "highlights", "tabular")


def load(study):
    return read_json(study.p("venue.json"))


def _rules(v):
    return {k: r for k, r in (v.get("rules") or {}).items() if isinstance(r, dict) and r.get("value") not in (None, "")}


def files(study):
    """(main, supplement or None) from the manuscript list: the supplement is the file whose name has 'supp'."""
    fs = [study.r(p) for p in study.config.get("manuscript", [])]
    fs = [f for f in fs if os.path.exists(f)]
    supp = next((f for f in fs if "supp" in os.path.basename(f).lower()), None)
    main = next((f for f in fs if f != supp), None)
    return main, supp


def _text(path):
    """The file's prose and markup with comments (and, for Markdown, code and YAML) blanked."""
    lines = read_lines(path)
    if path.endswith(".tex"):
        return "".join(re.sub(r"(?<!\\)%.*", "", l) for l in lines)
    return "".join(md_prose(lines))


def _inputs(path, t, seen=None, base=None):
    """Text of the files a LaTeX file pulls in with \\input or \\include (generated tables, chapters), recursively,
    so their floats, labels and citations count. Paths resolve from the main file's folder, as LaTeX does."""
    seen = seen if seen is not None else {os.path.abspath(path)}
    out = []
    for name in re.findall(r"\\(?:input|include)\{([^}]*)\}", t):
        base = base or os.path.dirname(path)
        f = os.path.join(base, name.strip())
        f = f if os.path.exists(f) else f + ".tex"
        if not os.path.isfile(f) or os.path.abspath(f) in seen:
            continue
        seen.add(os.path.abspath(f))
        sub = _text(f)
        out += [sub, _inputs(f, sub, seen, base)]
    return "".join(out)


def _yaml(path):
    """Front matter of a Markdown file as {key: raw value text} (lists joined), or {}."""
    lines = read_lines(path)
    if not lines or lines[0].strip() != "---":
        return {}
    out, key = {}, None
    for l in lines[1:]:
        if l.strip() in ("---", "..."):
            break
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", l)
        if m:
            key = m.group(1).lower()
            out[key] = m.group(2).strip()
        elif key and l.strip():
            out[key] = (out[key] + "\n" + l.strip()).strip()
    return out


def _words(s):
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", s))


def _tex_prose(t):
    for env in DROP_ENVS:
        e = re.escape(env)
        t = re.sub(r"\\begin\{" + e + r"\}.*?\\end\{" + e + r"\}", " ", t, flags=re.S)
    t = re.sub(r"\$\$.*?\$\$|\$[^$]*\$|\\\[.*?\\\]", " ", t, flags=re.S)
    t = re.sub(r"\\(?:cite\w*|ref|autoref|cref|Cref|eqref|label|input|include|includegraphics|bibliography\w*|"
               r"usepackage|documentclass|newcommand|renewcommand|lcskel)\*?(\[[^\]]*\])*\{[^}]*\}", " ", t)
    t = re.sub(r"\\[A-Za-z]+\*?", " ", t)  # remaining command names; their {text} is kept and counted
    return re.sub(r"[{}\[\]]", " ", t)


def _tex_body(t):
    m = re.search(r"\\begin\{document\}(.*?)(\\end\{document\}|$)", t, re.S)
    body = m.group(1) if m else t
    return re.split(r"\\bibliography\{|\\begin\{thebibliography\}|\\printbibliography", body)[0]


def _sections_tex(t):
    """[(title, text)] for each \\section, the text running to the next one."""
    parts = TEX_SEC.split(t)
    return [(parts[i].strip(), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def _sections_md(path):
    lines = md_prose(read_lines(path))
    heads = [(i, len(m.group(1)), m.group(2).strip()) for i, l in enumerate(lines) for m in [MD_HEAD.match(l)] if m]
    if not heads:
        return []
    top = min(h[1] for h in heads)
    tops = [h for h in heads if h[1] == top]
    out = []
    for j, (i, _lv, title) in enumerate(tops):
        end = tops[j + 1][0] if j + 1 < len(tops) else len(lines)
        out.append((title, "".join(lines[i + 1:end])))
    return out


def _heads(path):
    """Every heading title at any level (and LaTeX \\paragraph titles), lower case."""
    t = _text(path)
    if path.endswith(".tex"):
        return [(a or b).strip().lower() for a, b in TEX_ANY_HEAD.findall(t)]
    return [m.group(2).strip().lower() for l in t.splitlines() for m in [MD_HEAD.match(l)] if m] + \
           [m.group(1).strip().lower() for m in re.finditer(r"^\*\*([^*]+?)\.?\*\*", t, re.M)]


def _norm_title(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def _has(names, want):
    w = _norm_title(want)
    return any(w and (w == _norm_title(n) or w in _norm_title(n)) for n in names)


def _measure(study, path):
    """Title, abstract, keywords, sections, main-text words, figures, tables, cite keys, labels, refs."""
    md = not path.endswith(".tex")
    t = _text(path)
    m = {"title": "", "abstract": "", "keywords": [], "sections": [], "words": 0, "figures": 0, "tables": 0,
         "cites": set(), "labels": set(), "refs": set(), "bibstyle": None, "csl": None, "envs": set()}
    if md:
        y = _yaml(path)
        m["title"] = y.get("title", "").strip("'\"")
        m["abstract"] = y.get("abstract", "").lstrip("|>").strip()
        kw = y.get("keywords", "")
        m["keywords"] = [k.strip(" -[]'\"") for k in re.split(r"[,\n]", kw) if k.strip(" -[]'\"")]
        m["csl"] = y.get("csl")
        m["yaml"] = set(y)
        secs = _sections_md(path)
        if not m["abstract"]:
            m["abstract"] = next((s for n, s in secs if _norm_title(n) == "abstract"), "")
        m["sections"] = [n for n, _ in secs]
        m["figures"] = len(re.findall(r"!\[[^\]]*\]\(", t)) + len(re.findall(r"#\|\s*label:\s*fig-", "".join(read_lines(path))))
        m["tables"] = len(set(re.findall(r"\{#(tbl-[\w-]+)", t)) | set(re.findall(r"#\|\s*label:\s*(tbl-[\w-]+)", "".join(read_lines(path)))))
        m["cites"] = set(re.findall(r"@([\w:-]+)", re.sub(r"\{#[^}]*\}", "", t))) - {"fig", "tbl", "sec", "eq"}
        m["cites"] = {c for c in m["cites"] if not re.match(r"(fig|tbl|sec|eq)-", c)}
        m["labels"] = set(re.findall(r"\{#([\w:-]+)", t)) | set(re.findall(r"#\|\s*label:\s*([\w:-]+)", "".join(read_lines(path))))
        m["refs"] = set(re.findall(r"@((?:fig|tbl|sec|eq)-[\w-]+)", t))
    else:
        tm = re.search(r"\\title(?:\[[^\]]*\])?\{((?:[^{}]|\{[^{}]*\})*)\}", t)
        m["title"] = re.sub(r"\\[A-Za-z]+|[{}]", "", tm.group(1)).strip() if tm else ""
        am = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, re.S)
        m["abstract"] = _tex_prose(am.group(1)) if am else ""
        km = re.search(r"\\keywords\{([^}]*)\}|\\begin\{keyword\}(.*?)\\end\{keyword\}", t, re.S)
        if km:
            m["keywords"] = [k.strip() for k in re.split(r",|;|\\sep", km.group(1) or km.group(2)) if k.strip()]
        body = _tex_body(t)
        secs = _sections_tex(body)
        m["sections"] = [n for n, _ in secs]
        t = t + _inputs(path, t)
        m["figures"] = len(re.findall(r"\\begin\{figure\*?\}", t))
        m["tables"] = len(re.findall(r"\\begin\{table\*?\}", t))
        m["cites"] = {k.strip() for g in re.findall(r"\\\w*cite\w*\*?(?:\[[^\]]*\])*\{([^}]*)\}", t) for k in g.split(",")}
        m["labels"] = set(re.findall(r"\\label\{([^}]*)\}", t))
        m["refs"] = set(re.findall(r"\\(?:ref|autoref|cref|Cref|eqref)\{([^}]*)\}", t))
        bs = re.search(r"\\bibliographystyle\{([^}]*)\}", t)
        m["bibstyle"] = bs.group(1) if bs else None
        m["envs"] = set(re.findall(r"\\begin\{([^}]*)\}", t))
    m["secs"] = secs
    return m


def _excluded(title, rules):
    """Sections that do not count toward the main-text words: statements, references, acknowledgements."""
    names = list((rules.get("statements") or {}).get("value") or []) + ["references", "bibliography",
                                                                          "acknowledgements", "acknowledgments"]
    return any(_norm_title(n) and _norm_title(n) in _norm_title(title) for n in names)


def _md_clean(text):
    """Markdown body text with figures, pipe tables, fenced-div lines, attributes and citations removed."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?", " ", text)
    text = re.sub(r"^\|.*\|\s*$", " ", text, flags=re.M)
    return re.sub(r"^:::.*$|\{[#.][^}]*\}|\[@[^\]]*\]|@[\w:-]+", " ", text, flags=re.M)


def main_words(path, rules):
    """Words in the main text: every top-level section except the abstract, statements and references, without
    floats, math, comments, code and citations."""
    if path.endswith(".tex"):
        secs = _sections_tex(_tex_body(_text(path)))
        return _words(_tex_prose("".join(t for n, t in secs if not _excluded(n, rules))))
    secs = _sections_md(path)
    return _words(_md_clean("".join(t for n, t in secs if not _excluded(n, rules) and _norm_title(n) != "abstract")))


def check(study, level=None):
    rep = Report(level or study.level)
    main, supp = files(study)
    if main is None:
        return rep
    v = load(study)
    if not v:
        rep.warn("V0", "labcoat/venue.json is missing: /labcoat-draft records the target journal's rules there, each "
                       "with a verbatim quote from its author guidelines")
    else:
        _venue(study, rep, v, main, supp)
    for f in [main] + ([supp] if supp else []):
        _skeleton(study, rep, f)
    return rep


def _venue(study, rep, v, main, supp):
    rules = _rules(v)
    name = v.get("journal") or "the journal"
    for k, r in rules.items():
        if not str(r.get("quote") or "").strip():
            rep.warn("V0", f"venue.json rule {k} has no verbatim quote from {name}'s guidelines ({v.get('url') or 'no url'})")
    m = _measure(study, main)
    rel = study.rel(main)
    val = lambda k: rules[k]["value"] if k in rules else None  # noqa: E731

    def over(k, n, what):
        lim = val(k)
        if lim is not None and n > int(lim):
            rep.warn("V1", f"{rel}: {what} is {n}, over {name}'s limit of {lim}")

    over("main_words", main_words(main, rules), "the main text's word count")
    over("abstract_words", _words(m["abstract"]), "the abstract's word count")
    over("title_chars", len(m["title"]), "the title's length in characters")
    over("title_words", _words(m["title"]), "the title's word count")
    over("display_items", m["figures"] + m["tables"], f"figures + tables ({m['figures']} + {m['tables']})")
    over("references", len(m["cites"]), "the number of works cited")
    over("keywords", len(m["keywords"]), "the number of keywords")

    # V2 sections in order, statements present and written
    want = [s for s in (val("sections") or [])]
    have = m["sections"]
    pos = []
    for s in want:
        hit = next((i for i, h in enumerate(have) if _has([h], s)), None)
        if hit is None:
            rep.warn("V2", f"{rel}: required section {s!r} is missing")
        else:
            pos.append((hit, s))
    if [s for _i, s in sorted(pos)] != [s for _i, s in pos]:
        rep.warn("V2", f"{rel}: sections are out of {name}'s order ({', '.join(want)})")
    heads = _heads(main)
    for s in (val("statements") or []):
        if not _has(heads, s):
            rep.warn("V2", f"{rel}: required statement {s!r} is missing (a heading or paragraph titled {s!r})")
        else:
            sec = next((t for n, t in m["secs"] if _has([n], s)), None)
            if sec is not None and (SKEL_TEX.search(sec) or SKEL_MD.search(sec)):
                rep.warn("V2", f"{rel}: required statement {s!r} is still a skeleton box")

    # V3 supplement
    allowed = val("supplement")
    if supp and allowed is False:
        rep.warn("V3", f"{study.rel(supp)}: {name} does not allow supplementary material")
    if supp and val("supplement_display_items") is not None:
        sm = _measure(study, supp)
        n = sm["figures"] + sm["tables"]
        if n > int(val("supplement_display_items")):
            rep.warn("V3", f"{study.rel(supp)}: {n} supplementary figures + tables, over the limit of "
                           f"{val('supplement_display_items')}")
    labels = set(m["labels"]) | (_measure(study, supp)["labels"] if supp else set())
    for r in sorted(m["refs"] - labels):
        rep.warn("V3", f"{rel}: reference to {r!r}, which no figure, table or section in the paper or supplement defines")

    # V4 extras and reference style
    envs = {e.lower() for e in m["envs"]} | {k.lower() for k in m.get("yaml", set())}
    for x in (val("extras") or []):
        key = _norm_title(x).replace(" ", "")
        if not (_has(heads, x) or any(key and key in _norm_title(e).replace(" ", "") for e in envs)):
            rep.warn("V4", f"{rel}: {name} requires {x!r}, which the paper does not have yet")
    style = val("reference_style")
    if style:
        got = m["bibstyle"] if main.endswith(".tex") else m["csl"]
        if not got or _norm_title(str(style)).replace(" ", "") not in _norm_title(str(got)).replace(" ", ""):
            rep.warn("V4", f"{rel}: reference style is {got or 'not set'}, {name} uses {style}")


def _skeleton(study, rep, path):
    rel = study.rel(path)
    lines = read_lines(path)
    marks, tags = [], {}
    for i, l in enumerate(lines, 1):
        m = LC_LINE.match(l)
        tag = (m.group(1) or m.group(2)) if m else None
        skel = SKEL_TEX.search(l) or SKEL_MD.search(l)
        if (tag and tag != "values") or skel:
            marks.append(i)
            if tag:
                tags[tag] = tags.get(tag, 0) + 1
        if (tag and tag != "values") or skel:
            for bare in BARE_ID.findall(l):
                rep.warn("W2", f"{rel}:{i} {bare} has no plain-English meaning beside it; write it as "
                               f"{bare} (<what it is>), e.g. F-003 (finding: spatial holdout lowers accuracy)")
    if marks:
        kinds = ", ".join(f"{n} {t}" for t, n in sorted(tags.items()))
        rep.warn("W1", f"{rel}: {len(marks)} skeleton marker line(s) left, first at line {marks[0]}"
                       + (f" ({kinds} guidance comments)" if kinds else "")
                       + "; draft the section (/labcoat-draft <section>) and delete its guidance")
    for n, prob in numbers.annotated(study, path)[1]:
        rep.warn("W3", f"{rel}:{n} {prob}; run lc numbers --annotate")


def unwritten_sections(study):
    """Top-level section titles of the manuscript that still hold skeleton markers, in order."""
    main, supp = files(study)
    out = []
    for f in [x for x in (main, supp) if x]:
        if f.endswith(".tex"):
            raw = "".join(read_lines(f))
            parts = TEX_SEC.split(raw)
            secs = [(parts[i].strip(), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]
        else:
            lines = read_lines(f)
            heads = [(i, len(m.group(1)), m.group(2).strip()) for i, l in enumerate(lines)
                     for m in [MD_HEAD.match(l)] if m]
            top = min((h[1] for h in heads), default=1)
            tops = [h for h in heads if h[1] == top]
            secs = [(t, "".join(lines[i + 1:(tops[j + 1][0] if j + 1 < len(tops) else len(lines))]))
                    for j, (i, _lv, t) in enumerate(tops)]
        out += [t for t, s in secs if SKEL_TEX.search(s) or SKEL_MD.search(s)]
    return out
