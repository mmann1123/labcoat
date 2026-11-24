"""K-rules: the holdout shares no group, row, place or time with training, nothing is fitted on it, and no
single feature gives the target away. Reads splits.csv (and optionally a features CSV) named in contract.json."""
import csv
import hashlib
import math
import os

from .data import BAD_FIT, FIT_OPS, load_contract, resolve
from .util import (Report, acked, read_csv)


def _f(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def check(study, contract_path, level=None):
    rep = Report(level or study.level)
    c = load_contract(study, contract_path)
    nm = c["_name"]
    ack = c.get("ack", {})
    ho = c.get("holdout") or {}
    htype = ho.get("type", "random")
    trains = set(c.get("train_splits", ["train"]))
    tests = set(c.get("test_splits", ["holdout"]))

    # K5 preprocessing fitted on the holdout (same evidence as D1, reported as leakage)
    for pl in c.get("pipelines", []):
        for s in pl.get("steps", []):
            if s.get("op") in FIT_OPS and str(s.get("fit_on", "train")).lower() in BAD_FIT:
                rep.err("K5", f"{nm} [{pl.get('name')}] {s['op']} fitted on {s.get('fit_on')}: holdout statistics leak into the model")

    sp = resolve(study, c, c.get("splits"))
    if not sp or not os.path.exists(sp):
        if htype != "random" or c.get("splits"):
            rep.err("K7", f"{nm}: holdout type {htype!r} declared but no splits file ({c.get('splits')})")
        return rep
    rows = read_csv(sp)
    tr = [r for r in rows if r.get("split") in trains]
    te = [r for r in rows if r.get("split") in tests]
    if not tr or not te:
        rep.err("K7", f"{nm}: splits file has {len(tr)} training and {len(te)} holdout rows; check split names")
        return rep

    # K1 group overlap
    if "group" in rows[0]:
        g_tr = {r["group"] for r in tr if r.get("group")}
        both = sorted({r["group"] for r in te if r.get("group")} & g_tr)
        if both:
            rep.err("K1", f"{nm}: {len(both)} group(s) appear in training and holdout, e.g. {both[:5]}")
    elif htype == "group":
        rep.err("K1", f"{nm}: group holdout declared but splits file has no group column")
    # ids in both
    if "id" in rows[0]:
        dup = sorted({r["id"] for r in tr} & {r["id"] for r in te})
        if dup:
            rep.err("K1", f"{nm}: {len(dup)} id(s) appear in training and holdout, e.g. {dup[:5]}")

    # K3 spatial buffer (grid-bucket nearest neighbour)
    if htype == "spatial":
        buf = _f(ho.get("buffer"))
        if not buf:
            rep.err("K3", f"{nm}: spatial holdout needs holdout.buffer (distance in coordinate units)")
        elif "x" not in rows[0] or "y" not in rows[0]:
            rep.err("K3", f"{nm}: spatial holdout needs x and y columns in the splits file")
        else:
            grid = {}
            for r in tr:
                x, y = _f(r["x"]), _f(r["y"])
                if x is not None and y is not None:
                    grid.setdefault((int(x // buf), int(y // buf)), []).append((x, y))
            close, worst = 0, None
            for r in te:
                x, y = _f(r["x"]), _f(r["y"])
                if x is None or y is None:
                    continue
                cx, cy = int(x // buf), int(y // buf)
                best = min((math.hypot(x - a, y - b) for i in (-1, 0, 1) for j in (-1, 0, 1)
                            for a, b in grid.get((cx + i, cy + j), ())), default=None)
                if best is not None and best < buf:
                    close += 1
                    worst = best if worst is None else min(worst, best)
            if close:
                rep.err("K3", f"{nm}: {close} holdout point(s) lie within {buf:g} of a training point "
                              f"(closest {worst:.3g}); spatial autocorrelation leaks across the split")
    # K9 coordinates inside the declared study area
    bbox = ho.get("bbox") or c.get("bbox")
    if bbox and "x" in rows[0]:
        xs = [(r, _f(r["x"]), _f(r["y"])) for r in rows]
        out = [r["id"] for r, x, y in xs if x is not None and not (bbox[0] <= x <= bbox[2] and bbox[1] <= y <= bbox[3])]
        if out:
            swapped = sum(1 for r, x, y in xs if x is not None and bbox[0] <= y <= bbox[2] and bbox[1] <= x <= bbox[3])
            rep.err("K9", f"{nm}: {len(out)} point(s) outside the study bbox {bbox}, e.g. {out[:3]}"
                          + (f"; {swapped} would fit with x and y swapped" if swapped else ""))
    # K4 temporal order
    if htype == "temporal":
        if "t" not in rows[0]:
            rep.err("K4", f"{nm}: temporal holdout needs a t column (ISO date or number)")
        else:
            def tv(s):
                return _f(s) if _f(s) is not None else s
            tmax = max(tv(r["t"]) for r in tr)
            early = [r for r in te if tv(r["t"]) <= tmax]
            if early:
                rep.err("K4", f"{nm}: {len(early)} holdout row(s) are dated at or before the last training date ({tmax})")

    # K2 duplicate feature rows, K6 single-feature target leakage
    fp = resolve(study, c, c.get("features"))
    if fp and os.path.exists(fp):
        idc, tgt = c.get("id_col", "id"), c.get("target")
        split_of = {r["id"]: r["split"] for r in rows if "id" in r}
        feats = read_csv(fp)
        if feats:
            cols = [k for k in feats[0] if k not in (idc, tgt, "split")]
            seen = {}
            for r in feats:
                s = split_of.get(r.get(idc))
                h = hashlib.sha1("\x1f".join(r[k] or "" for k in cols).encode()).hexdigest()
                seen.setdefault(h, set()).add("train" if s in trains else "test" if s in tests else "other")
            dups = sum(1 for v in seen.values() if {"train", "test"} <= v)
            if dups:
                rep.err("K2", f"{nm}: {dups} feature vector(s) occur identically in training and holdout")
            if tgt and tgt in feats[0]:
                _target_leak(rep, nm, ack, study, feats, cols, tgt)
                tr_cls = {r[tgt] for r in feats if split_of.get(r.get(idc)) in trains}
                te_cls = {r[tgt] for r in feats if split_of.get(r.get(idc)) in tests}
                if te_cls - tr_cls:
                    rep.err("K8", f"{nm}: holdout labels never seen in training: {sorted(te_cls - tr_cls)[:5]}")
    return rep


def _target_leak(rep, nm, ack, study, feats, cols, tgt):
    y = [r[tgt] for r in feats]
    n = len(y)
    base = max((y.count(v) for v in set(y)), default=0) / n if n else 1
    for col in cols:
        if acked(study, ack, f"K6:{col}"):
            continue
        if col.lower().replace("_", "") in (tgt.lower().replace("_", ""), tgt.lower() + "id"):
            rep.warn("K6", f"{nm}: feature {col} is named like the target {tgt}")
            continue
        xs = [_f(r[col]) for r in feats]
        pairs = [(x, t) for x, t in zip(xs, y) if x is not None]
        if len(pairs) < 20 or base > 0.9:
            continue
        pairs.sort(key=lambda p: p[0])
        # label changes along the sorted feature: a perfect separator changes k-1 times; noise about n(1-sum p^2)
        changes = sum(1 for a, b in zip(pairs, pairs[1:]) if a[1] != b[1])
        k = len({t for _, t in pairs})
        purity = 1 - max(0, changes - (k - 1)) / len(pairs)
        if purity >= 0.98:
            rep.warn("K6", f"{nm}: {col} alone predicts {tgt} for {purity:.1%} of rows (majority class {base:.1%}); "
                           f"check it is not derived from the target, or ack with a decision (\"K6:{col}\")")
