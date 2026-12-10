"""Replicability. `lc run` wraps any command (Python, R, shell) and records what is needed to run it again: commit,
uncommitted changes, command, seed, timing, exit code, input and output hashes, and a snapshot of the software
environment (pip, conda, R sessionInfo and renv.lock, Julia manifest, OS, GPU). R-rules check that every result the
paper uses came from such a run on committed code; `lc replicate` re-runs a recorded command in a clean worktree at
the recorded commit and compares outputs; `lc package` writes REPLICATION.md. The raw-data manifest is checked too."""
import csv
import glob
import hashlib
import json
import os
import platform
import shlex
import shutil
import subprocess
import tempfile
import time
from datetime import datetime

from .util import Report, git, read_json, read_text, sha256, today, write_json, write_text


def _sh(cmd, cwd=None, timeout=120, env=None):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:  # noqa: BLE001
        return ""


def _conda_name(cmd):
    """Environment named by `conda run -n NAME ...` or `mamba run -n NAME ...`."""
    for i, tok in enumerate(cmd[:-1]):
        if tok in ("-n", "--name") and any(c in ("conda", "mamba", "micromamba") for c in cmd[:i]):
            return cmd[i + 1]
    return None


def snapshot_env(study, cmd):
    """Write labcoat/envs/<sha12>.txt (deduplicated) and return its id."""
    parts = [f"# labcoat environment snapshot {today()}",
             f"## system\nplatform: {platform.platform()}\nmachine: {platform.machine()}\npython_launcher: {platform.python_version()}"]
    gpu = _sh(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"], timeout=20)
    if gpu:
        parts.append("## gpu\n" + gpu)
    cname = _conda_name(cmd)
    prefix = os.environ.get("CONDA_PREFIX")
    if cname:
        parts.append(f"## conda env {cname}\n" + _sh(["conda", "env", "export", "-n", cname, "--no-builds"], timeout=180))
        parts.append(f"## pip freeze ({cname})\n" + _sh(["conda", "run", "-n", cname, "python", "-m", "pip", "freeze"], timeout=180))
        parts.append(f"## python ({cname})\n" + _sh(["conda", "run", "-n", cname, "python", "--version"], timeout=60))
    else:
        py = next((t for t in cmd if os.path.basename(t).startswith("python")), None)
        if py:
            parts.append("## python\n" + _sh([py, "--version"]))
            parts.append("## pip freeze\n" + _sh([py, "-m", "pip", "freeze"], timeout=120))
        if prefix:
            parts.append(f"## conda env (active, {os.path.basename(prefix)})\n" +
                         _sh(["conda", "env", "export", "-p", prefix, "--no-builds"], timeout=180))
    if any(os.path.basename(t) in ("Rscript", "R") or t.endswith((".R", ".r", ".Rmd", ".qmd")) for t in cmd):
        parts.append("## R sessionInfo\n" + _sh(["Rscript", "-e", "sessionInfo()"], timeout=120))
    for lock in ("renv.lock", "Manifest.toml", "requirements.txt", "environment.yml", "pyproject.toml", "uv.lock",
                 "poetry.lock"):
        p = study.r(lock)
        if os.path.exists(p):
            parts.append(f"## {lock} sha256 {sha256(p)}")
    text = "\n\n".join(parts) + "\n"
    eid = hashlib.sha256(text.split("\n", 1)[1].encode()).hexdigest()[:12]  # ignore the date line
    p = study.p("envs", f"{eid}.txt")
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        write_text(p, text)
    return eid


def _hash_paths(study, paths, since=None):
    out = {}
    for spec in paths:
        for p in sorted(glob.glob(study.r(spec), recursive=True)) or [study.r(spec)]:
            items = [p] if os.path.isfile(p) else sorted(
                os.path.join(b, f) for b, _, fs in os.walk(p) for f in fs) if os.path.isdir(p) else []
            for f in items:
                if since is None or os.path.getmtime(f) >= since - 1:
                    out[study.rel(f)] = sha256(f)
    return out


def run(study, cmd, experiment=None, inputs=(), outputs=(), seed=None, allow_dirty=False, cwd=None):
    root = study.root
    cwd = os.path.abspath(cwd or os.getcwd())
    if os.path.relpath(cwd, root).startswith(".."):
        raise SystemExit(f"run from inside the study ({root}); the replay re-creates the working directory there")
    dirty = bool(git(root, "status", "--porcelain", "--untracked-files=no"))
    if dirty and not allow_dirty and study.level != "lite":
        raise SystemExit("uncommitted changes to tracked files: commit first so this run can be replayed "
                         "(or pass --allow-dirty and accept an R2 error on its outputs)")
    env_id = snapshot_env(study, cmd)
    rid = "RUN-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + hashlib.sha1(" ".join(cmd).encode()).hexdigest()[:6]
    env = dict(os.environ)
    if seed is not None:
        env.update(LABCOAT_SEED=str(seed), PYTHONHASHSEED=str(seed))
    env["LABCOAT_RUN_ID"] = rid
    rec = {"id": rid, "experiment": experiment, "command": cmd, "cwd": study.rel(cwd), "seed": seed,
           "git": {"head": git(root, "rev-parse", "HEAD") or "nogit", "dirty": dirty,
                   "diff_sha": hashlib.sha256(git(root, "diff", "HEAD").encode()).hexdigest()[:12] if dirty else None},
           "env": env_id, "inputs": _hash_paths(study, inputs), "start": datetime.now().isoformat(timespec="seconds")}
    t0 = time.time()
    code = subprocess.call(cmd, env=env, cwd=cwd)
    rec.update(seconds=round(time.time() - t0, 1), exit=code, end=datetime.now().isoformat(timespec="seconds"),
               outputs=_hash_paths(study, outputs, since=t0))
    write_json(study.p("runs", f"{rid}.json"), rec)
    return rec


def runs(study):
    return [read_json(p) for p in sorted(glob.glob(study.p("runs", "RUN-*.json")))]


def producer(study, rel, sha):
    """Latest successful run whose outputs include rel with this sha."""
    hits = [r for r in runs(study) if r.get("exit") == 0 and r.get("outputs", {}).get(rel) == sha]
    return hits[-1] if hits else None


def check(study, level=None):
    rep = Report(level or study.level)
    src = read_json(study.p("sources.json"), {}) or {}
    exps = {}
    from .util import parse_entries
    for e in parse_entries(study.p("experiments.md")):
        exps[e["id"]] = e["fields"].get("status", "").split()[0].lower() if e["fields"].get("status") else ""
    for name, s in src.items():
        p = study.r(s["path"])
        if not os.path.exists(p):
            continue
        if s.get("experiment") and exps.get(s["experiment"]) == "exploratory":
            rep.err("R7", f"source {name} comes from exploratory experiment {s['experiment']}; exploratory results "
                          "cannot feed the paper. Re-run it as a registered experiment")
        if s.get("external"):
            rep.info("R1", f"source {name} is external ({s['external']}); not replayable here")
            continue
        r = producer(study, s["path"], sha256(p))
        if not r:
            rep.err("R1", f"source {name} ({s['path']}) was not written by a recorded run; produce it with "
                          "lc run --out ... -- <command>, or mark it \"external\": \"<reason>\" in sources.json")
            continue
        if r["git"]["dirty"]:
            rep.err("R2", f"source {name} came from {r['id']} on uncommitted code; commit and re-run")
        if not r.get("env") or not os.path.exists(study.p("envs", f"{r['env']}.txt")):
            rep.err("R3", f"source {name}: run {r['id']} has no environment snapshot")
        else:
            snap = read_text(study.p("envs", f"{r['env']}.txt"))
            if "## pip freeze" not in snap and "## conda env" not in snap and "## R sessionInfo" not in snap:
                rep.warn("R3", f"source {name}: environment snapshot {r['env']} lists no packages (pip, conda or R)")
        if r.get("seed") is None:
            rep.warn("R4", f"source {name}: run {r['id']} recorded no seed (lc run --seed N)")
        for f, h in (r.get("inputs") or {}).items():
            if os.path.exists(study.r(f)) and sha256(study.r(f)) != h:
                rep.warn("R6", f"source {name}: input {f} changed since {r['id']} used it; re-run")
    rep.extend(check_raw(study, level))
    return rep


def check_raw(study, level=None):
    rep = Report(level or study.level)
    man = study.r(study.config.get("raw_manifest", "data/raw/MANIFEST.csv"))
    rawdir = os.path.dirname(man)
    if not os.path.exists(man):
        if os.path.isdir(rawdir):
            rep.warn("R8", f"{study.rel(rawdir)} has no MANIFEST.csv; record every raw input (lc raw add <file>)")
        return rep
    with open(man, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    listed = set()
    for r in rows:
        fp = r["file"] if os.path.isabs(r["file"]) else os.path.join(rawdir, r["file"])
        listed.add(os.path.abspath(fp))
        if not r.get("sha256"):
            rep.err("R8", f"MANIFEST.csv: {r['file']} has no sha256")
        elif not os.path.exists(fp):
            rep.warn("R8", f"MANIFEST.csv: {r['file']} is not present here; cannot verify (source: {r.get('source')})")
        elif not sha256(fp).startswith(r["sha256"]):
            rep.err("R8", f"MANIFEST.csv: {r['file']} differs from its recorded sha256; raw data must never change")
        if not r.get("source"):
            rep.warn("R8", f"MANIFEST.csv: {r['file']} has no source")
    for f in glob.glob(os.path.join(rawdir, "**", "*"), recursive=True):
        if os.path.isfile(f) and os.path.basename(f) not in ("MANIFEST.csv", "README.md", ".gitkeep") \
                and os.path.abspath(f) not in listed:
            rep.err("R8", f"{study.rel(f)} is in data/raw but not in MANIFEST.csv")
    return rep


def raw_add(study, path, source, licence="", notes=""):
    man = study.r(study.config.get("raw_manifest", "data/raw/MANIFEST.csv"))
    rawdir = os.path.dirname(man)
    os.makedirs(rawdir, exist_ok=True)
    new = not os.path.exists(man)
    ap = os.path.abspath(path)
    rel = os.path.relpath(ap, rawdir) if ap.startswith(os.path.abspath(rawdir) + os.sep) else ap
    with open(man, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["file", "source", "date", "sha256", "licence", "notes"])
        w.writerow([rel, source, today(), sha256(ap), licence, notes])
    return rel


def replicate(study, rid, rtol=1e-6):
    """Re-run a recorded command in a fresh worktree at its commit; compare outputs. Returns (ok, lines)."""
    rec = read_json(study.p("runs", f"{rid}.json"))
    if not rec:
        raise SystemExit(f"no run {rid}")
    if rec["git"]["dirty"]:
        raise SystemExit(f"{rid} ran on uncommitted code; it cannot be replayed from a commit")
    tmp = tempfile.mkdtemp(prefix="labcoat-rep-")
    wt = os.path.join(tmp, "wt")
    lines = []
    try:
        subprocess.run(["git", "worktree", "add", "--detach", wt, rec["git"]["head"]], cwd=study.root,
                       check=True, capture_output=True)
        _link_untracked(study.root, wt)
        for f in rec["outputs"]:  # outputs must be written fresh, never into the shared tree
            _materialize(wt, os.path.dirname(f))
            p = os.path.join(wt, f)
            if os.path.lexists(p):
                os.remove(p)
        env = dict(os.environ, LABCOAT_RUN_ID=rid + "-replay")
        if rec.get("seed") is not None:
            env.update(LABCOAT_SEED=str(rec["seed"]), PYTHONHASHSEED=str(rec["seed"]))
        code = subprocess.call(rec["command"], cwd=os.path.join(wt, rec.get("cwd") or "."), env=env)
        lines.append(f"replay exit code {code} (recorded {rec['exit']})")
        ok = code == rec["exit"]
        for f, h in rec["outputs"].items():
            p = os.path.join(wt, f)
            if not os.path.exists(p):
                ok = False
                lines.append(f"MISSING  {f}")
            elif sha256(p) == h:
                lines.append(f"SAME     {f}")
            elif f.endswith(".csv") and _csv_close(p, study.r(f), rtol):
                lines.append(f"CLOSE    {f} (numbers agree within rtol {rtol})")
            else:
                ok = False
                lines.append(f"DIFFERS  {f}")
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", wt], cwd=study.root, capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    log = read_json(study.p("replications.json"), {}) or {}
    log[rid] = {"date": today(), "ok": ok, "lines": lines}
    write_json(study.p("replications.json"), log)
    return ok, lines


def _untracked(root):
    """Untracked and git-ignored paths at any depth (a wholly untracked directory comes back as one 'dir/' entry)."""
    out = set()
    for extra in ([], ["--ignored"]):
        r = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--directory", "-z", *extra],
                           cwd=root, capture_output=True)
        out.update(p for p in r.stdout.decode("utf-8", "replace").split("\0") if p)
    return sorted(out)


def _link_untracked(root, wt):
    """Share the study's untracked inputs with the worktree, read-only, by symlink. This reaches ignored files inside
    tracked folders too (data/processed/x.parquet next to a tracked data/processed/.gitkeep)."""
    for rel in _untracked(root):
        rel = rel.rstrip("/")
        if rel.split("/")[0] == ".git":
            continue
        dest = os.path.join(wt, rel)
        if os.path.lexists(dest):
            continue
        parent = os.path.dirname(dest)
        if os.path.islink(parent) or any(os.path.islink(os.path.join(wt, *rel.split("/")[:i]))
                                         for i in range(1, rel.count("/") + 1)):
            continue  # already reachable through a linked parent directory
        os.makedirs(parent, exist_ok=True)
        os.symlink(os.path.join(root, rel), dest)


def _materialize(wt, rel_dir):
    """Turn each symlinked directory on the path to rel_dir into a real directory of symlinks, so files written there
    land in the worktree and the shared originals are untouched. Only the path itself is rebuilt, never a whole tree."""
    cur = wt
    for part in [p for p in rel_dir.split(os.sep) if p]:
        cur = os.path.join(cur, part)
        if os.path.islink(cur):
            target = os.path.realpath(cur)
            os.unlink(cur)
            os.makedirs(cur)
            for child in os.listdir(target):
                os.symlink(os.path.join(target, child), os.path.join(cur, child))
        else:
            os.makedirs(cur, exist_ok=True)


def _csv_close(a, b, rtol):
    if not os.path.exists(b):
        return False
    with open(a, newline="", encoding="utf-8") as fa, open(b, newline="", encoding="utf-8") as fb:
        ra, rb = list(csv.reader(fa)), list(csv.reader(fb))
    if len(ra) != len(rb):
        return False
    for x, y in zip(ra, rb):
        if len(x) != len(y):
            return False
        for u, v in zip(x, y):
            if u == v:
                continue
            try:
                fu, fv = float(u), float(v)
            except ValueError:
                return False
            if abs(fu - fv) > rtol * max(1.0, abs(fv)):
                return False
    return True


def package(study):
    """Write REPLICATION.md: environments, raw inputs, and the ordered runs behind every source."""
    src = read_json(study.p("sources.json"), {}) or {}
    reps = read_json(study.p("replications.json"), {}) or {}
    L = ["# Replication", "", f"Generated by `lc package` on {today()}. Every number, table and figure in the paper "
         "comes from the result files below; each was written by the recorded run named beside it.", "",
         "## Software environments", ""]
    used = {}
    rows = []
    for name, s in src.items():
        p = study.r(s["path"])
        r = producer(study, s["path"], sha256(p)) if os.path.exists(p) else None
        if r:
            used.setdefault(r["env"], []).append(name)
        rows.append((name, s, r))
    for eid, names in used.items():
        L.append(f"- `labcoat/envs/{eid}.txt` (used by {', '.join(sorted(names))})")
    L += ["", "## Raw inputs", "", "See `data/raw/MANIFEST.csv` (source, date, sha256, licence of every input).", "",
          "## Runs, in order", "", "| source | file | run | commit | seed | minutes | command | replayed |",
          "|---|---|---|---|---|---|---|---|"]
    for name, s, r in sorted(rows, key=lambda x: (x[2] or {}).get("end", "")):
        if r:
            rp = reps.get(r["id"], {})
            L.append(f"| {name} | `{s['path']}` | {r['id']} | {r['git']['head'][:10]} | {r.get('seed')} | "
                     f"{r['seconds'] / 60:.1f} | `{' '.join(shlex.quote(c) for c in r['command'])}` | "
                     f"{'yes, ' + rp['date'] if rp.get('ok') else 'no' if rp else 'not tried'} |")
        else:
            L.append(f"| {name} | `{s['path']}` | {s.get('external') and 'external: ' + s['external'] or 'NO RUN RECORD'} "
                     "| | | | | |")
    L += ["", "To replay one run: `lc replicate <RUN-id>` (clean worktree at the recorded commit, outputs compared).", ""]
    dev = disclosures(study)
    if dev:
        L += ["## Documented deviations", "", "Exceptions the checks allow because a decision documents them "
              "(labcoat/decisions.md).", ""] + [f"- [{c}] {m}" for c, m in dev] + [""]
    out = study.r("REPLICATION.md")
    write_text(out, "\n".join(L))
    return out


def disclosures(study):
    """(code, message) for every documented deviation: acks on file, citations verified against their PDF only, and
    checklist declines logged after registration."""
    from . import plancheck, state
    out = state.acknowledgments(study)
    for v in sorted((read_json(study.p("bib.json"), {}) or {}).values(), key=lambda v: v.get("key") or ""):
        if v.get("status") == "pdf-verified":
            out.append(("C2", f"{v.get('key')}: no online record; verified against its PDF only "
                              f"({v.get('checked')}, {v.get('decision')})"))
    out += [(c, m) for sev, c, m in plancheck.check(study, require_done=False).items if sev == "DISCLOSED"]
    return out
