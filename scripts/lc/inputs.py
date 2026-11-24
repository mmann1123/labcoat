"""M-rules: what the model actually receives. prov.capture() profiles the final input matrix (after every
preprocessing step) for each split; these rules compare prediction-time inputs with training inputs, so a zero-filled
month, a swapped column, a wrong scaler or a unit change is caught without anyone describing the pipeline."""
import glob
import os

from .util import Report, acked, read_json


def captures(study):
    """{tag: {split: profile}} from labcoat/inputs/<tag>/<split>.json."""
    out = {}
    for p in sorted(glob.glob(study.p("inputs", "*", "*.json"))):
        tag = os.path.basename(os.path.dirname(p))
        out.setdefault(tag, {})[os.path.splitext(os.path.basename(p))[0]] = read_json(p)
    return out


def check(study, level=None, ack=None):
    rep = Report(level or study.level)
    ack = ack if ack is not None else study.config.get("ack", {})
    caps = captures(study)
    if not caps:
        rep.warn("M0", "no model inputs captured; call prov.capture(tag, split, X) on the final matrix for each split")
    for tag, splits in caps.items():
        train = splits.get("train")
        if not train:
            rep.err("M0", f"inputs/{tag}: no 'train' capture to compare against")
            continue
        tcols = train["order"]
        for split, prof in splits.items():
            if split == "train":
                continue
            where = f"inputs/{tag}/{split}"
            # M5 same columns, same order
            if prof["order"] != tcols:
                miss = [c for c in tcols if c not in prof["order"]]
                extra = [c for c in prof["order"] if c not in tcols]
                moved = [c for i, c in enumerate(prof["order"]) if i < len(tcols) and tcols[i] != c and c in tcols]
                rep.err("M5", f"{where}: columns differ from training (missing {miss[:5]}, extra {extra[:5]}, "
                              f"out of order {moved[:5]}); the model reads columns by position")
            for col in tcols:
                t, h = train["columns"].get(col), prof["columns"].get(col)
                if not t or not h:
                    continue
                if acked(study, ack, f"M:{tag}:{col}"):
                    continue
                # M4 NaN left at the model boundary
                if (h.get("missing") or 0) > 0 and not (t.get("missing") or 0):
                    rep.err("M4", f"{where} {col}: {h['missing']} NaN reach the model at {split} but none in training")
                if t.get("min") is None or h.get("min") is None:
                    continue
                # M1 outside the training range
                out = h.get("share_out_of_train_range")
                if col.endswith("__missing"):
                    # M7 an indicator that never fired in training: the model never saw this gap
                    if t.get("max", 0) == 0 and (h.get("max") or 0) > 0:
                        rep.err("M7", f"{where} {col}: the gap occurs in {h['mean']:.1%} of {split} rows but never in "
                                      "training, so the model never learned what a missing value means here. Train with "
                                      "the gap (drop observations at random during training) or delete the step at "
                                      "prediction, and score observed and missing rows separately")
                    continue
                if out is None:
                    rep.warn("M0", f"{where} {col}: captured before training; capture 'train' first, then re-capture")
                elif out > 0.01:
                    rep.err("M1", f"{where} {col}: {out:.1%} of {split} inputs fall outside the training range "
                                  f"[{t['min']:.4g}, {t['max']:.4g}] (seen {h['min']:.4g} to {h['max']:.4g}); the model "
                                  "extrapolates. Look for a fill constant, a unit change or a different scaler")
                # M2 point mass: one value common at prediction, rare in training
                hm, hs = h.get("mode"), h.get("mode_share") or 0
                ts = (t.get("shares") or {}).get(_k(hm), 0.0)
                if hs >= 0.05 and hs - ts > 0.05:
                    ind = f"{col}__missing" in prof["columns"]
                    msg = (f"{where} {col}: the single value {hm:.4g} is {hs:.1%} of {split} inputs but {ts:.1%} of "
                           "training; usually a fill. ")
                    if ind:
                        rep.info("M2", msg + "A missing indicator column is present.")
                    else:
                        rep.warn("M2", msg + "Add a missing indicator, or train with the gap (dropout)")
                # M3 constant columns
                if (h.get("std") == 0 or t.get("std") == 0) and not col.endswith("__missing"):
                    rep.warn("M3", f"{where} {col}: constant in {'training' if t.get('std') == 0 else split}")
                # M6 large shift (information, not an error: real covariate shift exists)
                if t.get("std") and h.get("mean") is not None and abs(h["mean"] - t["mean"]) / t["std"] > 1:
                    rep.warn("M6", f"{where} {col}: mean moved {abs(h['mean'] - t['mean']) / t['std']:.1f} training SDs "
                                   f"({t['mean']:.4g} -> {h['mean']:.4g}); real shift, or a preprocessing difference?")
    return rep


def _k(v):
    return repr(round(v, 9)) if isinstance(v, float) else repr(v)
