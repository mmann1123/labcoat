"""Shared helpers: locate the study, read config and state, parse ID'd markdown logs, report results."""
import hashlib
import json
import os
import re
import subprocess
from datetime import date

LEVELS = ("off", "lite", "full", "strict")

LITERAL_REGEX = (r"(?<![\w.,])[-\u2212]?\d+(?:\.\d+)?\s?(?:\\%|%|percent\b|per\s?cent\b)"
                 r"|(?<![\w.,])[-\u2212]?\d{1,3}(?:(?:,|\{,\}|\\,)\d{3})+(?:\.\d+)?(?!\d)"
                 r"|(?<![\w.,])[-\u2212]?\d*\.\d+(?!\d|\.\d)")
LITERAL_WHITELIST = [
    r"\\(?:ref|eqref|[cC]ref|autoref|pageref|label|cite\w*|url|href)\{[^}]*\}",
    r"\[@[^\]]*\]|@[\w:.-]+",
    r"(?i)\b(?:sections?|sec\.|figures?|figs?\.|tables?|tab\.|equations?|eqs?\.|chapters?|ch\.|appendix|"
    r"algorithms?|alg\.|steps?|lines?|pages?|pp?\.)\s*~?\s*[A-Z]?\d+(?:\.\d+)*",
    r"\b(?:[Vv]ersion|ver\.|v|Python|R|Stata|Julia|MATLAB|GDAL|CUDA)\s*[1-9]\d*(?:\.\d+)+",
    r"\b\d+(?:\.\d+){2,}",
    r"\bp\s*[<>=\u2264\u2265]\s*0?\.0*[15]\b",
    r"\\alpha\s*=\s*0?\.0[15]\b",
    r"\b0\.05\b",
]
# Stored configs that still hold an earlier default get the current one; a value the user changed is kept.
PAST_DEFAULTS = {
    "literal_regex": [r"(?<![\w.\d\-])[01]?\.\d{2,3}(?![\d])|(?<![\w.\d])\d{1,3}\.\d+\s?\\?%"],
    "literal_whitelist": [[r"p\s*[<>=]\s*0\.0+[15]", r"\\alpha\s*=\s*0\.0[15]", r"\b0\.05\b"]],
}

DEFAULT_CONFIG = {
    "lit_dir": "literature",
    "bib": "literature/references.bib",
    "manuscript": ["paper/article.tex"],
    "numbers_file": "paper/numbers.tex",
    "numbers_prefix": "n",
    "figures_dir": "paper/figures",
    "tables_dir": "paper/tables",
    "experiments_dir": "experiments",
    # result-looking literals in prose: any decimal (signed, with or without a leading digit), any percentage
    # (73%, 4.2\%, 73 percent) and thousands-separated counts (12,345 or 12{,}345). Bare integers are not flagged.
    "literal_regex": LITERAL_REGEX,
    # numbers that name things rather than report them: sections, figures, equations, versions, thresholds, keys
    "literal_whitelist": LITERAL_WHITELIST,
    "block": [],
    # cite keys that are not papers (datasets, software, standards) and so have no briefer: {"key": "reason"}
    "cite_exempt": {},
    # citations need a claim row checked against the PDF (quote, page, verdict) in labcoat/claims.csv. Empty means
    # every section; naming sections (e.g. ["Results", "Discussion"]) narrows it until stage 6. Gate 6 checks all.
    "claim_sections": [],
    # a sentence with more citation keys than this is flagged (C8): each clause should carry its own keys
    "bundle_max": 2,
}


def find_root(start=None):
    """Directory that contains labcoat/state.json, walking up from start (default: cwd)."""
    d = os.path.abspath(start or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    while True:
        if os.path.isfile(os.path.join(d, "labcoat", "state.json")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


class Study:
    def __init__(self, root):
        self.root = root
        self.dir = os.path.join(root, "labcoat")
        cfg = dict(DEFAULT_CONFIG)
        p = self.p("config.json")
        if os.path.exists(p):
            cfg.update(read_json(p))
        for k, olds in PAST_DEFAULTS.items():
            if cfg.get(k) in olds:
                cfg[k] = DEFAULT_CONFIG[k]
        self.config = cfg

    def p(self, *parts):
        """Path inside labcoat/."""
        return os.path.join(self.dir, *parts)

    def r(self, rel):
        """Path relative to the study root."""
        return rel if os.path.isabs(rel) else os.path.join(self.root, rel)

    def rel(self, path):
        return os.path.relpath(path, self.root)

    @property
    def state(self):
        return read_json(self.p("state.json"))

    def save_state(self, st):
        write_json(self.p("state.json"), st)

    @property
    def level(self):
        return self.state.get("level", "full")


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, sort_keys=False)
        f.write("\n")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def text_sha(s):
    return hashlib.sha256(" ".join(s.split()).encode("utf-8")).hexdigest()[:12]


def git(root, *args):
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def git_head(root):
    return git(root, "rev-parse", "--short=12", "HEAD") or "nogit"


def git_dirty(root, path=None):
    args = ["status", "--porcelain"] + ([path] if path else [])
    return bool(git(root, *args))


def today():
    return str(date.today())


ENTRY = re.compile(r"^##\s+([A-Z]+-\d+)\b\s*(.*)$")
FIELD = re.compile(r"^\s*-\s+([a-z_\-]+):\s*(.*)$")


def parse_entries(path):
    """Parse a log of '## X-001 title' headings followed by '- field: value' lines."""
    out = []
    if not os.path.exists(path):
        return out
    cur = None
    in_comment = False
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            if in_comment or "<!--" in line:
                in_comment = "-->" not in line.split("<!--")[-1] if "<!--" in line else "-->" not in line
                continue
            m = ENTRY.match(line)
            if m:
                cur = {"id": m.group(1), "title": m.group(2).strip(), "line": i, "fields": {}}
                out.append(cur)
                continue
            if cur is not None:
                fm = FIELD.match(line)
                if fm:
                    cur["fields"][fm.group(1).lower()] = fm.group(2).strip()
    return out


class Report:
    """Collects rule hits. Warnings become errors at level strict. A disclosure is a documented deviation (an ack,
    a citation verified against its PDF only, a checklist decline logged after registration): it never blocks, at any
    level, and gates print it so the reviewer sees it."""

    def __init__(self, level="full"):
        self.level = level
        self.items = []  # (severity, code, message)

    def err(self, code, msg):
        self.items.append(("ERROR", code, msg))

    def warn(self, code, msg):
        self.items.append(("ERROR" if self.level == "strict" else "WARNING", code, msg))

    def disclose(self, code, msg):
        self.items.append(("DISCLOSED", code, msg))

    def info(self, code, msg):
        self.items.append(("INFO", code, msg))

    @property
    def errors(self):
        return [i for i in self.items if i[0] == "ERROR"]

    @property
    def warnings(self):
        return [i for i in self.items if i[0] == "WARNING"]

    @property
    def disclosures(self):
        return [i for i in self.items if i[0] == "DISCLOSED"]

    def codes(self):
        return sorted({code for sev, code, _msg in self.items if sev in ("ERROR", "WARNING")})

    def extend(self, other):
        self.items.extend(other.items)

    def render(self, title):
        lines = [f"{sev} [{code}] {msg}" for sev, code, msg in self.items]
        tail = f", {len(self.disclosures)} disclosed" if self.disclosures else ""
        lines.append(f"{title}: {len(self.errors)} error(s), {len(self.warnings)} warning(s){tail}")
        return "\n".join(lines)

    def as_json(self):
        return [{"severity": s, "code": c, "message": m} for s, c, m in self.items]


def acked(study, ack, key):
    """True when contract ack maps key (e.g. 'D4:B2_09') to a D-id that exists in decisions.md."""
    did = (ack or {}).get(key)
    if not did:
        return False
    ids = {e["id"] for e in parse_entries(study.p("decisions.md"))}
    return did in ids


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def read_lines(path, errors=None):
    with open(path, encoding="utf-8", errors=errors or "replace") as f:
        return f.readlines()


FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
INCLUDE_GRAPHICS = re.compile(r"include_graphics\(\s*[\"']([^\"']+)[\"']")


def md_prose(lines):
    """Markdown, R Markdown and Quarto lines with code chunks, YAML front matter and HTML comments blanked out, so number
    and citation checks see only prose. A knitr::include_graphics("x.png") call in a chunk becomes ![](x.png) so its
    figure is still checked."""
    out, fence, yaml, comment = [], None, bool(lines) and lines[0].strip() == "---", False
    for i, raw in enumerate(lines):
        if yaml:
            out.append("\n")
            if i > 0 and raw.strip() in ("---", "..."):
                yaml = False
            continue
        m = FENCE.match(raw)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            figs = INCLUDE_GRAPHICS.findall(raw)
            out.append(" ".join(f"![]({f})" for f in figs) + "\n")
            continue
        if m and not comment:
            fence = m.group(1)
            out.append("\n")
            continue
        line, comment = _blank_html_comments(raw, comment)
        out.append(line)
    return out


def _blank_html_comments(line, inside):
    """(line with <!-- ... --> spans removed, whether a comment is still open at its end)."""
    out, i = [], 0
    while i < len(line):
        if inside:
            j = line.find("-->", i)
            if j < 0:
                return "".join(out) + ("\n" if line.endswith("\n") else ""), True
            i, inside = j + 3, False
        else:
            j = line.find("<!--", i)
            if j < 0:
                out.append(line[i:])
                break
            out.append(line[i:j])
            i, inside = j + 4, True
    return "".join(out), inside


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read_csv(path):
    import csv
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def next_id(path, prefix):
    """Next free PREFIX-### among the entries of a log."""
    n = 0
    for e in parse_entries(path):
        m = re.fullmatch(re.escape(prefix) + r"-(\d+)", e["id"])
        if m:
            n = max(n, int(m.group(1)))
    return f"{prefix}-{n + 1:03d}"


def set_field(path, eid, field, value):
    """Replace or insert '- field: value' in entry eid of a log."""
    ents = parse_entries(path)
    ent = next((e for e in ents if e["id"] == eid), None)
    if ent is None:
        raise SystemExit(f"{eid} not in {os.path.basename(path)}")
    lines = read_text(path).splitlines()
    start = ent["line"]
    end = next((e["line"] - 1 for e in ents if e["line"] > start), len(lines))
    pat = re.compile(r"^\s*-\s+" + re.escape(field) + r":")
    for i in range(start, end):
        if pat.match(lines[i]):
            lines[i] = f"- {field}: {value}"
            break
    else:
        lines.insert(start, f"- {field}: {value}")
    write_text(path, "\n".join(lines) + "\n")
