"""Look up study ids (F-007, G-01, E-002, D-014, H1, SQ2, R-004, O-3) and print each as a clickable link to the
line that defines it, with its title, so chat never shows a bare code."""
import glob
import os
import re

from .util import parse_entries, read_text

LOGS = {"F": "findings.md", "E": "experiments.md", "D": "decisions.md", "G": "gaps.md"}
QLINE = re.compile(r"^\s*-\s+((?:H|SQ)\d+):\s*(.*)$")
OBJ = re.compile(r"^###\s+(O-\d+)\s+\[(BLOCK|MAJOR|MINOR)\]\s*(.*)$")


def _norm(i):
    return i.strip().strip(".,;:()[]").upper()


def index(study):
    """{id: (path, line, title, note)} for every id the study defines. O-ids come from the newest review that has them."""
    out = {}
    for prefix, name in LOGS.items():
        for e in parse_entries(study.p(name)):
            if e["id"].startswith(prefix + "-"):
                out[e["id"]] = (study.p(name), e["line"], e["title"], e["fields"].get("status", ""))
    q = study.p("question.md")
    if os.path.exists(q):
        for n, line in enumerate(read_text(q).splitlines(), 1):
            m = QLINE.match(line)
            if m and m.group(1) not in out:
                out[m.group(1)] = (q, n, m.group(2).strip(), "")
    for path in sorted(glob.glob(study.p("reviews", "R-*.md"))):
        rid = re.match(r"(R-\d+)", os.path.basename(path)).group(1)
        text = read_text(path).splitlines()
        verdict = next((l.split(":", 1)[1].strip() for l in text if l.lower().startswith("verdict:")), "")
        out[rid] = (path, 1, os.path.basename(path)[:-3], verdict)
        for n, line in enumerate(text, 1):
            m = OBJ.match(line)
            if m:
                out[m.group(1)] = (path, n, m.group(3).strip(), m.group(2))  # newest review wins
                out[f"{rid}/{m.group(1)}"] = (path, n, m.group(3).strip(), m.group(2))
    return out


def link(path, line, base=None):
    rel = os.path.relpath(path, base or os.getcwd()).replace(os.sep, "/")
    return f"{rel}#L{line}"


def lookup(study, ids=(), base=None):
    """Markdown lines, one per id: '[F-007](labcoat/findings.md#L42) title (status)'. No ids: every id."""
    idx = index(study)
    if ids:
        want = [_norm(i) for i in ids]
    else:  # bare O-ids repeat across reviews: list them as R-###/O-n only
        want = sorted((k for k in idx if not k.startswith("O-")),
                      key=lambda k: (re.sub(r"\d+", "", k), [int(x) for x in re.findall(r"\d+", k)]))
    lines = []
    for i in want:
        if i not in idx:
            lines.append(f"{i}: not found in this study")
            continue
        path, n, title, note = idx[i]
        lines.append(f"[{i}]({link(path, n, base)}) {title}" + (f" ({note})" if note else ""))
    return lines
