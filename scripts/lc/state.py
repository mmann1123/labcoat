"""Study state: init, status, the S-rules, experiment registration, gates and levels."""
import glob
import os
import re
import shutil

from .util import (DEFAULT_CONFIG, set_field, LEVELS, Report, Study, git_head, parse_entries, read_json, read_lines,
                   read_text, sha256, today, write_json, write_text)

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEMPLATES = os.path.join(PLUGIN, "templates")
VENDOR = os.path.join(PLUGIN, "scripts", "vendor")

STAGES = {1: "question", 2: "literature and gaps", 3: "experiment plan", 4: "run and confirm",
          5: "scope", 6: "write", 7: "submitted"}
LAST_GATE = 6
NEXT = {1: "/labcoat-start: settle the question, then lc gate 1",
        2: "/labcoat-lit: search, brief PDFs, write gaps.md, then lc gate 2",
        3: "/labcoat-plan: fill each experiment's checklist, register (contracts where an audit item needs one), then lc gate 3",
        4: "/labcoat-run: run, audit, confirm findings, then lc gate 4",
        5: "/labcoat-scope: write scope.md, refresh the search, then lc gate 5",
        6: "/labcoat-draft: generated numbers, tables, figures; claims pass; copyedit; replication package; lc gate 6",
        7: "submitted; record revisions as new decisions"}
REQUIRED = ["state.json", "question.md", "decisions.md", "findings.md", "experiments.md", "novelty.md",
            "gaps.md", "todo.md", "sources.json"]


def init(root, level="lite"):
    d = os.path.join(root, "labcoat")
    os.makedirs(os.path.join(d, "reviews"), exist_ok=True)
    os.makedirs(os.path.join(d, "audits"), exist_ok=True)
    made = []
    for fn in sorted(os.listdir(TEMPLATES)):
        if os.path.isdir(os.path.join(TEMPLATES, fn)):
            continue
        dst = os.path.join(d, fn)
        if not os.path.exists(dst):
            shutil.copy(os.path.join(TEMPLATES, fn), dst)
            made.append(fn)
    if not os.path.exists(os.path.join(d, "config.json")):
        write_json(os.path.join(d, "config.json"), DEFAULT_CONFIG)
        made.append("config.json")
    for fn in ("prov.py", "prov.R", "lcprofile.py"):
        dst = os.path.join(d, fn)
        if not os.path.exists(dst):
            shutil.copy(os.path.join(VENDOR, fn), dst)
            made.append(fn)
    sp = os.path.join(d, "state.json")
    if not os.path.exists(sp):
        write_json(sp, {"version": 1, "created": today(), "stage": 1, "level": level, "question": "",
                        "gates": []})
        made.append("state.json")
    return made


def vendor_status(root):
    """Vendored helpers that differ from this plugin's version: [(name, 'missing'|'stale')]."""
    from .util import sha256 as _sha
    out = []
    for fn in ("prov.py", "prov.R", "lcprofile.py"):
        dst = os.path.join(root, "labcoat", fn)
        if not os.path.exists(dst):
            out.append((fn, "missing"))
        elif _sha(dst) != _sha(os.path.join(VENDOR, fn)):
            out.append((fn, "stale"))
    return out


def vendor_update(root):
    changed = []
    for fn, _why in vendor_status(root):
        shutil.copy(os.path.join(VENDOR, fn), os.path.join(root, "labcoat", fn))
        changed.append(fn)
    return changed


def scaffold(root, package="study", dry=False, git_init=False):
    """Create the standard study layout. Adds only what is missing; never moves, renames or overwrites a file.
    Returns (created paths, existing paths that were left alone)."""
    import re as _re
    import subprocess
    if not _re.fullmatch(r"[a-z_][a-z0-9_]*", package):
        raise SystemExit(f"package name {package!r} must be a lowercase Python identifier")
    src = os.path.join(TEMPLATES, "scaffold")
    created, kept = [], []
    for base, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache")]  # left by test runners and IDEs
        for fn in sorted(files):
            if fn == "gitignore.txt" or fn.endswith((".pyc", ".pyo")):
                continue
            s = os.path.join(base, fn)
            rel = os.path.relpath(s, src).replace("PKG", package)
            dst = os.path.join(root, rel)
            if os.path.exists(dst):
                kept.append(rel)
                continue
            created.append(rel)
            if not dry:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                text = read_text(s).replace("PKG", package)
                write_text(dst, text)
    gi = os.path.join(root, ".gitignore")
    want = read_text(os.path.join(src, "gitignore.txt")).splitlines()
    have = set(read_text(gi).splitlines()) if os.path.exists(gi) else set()
    add = [l for l in want if l and l not in have]
    if add:
        created.append(f".gitignore (+{len([l for l in add if not l.startswith('#')])} lines)")
        if not dry:
            with open(gi, "a", encoding="utf-8") as f:
                f.write(("\n" if have else "") + "\n".join(add) + "\n")
    from .util import git as _git
    if git_init and not _git(root, "rev-parse", "--show-toplevel"):
        created.append(".git (git init)")
        if not dry:
            subprocess.run(["git", "init", "-q"], cwd=root, check=False)
    return created, kept


def _open_blocks(study):
    """BLOCK objections without an answer line, across all reviews."""
    out = []
    for p in sorted(glob.glob(study.p("reviews", "R-*.md"))):
        out += [(os.path.basename(p), o) for o in unanswered_blocks(p)]
    return out


OBJ = re.compile(r"^###\s+(O-\d+)\s+\[(BLOCK|MAJOR|MINOR)\]\s*(.*)$")


def review_objections(path):
    objs, cur = [], None
    for line in read_lines(path):
        m = OBJ.match(line)
        if m:
            cur = {"id": m.group(1), "sev": m.group(2), "title": m.group(3).strip(), "answer": ""}
            objs.append(cur)
        elif cur and re.match(r"^\s*-\s+answer:\s*\S", line):
            cur["answer"] = line.split(":", 1)[1].strip()
    return objs


def unanswered_blocks(path):
    return [o for o in review_objections(path) if o["sev"] == "BLOCK" and not o["answer"]]


def review_verdict(path):
    for line in read_lines(path):
        m = re.match(r"^\*?\*?verdict:?\*?\*?\s*:?\s*(PASS|REVISE|BLOCK)", line.strip(), re.I)
        if m:
            return m.group(1).upper()
    return None


def status(study, mode="full"):
    st = study.state
    stage = st.get("stage", 1)
    fnd = parse_entries(study.p("findings.md"))
    counts = {}
    for f in fnd:
        s = f["fields"].get("status", "candidate").split()[0].lower() if f["fields"].get("status") else "candidate"
        counts[s] = counts.get(s, 0) + 1
    dec = parse_entries(study.p("decisions.md"))
    blocks = _open_blocks(study)
    q = st.get("question") or _question_line(study)
    lines = [f"labcoat study at {study.root}",
             f"stage {stage} ({STAGES.get(stage, '?')}), level {st.get('level', 'full')}",
             f"Q: {q or '(not set: run /labcoat-start)'}"]
    if mode == "subagent":
        lines += ["Paths: labcoat/question.md, labcoat/decisions.md, labcoat/sources.json, labcoat/config.json.",
                  "Do not edit labcoat/findings.md or labcoat/state.json; report back to the main session."]
        return "\n".join(lines)
    lines.append("findings: " + (", ".join(f"{v} {k}" for k, v in sorted(counts.items())) or "none"))
    if blocks:
        lines.append("OPEN BLOCKS: " + "; ".join(f"{r} {o['id']} {o['title']}" for r, o in blocks[:5]))
    if dec:
        lines.append("recent decisions: " + "; ".join(f"{e['id']} {e['title']}" for e in dec[-5:]))
    stale = vendor_status(study.root)
    if stale:
        lines.append("labcoat helpers out of date: " + ", ".join(f"{f} ({w})" for f, w in stale) + "; run lc vendor")
    lines.append("next: " + NEXT.get(stage, ""))
    if mode == "brief":
        lines.append("Decision ids are binding; cite them rather than re-deciding. Read files for numbers; "
                     "do not trust numbers quoted in this brief.")
    return "\n".join(lines)


def _question_line(study):
    p = study.p("question.md")
    if not os.path.exists(p):
        return ""
    m = re.search(r"\*\*Q:\*\*\s*(.+)", read_text(p))
    q = m.group(1).strip() if m else ""
    return "" if q.startswith("<") else q


def check_state(study, rep=None):
    rep = rep or Report(study.level)
    # S1 required files
    for fn in REQUIRED:
        if not os.path.exists(study.p(fn)):
            rep.err("S1", f"labcoat/{fn} missing; run lc init")
    # S2 unique ids and referenced paths
    for log in ("decisions.md", "findings.md", "experiments.md", "gaps.md"):
        ents = parse_entries(study.p(log))
        seen = set()
        for e in ents:
            if e["id"] in seen:
                rep.err("S2", f"{log}:{e['line']} duplicate id {e['id']}")
            seen.add(e["id"])
            for key in ("spec", "contract", "audit"):
                v = e["fields"].get(key, "").split()[0] if e["fields"].get(key) else ""
                if v and not os.path.exists(study.r(v)):
                    rep.err("S2", f"{log}:{e['line']} {e['id']} {key} path does not exist: {v}")
    # S3 decisions carry a revisit trigger
    for e in parse_entries(study.p("decisions.md")):
        if not e["fields"].get("revisit-if"):
            rep.err("S3", f"decisions.md:{e['line']} {e['id']} has no revisit-if trigger")
    # S4 confirmed findings have a passing audit; headline findings have a review
    exps = {e["id"]: e for e in parse_entries(study.p("experiments.md"))}
    for f in parse_entries(study.p("findings.md")):
        fs = f["fields"]
        if fs.get("status", "").lower().startswith("confirmed"):
            eid = fs.get("experiment", "").split()[0] if fs.get("experiment") else ""
            if eid in exps and exps[eid]["fields"].get("status", "").lower().startswith("exploratory"):
                rep.err("S4", f"findings.md:{f['line']} {f['id']} is confirmed from exploratory experiment {eid}; "
                              "exploration suggests, it does not confirm. Register a confirmatory experiment")
            ap = fs.get("audit") or (f"labcoat/audits/{eid}.json" if eid else "")
            aud = read_json(study.r(ap)) if ap else None
            if not aud:
                rep.err("S4", f"findings.md:{f['line']} {f['id']} is confirmed but has no audit (run lc audit {eid or 'E-###'})")
            elif aud.get("errors", 1):
                rep.err("S4", f"findings.md:{f['line']} {f['id']} is confirmed but its audit {ap} has errors")
            if fs.get("headline", "").lower().startswith("y") and not fs.get("review"):
                rep.err("S4", f"findings.md:{f['line']} {f['id']} is a headline finding without a review id")
            if eid and eid not in exps:
                rep.err("S2", f"findings.md:{f['line']} {f['id']} names unknown experiment {eid}")
    # S5 stage consistent with gate records
    st = study.state
    passed = sorted(g["n"] for g in st.get("gates", []))
    stage = st.get("stage", 1)
    if passed != list(range(1, stage)):
        rep.err("S5", f"stage is {stage} but gates passed are {passed}; stages advance only through lc gate")
    # S6 spec changed after registration
    for e in exps.values():
        spec, want = e["fields"].get("spec"), e["fields"].get("spec_sha")
        if spec and want and os.path.exists(study.r(spec)) and sha256(study.r(spec))[:12] != want[:12]:
            msg = f"experiments.md:{e['line']} {e['id']} spec changed since registration ({want[:12]})"
            if e["fields"].get("status", "").startswith("done"):
                rep.err("S6", msg + "; post-hoc change to a finished experiment: log a decision and re-register")
            else:
                rep.warn("S6", msg + "; re-register with lc register " + e["id"])
    # S6 design brief changed after registration
    dpath = study.p("design.md")
    dsha = sha256(dpath)[:12] if os.path.exists(dpath) else None
    for e in exps.values():
        want = e["fields"].get("design_sha")
        if want and dsha != want[:12]:
            msg = f"experiments.md:{e['line']} {e['id']} design.md changed since registration ({want[:12]})"
            if e["fields"].get("status", "").startswith("done"):
                rep.err("S6", msg + "; post-hoc change to a finished experiment: log a decision and re-register")
            else:
                rep.warn("S6", msg + "; show the user the change, then re-register with lc register " + e["id"])
    # S6 checklist rows changed after registration (plancheck's P5)
    from . import plancheck
    rep.items += [i for i in plancheck.check(study, stage=3, level=rep.level).items if i[1] == "P5"]
    return rep


def register(study, eid):
    p = study.p("experiments.md")
    ents = {e["id"]: e for e in parse_entries(p)}
    if eid not in ents:
        raise SystemExit(f"{eid} not in labcoat/experiments.md")
    spec = ents[eid]["fields"].get("spec")
    if not spec or not os.path.exists(study.r(spec)):
        raise SystemExit(f"{eid}: spec path missing or not found: {spec}")
    cl = ents[eid]["fields"].get("checklist")
    if cl and not os.path.isfile(study.r(cl)):
        raise SystemExit(f"{eid}: checklist {cl} is missing; run lc checklist {eid} or fix - checklist: in "
                         "labcoat/experiments.md")
    ups = uses_runs_from(ents[eid]["fields"])
    for u in ups:
        if u == eid or u not in ents:
            raise SystemExit(f"{eid}: uses-runs-from names {u}, which is "
                             f"{'this experiment' if u == eid else 'not in labcoat/experiments.md'}")
        if ents[u]["fields"].get("status", "").lower().startswith("abandoned"):
            raise SystemExit(f"{eid}: uses-runs-from names {u}, which is abandoned")
    h = sha256(study.r(spec))[:12]
    set_field(p, eid, "spec_sha", h)
    if design_written(study):
        set_field(p, eid, "design_sha", sha256(study.p("design.md"))[:12])
    if cl:
        from . import checklist
        checklist.lock(study, eid, uses=ups)
    return h


def design_written(study):
    """True when labcoat/design.md holds more than its title and template comment."""
    p = study.p("design.md")
    if not os.path.exists(p):
        return False
    text = re.sub(r"<!--.*?-->", "", read_text(p), flags=re.S)
    return any(ln.strip() and not ln.startswith("# ") for ln in text.splitlines())


def uses_runs_from(fields):
    """Experiments whose runs this one cites as its own evidence, from '- uses-runs-from: E-002, E-004'."""
    return sorted({u.strip() for u in re.split(r"[,;\s]+", fields.get("uses-runs-from", "")) if u.strip()})


def reopen(study, n, decision):
    """Go back to stage n. Needs a decision entry saying why; later gate records move to the reopen history."""
    st = study.state
    if not 1 <= n < st.get("stage", 1):
        raise SystemExit(f"can only reopen an earlier stage (now at {st.get('stage')})")
    if decision not in {e["id"] for e in parse_entries(study.p("decisions.md"))}:
        raise SystemExit(f"{decision} is not in labcoat/decisions.md; write down why the stage reopens first")
    later = [g for g in st["gates"] if g["n"] >= n]
    st["gates"] = [g for g in st["gates"] if g["n"] < n]
    st.setdefault("reopened", []).append({"date": today(), "from": st["stage"], "to": n, "decision": decision,
                                          "superseded_gates": later})
    st["stage"] = n
    study.save_state(st)


def set_level(study, level):
    if level not in LEVELS:
        raise SystemExit(f"level must be one of {LEVELS}")
    st = study.state
    st["level"] = level
    study.save_state(st)


def latest_review(study, n):
    rs = sorted(glob.glob(study.p("reviews", f"R-*-G{n}.md")))
    return rs[-1] if rs else None


def _g1_type(study, q, rep):
    """G1 study-type rule: legacy studies declare a holdout type; typed studies fill the type's question fields."""
    from . import types
    raw = types.study_type_line(study)
    name = types.resolve(raw) if raw is not None else None
    if raw is not None and not name:
        rep.err("G1", f"question.md has an unknown **Study type:** {raw!r}; valid: {', '.join(types.names())}")
    elif raw is None:
        h = re.search(r"\*\*Holdout type:\*\*\s*(\w+)", q)
        if not h or h.group(1).startswith("<"):
            rep.err("G1", "question.md does not declare a holdout type")
    else:
        for qf in types.load(name)["question_fields"]:
            f = re.search(r"\*\*" + re.escape(qf["field"]) + r":\*\*[ \t]*(\S.*)", q)
            if not f or f.group(1).startswith("<"):
                rep.err("G1", f"question.md has no **{qf['field']}:** ({qf['hint']})")


def _needs_contract(t, path):
    """True when a planned row of the checklist accepts audit evidence. Rows of unknown items are P1's to report."""
    from . import checklist, types
    for r in checklist.read(path):
        if r["status"] == "planned":
            try:
                if any(k.startswith("audit:") for k in types.item(t, r["item"])["evidence"]):
                    return True
            except KeyError:
                pass
    return False


def contract_acks(study):
    """Acknowledgements from config.json and every experiment's contract, for checks that span all experiments
    (gates 4 and 6, lc check inputs/all). A contract's ack holds wherever that experiment's inputs are checked."""
    from . import data
    acks = dict(study.config.get("ack", {}))
    for e in parse_entries(study.p("experiments.md")):
        c = e["fields"].get("contract")
        if c and os.path.exists(study.r(c)):
            acks.update(data.load_contract(study, study.r(c)).get("ack", {}))
    return acks


def acknowledgments(study):
    """(code, message) for every ack on file whose decision exists: config.json's and each experiment's contract's."""
    ids = {e["id"] for e in parse_entries(study.p("decisions.md"))}
    out = []
    for key, did in sorted(contract_acks(study).items()):
        if did in ids:
            out.append(("ACK", f"{key} acknowledged by {did}"))
    return out


def gate_checks(study, n):
    """Checks a gate runs. Imported lazily to keep the dependency graph flat."""
    from . import cites, data, inputs, leakage, numcheck, plancheck, quotes, runs, screen, series, types, venue
    rep = check_state(study)
    lvl = study.level
    if n == 1:
        q = read_text(study.p("question.md"))
        if not _question_line(study):
            rep.err("G1", "question.md has no **Q:** line")
        sec = q.split("## Hypotheses", 1)[1].split("\n## ", 1)[0] if "## Hypotheses" in q else ""
        parts = re.split(r"^-\s+(H\d+):", sec, flags=re.M)
        hyps = list(zip(parts[1::2], parts[2::2]))
        if not hyps or hyps[0][1].strip().startswith("<"):
            rep.err("G1", "question.md lists no hypotheses (- H1: ...)")
            hyps = []
        for h, body in hyps:
            if not re.search(r"wrong if:\s*[^\s<]", body):
                rep.err("G1", f"{h} has no 'wrong if' line")
        _g1_type(study, q, rep)
    elif n == 2:
        rep.extend(cites.check(study, files=[study.p("gaps.md"), study.p("novelty.md")], claims=False))
        rep.extend(screen.check(study))
        rep.extend(quotes.check(study))
        if not re.search(r"^\|\s*\d{4}-\d{2}-\d{2}", read_text(study.p("novelty.md")), re.M):
            rep.err("G2", "novelty.md has no dated search rows")
        if not parse_entries(study.p("gaps.md")):
            rep.err("G2", "gaps.md has no G-## entries")
    elif n == 3:
        exps = parse_entries(study.p("experiments.md"))
        if not exps:
            rep.err("G3", "no experiments registered in experiments.md")
        typed = types.study_type(study) is not None
        if exps and not design_written(study):
            rep.err("G3", "labcoat/design.md is empty: write the design brief and have the user approve it "
                          "(/labcoat-plan steps 2-3) before registering")
        for e in exps:
            f = e["fields"]
            if f.get("status", "").startswith(("abandoned", "exploratory")):
                continue
            if not f.get("spec_sha"):
                rep.err("G3", f"{e['id']} not registered (lc register {e['id']})")
            elif design_written(study) and not f.get("design_sha"):
                rep.err("G3", f"{e['id']} was registered before design.md was written; re-register with "
                              f"lc register {e['id']} once the user approves the brief")
            if not typed:
                if not f.get("checklist"):
                    rep.warn("G3", f"{e['id']} has no checklist; consider lc checklist {e['id']}")
                if not f.get("contract"):
                    rep.err("G3", f"{e['id']} has no data contract (contract.json)")
            elif not f.get("checklist"):
                rep.err("G3", f"{e['id']} has no checklist (lc checklist {e['id']})")
            elif not os.path.isfile(study.r(f["checklist"])):
                rep.err("G3", f"{e['id']} checklist {f['checklist']} is missing (lc checklist {e['id']})")
            else:
                name = types.resolve(f["type"]) if f.get("type") else types.study_type(study)
                if not name:
                    rep.err("G3", f"{e['id']} has unknown type {f.get('type')!r}; valid: {', '.join(types.names())}")
                elif not f.get("contract") and _needs_contract(types.load(name), study.r(f["checklist"])):
                    rep.err("G3", f"{e['id']} has a planned audit item but no data contract (contract.json)")
        if typed:
            rep.extend(plancheck.check(study, stage=3))
    elif n == 4:
        for e in parse_entries(study.p("experiments.md")):
            c = e["fields"].get("contract")
            if c and e["fields"].get("status", "").startswith("done"):
                rep.extend(audit_contract(study, study.r(c)))
        rep.extend(inputs.check(study, ack=contract_acks(study)))
        rep.extend(runs.check(study))
        rep.extend(plancheck.check(study, stage=4, code="G4"))
    elif n == 5:
        if not os.path.exists(study.p("scope.md")):
            rep.err("G5", "labcoat/scope.md missing")
        g2 = next((g for g in study.state.get("gates", []) if g["n"] == 2), {})
        if _search_rows(study) <= g2.get("novelty_rows", 0):
            rep.err("G5", "no literature search logged since gate 2; re-run the searches (lc search) and brief "
                          "anything new and close before scoping")
    elif n == 6:  # the paper: everything at strict
        rep.extend(numcheck.check(study, level="strict"))
        rep.extend(cites.check(study, level="strict", all_sections=True, blind=True))
        rep.extend(quotes.check(study, level="strict"))
        for e in parse_entries(study.p("experiments.md")):
            c = e["fields"].get("contract")
            if c and not e["fields"].get("status", "").startswith(("abandoned", "exploratory")):
                rep.extend(audit_contract(study, study.r(c), level="strict"))
        rep.extend(inputs.check(study, level="strict", ack=contract_acks(study)))
        rep.extend(runs.check(study, level="strict"))
        rep.extend(plancheck.check(study, level="strict", code="G6"))
        if not os.path.exists(study.r("REPLICATION.md")):
            rep.err("G6", "REPLICATION.md missing; run lc package")
        _reporting(study, rep)
        rep.extend(venue.check(study, level="strict"))
    if n in (4, 6):
        for code, msg in acknowledgments(study):
            rep.disclose(code, msg)
    rep.items = list(dict.fromkeys(rep.items))  # check_state and the plan checks both report P5
    # review requirement (gate 1 is a self-check; a review there is optional but its BLOCKs still count)
    if n == 1:
        rv = latest_review(study, 1)
        for o in (unanswered_blocks(rv) if rv else []):
            rep.err("REV", f"{os.path.basename(rv)} {o['id']} BLOCK unanswered: {o['title']}")
    elif lvl != "lite":
        rv = latest_review(study, n)
        if not rv:
            rep.err("REV", f"no review for gate {n}: run /labcoat-review (writes labcoat/reviews/R-###-G{n}.md)")
        else:
            for o in unanswered_blocks(rv):
                rep.err("REV", f"{os.path.basename(rv)} {o['id']} BLOCK unanswered: {o['title']}")
    return rep


def _reporting(study, rep):
    """labcoat/reporting.md: one table row per item of the type's reporting guideline, `reported` with where, or
    `n/a: <reason>`."""
    p = study.p("reporting.md")
    if not os.path.exists(p):
        rep.err("G6", "labcoat/reporting.md missing; fill the study type's reporting checklist (lc types <type>)")
        return
    rows = []
    for line in read_text(p).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
        if len(cells) < 3 or cells[0].lower() == "item" or set("".join(cells)) <= set("-: "):
            continue
        rows.append(cells)
    if not rows:
        rep.err("G6", "labcoat/reporting.md has no checklist rows (| item | where | status |)")
    for item, where, status in (r[:3] for r in rows):
        ok = (status.lower() == "reported" and where) or re.fullmatch(r"n/a:\s*\S.*", status, re.I)
        if not ok:
            rep.err("G6", f"reporting.md item {item!r}: status {status or 'empty'!r}; needs 'reported' with where, "
                          f"or 'n/a: <reason>'")


def audit_contract(study, path, level=None):
    """Every contract-driven check: data, leakage, time series, and the experiment's captured model inputs."""
    from . import data, inputs, leakage, series
    rep = data.check(study, path, level=level)
    rep.extend(leakage.check(study, path, level=level))
    c = data.load_contract(study, path)
    rep.extend(series.check(study, c, level=level))
    if c.get("inputs"):
        r = inputs.check(study, level=level, ack=c.get("ack", {}))
        r.items = [i for i in r.items if f"inputs/{c['inputs']}/" in i[2]]
        if not os.path.isdir(study.p("inputs", c["inputs"])):  # no findings is not the same as no captures
            r.items = [("ERROR", "M0", f"{c['_name']}: no captured inputs under labcoat/inputs/{c['inputs']}/")]
        rep.extend(r)
    return rep


def _search_rows(study):
    """Dated search rows in novelty.md."""
    p = study.p("novelty.md")
    return len(re.findall(r"^\|\s*\d{4}-\d{2}-\d{2}", read_text(p), re.M)) if os.path.exists(p) else 0


def gate(study, n, dry=False):
    st = study.state
    if not 1 <= n <= LAST_GATE:
        raise SystemExit(f"gates run 1 to {LAST_GATE}")
    if st.get("stage", 1) != n:
        raise SystemExit(f"study is at stage {st.get('stage')}; cannot pass gate {n}")
    rep = gate_checks(study, n)
    ok = not rep.errors
    if ok and not dry:
        rv = latest_review(study, n)
        st["gates"].append({"n": n, "date": today(), "head": git_head(study.root),
                            "review": os.path.basename(rv) if rv else None, "novelty_rows": _search_rows(study)})
        st["stage"] = n + 1
        study.save_state(st)
    return rep, ok
