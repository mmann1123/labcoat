"""D-rules: preprocessing fitted on training data only, identical train and inference paths, fill values in
range, missingness compared between splits, units and nodata sanity. Reads an experiment's contract.json."""
import csv
import os
import re

from .util import (Report, acked, read_json, read_lines)

FIT_OPS = {"impute", "scale", "select", "reduce", "encode", "normalize", "resample"}
BAD_FIT = {"holdout", "test", "all", "target", "inference"}
GAP_OPS = {"impute", "mask", "delete"}


def load_contract(study, path):
    c = read_json(path)
    if c is None:
        raise SystemExit(f"contract not found: {path}")
    c["_dir"] = os.path.dirname(os.path.abspath(path))
    c["_name"] = study.rel(path)
    return c


def resolve(study, c, rel):
    if not rel:
        return None
    for base in (c["_dir"], study.root):
        p = os.path.join(base, rel)
        if os.path.exists(p):
            return p
    return os.path.join(c["_dir"], rel)


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def read_profile(path):
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["column"]] = {k: (_f(v) if k != "column" else v) for k, v in r.items()}
    return out


def _cols(step, train_prof):
    cols = step.get("columns", "*")
    if cols == "*" or cols is None:
        return list(train_prof)
    return [cols] if isinstance(cols, str) else list(cols)


def check(study, contract_path, level=None):
    rep = Report(level or study.level)
    c = load_contract(study, contract_path)
    nm = c["_name"]
    ack = c.get("ack", {})
    trains = c.get("train_splits", ["train"])
    tests = c.get("test_splits", ["holdout"])
    profs = {}
    for split, rel in (c.get("profiles") or {}).items():
        p = resolve(study, c, rel)
        if p and os.path.exists(p):
            profs[split] = read_profile(p)
        else:
            rep.err("D0", f"{nm}: profile for {split} not found ({rel}); run labcoat/lcprofile.py")
    train_prof = {}
    for s in trains:
        for col, r in profs.get(s, {}).items():
            t = train_prof.setdefault(col, dict(r))
            if t is not r:
                t["n"] += r["n"] or 0
                t["n_missing"] += r["n_missing"] or 0
                for k, fn in (("min", min), ("max", max)):
                    if r[k] is not None:
                        t[k] = r[k] if t[k] is None else fn(t[k], r[k])

    pipes = c.get("pipelines", [])
    if not pipes:
        rep.err("D0", f"{nm}: no pipelines declared; list every preprocessing step on both paths")
    for pl in pipes:
        pn = pl.get("name", "?")
        steps = pl.get("steps", [])
        # D1 fitted on anything but training data
        for s in steps:
            if s.get("op") in FIT_OPS and str(s.get("fit_on", "train")).lower() in BAD_FIT:
                rep.err("D1", f"{nm} [{pn}] {s['op']} step on the {s.get('path')} path is fitted on "
                              f"{s.get('fit_on')}; fit on training data only")
        # D2 train and inference paths identical
        def key(s):
            cols = s.get("columns", "*")
            return (s.get("op"), cols if isinstance(cols, str) else ",".join(cols))
        tr = {key(s): s for s in steps if s.get("path") == "train"}
        inf = {key(s): s for s in steps if s.get("path") == "inference"}
        for k in sorted(set(tr) | set(inf), key=str):
            a, b = tr.get(k), inf.get(k)
            if acked(study, ack, f"D2:{pn}"):
                continue
            if a is None or b is None:
                which = "inference" if a is None else "training"
                rep.err("D2", f"{nm} [{pn}] {k[0]} on {k[1]} exists only on the {which} path; "
                              "declare the same step on both paths, even if it never fires in training")
                continue
            for field in ("operator", "fit_on", "order", "value"):
                if a.get(field) != b.get(field):
                    rep.err("D2", f"{nm} [{pn}] {k[0]} on {k[1]}: {field} differs between training "
                                  f"({a.get(field)!r}) and inference ({b.get(field)!r})")
        # D3 constant fill inside the training range, wherever the fill actually fires on that path's data
        for s in steps:
            if s.get("op") == "impute" and _f(s.get("value")) is not None:
                v = _f(s["value"])
                splits = trains if s.get("path") == "train" else tests
                bad = []
                for col in _cols(s, train_prof):
                    tp = train_prof.get(col)
                    if not tp or tp["min"] is None:
                        continue
                    fires = any((profs.get(sp, {}).get(col) or {}).get("n_missing") for sp in splits)
                    if fires and (v < tp["min"] or v > tp["max"]):
                        bad.append(f"{col} [{tp['min']:.3g}, {tp['max']:.3g}]")
                if bad:
                    rep.err("D3", f"{nm} [{pn}] fill value {v:g} on the {s.get('path')} path lies outside the training "
                                  f"range of {len(bad)} column(s) where it fills real gaps: {', '.join(bad[:6])}"
                                  f"{' ...' if len(bad) > 6 else ''}. The model sees an out-of-distribution value, "
                                  "not a missing one")
        # D4b unhandled gap at inference
        inf_cov = set()
        for s in steps:
            if s.get("path") == "inference" and s.get("op") in GAP_OPS:
                inf_cov |= set(_cols(s, train_prof))
        for split in tests:
            for col, r in profs.get(split, {}).items():
                tp = train_prof.get(col)
                if tp and (r["n_missing"] or 0) > 0 and (tp["n_missing"] or 0) == 0 and col not in inf_cov:
                    rep.err("D4", f"{nm} [{pn}] {col} is missing in {split} ({int(r['n_missing'])} rows) but never in "
                                  "training, and no inference step imputes, masks or deletes it")

    # D4 missingness shift, D6 units, D7 nodata
    for split in tests:
        for col, r in profs.get(split, {}).items():
            tp = train_prof.get(col)
            if not tp:
                continue
            mt = (tp["n_missing"] or 0) / tp["n"] if tp["n"] else 0
            mh = (r["n_missing"] or 0) / r["n"] if r["n"] else 0
            if (abs(mh - mt) > 0.05 or (mh == 1) != (mt == 1)) and not (acked(study, ack, f"D4:{col}") or acked(study, ack, "D4:*")):
                rep.warn("D4", f"{nm} {col}: missing {mt:.1%} in training vs {mh:.1%} in {split}; a missingness shift. "
                               f"Score {split} on observed and missing subsets, then ack with a decision (\"D4:{col}\": \"D-###\")")
            if tp["median"] and r["median"] and tp["median"] > 0 and r["median"] > 0:
                ratio = r["median"] / tp["median"]
                if (ratio > 10 or ratio < 0.1) and not acked(study, ack, f"D6:{col}"):
                    rep.err("D6", f"{nm} {col}: median {r['median']:g} in {split} vs {tp['median']:g} in training "
                                  f"(x{ratio:.3g}); probable unit or scale mismatch")
            for kind in ("n_zero", "n_sentinel"):
                if (r.get(kind) or 0) > 0 and (tp.get(kind) or 0) == 0 and not acked(study, ack, f"D7:{col}"):
                    if kind == "n_zero" and tp["min"] is not None and tp["min"] <= 0:
                        continue
                    what = "exact zeros" if kind == "n_zero" else "sentinel values (-9999, 65535, ...)"
                    rep.warn("D7", f"{nm} {col}: {int(r[kind])} {what} in {split}, none in training; "
                                   "probable undeclared nodata")

    # D5 data dictionary ranges
    dd = resolve(study, c, c.get("data_dictionary") or "labcoat/data_dictionary.csv")
    if dd and os.path.exists(dd):
        with open(dd, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                lo, hi = _f(row.get("min")), _f(row.get("max"))
                for split, prof in profs.items():
                    r = prof.get(row["column"])
                    if not r or r["min"] is None:
                        continue
                    if (lo is not None and r["min"] < lo) or (hi is not None and r["max"] > hi):
                        rep.err("D5", f"{nm} {row['column']} in {split} spans [{r['min']:g}, {r['max']:g}], outside the "
                                      f"data dictionary range [{row.get('min')}, {row.get('max')}] {row.get('unit', '')}")

    return rep
