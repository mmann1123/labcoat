"""Screening between search and fetch: inclusion and exclusion criteria written before screening, one decision per
record with the criterion that decided it, and PRISMA-style counts. L-rules check the trail is complete."""
import csv
import glob
import os
import re

from .util import Report, read_lines, read_text, today, write_text

COLS = ["key", "doi", "title", "year", "venue", "type", "cited_by", "found_by", "abstract", "decision", "criterion",
        "reason", "date"]
CRITERIA_TEMPLATE = """# Screening criteria

<!-- Write these BEFORE screening, from question.md. One line each, with a code. Change them only through a decision
(D-###), and re-screen what the change affects. -->

## Include
- I1: <population / data: e.g. optical satellite time series of agricultural land>
- I2: <task: e.g. supervised crop-type or land-cover classification>
- I3: <evidence: e.g. reports accuracy on data from a region or year not used in training>

## Exclude
- E1: <wrong task or data>
- E2: <no empirical evaluation (opinion, editorial)>
- E3: <not peer reviewed and not a widely used preprint>
- E4: <duplicate or superseded version>
"""


def _key(doi, title):
    return (doi or "").lower() or re.sub(r"[^a-z0-9]", "", (title or "").lower())[:80]


def read(study):
    p = study.p("screening.csv")
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(study, rows):
    with open(study.p("screening.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in COLS} for r in rows)


def ensure_criteria(study):
    p = study.p("screening.md")
    if not os.path.exists(p):
        write_text(p, CRITERIA_TEMPLATE)
    return p


def criteria(study):
    p = study.p("screening.md")
    if not os.path.exists(p):
        return {}
    text = re.sub(r"<!--.*?-->", "", read_text(p), flags=re.S)
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^-\s+([IE]\d+):\s*(.+)$", text, re.M)
            if not m.group(2).strip().startswith("<")}


def import_searches(study):
    """Merge every labcoat/search/*.csv into screening.csv; keep decisions already made; count duplicates."""
    ensure_criteria(study)
    rows = read(study)
    have = {r["key"]: r for r in rows}
    seen_total = dup = 0
    for p in sorted(glob.glob(study.p("search", "*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                seen_total += 1
                k = _key(r.get("doi"), r.get("title"))
                if not k:
                    continue
                if k in have:
                    dup += 1
                    fb = have[k].get("found_by", "")
                    name = os.path.basename(p)
                    if name not in fb.split(";"):
                        have[k]["found_by"] = (fb + ";" + name).strip(";")
                    continue
                have[k] = {"key": k, "doi": r.get("doi", ""), "title": r.get("title", ""), "year": r.get("year", ""),
                           "venue": r.get("venue", ""), "type": r.get("type", ""), "cited_by": r.get("cited_by", ""),
                           "found_by": os.path.basename(p), "abstract": r.get("abstract", ""), "decision": ""}
                rows.append(have[k])
    write(study, rows)
    return seen_total, dup, sum(1 for r in rows if not r.get("decision"))


def summary(study):
    """PRISMA-style counts to labcoat/prisma.md."""
    from .lit import read_list
    rows = read(study)
    rl = {r["doi"].lower(): r for r in read_list(study)}
    searched = sum(1 for p in glob.glob(study.p("search", "*.csv")) for _ in read_lines(p)) \
        - len(glob.glob(study.p("search", "*.csv")))
    inc = [r for r in rows if r.get("decision") == "include"]
    exc = [r for r in rows if r.get("decision") == "exclude"]
    by = {}
    for r in exc:
        by[r.get("criterion", "?")] = by.get(r.get("criterion", "?"), 0) + 1
    got = [r for r in inc if rl.get(r["doi"].lower(), {}).get("status") in ("downloaded", "manual-done", "briefed")]
    manual = [r for r in inc if rl.get(r["doi"].lower(), {}).get("status") == "needs-manual"]
    L = [f"# Screening flow ({today()})", "",
         f"- records identified by searches: {searched}",
         f"- unique records after removing duplicates: {len(rows)}",
         f"- screened (title and abstract): {len(inc) + len(exc)}; not yet screened: {len(rows) - len(inc) - len(exc)}",
         f"- excluded: {len(exc)} ({', '.join(f'{k} {v}' for k, v in sorted(by.items())) or 'none'})",
         f"- included for full text: {len(inc)}",
         f"- full text obtained: {len(got)}; awaiting manual download: {len(manual)}", ""]
    write_text(study.p("prisma.md"), "\n".join(L))
    return "\n".join(L)


def check(study, level=None):
    rep = Report(level or study.level)
    rows = read(study)
    if not rows:
        rep.err("L1", "labcoat/screening.csv is empty; run lc screen import after searching")
        return rep
    crit = criteria(study)
    if not any(k.startswith("I") for k in crit) or not any(k.startswith("E") for k in crit):
        rep.err("L1", "labcoat/screening.md needs written include (I#) and exclude (E#) criteria")
    from .lit import read_list
    rl = {r["doi"].lower() for r in read_list(study)}
    und = [r for r in rows if r.get("decision") not in ("include", "exclude")]
    if und:
        rep.err("L2", f"{len(und)} of {len(rows)} screening records have no decision (include or exclude)")
    for r in rows:
        if r.get("decision") == "exclude" and r.get("criterion") not in crit:
            rep.err("L3", f"excluded '{r['title'][:60]}' cites criterion {r.get('criterion') or '(none)'}, "
                          "which is not in screening.md")
        if r.get("decision") == "include" and r.get("doi") and r["doi"].lower() not in rl:
            rep.warn("L4", f"included '{r['title'][:60]}' is not on the reading list (lc fetch --screened)")
    return rep
