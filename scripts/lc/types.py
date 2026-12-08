"""Study types: data-driven checklists (scripts/lc/types/<name>.json). No per-type code lives here."""
import json
import os
import re

from .util import read_text

TIERS = ("core", "recommended", "optional")
EVIDENCE = ("run", "source", "file", "audit", "registration", "decision", "rule")
PREDATES = ("run", "screening")
# The data directory sits next to this module and shares its name. It must never get an __init__.py: it would then be a
# package, and `from . import types` would import the empty package instead of this module.
_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "types")
_MARK = {"core": "C", "recommended": "R", "optional": "O"}


def names():
    return sorted(f[:-5] for f in os.listdir(_DIR) if f.endswith(".json"))


def load(name):
    p = os.path.join(_DIR, f"{name}.json")
    if not re.fullmatch(r"[a-z_]+", str(name)) or not os.path.isfile(p):
        raise KeyError(f"unknown study type {name!r}; valid: {', '.join(names())}")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _norm(s):
    return re.sub(r"\s+", "", str(s)).lower()


def resolve(text):
    key = _norm(text)
    for n in names():
        if key in (_norm(n), _norm(load(n)["label"])):
            return n
    return None


def item(t, item_id):
    for i in t["items"]:
        if i["id"] == item_id:
            return i
    raise KeyError(f"{t['name']}: no item {item_id!r}")


def render_markdown(name):
    t = load(name)
    out = [f"### {t['label']}", "", "Fields: " + ", ".join(q["field"] for q in t["question_fields"]), "",
           "Briefer methods prompts:"]
    out += [f"- {m}" for m in t["briefer_methods"]] + ["", "Spec fields:"]
    out += [f"- {q['field']}: {q['hint']}" for q in t["spec_fields"]] + ["", "Surprise checks:"]
    out += [f"- {c}" for c in t["surprise_checks"]] + ["", "Reviewer focus:"]
    out += [f"- {c}" for c in t["reviewer_focus"]] + ["", f"Follow-ups: {t['follow_ups']}", "", "Standard figures and tables:"]
    out += [f"- {f}" for f in t["figures"]]
    g = t["reporting_guideline"]
    out += ["", f"Reporting guideline: {g['name']} ({g['url']})", ""]
    groups = []
    for i in t["items"]:
        if i["group"] not in groups:
            groups.append(i["group"])
    for g in groups:
        out.append(f"**{g}**")
        for i in t["items"]:
            if i["group"] == g:
                many = " (one row each)" if i.get("many") else ""
                ev = " | ".join(i["evidence"])
                out.append(f"- {_MARK[i['tier']]} {i['text']}{many} (`{i['id']}`) [evidence: {ev}]")
        out.append("")
    return "\n".join(out)


def study_type_line(study):
    """Raw text of the **Study type:** line in question.md, or None when there is no such line."""
    p = study.p("question.md")
    if not os.path.exists(p):
        return None
    m = re.search(r"^\s*\*\*Study type:\*\*[ \t]*(.+?)[ \t]*$", read_text(p), re.M)
    return m.group(1) if m else None


def study_type(study):
    raw = study_type_line(study)
    return resolve(raw) if raw is not None else None
