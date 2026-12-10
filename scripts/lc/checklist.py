"""Per-experiment checklists: one CSV row per study-type item, declines recorded as decisions, rows locked at registration."""
import csv
import hashlib
import os

from . import types
from .util import next_id, parse_entries, read_text, set_field, today, write_json

COLS = ["item", "instance", "tier", "status", "plan", "decision", "evidence", "added"]
REASONS = ("irrelevant", "infeasible", "limitation")


def _entry(study, eid):
    ent = next((e for e in parse_entries(study.p("experiments.md")) if e["id"] == eid), None)
    if ent is None:
        raise SystemExit(f"{eid} not in labcoat/experiments.md")
    return ent


def path_for(study, eid):
    """The recorded checklist; else next to the experiment's spec or contract (experiments/E-001-slug/); else
    <experiments_dir>/e001/ as in the template."""
    f = _entry(study, eid)["fields"]
    if f.get("checklist"):
        return study.r(f["checklist"])
    for k in ("spec", "contract"):
        if f.get(k):
            return os.path.join(os.path.dirname(study.r(f[k])), "checklist.csv")
    return study.r(os.path.join(study.config.get("experiments_dir", "experiments"), eid.lower().replace("-", ""),
                                "checklist.csv"))


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [{c: (r.get(c) or "") for c in COLS} for r in csv.DictReader(f)]


def write(path, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})


def _row(it, instance="", added=""):
    return {"item": it["id"], "instance": instance, "tier": it["tier"], "status": "planned", "plan": "",
            "decision": "", "evidence": "", "added": added}


def _resolve(text, where):
    name = types.resolve(text)
    if not name:
        raise SystemExit(f"unknown study type {text!r} ({where}); valid: {', '.join(types.names())}")
    return name


def _type_of(study, eid):
    """The experiment's own - type:, else the study's **Study type:** (the template says to leave type out when
    they agree)."""
    name = _entry(study, eid)["fields"].get("type")
    if name:
        return types.load(_resolve(name, f"{eid} - type: in labcoat/experiments.md"))
    raw = types.study_type_line(study)
    if raw is None:
        raise SystemExit(f"{eid} has no type: set **Study type:** in labcoat/question.md or - type: for {eid}")
    return types.load(_resolve(raw, "**Study type:** in labcoat/question.md"))


def create(study, eid, optional=(), type_name=None):
    """The type is --type, else the experiment's own - type:, else the study's **Study type:**."""
    ent = _entry(study, eid)
    own = ent["fields"].get("type")
    if type_name:
        name = _resolve(type_name, "--type")
    elif own:
        name = _resolve(own, f"{eid} - type: in labcoat/experiments.md")
    else:
        raw = types.study_type_line(study)
        if raw is None:
            raise SystemExit("no study type: set **Study type:** in labcoat/question.md or pass --type")
        name = _resolve(raw, "**Study type:** in labcoat/question.md")
    t = types.load(name)
    path = path_for(study, eid)
    if os.path.exists(path):
        raise SystemExit(f"{study.rel(path)} already exists")
    valid = [i["id"] for i in t["items"] if i["tier"] == "optional"]
    bad = [o for o in optional if o not in valid]
    if bad:
        raise SystemExit(f"unknown optional item(s) {', '.join(bad)}; valid: {', '.join(valid)}")
    rows = [_row(i, "1" if i.get("many") else "") for i in t["items"] if i["tier"] != "optional" or i["id"] in optional]
    write(path, rows)
    p = study.p("experiments.md")
    set_field(p, eid, "type", t["name"])  # pins the menu these rows came from, should the study type change later
    set_field(p, eid, "checklist", study.rel(path))
    return path


def decline(study, eid, item_id, reason):
    if reason not in REASONS:
        raise SystemExit(f"reason must be one of {', '.join(REASONS)}")
    t = _type_of(study, eid)
    try:
        it = types.item(t, item_id)
    except KeyError as e:
        raise SystemExit(str(e.args[0]))
    if it["tier"] == "core":
        raise SystemExit(f"{item_id} is a core item and cannot be declined")
    path = path_for(study, eid)
    rows = read(path)
    hit = [r for r in rows if r["item"] == item_id]
    if not hit:
        raise SystemExit(f"{item_id} is not in {study.rel(path)}")
    if any(r["status"] == "declined" for r in hit):
        raise SystemExit(f"{item_id} is already declined ({', '.join(r['decision'] for r in hit if r['decision'])})")
    # all validation is done above; the decision is written first so a row never points at a missing decision
    dp = study.p("decisions.md")
    did = next_id(dp, "D")
    prev = read_text(dp) if os.path.exists(dp) else "# Decision log\n"
    entry = (f"\n## {did} {today()} {eid} declines {item_id}\n"
             f"- decision: {eid} does not do: {it['text']}\n"
             f"- reason: {reason}\n"
             f"- checklist-decline: {eid}/{item_id}\n"
             f"- revisit-if: the design changes so that {it['text']} applies\n")
    with open(dp, "w", encoding="utf-8") as f:
        f.write(prev.rstrip("\n") + "\n" + entry)
    for r in hit:
        r["status"], r["decision"] = "declined", did
    write(path, rows)
    return did


def add(study, eid, item_id, instance=""):
    t = _type_of(study, eid)
    try:
        it = types.item(t, item_id)
    except KeyError as e:
        raise SystemExit(str(e.args[0]))
    path = path_for(study, eid)
    rows = read(path)
    if any(r["item"] == item_id and r["instance"] == instance for r in rows):
        raise SystemExit(f"{item_id} {instance!r} is already in {study.rel(path)}")
    registered = bool(_entry(study, eid)["fields"].get("spec_sha"))
    rows.append(_row(it, instance, today() if registered else ""))
    write(path, rows)


def row_sha(r):
    """The hash checklist.lock.json keeps per row: item, instance, status, plan and decision."""
    s = "|".join([r["item"], r["instance"], r["status"], r["plan"], r["decision"]])
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def lock(study, eid, uses=()):
    """Lock the rows, and the experiments whose runs this one may cite (uses-runs-from), at registration."""
    path = path_for(study, eid)
    rows = read(path)
    write_json(os.path.join(os.path.dirname(path), "checklist.lock.json"),
               {"date": today(), "rows": {f"{r['item']}#{r['instance']}": row_sha(r) for r in rows},
                "uses_runs_from": sorted(uses)})


def limitations(study):
    out = []
    for e in parse_entries(study.p("decisions.md")):
        f = e["fields"]
        ref = f.get("checklist-decline")
        if f.get("reason") != "limitation" or not ref or "/" not in ref:
            continue
        eid, item_id = ref.split("/", 1)
        try:
            out.append(types.item(_type_of(study, eid), item_id)["text"])
        except (KeyError, SystemExit):
            continue
    return out
