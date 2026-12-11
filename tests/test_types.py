"""Study type definitions and loader. Run: python -m unittest -v tests.test_types"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)

from lc import checklist, plancheck, runs, state, types  # noqa: E402
from lc.util import Study, parse_entries, set_field, today  # noqa: E402

from test_checks import STEPS_OK, Base, prof, wcsv, wtxt  # noqa: E402

CORE = {
    "prediction": {"holdout", "leakage"},
    "causal": {"spec", "assumptions"},
    "experiment": {"randomization", "balance", "itt"},
    "measurement": {"independent_reference", "design_accuracy"},
    "synthesis": {"search", "screening"},
}


class TestTypes(unittest.TestCase):
    def test_all_types_load(self):
        self.assertEqual(types.names(), ["causal", "experiment", "measurement", "prediction", "synthesis"])
        for n in types.names():
            t = types.load(n)
            ids = [i["id"] for i in t["items"]]
            self.assertEqual(len(ids), len(set(ids)), n)
            for i in t["items"]:
                self.assertIn(i["tier"], types.TIERS)
                for e in i["evidence"]:
                    self.assertIn(e.split(":")[0], types.EVIDENCE)
        with self.assertRaises(KeyError):
            types.load("vibes")

    def test_each_type_has_core_and_fields(self):
        for n in types.names():
            t = types.load(n)
            self.assertTrue([i for i in t["items"] if i["tier"] == "core"], n)
            self.assertTrue(t["question_fields"], n)
            self.assertEqual(set(t["review"]), {"3", "4"})

    def test_each_type_has_briefer_methods(self):
        for n in types.names():
            prompts = types.load(n)["briefer_methods"]
            self.assertGreaterEqual(len(prompts), 3, n)
            self.assertTrue(all(isinstance(m, str) and m.strip() for m in prompts), n)
            for m in prompts:
                self.assertIn(f"- {m}", types.render_markdown(n))
        self.assertIn("held out", " ".join(types.load("prediction")["briefer_methods"]))

    def test_each_type_has_plan_run_and_review_guidance(self):
        for n in types.names():
            t = types.load(n)
            self.assertGreaterEqual(len(t["spec_fields"]), 3, n)
            self.assertTrue(all(q["field"] and q["hint"] for q in t["spec_fields"]), n)
            self.assertGreaterEqual(len(t["surprise_checks"]), 3, n)
            self.assertGreaterEqual(len(t["reviewer_focus"]), 3, n)
            self.assertTrue(t["follow_ups"].strip(), n)
            md = types.render_markdown(n)
            for q in t["spec_fields"]:
                self.assertIn(f"- {q['field']}: ", md)
            self.assertIn(f"Follow-ups: {t['follow_ups']}", md)
            self.assertGreaterEqual(len(t["figures"]), 3, n)
            g = t["reporting_guideline"]
            self.assertTrue(g["name"] and g["url"].startswith("https://"), n)
            self.assertIn(g["url"], md)

    def test_groups_fit_one_question(self):
        for n in types.names():
            counts = {}
            for i in types.load(n)["items"]:
                if i["tier"] != "core":
                    counts[i["group"]] = counts.get(i["group"], 0) + 1
            for g, c in counts.items():
                self.assertLessEqual(c, 4, f"{n}/{g}")

    def test_spec_core_items(self):
        for n, core in CORE.items():
            got = {i["id"] for i in types.load(n)["items"] if i["tier"] == "core"}
            self.assertEqual(got, core, n)

    def test_resolve(self):
        self.assertEqual(types.resolve("Causal inference"), "causal")
        self.assertEqual(types.resolve(" CAUSAL "), "causal")
        self.assertEqual(types.resolve("prediction"), "prediction")
        self.assertIsNone(types.resolve("vibes"))

    def test_study_type_from_question(self):
        tmp = tempfile.mkdtemp()
        try:
            subprocess.run(["git", "init", "-q"], cwd=tmp)
            state.init(tmp, level="full")
            st = Study(tmp)
            wtxt(st.p("question.md"), "**Q:** x\n**Study type:** Causal inference\n")
            self.assertEqual(types.study_type(st), "causal")
            wtxt(st.p("question.md"), "**Q:** x\n")
            self.assertIsNone(types.study_type(st))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_render_markdown(self):
        md = types.render_markdown("experiment")
        self.assertIn("Pre-registration", md)
        text = types.item(types.load("experiment"), "balance")["text"]
        self.assertIn(f"- C {text}", md)

    def test_render_marks_many_and_evidence(self):
        md = types.render_markdown("causal")
        self.assertTrue(md.startswith("### Causal inference"), md[:40])
        line = next(l for l in md.splitlines() if "(`assumptions`)" in l)
        self.assertIn("(one row each)", line)
        self.assertIn("[evidence: run]", line)
        md = types.render_markdown("prediction")
        self.assertIn("(`holdout`) [evidence: file | audit:K]", md)
        self.assertNotIn("one row each", next(l for l in md.splitlines() if "(`holdout`)" in l))

    def test_predates(self):
        for n in types.names():
            for i in types.load(n)["items"]:
                self.assertLessEqual(set(i.get("predates", ["run"])), set(types.PREDATES), (n, i["id"]))
                if "predates" in i:
                    self.assertIn("registration", i["evidence"], (n, i["id"]))
        syn = types.load("synthesis")
        for i in syn["items"]:
            if "registration" in i["evidence"]:
                self.assertIn("screening", i.get("predates", []), i["id"])

    def test_item_wording(self):
        self.assertEqual(types.item(types.load("experiment"), "balance")["text"],
                         "Baseline balance table (standardized differences)")
        m = types.load("measurement")
        ref = types.item(m, "independent_reference")
        self.assertEqual(ref["text"], "Reference data independent of any training or production data")
        self.assertEqual(set(ref["evidence"]), {"audit:K", "decision"})
        for k in ("3", "4"):
            self.assertIn("rests on a decision", m["review"][k])

    def test_template_example_parses(self):
        with open(os.path.join(os.path.dirname(HERE), "templates", "experiments.md"), encoding="utf-8") as f:
            text = f.read()
        fields = dict(re.findall(r"^- (\w+): (.*)$", text, re.M))
        self.assertEqual(types.resolve(fields["type"]), "causal")
        self.assertNotIn(" ", fields["checklist"])
        self.assertNotIn("spec_sha", fields)

    def test_cli_types(self):
        cli = os.path.join(SCRIPTS, "labcoat_cli.py")
        out = subprocess.run([sys.executable, cli, "types"], capture_output=True, text=True, cwd=tempfile.gettempdir()).stdout
        for n in types.names():
            self.assertIn(n, out)
        out = subprocess.run([sys.executable, cli, "types", "causal"], capture_output=True, text=True,
                             cwd=tempfile.gettempdir()).stdout
        t = types.load("causal")
        self.assertIn("Estimand", out)
        self.assertIn(t["items"][0]["text"], out)
        self.assertIn(t["review"]["3"], out)
        self.assertIn(t["review"]["4"], out)


class TestChecklist(Base):
    def setUp(self):
        super().setUp()
        wtxt(self.st.p("question.md"), "**Study type:** causal\n")
        wtxt(os.path.join(self.tmp, "experiments", "e001", "spec.md"), "spec\n")
        wtxt(self.st.p("experiments.md"), "## E-001 first\n- spec: experiments/e001/spec.md\n")
        self.path = checklist.path_for(self.st, "E-001")

    def raw(self, path=None):
        with open(path or self.path, "rb") as f:
            return f.read()

    def rows(self):
        return checklist.read(self.path)

    def test_create_core_and_recommended(self):
        checklist.create(self.st, "E-001", optional=["dag"])
        ids = {r["item"] for r in self.rows()}
        t = types.load("causal")
        want = {i["id"] for i in t["items"] if i["tier"] != "optional"} | {"dag"}
        self.assertEqual(ids, want)
        self.assertTrue({"spec", "assumptions"} <= ids)
        self.assertEqual({r["status"] for r in self.rows()}, {"planned"})
        f = parse_entries(self.st.p("experiments.md"))[0]["fields"]
        self.assertEqual(f["type"], "causal")
        self.assertIn("checklist", f)
        with self.assertRaises(SystemExit):
            checklist.create(self.st, "E-001")

    def test_decline_without_type_line_uses_study_type(self):
        checklist.create(self.st, "E-001")
        self.assertEqual(checklist.decline(self.st, "E-001", "placebo", "infeasible"), "D-001")

    def test_checklist_goes_next_to_the_spec(self):
        wtxt(os.path.join(self.tmp, "experiments", "E-002-loto-tile", "spec.md"), "spec\n")
        wtxt(self.st.p("experiments.md"), "## E-002 loto\n- spec: experiments/E-002-loto-tile/spec.md\n")
        path = checklist.create(self.st, "E-002")
        self.assertEqual(self.st.rel(path), os.path.join("experiments", "E-002-loto-tile", "checklist.csv"))

    def test_unknown_optional_refused(self):
        with self.assertRaises(SystemExit):
            checklist.create(self.st, "E-001", optional=["nope"])

    def test_type_override(self):
        checklist.create(self.st, "E-001", type_name="measurement")
        ids = {r["item"] for r in self.rows()}
        self.assertIn("independent_reference", ids)
        self.assertNotIn("spec", ids)
        self.assertEqual(parse_entries(self.st.p("experiments.md"))[0]["fields"]["type"], "measurement")

    def test_entry_type_used(self):
        wtxt(self.st.p("question.md"), "**Study type:** measurement\n")
        wtxt(self.st.p("experiments.md"), "## E-001 first\n- spec: experiments/e001/spec.md\n- type: causal\n")
        checklist.create(self.st, "E-001")
        ids = {r["item"] for r in self.rows()}
        self.assertIn("spec", ids)
        self.assertNotIn("independent_reference", ids)
        self.assertEqual(parse_entries(self.st.p("experiments.md"))[0]["fields"]["type"], "causal")

    def test_entry_type_label(self):
        wtxt(self.st.p("experiments.md"), "## E-001 first\n- spec: experiments/e001/spec.md\n"
                                          "- type: Descriptive / measurement\n")
        checklist.create(self.st, "E-001")
        self.assertIn("independent_reference", {r["item"] for r in self.rows()})
        self.assertEqual(parse_entries(self.st.p("experiments.md"))[0]["fields"]["type"], "measurement")
        checklist.decline(self.st, "E-001", "class_accuracy", "irrelevant")

    def test_unknown_type_exits(self):
        wtxt(self.st.p("experiments.md"), "## E-001 first\n- spec: experiments/e001/spec.md\n- type: vibes\n")
        with self.assertRaises(SystemExit) as cm:
            checklist.create(self.st, "E-001")
        self.assertIn("vibes", str(cm.exception))
        self.assertFalse(os.path.exists(self.path))
        with self.assertRaises(SystemExit) as cm:
            checklist.create(self.st, "E-001", type_name="Vibes")
        self.assertIn("Vibes", str(cm.exception))

    def test_register_missing_checklist_file(self):
        wtxt(self.st.p("experiments.md"), "## E-001 first\n- spec: experiments/e001/spec.md\n"
                                          "- checklist: experiments/e001/nope.csv\n")
        with self.assertRaises(SystemExit) as cm:
            state.register(self.st, "E-001")
        self.assertIn("nope.csv", str(cm.exception))
        self.assertNotIn("spec_sha", parse_entries(self.st.p("experiments.md"))[0]["fields"])

    def test_cli_help_instances(self):
        cli = os.path.join(SCRIPTS, "labcoat_cli.py")
        out = subprocess.run([sys.executable, cli, "--help"], capture_output=True, text=True, cwd=self.tmp).stdout
        self.assertIn("instance 1", out)
        self.assertIn("all instances", out)

    def test_decline_writes_decision(self):
        checklist.create(self.st, "E-001")
        self.assertEqual(checklist.decline(self.st, "E-001", "placebo", "infeasible"), "D-001")
        r = next(r for r in self.rows() if r["item"] == "placebo")
        self.assertEqual((r["status"], r["decision"]), ("declined", "D-001"))
        e = parse_entries(self.st.p("decisions.md"))[0]
        self.assertEqual(e["fields"]["reason"], "infeasible")
        self.assertTrue(e["fields"]["revisit-if"])
        self.assertEqual(e["fields"]["checklist-decline"], "E-001/placebo")
        self.assertEqual(e["title"].split(" ", 1)[1], "E-001 declines placebo")
        self.assertNotIn("S3", {c for c in state.check_state(self.st).codes()})

    def test_decline_core_refused(self):
        checklist.create(self.st, "E-001")
        before = self.raw()
        with self.assertRaises(SystemExit):
            checklist.decline(self.st, "E-001", "spec", "irrelevant")
        self.assertEqual(self.raw(), before)

    def test_bad_reason_refused(self):
        checklist.create(self.st, "E-001")
        with self.assertRaises(SystemExit):
            checklist.decline(self.st, "E-001", "placebo", "bored")

    def test_excel_saved_csv_reads(self):
        checklist.create(self.st, "E-001")
        rows = self.rows()
        raw = self.raw().replace(b"\n", b"\r\n")
        with open(self.path, "wb") as f:
            f.write(b"\xef\xbb\xbf" + raw)
        self.assertEqual(self.rows(), rows)

    def test_register_locks_rows(self):
        import hashlib
        import json
        checklist.create(self.st, "E-001")
        rows = self.rows()
        for r in rows:
            r["plan"] = "planned somehow"
        checklist.write(self.path, rows)
        state.register(self.st, "E-001")
        lock = os.path.join(os.path.dirname(self.path), "checklist.lock.json")
        with open(lock, encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual(len(d["rows"]), len(rows))
        self.assertEqual(d["date"], today())
        self.assertIn("assumptions#1", d["rows"])
        want = hashlib.sha256(b"spec||planned|planned somehow|").hexdigest()[:12]
        self.assertEqual(d["rows"]["spec#"], want)
        rows = self.rows()
        rows[0]["plan"] = "changed"
        checklist.write(self.path, rows)
        checklist.lock(self.st, "E-001")
        with open(lock, encoding="utf-8") as f:
            d2 = json.load(f)
        self.assertNotEqual(d2["rows"]["spec#"], want)

    def test_decline_twice_refused(self):
        checklist.create(self.st, "E-001")
        checklist.decline(self.st, "E-001", "placebo", "infeasible")
        before, dec = self.raw(), self.raw(self.st.p("decisions.md"))
        with self.assertRaises(SystemExit):
            checklist.decline(self.st, "E-001", "placebo", "limitation")
        self.assertEqual(self.raw(), before)
        self.assertEqual(self.raw(self.st.p("decisions.md")), dec)

    def test_add_after_registration_dated(self):
        checklist.create(self.st, "E-001")
        state.register(self.st, "E-001")
        checklist.add(self.st, "E-001", "robustness", "drop 2020")
        r = [r for r in self.rows() if r["item"] == "robustness" and r["instance"] == "drop 2020"]
        self.assertEqual(r[0]["added"], today())

    def test_limitations(self):
        checklist.create(self.st, "E-001")
        checklist.decline(self.st, "E-001", "placebo", "limitation")
        self.assertIn(types.item(types.load("causal"), "placebo")["text"], checklist.limitations(self.st))


def _git(root, *args, env=None):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=env)


class TestPlanCheck(Base):
    """A causal study: E-001 registered, done, one committed run, D-001 logged."""

    def setUp(self):
        super().setUp()
        _git(self.tmp, "config", "user.email", "t@example.com")
        _git(self.tmp, "config", "user.name", "t")
        wtxt(self.st.p("question.md"), "**Study type:** causal\n")
        wtxt(os.path.join(self.exp, "spec.md"), "spec\n")
        wtxt(self.st.p("experiments.md"), "## E-001 first\n- spec: experiments/e001/spec.md\n- status: running\n")
        wtxt(self.st.p("decisions.md"), "# Decision log\n\n## D-001 clustering\n- decision: cluster by county\n"
                                        "- revisit-if: never\n")
        self.path = checklist.path_for(self.st, "E-001")
        checklist.create(self.st, "E-001")
        rows = checklist.read(self.path)
        for r in rows:
            r["plan"] = f"do {r['item']}"
        checklist.write(self.path, rows)
        state.register(self.st, "E-001")
        _git(self.tmp, "add", "-A")
        _git(self.tmp, "commit", "-qm", "study")
        self.run_rec = runs.run(self.st, [sys.executable, "-c", "pass"], experiment="E-001", outputs=[], cwd=self.tmp)
        self.rid = self.run_rec["id"]
        t = types.load("causal")
        rows = checklist.read(self.path)
        for r in rows:
            ev = types.item(t, r["item"])["evidence"]
            r["evidence"] = self.rid + (";D-001" if "decision" in ev else "")
        checklist.write(self.path, rows)
        self.set_status("done")

    def set_status(self, status):
        set_field(self.st.p("experiments.md"), "E-001", "status", status)

    def edit(self, item, **kw):
        rows = checklist.read(self.path)
        for r in rows:
            if r["item"] == item:
                r.update(kw)
        checklist.write(self.path, rows)

    def check(self, **kw):
        return plancheck.check(self.st, **kw)

    def add_decision(self, did, title, extra=""):
        with open(self.st.p("decisions.md"), "a", encoding="utf-8") as f:
            f.write(f"\n## {did} {title}\n- decision: x\n- revisit-if: never\n{extra}")

    def msgs(self, rep, code):
        return [m for _s, c, m in rep.items if c == code]

    def test_clean_passes(self):
        rep = self.check()
        self.assertEqual(rep.errors, [], rep.render("plan"))
        self.assertEqual(rep.warnings, [], rep.render("plan"))

    def test_missing_plan_P1(self):
        self.edit("placebo", plan="")
        self.assertIn("P1", self.check().codes())

    def test_core_declined_P1(self):
        self.edit("spec", status="declined", decision="D-001")
        rep = self.check()
        self.assertTrue(any("spec" in m for m in self.msgs(rep, "P1")))

    def test_missing_recommended_row_P1(self):
        checklist.write(self.path, [r for r in checklist.read(self.path) if r["item"] != "placebo"])
        rep = self.check()
        self.assertTrue(any("placebo" in m for m in self.msgs(rep, "P1")))

    def test_type_changed_P1(self):
        set_field(self.st.p("experiments.md"), "E-001", "type", "experiment")
        rep = self.check()
        self.assertTrue(any("causal" in m and "experiment" in m for m in self.msgs(rep, "P1")), rep.render("p"))

    def test_decline_without_decision_P2(self):
        self.edit("placebo", status="declined", decision="")
        self.assertIn("P2", self.check().codes())
        self.edit("placebo", status="declined", decision="D-777")
        self.assertIn("P2", self.check().codes())
        self.add_decision("D-002", "E-001 declines placebo", "- checklist-decline: E-001/placebo\n")
        self.edit("placebo", status="declined", decision="D-002")
        self.assertNotIn("P2", self.check().codes())

    def test_decline_decision_must_match_P2(self):
        self.edit("placebo", status="declined", decision="D-001")
        self.assertTrue(any("placebo" in m and "D-001" in m for m in self.msgs(self.check(), "P2")))
        self.add_decision("D-002", "E-001 declines multiple_testing", "- checklist-decline: E-001/multiple_testing\n")
        self.edit("placebo", decision="D-002")
        self.assertTrue(any("placebo" in m and "D-002" in m for m in self.msgs(self.check(), "P2")))
        self.add_decision("D-003", "E-002 declines placebo", "- checklist-decline: E-002/placebo\n")
        self.edit("placebo", decision="D-003")
        self.assertIn("P2", self.check().codes())
        self.add_decision("D-004", "E-001 declines placebo", "- checklist-decline: E-001/placebo\n")
        self.edit("placebo", decision="D-004")
        self.assertNotIn("P2", self.check().codes())

    def test_decline_decision_is_not_evidence_P4(self):
        self.add_decision("D-002", "E-001 declines dag", "- checklist-decline: E-001/dag\n")
        self.edit("clustered_se", evidence=f"{self.rid};D-002")
        msgs = self.msgs(self.check(), "P4")
        self.assertTrue(any("D-002" in m and "decline" in m for m in msgs), msgs)
        self.assertTrue(plancheck.resolve(self.st, "E-001", "D-002")[1])

    def test_late_decision_warns_P4(self):
        wtxt(self.st.p("decisions.md"), "# Decision log\n\n## D-001 2999-01-01 clustering\n- decision: cluster\n"
                                        "- revisit-if: never\n")
        rep = self.check()
        self.assertEqual(rep.errors, [], rep.render("p"))
        self.assertTrue(any("D-001" in m and "after" in m for _s, c, m in rep.warnings if c == "P4"), rep.render("p"))
        wtxt(self.st.p("decisions.md"), "# Decision log\n\n## D-001 2000-01-01 clustering\n- decision: cluster\n"
                                        "- revisit-if: never\n")
        self.assertEqual(self.check().warnings, [])

    def test_no_evidence_P3(self):
        self.edit("placebo", evidence=" ; ")
        self.assertIn("P3", self.check().codes())
        self.set_status("running")
        self.assertFalse(any("no evidence" in m for m in self.msgs(self.check(), "P3")))

    def test_unfinished_experiment_P3(self):
        self.set_status("running")
        self.assertTrue(any("E-001 is still running" in m and "mark it done, exploratory or abandoned" in m
                            for m in self.msgs(self.check(), "P3")))
        self.assertNotIn("P3", self.check(stage=3).codes())
        self.assertNotIn("P3", self.check(require_done=False).codes())
        for s in ("exploratory", "abandoned"):
            self.set_status(s)
            self.assertNotIn("P3", self.check().codes())

    def test_many_placeholder_P1(self):
        self.edit("assumptions", plan="<one row per assumption>")
        msgs = self.msgs(self.check(), "P1")
        self.assertTrue(any("assumptions" in m and "--add assumptions" in m for m in msgs), msgs)
        self.edit("assumptions", plan="")
        self.assertTrue(any("--add assumptions" in m for m in self.msgs(self.check(), "P1")))
        self.edit("assumptions", plan="parallel trends: event study leads")
        self.assertFalse(any("assumptions" in m for m in self.msgs(self.check(), "P1")))
        self.edit("assumptions", plan="<one row per assumption>")
        checklist.add(self.st, "E-001", "assumptions", "parallel trends")
        self.assertFalse(any("--add assumptions" in m for m in self.msgs(self.check(), "P1")))

    def test_label_type_passes_P1(self):
        set_field(self.st.p("experiments.md"), "E-001", "type", "Causal inference")
        rep = self.check()
        self.assertEqual(self.msgs(rep, "P1"), [], rep.render("p"))
        self.assertEqual(rep.errors, [], rep.render("p"))

    def test_bad_evidence_P4(self):
        bad = dict(self.run_rec, id="RUN-failed", exit=1)
        with open(self.st.p("runs", "RUN-failed.json"), "w", encoding="utf-8") as f:
            json.dump(bad, f)
        dirty = dict(self.run_rec, id="RUN-dirty", git=dict(self.run_rec["git"], dirty=True))
        with open(self.st.p("runs", "RUN-dirty.json"), "w", encoding="utf-8") as f:
            json.dump(dirty, f)
        wtxt(os.path.join(self.tmp, "notes.txt"), "uncommitted\n")
        wtxt(os.path.join(self.tmp, "results", "est.csv"), "x\n1\n")
        with open(self.st.p("sources.json"), "w", encoding="utf-8") as f:
            json.dump({"est": {"path": "results/est.csv"}}, f)
        self.assertIsNone(plancheck.resolve(self.st, "E-001", self.rid)[1])
        for tok, kind in (("RUN-nope", "run"), ("RUN-failed", "run"), ("RUN-dirty", "run"), ("D-999", "decision"),
                          ("notes.txt", "file"), ("est", "source")):
            k, prob = plancheck.resolve(self.st, "E-001", tok)
            self.assertEqual(k, kind, tok)
            self.assertTrue(prob, tok)
            self.edit("placebo", evidence=tok)
            rep = self.check()
            self.assertTrue(any(tok in m for m in self.msgs(rep, "P4")), (tok, rep.render("p")))
            self.assertTrue(rep.errors)

    def test_run_of_other_experiment_warns_P4(self):
        other = dict(self.run_rec, id="RUN-other", experiment="E-009")
        with open(self.st.p("runs", "RUN-other.json"), "w", encoding="utf-8") as f:
            json.dump(other, f)
        self.edit("placebo", evidence="RUN-other")
        rep = self.check()
        self.assertEqual(rep.errors, [], rep.render("p"))
        self.assertTrue(any("E-009" in m for _s, c, m in rep.warnings if c == "P4"))

    def test_uses_runs_from_declared_at_registration(self):
        with open(self.st.p("experiments.md"), "a", encoding="utf-8") as f:
            f.write("\n## E-002 shared baselines\n- spec: experiments/e001/spec.md\n- status: done\n")
        other = dict(self.run_rec, id="RUN-other", experiment="E-002")
        with open(self.st.p("runs", "RUN-other.json"), "w", encoding="utf-8") as f:
            json.dump(other, f)
        self.edit("placebo", evidence="RUN-other")
        warn = [m for _s, c, m in self.check().warnings if c == "P4"]
        self.assertTrue(any("uses-runs-from: E-002" in m for m in warn), warn)
        # declared after registration: P5, and the run is still not accepted
        set_field(self.st.p("experiments.md"), "E-001", "uses-runs-from", "E-002")
        rep = self.check()
        self.assertTrue(any("uses-runs-from" in m for _s, c, m in rep.errors if c == "P5"), rep.render("p"))
        self.assertIn("P4", [c for _s, c, _m in rep.warnings])
        # locked at registration: accepted, clean even at strict
        state.register(self.st, "E-001")
        rep = self.check(level="strict")
        self.assertEqual(rep.errors, [], rep.render("p"))
        with open(os.path.join(os.path.dirname(self.path), "checklist.lock.json")) as fh:
            lock = json.load(fh)
        self.assertEqual(lock["uses_runs_from"], ["E-002"])
        # a run of an experiment not declared still warns
        third = dict(self.run_rec, id="RUN-third", experiment="E-009")
        with open(self.st.p("runs", "RUN-third.json"), "w", encoding="utf-8") as f:
            json.dump(third, f)
        self.edit("placebo", evidence="RUN-third")
        self.assertTrue(any("E-009" in m for _s, c, m in self.check().warnings if c == "P4"))

    def test_register_refuses_bad_uses_runs_from(self):
        for bad in ("E-404", "E-001"):
            set_field(self.st.p("experiments.md"), "E-001", "uses-runs-from", bad)
            with self.assertRaises(SystemExit):
                state.register(self.st, "E-001")

    def test_audit_M_T_need_their_section(self):
        wtxt(os.path.join(self.exp, "contract.json"), json.dumps({"splits": "splits.csv"}))
        set_field(self.st.p("experiments.md"), "E-001", "contract", "experiments/e001/contract.json")
        os.makedirs(self.st.p("audits"), exist_ok=True)
        with open(self.st.p("audits", "E-001.json"), "w", encoding="utf-8") as f:
            json.dump({"experiment": "E-001", "errors": 0, "warnings": 0, "items": []}, f)
        self.assertIsNone(plancheck.resolve(self.st, "E-001", "audit:K")[1])
        self.assertIn("inputs", plancheck.resolve(self.st, "E-001", "audit:M")[1])
        self.assertIn("series", plancheck.resolve(self.st, "E-001", "audit:T")[1])
        wtxt(os.path.join(self.exp, "contract.json"), json.dumps({"inputs": "m", "series": [{"file": "s.csv"}]}))
        self.assertIsNone(plancheck.resolve(self.st, "E-001", "audit:M")[1])
        self.assertIsNone(plancheck.resolve(self.st, "E-001", "audit:T")[1])

    def test_audit_K_requires_splits(self):
        wtxt(os.path.join(self.exp, "contract.json"), json.dumps({"holdout": {"type": "random"}}))
        set_field(self.st.p("experiments.md"), "E-001", "contract", "experiments/e001/contract.json")
        os.makedirs(self.st.p("audits"), exist_ok=True)
        with open(self.st.p("audits", "E-001.json"), "w", encoding="utf-8") as f:
            json.dump({"experiment": "E-001", "errors": 0, "warnings": 0, "items": []}, f)
        prob = plancheck.resolve(self.st, "E-001", "audit:K")[1]
        self.assertIn("audit:K requires a splits file", prob)
        self.assertNotIn("checked nothing", prob)

    def test_registration_predates_screening(self):
        rows = [{"key": f"k{i}", "title": f"t{i}", "decision": "exclude", "date": d}
                for i, d in enumerate(("2025-03-01", "", "2025-01-01"))]
        wcsv(self.st.p("screening.csv"), rows, cols=["key", "title", "decision", "date"])
        item = types.item(types.load("synthesis"), "protocol")
        late = "https://osf.io/abc (registered 2025-02-01)"
        prob = plancheck.resolve(self.st, "E-001", late, item)[1]
        self.assertIn("screening", prob)
        self.assertIn("2025-01-01", prob)
        self.assertIsNone(plancheck.resolve(self.st, "E-001", late)[1])  # default: before the first run only
        self.assertIsNone(plancheck.resolve(self.st, "E-001", "https://osf.io/abc (registered 2024-12-31)", item)[1])
        prob = plancheck.resolve(self.st, "E-001", "experiments/e001/spec.md", item)[1]
        self.assertIn("screening", prob)
        os.remove(self.st.p("screening.csv"))
        self.assertIsNone(plancheck.resolve(self.st, "E-001", late, item)[1])  # no screening: the run dates it

    def test_registration_file_rewritten_after_run_P4(self):
        rows = checklist.read(self.path)
        rows.append({"item": "preregistration", "instance": "", "tier": "optional", "status": "planned",
                     "plan": "spec", "decision": "", "added": "", "evidence": "experiments/e001/spec.md"})
        checklist.write(self.path, rows)
        self.assertNotIn("P4", self.check().codes())
        wtxt(os.path.join(self.exp, "spec.md"), "rewritten after the results\n")
        _git(self.tmp, "add", "experiments/e001/spec.md")
        _git(self.tmp, "commit", "-qm", "late", "--date=2090-01-01T00:00:00", env=dict(
            os.environ, GIT_COMMITTER_DATE="2090-01-01T00:00:00"))
        msgs = self.msgs(self.check(), "P4")
        self.assertTrue(any("spec.md" in m and "last committed after" in m for m in msgs), msgs)

    def test_directory_is_not_file_evidence_P4(self):
        _git(self.tmp, "add", "-A")
        _git(self.tmp, "commit", "-qm", "clean tree, so only the directory check can fail")
        self.assertEqual(plancheck.resolve(self.st, "E-001", "experiments/e001/spec.md"), ("file", None))
        for tok in (".", "experiments/e001", "experiments"):
            k, prob = plancheck.resolve(self.st, "E-001", tok)
            self.assertEqual(k, "file", tok)
            self.assertTrue(prob, tok)
        rows = checklist.read(self.path)
        rows.append({"item": "dag", "instance": "", "tier": "optional", "status": "planned", "plan": "draw",
                     "decision": "", "added": today(), "evidence": "experiments/e001"})
        checklist.write(self.path, rows)
        self.assertTrue(any("experiments/e001" in m for m in self.msgs(self.check(), "P4")))
        self.edit("dag", evidence=".")
        self.assertTrue(any("evidence ." in m for m in self.msgs(self.check(), "P4")))

    def test_missing_lock_P5(self):
        lock = os.path.join(os.path.dirname(self.path), "checklist.lock.json")
        os.remove(lock)
        self.assertIn("P5", [c for _s, c, _m in self.check().errors])
        self.set_status("running")
        self.assertIn("P5", [c for _s, c, _m in self.check(stage=3).errors])
        wtxt(lock, "{not json")
        self.assertIn("P5", [c for _s, c, _m in self.check(stage=3).errors])

    def test_registration_dated_by_cited_untagged_run(self):
        os.remove(self.st.p("runs", self.rid + ".json"))
        other = dict(self.run_rec, id="RUN-other", experiment="E-009")
        with open(self.st.p("runs", "RUN-other.json"), "w", encoding="utf-8") as f:
            json.dump(other, f)
        rows = checklist.read(self.path)
        for r in rows:
            r["evidence"] = r["evidence"].replace(self.rid, "RUN-other")
        rows.append({"item": "preregistration", "instance": "", "tier": "optional", "status": "planned",
                     "plan": "OSF", "decision": "", "added": "",
                     "evidence": "https://osf.io/abc (registered 2090-01-01)"})
        checklist.write(self.path, rows)
        rep = self.check()
        self.assertTrue(any("preregistration" in m for m in self.msgs(rep, "P4")), rep.render("p"))
        self.assertFalse([e for e in rep.errors if "preregistration" not in e[2]], rep.render("p"))
        self.edit("preregistration", evidence="https://osf.io/abc (registered 2020-01-01)")
        self.assertEqual(self.check().errors, [])

    def test_registration_done_without_runs_P4(self):
        os.remove(self.st.p("runs", self.rid + ".json"))
        tok = "https://osf.io/abc (registered 2020-01-01)"
        self.assertIn("no run", plancheck.resolve(self.st, "E-001", tok)[1])
        self.set_status("running")
        self.assertIsNone(plancheck.resolve(self.st, "E-001", tok)[1])

    def test_wrong_kind_P4(self):
        self.edit("placebo", evidence="D-001")
        rep = self.check()
        self.assertTrue(any("placebo" in m for m in self.msgs(rep, "P4")))

    def test_messy_evidence_cell(self):
        self.edit("clustered_se", evidence=f" {self.rid} ; ;D-001;")
        rep = self.check()
        self.assertNotIn("P3", rep.codes())
        self.assertNotIn("P4", rep.codes())

    def test_registration_must_predate(self):
        rows = checklist.read(self.path)
        rows.append({"item": "preregistration", "instance": "", "tier": "optional", "status": "planned",
                     "plan": "OSF", "decision": "", "added": "",
                     "evidence": "https://osf.io/abc (registered 2999-01-01)"})
        checklist.write(self.path, rows)
        rep = self.check()
        self.assertTrue(any("preregistration" in m for m in self.msgs(rep, "P4")), rep.render("p"))
        self.edit("preregistration", evidence="https://osf.io/abc (registered 2020-01-01)")
        self.assertNotIn("P4", self.check().codes())
        self.edit("preregistration", evidence="https://osf.io/abc")
        self.assertIn("P4", self.check().codes())

    def test_registration_file_first_commit(self):
        rows = checklist.read(self.path)
        rows.append({"item": "preregistration", "instance": "", "tier": "optional", "status": "planned",
                     "plan": "spec", "decision": "", "added": "", "evidence": "experiments/e001/spec.md"})
        checklist.write(self.path, rows)
        k, prob = plancheck.resolve(self.st, "E-001", "experiments/e001/spec.md",
                                    types.item(types.load("causal"), "preregistration"))
        self.assertEqual(k, "file")
        self.assertIsNone(prob)  # committed today; the run is today too, so not later than the run
        rep = self.check()
        self.assertNotIn("P4", rep.codes(), rep.render("p"))
        wtxt(os.path.join(self.tmp, "late.md"), "registered late\n")
        _git(self.tmp, "add", "late.md")
        _git(self.tmp, "commit", "-qm", "late", "--date=2090-01-01T00:00:00", env=dict(
            os.environ, GIT_COMMITTER_DATE="2090-01-01T00:00:00"))
        self.edit("preregistration", evidence="late.md")
        self.assertTrue(any("late.md" in m and "last committed after" in m for m in self.msgs(self.check(), "P4")))

    def test_locked_row_changed_P5(self):
        self.set_status("running")
        self.edit("placebo", plan="something else")
        rep = self.check()
        self.assertIn("P5", [c for _s, c, _m in rep.warnings])
        self.assertNotIn("P5", [c for _s, c, _m in rep.errors])
        self.set_status("done")
        self.assertIn("P5", [c for _s, c, _m in self.check().errors])
        self.add_decision("D-002", "E-001 declines placebo", "- checklist-decline: E-001/placebo\n")
        self.edit("placebo", plan="do placebo", status="declined", decision="D-002")
        rep = self.check(level="strict")  # a logged decline is disclosed, never blocks
        self.assertIn("P5", [c for _s, c, _m in rep.disclosures])
        self.assertNotIn("P5", rep.codes(), rep.render("p"))
        self.edit("placebo", status="planned", decision="")
        rows = checklist.read(self.path)
        rows.append({"item": "robustness", "instance": "drop 2020", "tier": "recommended", "status": "planned",
                     "plan": "drop", "decision": "", "added": today(), "evidence": self.rid})
        checklist.write(self.path, rows)
        rep = self.check()
        self.assertNotIn("P5", rep.codes(), rep.render("p"))
        checklist.write(self.path, [r for r in checklist.read(self.path) if r["item"] != "multiple_testing"])
        self.assertIn("P5", [c for _s, c, _m in self.check().errors])

    def test_stage3_skips_P3_P4(self):
        self.edit("placebo", evidence="")
        self.edit("spec", evidence="RUN-nope")
        rep = self.check(stage=3)
        self.assertNotIn("P3", rep.codes())
        self.assertNotIn("P4", rep.codes())
        self.assertIn("P3", self.check(stage=4).codes())

    def test_audit_family(self):
        wtxt(os.path.join(self.exp, "contract.json"), json.dumps({"splits": "splits.csv", "pipelines": [{"name": "m", "steps": []}]}))
        set_field(self.st.p("experiments.md"), "E-001", "contract", "experiments/e001/contract.json")
        os.makedirs(self.st.p("audits"), exist_ok=True)
        with open(self.st.p("audits", "E-001.json"), "w", encoding="utf-8") as f:
            json.dump({"experiment": "E-001", "errors": 1, "warnings": 0,
                       "items": [{"severity": "ERROR", "code": "K1", "message": "overlap"}]}, f)
        self.assertEqual(plancheck.resolve(self.st, "E-001", "audit:K")[0], "audit")
        self.assertTrue(plancheck.resolve(self.st, "E-001", "audit:K")[1])
        self.assertIsNone(plancheck.resolve(self.st, "E-001", "audit:D")[1])
        wtxt(os.path.join(self.exp, "contract.json"), json.dumps({"holdout": {"type": "random"}}))
        self.assertTrue(plancheck.resolve(self.st, "E-001", "audit:D")[1])

    def test_rule_family(self):
        self.assertEqual(plancheck.resolve(self.st, "E-001", "rule:L")[0], "rule")
        self.assertTrue(plancheck.resolve(self.st, "E-001", "rule:L")[1])  # empty screening fails L1
        self.assertTrue(plancheck.resolve(self.st, "E-001", "rule:X")[1])

    def test_mixed_study(self):
        wtxt(self.st.p("question.md"), "**Study type:** measurement\n")
        with open(self.st.p("experiments.md"), "a", encoding="utf-8") as f:
            f.write("\n## E-002 causal one\n- status: running\n\n## E-003 measurement one\n- status: running\n")
        checklist.create(self.st, "E-002", type_name="causal")
        checklist.create(self.st, "E-003")
        for eid in ("E-002", "E-003"):
            p = checklist.path_for(self.st, eid)
            rows = checklist.read(p)
            for r in rows:
                r["plan"] = "x"
            checklist.write(p, rows)
        rep = self.check(stage=3)
        self.assertEqual(rep.errors, [], rep.render("p"))
        self.assertIn("independent_reference", {r["item"] for r in checklist.read(checklist.path_for(self.st, "E-003"))})
        p2 = checklist.path_for(self.st, "E-002")
        checklist.write(p2, [r for r in checklist.read(p2) if r["item"] != "spec"])
        rep = self.check(stage=3)
        self.assertTrue(any("E-002" in m and "spec" in m for m in self.msgs(rep, "P1")), rep.render("p"))
        self.assertFalse(any("E-003" in m for m in self.msgs(rep, "P1")))
        self.assertEqual(self.check(eid="E-003", stage=3).errors, [])

    def test_cli_check_plan(self):
        cli = os.path.join(SCRIPTS, "labcoat_cli.py")
        r = subprocess.run([sys.executable, cli, "check", "plan", "--experiment", "E-001"], capture_output=True,
                           text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.edit("placebo", evidence="")
        r = subprocess.run([sys.executable, cli, "check", "plan", "--experiment", "E-001"], capture_output=True,
                           text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("P3", r.stdout)

    def test_no_checklist_unaffected(self):
        wtxt(self.st.p("experiments.md"), "## E-001 first\n- spec: experiments/e001/spec.md\n- status: done\n")
        self.assertEqual(self.check().items, [])


class TestGates(Base):
    def setUp(self):
        super().setUp()
        _git(self.tmp, "config", "user.email", "t@example.com")
        _git(self.tmp, "config", "user.name", "t")

    def question(self, extra, typed=True):
        head = "**Q:** does it work?\n\n" + extra + "\n\n## Hypotheses\n\n- H1: yes\n  - wrong if: effect is zero\n"
        wtxt(self.st.p("question.md"), head)

    def g1(self):
        return [m for _s, c, m in state.gate_checks(self.st, 1).items if c == "G1"]

    def reg(self, extra="", status="running"):
        wtxt(os.path.join(self.exp, "spec.md"), "spec\n")
        wtxt(self.st.p("design.md"), "# Design brief\n\n## Hypotheses\n- H1: x\n")
        wtxt(self.st.p("experiments.md"),
             f"## E-001 first\n- spec: experiments/e001/spec.md\n- status: {status}\n{extra}")

    def g3(self):
        return [m for _s, c, m in state.gate_checks(self.st, 3).items if c == "G3"]

    def test_g1_typed_fields(self):
        t = types.load("experiment")
        txt = "".join(f"**{q['field']}:** filled\n" for q in t["question_fields"])
        self.question("**Study type:** experiment\n" + txt)
        self.assertEqual(self.g1(), [])
        txt = txt.replace("**Primary outcome:** filled", "**Primary outcome:** <outcome>")
        self.question("**Study type:** experiment\n" + txt)
        self.assertTrue(any("Primary outcome" in m for m in self.g1()), self.g1())

    def test_gates_disclose_acks_and_replication_lists_them(self):
        self.question("**Study type:** causal")
        self.reg()
        wtxt(self.st.p("decisions.md"), "# Decision log\n\n## D-031 B2 missing by design\n- decision: x\n")
        with open(self.st.p("config.json")) as fh:
            cfg = json.load(fh)
        cfg["ack"] = {"D4:B2_09": "D-031", "D4:B3_01": "D-999"}
        wtxt(self.st.p("config.json"), json.dumps(cfg))
        self.st = Study(self.tmp)
        for n in (4, 6):
            rep = state.gate_checks(self.st, n)
            acks = [m for s, c, m in rep.items if c == "ACK"]
            self.assertEqual(acks, ["D4:B2_09 acknowledged by D-031"], rep.render("g"))  # D-999 does not exist
            self.assertTrue(all(s == "DISCLOSED" for s, c, _m in rep.items if c == "ACK"))
        self.assertFalse([i for i in state.gate_checks(self.st, 3).items if i[1] == "ACK"])
        with open(runs.package(self.st)) as fh:
            text = fh.read()
        self.assertIn("## Documented deviations", text)
        self.assertIn("- [ACK] D4:B2_09 acknowledged by D-031", text)

    def test_g1_unknown_type(self):
        self.question("**Study type:** vibes")
        self.assertTrue(any("causal" in m for m in self.g1()), self.g1())

    def test_g1_legacy(self):
        self.question("**Holdout type:** random")
        self.assertEqual(self.g1(), [])
        self.question("")
        self.assertTrue(any("holdout" in m for m in self.g1()))

    def test_g3_typed_needs_checklist(self):
        self.question("**Study type:** causal")
        self.reg()
        state.register(self.st, "E-001")
        self.assertTrue(any("checklist" in m for m in self.g3()), self.g3())

    def test_g3_typed_no_contract_needed(self):
        self.question("**Study type:** causal")
        self.reg()
        checklist.create(self.st, "E-001")
        state.register(self.st, "E-001")
        self.assertFalse(any("contract" in m for m in self.g3()), self.g3())
        self.assertFalse(checklist._row(types.item(types.load("causal"), "spec"))["evidence"])

    def _typed_checklist(self, typ):
        self.question(f"**Study type:** {typ}")
        self.reg()
        checklist.create(self.st, "E-001")
        return checklist.path_for(self.st, "E-001")

    def test_fresh_checklist_evidence_empty(self):
        path = self._typed_checklist("prediction")
        self.assertTrue(checklist.read(path))
        self.assertEqual({r["evidence"] for r in checklist.read(path)}, {""})

    def test_g3_audit_item_needs_contract(self):
        self._typed_checklist("prediction")
        state.register(self.st, "E-001")
        self.assertTrue(any("planned audit item" in m for m in self.g3()), self.g3())
        set_field(self.st.p("experiments.md"), "E-001", "contract", "experiments/e001/contract.json")
        self.assertFalse(any("contract" in m for m in self.g3()), self.g3())

    def test_g3_missing_checklist_file(self):
        self.question("**Study type:** causal")
        self.reg("- checklist: experiments/e001/nope.csv\n- spec_sha: abc\n")
        self.assertTrue(any("is missing" in m for m in self.g3()), self.g3())

    def test_g3_unknown_experiment_type(self):
        self.question("**Study type:** causal")
        self.reg("- type: vibes\n- checklist: experiments/e001/checklist.csv\n")
        wtxt(os.path.join(self.exp, "checklist.csv"), "item,instance,tier,status,plan,decision,evidence,added\n")
        state.register(self.st, "E-001")
        self.assertTrue(any("vibes" in m for m in self.g3()), self.g3())

    def test_g3_unknown_item_reported(self):
        path = self._typed_checklist("causal")
        rows = checklist.read(path)
        rows.append({"item": "bogus", "status": "planned", "plan": "x"})
        checklist.write(path, rows)
        state.register(self.st, "E-001")
        rep = state.gate_checks(self.st, 3)
        self.assertTrue(any(c == "P1" and "bogus" in m for _s, c, m in rep.items), rep.items)

    def test_p5_in_gate5_once(self):
        path = self._typed_checklist("causal")
        rows = checklist.read(path)
        for r in rows:
            r["plan"] = "do it"
        checklist.write(path, rows)
        state.register(self.st, "E-001")
        set_field(self.st.p("experiments.md"), "E-001", "status", "done")
        rows = checklist.read(path)
        rows[0]["plan"] = "changed after registration"
        checklist.write(path, rows)
        self.assertIn("P5", state.gate_checks(self.st, 5).codes())
        for n in (4, 6):
            p5 = [i for i in state.gate_checks(self.st, n).items if i[1] == "P5"]
            self.assertEqual(len(p5), len(set(p5)), p5)
            self.assertTrue(p5)

    def test_g3_legacy_warns(self):
        self.question("**Holdout type:** random")
        self.reg("- contract: experiments/e001/contract.json\n")
        self.write_contract()
        state.register(self.st, "E-001")
        rep = state.gate_checks(self.st, 3)
        self.assertEqual([m for _s, c, m in rep.items if c == "G3" and _s == "ERROR"], [])
        self.assertTrue(any("lc checklist" in m for s, c, m in rep.items if s == "WARNING"), rep.items)

    def test_g4_runs_plancheck(self):
        self.question("**Study type:** causal")
        self.reg()
        checklist.create(self.st, "E-001")
        path = checklist.path_for(self.st, "E-001")
        rows = checklist.read(path)
        for r in rows:
            r["plan"] = "do it"
        checklist.write(path, rows)
        state.register(self.st, "E-001")
        set_field(self.st.p("experiments.md"), "E-001", "status", "done")
        rep = state.gate_checks(self.st, 4)
        self.assertIn("P3", rep.codes())

    def _registered(self, typ, status):
        path = self._typed_checklist(typ)
        rows = checklist.read(path)
        for r in rows:
            r["plan"] = "do it"
        checklist.write(path, rows)
        state.register(self.st, "E-001")
        set_field(self.st.p("experiments.md"), "E-001", "status", status)

    def test_g3_label_experiment_type(self):
        self._registered("causal", "running")
        set_field(self.st.p("experiments.md"), "E-001", "type", "Causal inference")
        rep = state.gate_checks(self.st, 3)
        self.assertFalse([m for _s, c, m in rep.errors if c in ("G3", "P1")], rep.render("g3"))

    def test_g4_g6_unfinished_experiment(self):
        self._registered("causal", "running")
        want = "E-001 is still running: mark it done, exploratory or abandoned"
        for n in (4, 6):
            msgs = [m for _s, c, m in state.gate_checks(self.st, n).errors if c == f"G{n}"]
            self.assertIn(want, msgs, n)
        set_field(self.st.p("experiments.md"), "E-001", "status", "exploratory")
        self.assertFalse([m for _s, c, m in state.gate_checks(self.st, 4).items if c == "G4"])

    def test_audit_without_contract(self):
        self.question("**Study type:** causal")
        self.reg()
        path = checklist.path_for(self.st, "E-001")
        checklist.create(self.st, "E-001")
        rows = checklist.read(path)
        for r in rows:
            r["plan"] = f"do {r['item']}"
        checklist.write(path, rows)
        state.register(self.st, "E-001")
        cli = os.path.join(SCRIPTS, "labcoat_cli.py")
        r = subprocess.run([sys.executable, cli, "audit", "E-001"], cwd=self.tmp, capture_output=True, text=True)
        out = os.path.join(self.tmp, "labcoat", "audits", "E-001.json")
        self.assertTrue(os.path.exists(out), r.stdout + r.stderr)
        with open(out, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["errors"], 0)


FLOWS = {
    # type: (needs a contract, declined items, evidence by item; anything else gets the run id)
    "prediction": (True, ["inputs"], {"holdout": "audit:K", "leakage": "audit:K", "contract": "audit:D"}),
    "measurement": (True, [], {"independent_reference": "audit:K", "sampling_design": "D-001"}),
    "synthesis": (False, ["risk_of_bias", "effect_sizes"],
                  {"search": "rule:L", "screening": "rule:L", "second_screener": "D-001",
                   "protocol": "https://osf.io/abc (registered 2024-06-01)"}),
}


class TestReporting(Base):
    """Gate 6 needs labcoat/reporting.md: every item of the type's guideline reported (with where) or n/a with a reason."""

    def g6(self):
        return [m for _s, c, m in state.gate_checks(self.st, 6).items if c == "G6" and "reporting" in m]

    def test_missing_file(self):
        self.assertTrue(any("reporting.md missing" in m for m in self.g6()))

    def test_rows(self):
        wtxt(self.st.p("reporting.md"), "# Reporting checklist: PRISMA 2020\n\n| item | where | status |\n|---|---|---|\n"
             "| 1 Title | Title | reported |\n| 5 Eligibility | | reported |\n| 16b Excluded | | n/a |\n"
             "| 20 Synthesis | Sec. 3 | todo |\n| 21 Bias | | n/a: no studies pooled |\n")
        msgs = self.g6()
        self.assertEqual(len(msgs), 3, msgs)
        self.assertTrue(any("5 Eligibility" in m for m in msgs))
        self.assertTrue(any("16b Excluded" in m for m in msgs))
        self.assertTrue(any("20 Synthesis" in m for m in msgs))

    def test_complete(self):
        wtxt(self.st.p("reporting.md"), "| item | where | status |\n|---|---|---|\n| 1 Title | Title | reported |\n"
             "| 2 Abstract | | n/a: no abstract at this venue |\n")
        self.assertEqual(self.g6(), [])

    def test_empty_table(self):
        wtxt(self.st.p("reporting.md"), "# Reporting checklist\n")
        self.assertTrue(any("no checklist rows" in m for m in self.g6()))


class TestFlows(unittest.TestCase):
    """One clean study per type, built once for the class: gates 3 and 4 pass with no errors."""

    @classmethod
    def setUpClass(cls):
        cls.tmps, cls.studies = [], {}
        for typ in FLOWS:
            cls.studies[typ] = cls._build(typ)

    @classmethod
    def tearDownClass(cls):
        for t in cls.tmps:
            shutil.rmtree(t, ignore_errors=True)

    @classmethod
    def _build(cls, typ):
        contract, declines, evidence = FLOWS[typ]
        tmp = tempfile.mkdtemp()
        cls.tmps.append(tmp)
        _git(tmp, "init", "-q")
        _git(tmp, "config", "user.email", "t@example.com")
        _git(tmp, "config", "user.name", "t")
        state.init(tmp, level="full")
        st = Study(tmp)
        fields = "".join(f"**{q['field']}:** filled\n" for q in types.load(typ)["question_fields"])
        wtxt(st.p("question.md"), f"**Q:** does it work?\n\n**Study type:** {typ}\n{fields}\n"
                                  "## Hypotheses\n\n- H1: yes\n  - wrong if: effect is zero\n")
        exp = os.path.join(tmp, "experiments", "e001")
        wtxt(os.path.join(exp, "spec.md"), "spec\n")
        wtxt(st.p("design.md"), "# Design brief\n\n## Hypotheses\n- H1: x\n")
        wtxt(st.p("decisions.md"), "# Decision log\n\n## D-001 2000-01-01 design choice\n- decision: x\n"
                                   "- revisit-if: never\n")
        entry = "## E-001 first\n- spec: experiments/e001/spec.md\n- status: running\n"
        if contract:
            wcsv(os.path.join(exp, "profile_train.csv"), [prof("b1"), prof("b2")])
            wcsv(os.path.join(exp, "profile_holdout.csv"), [prof("b1"), prof("b2")])
            wcsv(os.path.join(exp, "splits.csv"),
                 [{"id": f"tr{i}", "split": "train", "group": f"g{i}"} for i in range(20)]
                 + [{"id": f"te{i}", "split": "holdout", "group": f"h{i}"} for i in range(10)])
            with open(os.path.join(exp, "contract.json"), "w", encoding="utf-8") as f:
                json.dump({"train_splits": ["train"], "test_splits": ["holdout"],
                           "profiles": {"train": "profile_train.csv", "holdout": "profile_holdout.csv"},
                           "pipelines": [{"name": "m", "steps": [dict(s) for s in STEPS_OK]}],
                           "splits": "splits.csv", "holdout": {"type": "random"}, "ack": {}}, f)
            entry += "- contract: experiments/e001/contract.json\n"
        wtxt(st.p("experiments.md"), entry)
        if typ == "synthesis":
            wtxt(st.p("screening.md"), "# Screening criteria\n\n## Include\n- I1: crop maps\n\n"
                                       "## Exclude\n- E1: wrong task\n")
            wcsv(st.p("screening.csv"), [
                {"key": "a", "title": "kept", "decision": "include", "date": "2025-01-01"},
                {"key": "b", "title": "dropped", "decision": "exclude", "criterion": "E1", "date": "2025-01-02"}],
                cols=["key", "doi", "title", "decision", "criterion", "reason", "date"])
        path = checklist.create(st, "E-001")
        for item in declines:
            checklist.decline(st, "E-001", item, "infeasible")
        rows = checklist.read(path)
        for r in rows:
            if r["status"] == "planned":
                r["plan"] = f"do {r['item']}"
        checklist.write(path, rows)
        state.register(st, "E-001")
        for n in (3, 4):
            wtxt(st.p("reviews", f"R-00{n}-G{n}.md"), f"# R-00{n} gate {n}\nverdict: PASS\n")
        _git(tmp, "add", "-A")
        _git(tmp, "commit", "-qm", "study")
        rid = runs.run(st, [sys.executable, "-c", "pass"], experiment="E-001", outputs=[], cwd=tmp)["id"]
        if contract:
            cli = os.path.join(SCRIPTS, "labcoat_cli.py")
            r = subprocess.run([sys.executable, cli, "audit", "E-001"], cwd=tmp, capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr
        rows = checklist.read(path)
        for r in rows:
            if r["status"] == "planned":
                r["evidence"] = evidence.get(r["item"], rid)
        checklist.write(path, rows)
        set_field(st.p("experiments.md"), "E-001", "status", "done")
        return st

    def gates(self, typ):
        st = self.studies[typ]
        for n in (3, 4):
            rep = state.gate_checks(st, n)
            self.assertEqual(rep.errors, [], f"{typ} gate {n}:\n" + rep.render(f"gate {n}"))

    def test_prediction(self):
        self.gates("prediction")

    def test_measurement(self):
        self.gates("measurement")

    def test_synthesis(self):
        self.gates("synthesis")
        st = self.studies["synthesis"]
        late = "https://osf.io/abc (registered 2025-06-01)"  # before the run, after screening began
        prob = plancheck.resolve(st, "E-001", late, types.item(types.load("synthesis"), "protocol"))[1]
        self.assertIn("screening", prob)


class TestDocs(unittest.TestCase):
    def lc(self, *args):
        cli = os.path.join(SCRIPTS, "labcoat_cli.py")
        return subprocess.run([sys.executable, cli, *args], capture_output=True, text=True,
                              cwd=tempfile.gettempdir()).stdout

    def test_reference_matches_type_files(self):
        with open(os.path.join(os.path.dirname(HERE), "docs", "reference.md"), encoding="utf-8") as f:
            text = f.read()
        m = re.search(r"<!-- types:begin -->(.*?)<!-- types:end -->", text, re.S)
        self.assertTrue(m, "markers missing in docs/reference.md")
        want = "\n".join(types.render_markdown(n) for n in types.names())
        self.assertEqual(m.group(1).strip(), want.strip())

    def test_reference_type_headings(self):
        with open(os.path.join(os.path.dirname(HERE), "docs", "reference.md"), encoding="utf-8") as f:
            text = f.read()
        block = re.search(r"<!-- types:begin -->(.*?)<!-- types:end -->", text, re.S).group(1)
        self.assertFalse(re.search(r"^## ", block, re.M))
        self.assertEqual(len(re.findall(r"^### ", block, re.M)), len(types.names()))
        before = text.split("<!-- types:begin -->")[0]
        self.assertEqual(re.findall(r"^## .*", before, re.M)[-1], "## Study types")

    def test_markdown_flag(self):
        out = self.lc("types", "prediction", "--markdown")
        self.assertEqual(out.strip(), types.render_markdown("prediction").strip())
        self.assertNotIn("Gate 3 brief", out)

    def test_markdown_all(self):
        out = self.lc("types", "--markdown", "--all")
        self.assertEqual(out.strip(), "\n".join(types.render_markdown(n) for n in types.names()).strip())

    def test_fields_line_once(self):
        out = self.lc("types", "prediction")
        self.assertNotIn("\nFields: ", "\n" + out)
        self.assertIn("Question fields:", out)


if __name__ == "__main__":
    unittest.main()
