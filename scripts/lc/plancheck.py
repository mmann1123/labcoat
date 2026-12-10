"""P-rules: each experiment's study-type checklist is complete, its declines are logged decline decisions, a confirmatory
experiment is finished before its results count, every planned row of a finished experiment has evidence that resolves
(a clean run, a decision, a file in git, a passing audit or rule family, a locked source, a dated registration), and rows
locked at registration have not quietly changed."""
import os
import re
from datetime import datetime

from . import checklist, types
from .util import Report, git, parse_entries, read_json, sha256

SKIP = ("exploratory", "abandoned")
# the contract section each audit family needs to have checked anything at all
AUDIT_NEEDS = {"K": (("splits",), "splits", "a splits file"),
               "D": (("profiles", "pipelines"), "profiles or pipelines", "them"),
               "M": (("inputs",), "inputs", "them"), "T": (("series",), "series", "them")}
DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})\b")
REGISTERED = re.compile(r"^https?://\S+\s*\(registered\s+(\d{4}-\d{2}-\d{2})\)$")


def _families():
    from . import cites, runs, screen
    return {"L": screen.check, "R": runs.check, "C": cites.check}


def tokens(cell):
    return [t.strip() for t in (cell or "").split(";") if t.strip()]


class _Ctx:
    """Per-check caches: runs, decisions, sources, rule-family results."""

    def __init__(self, study):
        from . import runs
        self.study = study
        self.runs = {r.get("id"): r for r in runs.runs(study)}
        self.decisions = {e["id"]: e for e in parse_entries(study.p("decisions.md"))}
        self.sources = read_json(study.p("sources.json"), {}) or {}
        self.lock = (read_json(study.p("sources.lock"), {}) or {}).get("sources", {})
        self.exps = {e["id"]: e for e in parse_entries(study.p("experiments.md"))}
        self.rules = {}

    def cited_runs(self, eid):
        """Run ids the experiment's checklist cites as evidence, whatever experiment they are tagged to."""
        f = (self.exps.get(eid) or {"fields": {}})["fields"].get("checklist")
        if not f or not os.path.isfile(self.study.r(f)):
            return set()
        return {t for r in checklist.read(self.study.r(f)) for t in tokens(r["evidence"]) if t.startswith("RUN-")}

    def first_run(self, eid):
        """Earliest start among runs tagged to eid and runs its checklist cites."""
        cited = self.cited_runs(eid)
        starts = [r.get("start") for r in self.runs.values()
                  if (r.get("experiment") == eid or r.get("id") in cited) and r.get("start")]
        return min(starts) if starts else None

    def upstream(self, eid):
        """Experiments whose runs eid may cite as its own: its uses-runs-from, as locked at registration."""
        f = (self.exps.get(eid) or {"fields": {}})["fields"].get("checklist")
        if not f:
            return set()
        try:
            lock = read_json(os.path.join(os.path.dirname(self.study.r(f)), "checklist.lock.json"))
        except (ValueError, OSError):
            lock = None
        return set((lock or {}).get("uses_runs_from") or []) if isinstance(lock, dict) else set()

    def first_screening(self):
        """Earliest screening date in labcoat/screening.csv, or None."""
        from . import screen
        dates = [r.get("date", "").strip() for r in screen.read(self.study)]
        dates = [d for d in dates if re.match(r"\d{4}-\d{2}-\d{2}", d)]
        return min(dates) if dates else None

    def reference(self, eid, events):
        """(when, label) of the earliest listed event that exists: the experiment's first run, or screening."""
        found = [(self.first_run(eid) if "run" in events else None, f"{eid}'s first run"),
                 (self.first_screening() if "screening" in events else None, "screening began")]
        found = [f for f in found if f[0]]
        return min(found) if found else None

    def declines(self, eid, r):
        """True when the row's decision is a logged checklist decline of exactly this row's item."""
        d = self.decisions.get(r["decision"].strip())
        return bool(d) and d["fields"].get("checklist-decline", "").strip() == f"{eid}/{r['item']}"

    def done(self, eid):
        return (self.exps.get(eid) or {"fields": {}})["fields"].get("status", "").lower().startswith("done")

    def rule(self, fam):
        if fam not in self.rules:
            self.rules[fam] = _families()[fam](self.study)
        return self.rules[fam]


def _resolve(ctx, eid, token, item=None):
    """(kind, problem, note): problem is None when valid; note is a warning for a valid token."""
    st = ctx.study
    if token.startswith("RUN-"):
        r = ctx.runs.get(token)
        if r is None:
            return "run", f"no run record labcoat/runs/{token}.json", None
        if r.get("exit") != 0:
            return "run", f"{token} exited {r.get('exit')}", None
        if (r.get("git") or {}).get("dirty", True):
            return "run", f"{token} ran on uncommitted code", None
        if r.get("experiment") != eid and r.get("experiment") not in ctx.upstream(eid):
            hint = (f"; if {eid} was planned to reuse it, declare - uses-runs-from: {r['experiment']} before "
                    f"lc register {eid}") if r.get("experiment") else ""
            return "run", None, f"{token} is tagged to {r.get('experiment') or 'no experiment'}, not {eid}{hint}"
        return "run", None, None
    if re.fullmatch(r"D-\d+", token):
        d = ctx.decisions.get(token)
        if d is None:
            return "decision", f"{token} is not in labcoat/decisions.md", None
        if d["fields"].get("checklist-decline"):
            return "decision", (f"{token} records a checklist decline ({d['fields']['checklist-decline']}), "
                                "not evidence that a check was done"), None
        m, first = DATED.match(d["title"]), ctx.first_run(eid)
        if m and first and m.group(1) > first[:10]:
            return "decision", None, f"{token} is dated {m.group(1)}, after {eid}'s first run on {first[:10]}"
        return "decision", None, None
    if token.startswith("audit:"):
        fam = token[6:]
        if fam not in ("D", "K", "M", "T"):
            return "audit", f"unknown audit family {fam!r} (D, K, M or T)", None
        aud = read_json(st.p("audits", f"{eid}.json"))
        if not aud:
            return "audit", f"no audit labcoat/audits/{eid}.json (lc audit {eid})", None
        bad = [i for i in aud.get("items", []) if i.get("severity") == "ERROR" and str(i.get("code", "")).startswith(fam)]
        if bad:
            return "audit", f"labcoat/audits/{eid}.json has {len(bad)} {fam} error(s), e.g. {bad[0].get('code')}", None
        if fam in AUDIT_NEEDS:
            keys, label, need = AUDIT_NEEDS[fam]
            cpath = (ctx.exps.get(eid) or {"fields": {}})["fields"].get("contract")
            c = read_json(st.r(cpath)) if cpath else None
            if not c:
                return "audit", f"audit:{fam} needs {eid}'s contract, which is missing", None
            if not any(c.get(k) for k in keys):
                return "audit", f"{cpath} has no {label}: audit:{fam} requires {need} in the contract", None
        return "audit", None, None
    if token.startswith("rule:"):
        fam = token[5:]
        if fam not in _families():
            return "rule", f"unknown rule family {fam!r} (L, R or C)", None
        errs = ctx.rule(fam).errors
        return "rule", (f"lc check finds {len(errs)} {fam} error(s), e.g. [{errs[0][1]}] {errs[0][2]}" if errs
                        else None), None
    events = (item or {}).get("predates") or ["run"]
    ref = ctx.reference(eid, events)
    undated = (f"{eid} is done but has no {' or '.join(events)}, so the registration cannot be dated before it"
               if ref is None and ctx.done(eid) else None)
    if re.match(r"https?://", token):
        m = REGISTERED.match(token)
        if not m:
            return "registration", "a registration is written as URL (registered YYYY-MM-DD)", None
        if undated:
            return "registration", undated, None
        if ref and not m.group(1) < ref[0][:10]:
            return "registration", f"registered {m.group(1)}, not before {ref[1]} on {ref[0][:10]}", None
        return "registration", None, None
    if token in ctx.sources:
        p = st.r(ctx.sources[token]["path"])
        if token not in ctx.lock:
            return "source", f"source {token} is not in sources.lock (lc lock)", None
        if not os.path.exists(p) or sha256(p) != ctx.lock[token]:
            return "source", f"source {token} differs from sources.lock", None
        return "source", None, None
    p = st.r(token)
    tracked = git(st.root, "ls-files", "--full-name", "--error-unmatch", "--", p).splitlines() if os.path.isfile(p) else []
    if len(tracked) != 1 or os.path.normcase(os.path.realpath(os.path.join(_toplevel(st), tracked[0]))) \
            != os.path.normcase(os.path.realpath(p)):
        return "file", f"{token} is not a single file tracked by git", None
    if git(st.root, "status", "--porcelain", "--", p):
        return "file", f"{token} has uncommitted changes", None
    if item and "registration" in item.get("evidence", []) and undated:
        return "file", undated, None
    if item and "registration" in item.get("evidence", []) and ref:
        # the last commit, so a placeholder committed early and rewritten after the results does not count
        last = git(st.root, "log", "-1", "--format=%ct", "--", p).split()
        if not last or float(last[0]) > datetime.fromisoformat(ref[0]).timestamp():
            return "file", f"{token} was last committed after {ref[1]} ({ref[0]})", None
    return "file", None, None


def _toplevel(study):
    return git(study.root, "rev-parse", "--show-toplevel") or study.root


def resolve(study, eid, token, item=None):
    """(kind, problem) for one evidence token; problem is None when it is valid. Pass the type item so a registration
    is dated against the events in its "predates" (default: the experiment's first run)."""
    kind, prob, _note = _resolve(_Ctx(study), eid, token.strip(), item)
    return kind, prob


def _accepts(item, kind, token):
    if kind in ("audit", "rule"):
        return token in item["evidence"]
    # a committed file can stand as a registration; _resolve dates its last commit against the item's "predates"
    return kind in item["evidence"] or (kind == "file" and "registration" in item["evidence"])


def _origin(row_ids):
    return [n for n in types.names() if row_ids <= {i["id"] for i in types.load(n)["items"]}]


def _check_one(study, ctx, e, stage, rep, require_done, code):
    eid, f = e["id"], e["fields"]
    done = f.get("status", "").lower().startswith("done")
    raw = f.get("type") or types.study_type_line(study)
    name = types.resolve(raw) if raw else None
    path = study.r(f["checklist"])
    if not os.path.exists(path):
        rep.err("P1", f"{eid}: checklist {f['checklist']} is missing")
        return
    if not name:
        rep.err("P1", f"{eid}: unknown study type {raw!r}; set - type: in experiments.md or **Study type:** in question.md")
        return
    t = types.load(name)
    rows = checklist.read(path)
    tag = lambda r: f"{eid} {r['item']}" + (f" [{r['instance']}]" if r["instance"] else "")  # noqa: E731
    ids = {i["id"] for i in t["items"]}
    stray = {r["item"] for r in rows} - ids
    if stray:
        came = _origin({r["item"] for r in rows})
        src = " or ".join(came) if came else "no known type"
        rep.err("P1", f"{eid}: rows were created for {src} but experiment type is {name} "
                      f"(not {name} items: {', '.join(sorted(stray))})")
    # P1 coverage and plans
    placeholder = []
    for it in t["items"]:
        mine = [r for r in rows if r["item"] == it["id"]]
        if it["tier"] in ("core", "recommended") and not mine:
            rep.err("P1", f"{eid}: {it['tier']} item {it['id']} ({it['text']}) has no checklist row")
        if it["tier"] == "core" and any(r["status"] == "declined" for r in mine):
            rep.err("P1", f"{eid}: core item {it['id']} is declined; core items cannot be declined")
        # a core "many" item still at its unplanned first row has not been split into one row each
        if (it.get("many") and it["tier"] == "core" and len(mine) == 1 and mine[0]["instance"] == "1"
                and mine[0]["status"] == "planned" and mine[0]["plan"].strip()[:1] in ("", "<")):
            placeholder.append(mine[0])
            rep.err("P1", f"{tag(mine[0])}: {it['text']} needs one row each: lc checklist {eid} --add {it['id']} "
                          f"--instance <name> for each, then plan or replace this placeholder row")
    for r in rows:
        if r["status"] not in ("planned", "declined"):
            rep.err("P1", f"{tag(r)}: status {r['status']!r} is not planned or declined")
        if r["status"] == "planned" and not r["plan"].strip() and r not in placeholder:
            rep.err("P1", f"{tag(r)}: planned but the plan is empty")
        # P2 declines are logged decline decisions for this row
        if r["status"] == "declined":
            dec = r["decision"].strip()
            if not dec:
                rep.err("P2", f"{tag(r)}: declined with no decision (lc checklist {eid} --decline ... --reason ...)")
            elif dec not in ctx.decisions:
                rep.err("P2", f"{tag(r)}: declined by {dec}, which is not in labcoat/decisions.md")
            elif not ctx.declines(eid, r):
                got = ctx.decisions[dec]["fields"].get("checklist-decline") or "none"
                rep.err("P2", f"{tag(r)}: declined by {dec}, whose checklist-decline is {got}, not {eid}/{r['item']} "
                              f"(lc checklist {eid} --decline {r['item']} --reason ...)")
    # P5 rows locked at registration
    lock_path = os.path.join(os.path.dirname(path), "checklist.lock.json")
    try:
        lock = read_json(lock_path)
    except (ValueError, OSError):
        lock = None
    if not isinstance(lock, dict) or not isinstance(lock.get("rows"), dict):
        lock = None
    if lock is None and f.get("spec_sha"):
        rep.err("P5", f"{eid} is registered but {study.rel(lock_path)} is missing or unreadable; "
                      f"re-register with lc register {eid} after reviewing the checklist")
    if lock:
        cur = {f"{r['item']}#{r['instance']}": r for r in rows if not r["added"].strip()}
        flag = rep.err if done else rep.warn
        for key, h in (lock.get("rows") or {}).items():
            r = cur.get(key)
            if r is None:
                flag("P5", f"{eid} {key}: locked row removed since registration ({lock.get('date')})")
            elif checklist.row_sha(r) != h:
                if r["status"] == "declined" and ctx.declines(eid, r):
                    rep.disclose("P5", f"{tag(r)}: declined by {r['decision']} after registration ({lock.get('date')})")
                else:
                    flag("P5", f"{tag(r)}: plan, status or decision changed since registration ({lock.get('date')})")
    if lock and f.get("spec_sha"):
        from .state import uses_runs_from
        now, then = set(uses_runs_from(f)), set(lock.get("uses_runs_from") or [])
        if now != then:
            flag("P5", f"{eid} uses-runs-from is {', '.join(sorted(now)) or 'empty'} but was "
                       f"{', '.join(sorted(then)) or 'empty'} at registration ({lock.get('date')}); runs are accepted "
                       "only from the experiments locked then")
    if stage == 3:
        return
    if not done:
        if require_done:
            status = (f.get("status") or "planned").split()[0]
            rep.err(code, f"{eid} is still {status}: mark it done, exploratory or abandoned")
        return
    # P3 evidence present, P4 evidence resolves and is of a kind the item accepts
    for r in rows:
        if r["status"] != "planned" or r["item"] not in ids:
            continue
        it = types.item(t, r["item"])
        toks = tokens(r["evidence"])
        if not toks:
            rep.err("P3", f"{tag(r)}: {eid} is done but this row has no evidence")
        for tok in toks:
            kind, prob, note = _resolve(ctx, eid, tok, it)
            if prob:
                rep.err("P4", f"{tag(r)}: evidence {tok}: {prob}")
            elif not _accepts(it, kind, tok):
                rep.err("P4", f"{tag(r)}: evidence {tok} is a {kind}; this item takes {', '.join(it['evidence'])}")
            if note:
                rep.warn("P4", f"{tag(r)}: evidence {note}")


def check(study, eid=None, stage=None, level=None, require_done=None, code="P3"):
    """stage 3 checks the plan only. Otherwise every confirmatory experiment with a checklist must be done (reported
    under code: P3, or G4 / G6 from a gate) unless require_done is False, as for lc audit before the results."""
    rep = Report(level or study.level)
    if require_done is None:
        require_done = stage != 3
    ctx = _Ctx(study)
    if eid and eid not in ctx.exps:
        raise SystemExit(f"{eid} not in labcoat/experiments.md")
    for e in ctx.exps.values():
        if eid and e["id"] != eid:
            continue
        if not e["fields"].get("checklist") or e["fields"].get("status", "").lower().startswith(SKIP):
            continue
        _check_one(study, ctx, e, stage, rep, require_done, code)
    return rep
