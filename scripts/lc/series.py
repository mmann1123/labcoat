"""T-rules: is a time series still made of observations? Catches a fitted trend, smoothed curve or interpolation that
has replaced real data, forward-filled runs, copied series, and broken time axes. Declared in contract.json as

  "series": [{"file": "data/processed/ndvi.csv", "id": "fid", "columns": ["Jan", "Feb", ...],     # wide, or
              "time": "date", "values": ["ndvi"],                                                  # long
              "raw": {"file": "data/interim/ndvi_raw.csv"},   # same layout, before any filling or smoothing
              "period": ["2017-01-01", "2017-12-31"], "smoothed": false}]
"""
import csv
import hashlib
import math
import os

from .util import Report, acked

MAX_UNITS = 5000


def _f(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def _rows(path, cols=None, wide=False):
    if path.lower().endswith(".csv"):
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    import pandas as pd  # parquet and friends need pandas
    df = pd.read_parquet(path, columns=cols) if path.endswith(".parquet") else pd.read_pickle(path)
    if wide and len(df) > MAX_UNITS:  # one row per unit: sample units before converting
        df = df.sample(n=MAX_UNITS, random_state=0)
    return df.astype(object).where(df.notna(), None).to_dict("records")


def load_series(spec, path):
    """{(unit, variable): [(time, value), ...]} sorted by time."""
    out = {}
    ids = spec["id"] if isinstance(spec["id"], list) else [spec["id"]]  # composite ids allowed: ["fid", "point"]

    def uid(r):
        return "/".join(str(r[c]) for c in ids)
    dups = 0
    if spec.get("columns"):
        rows = _rows(path, ids + spec["columns"], wide=True)
        for r in rows:
            k = (uid(r), "value")
            dups += k in out
            out[k] = [(i, _f(r.get(c))) for i, c in enumerate(spec["columns"])]
    else:
        tc, vals = spec["time"], spec.get("values") or ["value"]
        rows = _rows(path, ids + [tc] + vals)
        for r in rows:
            for v in vals:
                out.setdefault((uid(r), v), []).append((r[tc], _f(r.get(v))))
        for k in out:
            out[k].sort(key=lambda p: str(p[0]))
    if len(out) > MAX_UNITS:  # deterministic sample of units
        keep = sorted(out, key=lambda k: hashlib.sha1(repr(k).encode()).hexdigest())[:MAX_UNITS]
        out = {k: out[k] for k in keep}
    out[("__dups__", "")] = dups
    return out


def _r2_linear(ys):
    n = len(ys)
    xs = list(range(n))
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if syy == 0 or sxx == 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return sxy * sxy / (sxx * syy)


def check(study, contract, level=None):
    rep = Report(level or study.level)
    from .data import resolve
    nm, ack = contract["_name"], contract.get("ack", {})
    for spec in contract.get("series", []):
        path = resolve(study, contract, spec["file"])
        if not path or not os.path.exists(path):
            rep.err("T0", f"{nm}: series file not found: {spec['file']}")
            continue
        S = load_series(spec, path)
        dups = S.pop(("__dups__", ""))
        name = os.path.basename(path)
        if dups:
            rep.err("T6", f"{nm} {name}: unit id '{spec['id']}' is not unique ({dups} repeated in the rows read); "
                          "rows with the same id overwrite or mix with each other. Use the column that identifies one unit")
        units = len({u for u, _ in S})
        lin = interp = flat = 0
        flat_example = None
        hashes = {}
        for key, pts in S.items():
            ys = [y for _, y in pts if y is not None]
            if len(ys) >= 5:
                r2 = _r2_linear(ys)
                if r2 is not None and r2 >= 0.999:
                    lin += 1
                span = (max(ys) - min(ys)) or 1.0
                inner = [abs(ys[i - 1] - 2 * ys[i] + ys[i + 1]) <= 1e-9 * span for i in range(1, len(ys) - 1)]
                if inner and sum(inner) / len(inner) > 0.5 and len(set(ys)) > 2:
                    interp += 1
            run, best = 1, 1
            for a, b in zip(ys, ys[1:]):
                run = run + 1 if a == b else 1
                best = max(best, run)
            if best >= max(4, len(ys) // 3) and len(ys) >= 6:
                flat += 1
                flat_example = flat_example or key[0]
            if len(ys) >= 3 and len(set(ys)) > 1:
                h = hashlib.sha1(repr([None if y is None else round(y, 9) for _, y in pts]).encode()).hexdigest()
                hashes.setdefault((key[1], h), []).append(key[0])
        n = max(1, len(S))
        tag = f"{nm} {name}"
        if lin / n > 0.05 and not acked(study, ack, f"T1:{name}"):
            rep.warn("T1", f"{tag}: {lin} of {len(S)} series fit a straight line with R2 >= 0.999; observations are never "
                           "that clean. Is a fitted trend standing in for the data?")
        if interp / n > 0.05 and not acked(study, ack, f"T2:{name}"):
            rep.warn("T2", f"{tag}: {interp} of {len(S)} series are mostly straight segments (zero second differences); "
                           "interpolation has replaced most observations")
        if flat / n > 0.05 and not acked(study, ack, f"T3:{name}"):
            rep.warn("T3", f"{tag}: {flat} of {len(S)} series hold one value for a long run (e.g. unit {flat_example}); "
                           "forward fill or a stuck sensor?")
        dup_units = sum(len(v) for v in hashes.values() if len(v) > 1)
        if dup_units / n > 0.01 and not acked(study, ack, f"T4:{name}"):
            ex = next(v for v in hashes.values() if len(v) > 1)
            rep.warn("T4", f"{tag}: {dup_units} series are exact copies of another unit's (e.g. {ex[:3]}); "
                           "a join or broadcast copied one series across units")
        # T5 against the raw series: observed values must survive processing
        if spec.get("raw"):
            rpath = resolve(study, contract, spec["raw"]["file"])
            if not rpath or not os.path.exists(rpath):
                rep.err("T0", f"{tag}: raw series not found: {spec['raw']['file']}")
            else:
                R = load_series({**spec, **{k: v for k, v in spec["raw"].items() if k != "file"}}, rpath)
                obs = changed = filled = 0
                worst = None
                for key, pts in S.items():
                    raw = dict(R.get(key, []))
                    for t, y in pts:
                        r = raw.get(t)
                        if r is None:
                            if y is not None:
                                filled += 1
                            continue
                        obs += 1
                        if y is None or abs(y - r) > 1e-6 * max(1.0, abs(r)):
                            changed += 1
                            worst = worst or (key[0], t, r, y)
                if obs and changed / obs > 0.01 and not spec.get("smoothed"):
                    u, t, r, y = worst
                    rep.err("T5", f"{tag}: {changed} of {obs} observed values ({changed / obs:.1%}) differ from the raw data "
                                  f"(unit {u} at {t}: raw {r:.4g}, processed {y if y is None else round(y, 4)}). Gap filling must "
                                  "leave observations alone; a smoother or fitted trend has replaced data. If smoothing is "
                                  "intended, declare \"smoothed\": true and say so in the paper")
                if obs:
                    rep.info("T5", f"{tag}: {filled} values filled where raw had none ({filled / max(1, filled + obs):.1%})")
        # T6 time axis (long layout)
        if not spec.get("columns"):
            dup = sum(len(p) - len({t for t, _ in p}) for p in S.values())
            if dup:
                rep.err("T6", f"{tag}: {dup} duplicate timestamps within units")
            per = spec.get("period")
            if per:
                bad = sum(1 for p in S.values() for t, _ in p if not (str(per[0]) <= str(t) <= str(per[1])))
                if bad:
                    rep.err("T6", f"{tag}: {bad} observations dated outside the study period {per}")
        rep.info("T", f"{tag}: {len(S)} series from {units} units checked")
    return rep
