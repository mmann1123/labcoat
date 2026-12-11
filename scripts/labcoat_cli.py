#!/usr/bin/env python3
"""labcoat command line. Run from anywhere inside a study (a repo with labcoat/state.json).

  lc init [--level lite|full|strict] [--scaffold --package NAME [--git] [--dry-run]]
                                  create labcoat/ here; --scaffold also adds the standard study layout
                                  (only missing folders and files; nothing is moved or overwritten)
  lc status [--brief|--hook|--subagent]
  lc check state|numbers|cites|quotes|data|leakage|series|inputs|runs|raw|screening|plan|venue|all
           [--contract PATH] [--file F ...] [--experiment E-###] [--strict] [--fast] [--json]
                                  venue: the paper against its journal's rules (labcoat/venue.json) and the
                                  skeleton's leftovers; in "all" once venue.json exists or the study is at stage 6
  lc numbers [--annotate] [--replace]
                                  list every number as the writer types it, its value and what it is; --annotate
                                  writes the lc:values comment above each paragraph that uses one; --replace puts
                                  the macro in place of hand-typed values that match exactly one number
                                  quotes: every quoted passage in the briefers and claims.csv is in its PDF, on
                                  the page given (needs pdftotext from poppler, or PyMuPDF)
  lc audit E-###                  data, leakage, time series and model inputs for one experiment's contract;
                                  writes labcoat/audits/E-###.json
  lc run [--experiment E-###] [--seed N] [--in PATH ...] [--out PATH ...] -- <command ...>
                                  run any command (python, Rscript, bash) and record commit, seed, environment,
                                  inputs and outputs in labcoat/runs/
  lc replicate RUN-id             replay a recorded run in a clean worktree at its commit and compare outputs
  lc package                      write REPLICATION.md (environments, raw inputs, ordered runs)
  lc raw add FILE --source URL [--licence L]    record a raw input in data/raw/MANIFEST.csv
  lc screen import|summary        merge searches into labcoat/screening.csv; PRISMA-style counts
  lc reopen N --decision D-###    go back to stage N, with the reason on record
  lc vendor                       refresh labcoat/prov.py, prov.R and lcprofile.py from this plugin version
  lc checklist E-### [--type NAME] [--optional ID ...] | --decline ID --reason R | --add ID [--instance NAME] | --limitations
                                  per-experiment study-type checklist; declines are logged as decisions. An item
                                  marked "one row each" starts with one row, instance 1; add one row per
                                  assumption or check with --add ID --instance NAME. A decline covers all instances
  lc register E-###               record the spec sha (light pre-registration)
  lc lock                         pin sources.json files in sources.lock (after reviewing changes)
  lc search "query" [--limit 25] [--since YEAR]   OpenAlex search, logged in novelty.md
  lc fetch [DOI ...] [--why TEXT] [--scan] [--screened]
                                  get open-access PDFs; the rest go to labcoat/to_download.md
  lc bib [--offline] [--append]   build the .bib from briefers (Crossref / arXiv / OpenAlex); --append keeps every
                                  entry already in the file and only adds new ones (for a hand-curated .bib)
  lc bib --verify-pdf KEY --decision D-###
                                  check a manual entry with no online record against its briefed PDF's first page
  lc claims [--blind-sheet | --merge-blind]
                                  add claim rows for new citations to labcoat/claims.csv; --blind-sheet writes
                                  labcoat/claims_blind.csv for a blind second check, --merge-blind reads it back
  lc gate N [--dry-run]           run gate N's checks and, if clean, advance the stage
  lc types [NAME] [--markdown] [--all]  list study types, or show one type's fields, menu and review briefs
  lc level lite|full|strict|off
  lc ref [ID ...]                 link each id (F-007, G-01, E-002, D-014, H1, SQ2, R-004, O-3) to the line that
                                  defines it, with its title; no ids lists every id in the study
"""
import argparse
import json
import os
import sys
import re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lc import checklist, cites, data, inputs, leakage, numcheck, numbers, plancheck, quotes, runs, screen, series, state, venue  # noqa: E402,E501
from lc import types as study_types  # noqa: E402
from lc.util import Report, Study, find_root, parse_entries, write_json  # noqa: E402


def study_or_die():
    root = find_root()
    if not root:
        sys.exit("not inside a labcoat study (no labcoat/state.json above here); run lc init")
    return Study(root)


def contracts(st, given):
    if given:
        return [os.path.abspath(given)]
    out = []
    for e in parse_entries(st.p("experiments.md")):
        c = e["fields"].get("contract")
        if c and os.path.exists(st.r(c)):
            out.append(st.r(c))
    return out


def emit(rep, title, as_json):
    if as_json:
        print(json.dumps({"title": title, "errors": len(rep.errors), "warnings": len(rep.warnings),
                          "items": rep.as_json()}, indent=1))
    else:
        print(rep.render(title))
    return 1 if rep.errors else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="lc", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--level", default="lite")
    p.add_argument("--scaffold", action="store_true")
    p.add_argument("--package", default="study")
    p.add_argument("--git", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("status")
    p.add_argument("--brief", action="store_true")
    p.add_argument("--hook", action="store_true")
    p.add_argument("--subagent", action="store_true")
    p = sub.add_parser("check")
    p.add_argument("what", choices=["state", "numbers", "cites", "quotes", "data", "leakage", "series", "inputs", "runs",
                                    "raw", "screening", "plan", "venue", "all"])
    p.add_argument("--contract")
    p.add_argument("--file", nargs="*")
    p.add_argument("--experiment")
    p.add_argument("--strict", action="store_true")
    p.add_argument("--fast", action="store_true")
    p.add_argument("--json", action="store_true")
    for name in ("audit", "register"):
        p = sub.add_parser(name)
        p.add_argument("eid")
    sub.add_parser("lock")
    p = sub.add_parser("search")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=25)
    p.add_argument("--since")
    p = sub.add_parser("fetch")
    p.add_argument("dois", nargs="*")
    p.add_argument("--why", default="")
    p.add_argument("--scan", action="store_true")
    p.add_argument("--screened", action="store_true")
    p = sub.add_parser("run")
    p.add_argument("--experiment")
    p.add_argument("--seed", type=int)
    p.add_argument("--in", dest="inputs", nargs="*", default=[])
    p.add_argument("--out", dest="outputs", nargs="*", default=[])
    p.add_argument("--allow-dirty", action="store_true")
    p.add_argument("command", nargs=argparse.REMAINDER)
    p = sub.add_parser("replicate")
    p.add_argument("run_id")
    sub.add_parser("package")
    p = sub.add_parser("raw")
    p.add_argument("action", choices=["add"])
    p.add_argument("file")
    p.add_argument("--source", required=True)
    p.add_argument("--licence", default="")
    p.add_argument("--notes", default="")
    p = sub.add_parser("screen")
    p.add_argument("action", choices=["import", "summary"])
    sub.add_parser("vendor")
    p = sub.add_parser("reopen")
    p.add_argument("n", type=int)
    p.add_argument("--decision", required=True)
    p = sub.add_parser("numbers")
    p.add_argument("--annotate", action="store_true")
    p.add_argument("--replace", action="store_true")
    p = sub.add_parser("bib")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--append", action="store_true")
    p.add_argument("--verify-pdf", metavar="KEY")
    p.add_argument("--decision")
    p = sub.add_parser("claims")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--blind-sheet", action="store_true")
    g.add_argument("--merge-blind", action="store_true")
    p = sub.add_parser("gate")
    p.add_argument("n", type=int)
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("ref")
    p.add_argument("ids", nargs="*")
    p = sub.add_parser("types")
    p.add_argument("name", nargs="?")
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--all", action="store_true")
    p = sub.add_parser("checklist")
    p.add_argument("eid", nargs="?")
    p.add_argument("--type")
    p.add_argument("--optional", nargs="*", default=[])
    p.add_argument("--decline")
    p.add_argument("--reason")
    p.add_argument("--add")
    p.add_argument("--instance", default="")
    p.add_argument("--limitations", action="store_true")
    p = sub.add_parser("level")
    p.add_argument("level")
    a = ap.parse_args(argv)

    if a.cmd == "init":
        if a.scaffold:
            created, kept = state.scaffold(os.getcwd(), a.package, dry=a.dry_run, git_init=a.git)
            print(("would create" if a.dry_run else "created") + f" {len(created)}:")
            for x in created:
                print("  + " + x)
            if kept:
                print(f"left alone {len(kept)} existing: " + ", ".join(kept[:12]) + (" ..." if len(kept) > 12 else ""))
            if a.dry_run:
                return 0
        made = state.init(os.getcwd(), a.level)
        print("created labcoat/: " + (", ".join(made) or "nothing new"))
        print("next: edit labcoat/config.json paths, then /labcoat-start")
        return 0

    if a.cmd == "types":
        if a.markdown and a.all:
            print("\n".join(study_types.render_markdown(n) for n in study_types.names()))
            return 0
        if not a.name:
            for n in study_types.names():
                t = study_types.load(n)
                print(f"{n}: {t['label']} ({t['examples']})")
            return 0
        n = study_types.resolve(a.name)
        if not n:
            sys.exit(f"unknown study type {a.name!r}; valid: {', '.join(study_types.names())}")
        t = study_types.load(n)
        md = study_types.render_markdown(n)
        if a.markdown:
            print(md)
        else:
            print(re.sub(r"\n{3,}", "\n\n", "\n".join(l for l in md.splitlines() if not l.startswith("Fields: "))))
            print("Question fields:")
            for q in t["question_fields"]:
                print(f"- {q['field']}: {q['hint']}")
            print(f"\nGate 3 brief: {t['review']['3']}\nGate 4 brief: {t['review']['4']}")
        return 0

    st = study_or_die()
    if a.cmd == "ref":
        from lc import ref
        print("\n".join(ref.lookup(st, a.ids)) or "no ids defined yet")
        return 0
    if a.cmd == "status":
        if st.level == "off" and (a.hook or a.subagent):
            return 0
        mode = "subagent" if a.subagent else "brief" if a.brief else "hook" if a.hook else "full"
        text = state.status(st, mode)
        if a.hook:
            text = ("labcoat is active for this study. Follow the labcoat skill's rules: numbers from macros, "
                    "citations from briefed PDFs, preprocessing fitted on training only, surprises audited, "
                    "decisions logged; end result/prose replies with 'Unchecked: ...'.\n" + text)
        print(text)
        return 0
    if a.cmd == "check":
        level = "strict" if a.strict else None
        rep = Report(level or st.level)
        whats = (["state", "numbers", "cites", "quotes", "data", "inputs", "runs", "screening", "plan"] if a.what == "all"
                 else [a.what])
        if a.what == "all" and (os.path.exists(st.p("venue.json")) or st.state.get("stage", 1) >= 6):
            whats.append("venue")
        files = [os.path.abspath(f) for f in a.file] if a.file else None
        for w in whats:
            if w == "state":
                r = state.check_state(st)
            elif w == "numbers":
                r = numcheck.check(st, files=files, level=level, fast=a.fast)
            elif w == "cites":
                r = cites.check(st, files=files, level=level, fast=a.fast)
            elif w == "quotes":
                r = quotes.check(st, level=level, files=files if a.what == "quotes" else None)
            elif w == "inputs":
                r = inputs.check(st, level=level, ack=state.contract_acks(st))
            elif w == "runs":
                r = runs.check(st, level=level)
            elif w == "raw":
                r = runs.check_raw(st, level=level)
            elif w == "screening":
                r = screen.check(st, level=level)
            elif w == "plan":
                r = plancheck.check(st, eid=a.experiment, level=level)
            elif w == "venue":
                r = venue.check(st, level=level)
            else:
                r = Report(level or st.level)
                for c in contracts(st, a.contract):
                    if w == "data" and a.what == "all":
                        r.extend(state.audit_contract(st, c, level=level))
                    elif w == "series":
                        r.extend(series.check(st, data.load_contract(st, c), level=level))
                    else:
                        r.extend((data if w == "data" else leakage).check(st, c, level=level))
            rep.extend(r)
        return emit(rep, f"lc check {a.what}", a.json)
    if a.cmd == "audit":
        ents = {e["id"]: e for e in parse_entries(st.p("experiments.md"))}
        f = ents.get(a.eid, {"fields": {}})["fields"]
        if a.eid not in ents or not (f.get("contract") or f.get("checklist")):
            sys.exit(f"{a.eid}: not in experiments.md or has neither a contract nor a checklist")
        from lc.util import git_head, today
        c = st.r(f["contract"]) if f.get("contract") else None
        rep = state.audit_contract(st, c) if c else Report()
        if f.get("checklist"):
            rep.extend(plancheck.check(st, eid=a.eid, require_done=False))  # audits come before the results
        write_json(st.p("audits", f"{a.eid}.json"), {"experiment": a.eid, "contract": st.rel(c) if c else None,
                                                     "date": today(), "head": git_head(st.root), "level": st.level,
                                                     "errors": len(rep.errors), "warnings": len(rep.warnings),
                                                     "items": rep.as_json()})
        return emit(rep, f"lc audit {a.eid} -> labcoat/audits/{a.eid}.json", False)
    if a.cmd == "checklist":
        if a.limitations:
            print("\n".join(checklist.limitations(st)))
        elif not a.eid:
            raise SystemExit("lc checklist needs E-### (or --limitations)")
        elif a.decline:
            if not a.reason:
                raise SystemExit("--decline needs --reason irrelevant|infeasible|limitation")
            print(f"{a.eid} declines {a.decline}: {checklist.decline(st, a.eid, a.decline, a.reason)}")
        elif a.add:
            checklist.add(st, a.eid, a.add, a.instance)
            print(f"{a.eid}: added {a.add}")
        else:
            print(f"wrote {st.rel(checklist.create(st, a.eid, a.optional, a.type))}")
        return 0
    if a.cmd == "register":
        print(f"{a.eid} spec_sha {state.register(st, a.eid)}")
        return 0
    if a.cmd == "lock":
        ch = numcheck.lock(st)
        print("sources.lock written" + ("; changed: " + ", ".join(f"{k} {o}->{n}" for k, (o, n) in ch.items()) if ch else "; no changes"))
        return 0
    if a.cmd == "search":
        from lc import lit
        rows, out = lit.search(st, a.query, a.limit, a.since)
        for r in rows:
            print(f"{r['year']} | {r['cited_by']:>5} cites | {r['oa']:<7} | {r['doi'] or '-'} | {r['title'][:90]}")
        print(f"{len(rows)} hits saved to {st.rel(out)}; search logged in labcoat/novelty.md")
        return 0
    if a.cmd == "fetch":
        from lc import lit
        dois = list(a.dois)
        if a.screened:
            dois += [r["doi"] for r in screen.read(st) if r.get("decision") == "include" and r.get("doi")]
        rep = lit.fetch(st, dois, why=a.why or ("screened in" if a.screened else ""), scan=a.scan)
        for doi, status, src in rep:
            print(f"{status:<13} {doi}  {src[:90]}")
        need = [r for r in lit.read_list(st) if r.get("status") == "needs-manual"]
        print(f"reading list: labcoat/reading_list.csv; {len(need)} PDF(s) to download by hand: labcoat/to_download.md")
        for r in need:
            print(f"  {lit.link(r)}  save as {r.get('pdf')}  ({r.get('title', '')})")
        return 0
    if a.cmd == "run":
        cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
        if not cmd:
            sys.exit("give the command after --, e.g. lc run --seed 1 --out results/ -- python train.py")
        rec = runs.run(st, cmd, a.experiment, a.inputs, a.outputs, a.seed, a.allow_dirty)
        print(f"{rec['id']}: exit {rec['exit']}, {rec['seconds']} s, {len(rec['outputs'])} output file(s), "
              f"env {rec['env']} -> labcoat/runs/{rec['id']}.json")
        if not rec["outputs"]:
            print("warning: no outputs recorded; pass --out with the files or folders this command writes")
        return rec["exit"]
    if a.cmd == "replicate":
        ok, lines = runs.replicate(st, a.run_id)
        print("\n".join(lines))
        print("REPLICATED" if ok else "NOT REPLICATED")
        return 0 if ok else 1
    if a.cmd == "package":
        print("wrote " + st.rel(runs.package(st)))
        return 0
    if a.cmd == "raw":
        print("recorded " + runs.raw_add(st, a.file, a.source, a.licence, a.notes) + " in the raw manifest")
        return 0
    if a.cmd == "screen":
        if a.action == "import":
            seen, dup, todo = screen.import_searches(st)
            print(f"{seen} search hits, {dup} duplicates; {todo} records to screen in labcoat/screening.csv "
                  "(criteria in labcoat/screening.md)")
        else:
            print(screen.summary(st))
        return 0
    if a.cmd == "vendor":
        ch = state.vendor_update(st.root)
        print("refreshed: " + (", ".join(ch) if ch else "nothing; helpers are current"))
        return 0
    if a.cmd == "reopen":
        state.reopen(st, a.n, a.decision)
        print(f"stage reopened to {a.n} ({a.decision}); later gates must be passed again")
        return 0
    if a.cmd == "numbers":
        fs = [st.r(p) for p in st.config.get("manuscript", [])]
        md = bool(fs) and all(numbers.is_md(f) for f in fs)
        if a.replace:
            done, amb = numbers.replace(st, fs)
            for f, n, lit, key in done:
                print(f"{st.rel(f)}:{n}  {lit} -> {numbers.token(st, key, numbers.is_md(f))}")
            for f, n, lit, keys in amb:
                print(f"{st.rel(f)}:{n}  {lit} matches {', '.join(keys)}: pick one by hand")
            print(f"numbers: {len(done)} replaced, {len(amb)} ambiguous")
        if a.annotate:
            ch = numbers.annotate(st, fs)
            print(f"numbers: values comments updated in {', '.join(st.rel(f) for f in ch) or 'no file (all current)'}")
        if not (a.replace or a.annotate):
            print("\n".join(numbers.listing(st, md=md)))
        return 0
    if a.cmd == "bib":
        from lc import bib
        if a.verify_pdf:
            if not a.decision:
                raise SystemExit("--verify-pdf needs --decision D-### (why this paper has no online record)")
            problems = bib.verify_pdf(st, a.verify_pdf, a.decision)
            for x in problems:
                print(f"  {x}")
            print(f"{a.verify_pdf}: " + ("not verified; fix the .bib entry (or the briefer's PDF)" if problems
                                         else f"pdf-verified ({a.decision}); gates list it as disclosed"))
            return 1 if problems else 0
        log = bib.build(st, offline=a.offline, append=a.append)
        counts = {}
        for v in log.values():
            counts[v["status"]] = counts.get(v["status"], 0) + 1
        print("bib: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
        for n, v in sorted(log.items()):
            if v["status"] != "verified":
                print(f"  {v['status']}: {n} " + (f"(against its PDF, {v.get('decision')})" if v["status"] == "pdf-verified"
                                                   else v.get("error", "")))
        return 0
    if a.cmd == "claims":
        if a.blind_sheet:
            n = cites.blind_sheet(st)
            print(f"labcoat/claims_blind.csv: {n} rows for a blind second check. Give it to a checker that has not "
                  f"seen claims.csv; it fills blind_verdict ({', '.join(cites.VERDICTS)}), blind_quote and "
                  f"blind_page from the PDF. Then run lc claims --merge-blind.")
            return 0
        if a.merge_blind:
            merged, disagree = cites.merge_blind(st)
            print(f"labcoat/claims.csv: {merged} blind checks merged, {len(disagree)} disagree with the first check")
            for r in disagree:
                print(f"  {r['file']}:{r['line']} {r['key']}: first {r['verdict']}, blind {r['blind_verdict']}")
            if disagree:
                print("Adjudicate each: re-read the PDF page, set the final verdict, and write why in adjudication.")
            return 0
        added, total = cites.sync_claims(st)
        print(f"labcoat/claims.csv: {total} citation occurrences, {added} new rows to check (verdict todo). "
              f"For each, read the cited PDF page (not the briefer), copy a verbatim quote and its page, set verdict "
              f"and set checked_against to pdf.")
        return 0
    if a.cmd == "gate":
        rep, ok = state.gate(st, a.n, dry=a.dry_run)
        code = emit(rep, f"gate {a.n}", False)
        print(("PASSED" if ok else "NOT PASSED") + (" (dry run)" if a.dry_run else f"; stage is now {st.state['stage']}"))
        return 0 if ok else 1
    if a.cmd == "level":
        state.set_level(st, a.level)
        print(f"level {a.level}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
