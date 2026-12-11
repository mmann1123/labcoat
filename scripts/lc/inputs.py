"""M-rules: what the model actually receives. prov.capture() profiles the final input matrix (after every
preprocessing step) for each split; these rules compare prediction-time inputs with training inputs, so a zero-filled
month, a swapped column, a wrong scaler or a unit change is caught without anyone describing the pipeline.
M8 and M9 also compare the inputs with the data dictionary and look for identifiers a model should never see."""
import csv
import fnmatch
import glob
import os
import re

from .util import Report, acked, parse_entries, read_json

# Data dictionary roles. A model may receive the INPUT roles; the others describe a column the dataset needs (to split,
# weight, cluster, score or map) that must never be in the matrix the model is fitted on.
INPUT = {"feature", "covariate", "treatment", "fixed_effect", "trend"}
NOT_INPUT = {"id", "group", "target", "outcome", "label", "weight", "meta", "geometry"}
ID_TOKENS = {"id", "fid", "uid", "gid", "oid", "objectid", "rowid", "uuid", "guid"}  # anywhere in a name: plot_id, FID
ID_NAMES = {"index", "level_0", "unnamed: 0", "unnamed:0", "row", "rownum", "row_number", "idx", "pid",
            "point", "points", "point_id", "pointid", "pt_id", "ptid"}  # only as the whole name: not dew_point, ndvi_idx
MIN_ROWS = 50  # below this, an integer feature can be unique per row by chance
# How each study type weighs the soft evidence. In prediction an id or an undeclared column in X is how leaks start; in
# causal, experiment and synthesis work the design matrix legitimately holds unit and stratum codes (fixed effects),
# so a name that reads like an id, or a dictionary that is only a list of units, is information rather than a warning.
STRICT_TYPES = {"prediction", "measurement", None}


def dictionary(study):
    """[(pattern, role, exact)] from the data dictionary. column may be a glob pattern (B*_*); a row with no role is
    a feature. exact is True when the row names one column rather than a pattern."""
    path = study.r(study.config.get("data_dictionary") or "labcoat/data_dictionary.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = [(r["column"].strip(), (r.get("role") or "").strip().lower()) for r in csv.DictReader(f)
                if (r.get("column") or "").strip()]
    return [(c, role or "feature", not re.search(r"[*?\[]", c), bool(role)) for c, role in rows]


def tag_types(study):
    """{inputs tag: study type} from each experiment's contract; an experiment's own type beats the study's."""
    from . import types
    from .data import load_contract
    default, out = types.study_type(study), {}
    for e in parse_entries(study.p("experiments.md")):
        rel = e["fields"].get("contract")
        if not rel or not os.path.exists(study.r(rel)):
            continue
        tag = load_contract(study, study.r(rel)).get("inputs")
        if tag:
            own = e["fields"].get("type")
            out[tag] = types.resolve(own) if own else default
    return out, default


def contract_roles(study):
    """[(column, role)] that every experiment's contract already names: its id_col, target and series ids."""
    from .data import load_contract
    out = []
    for e in parse_entries(study.p("experiments.md")):
        rel = e["fields"].get("contract")
        if not rel or not os.path.exists(study.r(rel)):
            continue
        c = load_contract(study, study.r(rel))
        for k, role in (("id_col", "id"), ("target", "target")):
            if c.get(k):
                out.append((str(c[k]), role))
        for sr in c.get("series") or []:
            ids = sr.get("id") or []
            out += [(str(i), "id") for i in ([ids] if isinstance(ids, str) else ids)]
    return out


def _base(col):
    return col[:-len("__missing")] if col.endswith("__missing") else col


def _roles(col, rows, exact_only=False):
    """Roles of the rows that match a column (its missing indicator follows the column). Exact rows beat patterns."""
    base = _base(col)
    hit = [r for r in rows if (not exact_only or r[2]) and fnmatch.fnmatchcase(base, r[0])]
    exact = [r for r in hit if len(r) > 2 and r[2]]
    return {r[1] for r in (exact or hit)}


def _chosen(col, rows):
    """Input roles a row names this exact column with on purpose (a role filled in, not the default)."""
    return {r[1] for r in rows if r[2] and r[3] and r[0] == _base(col)} & INPUT


def id_name(col):
    """True when a column name reads like an identifier: id, FID, objectid, plot_id, rowID, point, ..."""
    toks = re.split(r"[^a-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", col).lower())
    return col.strip().lower() in ID_NAMES or any(t in ID_TOKENS for t in toks)


def id_values(rec):
    """Why a captured column's values look like a row identifier, or None. Needs a capture made by prov 0.8.0+.
    A row counter steps by one; a shuffled one is unique per row and dense (its range is near the row count). Unique
    alone is not enough: elevation in metres or a count can be unique across a few hundred rows."""
    if not rec or not rec.get("integer"):
        return None
    n = (rec.get("n") or 0) - (rec.get("missing") or 0)
    if n < MIN_ROWS:
        return None
    if (rec.get("row_step_one") or 0) >= 0.99:
        return "an integer that steps by one from row to row"
    lo, hi = rec.get("min"), rec.get("max")
    if rec.get("unique_per_row") and lo is not None and hi - lo + 1 <= 2 * n:
        return "an integer unique to every row with no gaps to speak of, like a row number"
    return None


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
    rows, used = dictionary(study), set()
    named = contract_roles(study)
    kinds, default = tag_types(study)
    odd = sorted({r[1] for r in rows} - INPUT - NOT_INPUT)
    if odd:
        rep.warn("M8", f"data dictionary roles labcoat does not know: {', '.join(odd)}; inputs may have "
                       f"{', '.join(sorted(INPUT))}; never {', '.join(sorted(NOT_INPUT))}")
    for tag, splits in caps.items():
        train = splits.get("train")
        if not train:
            rep.err("M0", f"inputs/{tag}: no 'train' capture to compare against")
            continue
        tcols = train["order"]
        _declared_and_ids(study, rep, tag, train, rows, named, ack, used, kinds.get(tag, default))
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
    unused = sorted(r[0] for r in rows if r[1] in INPUT and r[2] and r[0] not in used)
    if caps and unused:
        rep.info("M8", f"declared as features in the data dictionary but no captured model receives them: "
                       f"{', '.join(unused[:8])}{' ...' if len(unused) > 8 else ''}")
    return rep


def _declared_and_ids(study, rep, tag, train, rows, named, ack, used, kind):
    """M8: inputs against the data dictionary and the contracts. M9: no input is a row identifier.
    Blocks (error) only on hard evidence: a column marked as a non-input reached the model, or its values count rows.
    Softer evidence (an id-like name, a column the dictionary does not list) warns in prediction and measurement
    studies, where it is how leaks start, and is information in causal, experiment and synthesis studies, whose
    design matrices hold unit and stratum codes on purpose. Gate 6 runs at strict, where warnings must be resolved."""
    where, undeclared = f"inputs/{tag}", []
    soft = rep.warn if kind in STRICT_TYPES else rep.info
    tcols = train["order"]
    uses_roles = any(r[3] for r in rows)
    if not uses_roles:
        what = ("declares no columns" if not rows else
                "gives no column a role, so it is read as a list of units and ranges rather than of model inputs")
        soft("M8", f"{where}: the data dictionary {what}; the model's {len(tcols)} inputs are not checked against "
                   "it. Fill the role column in labcoat/data_dictionary.csv: feature (or covariate, treatment, "
                   "fixed_effect, trend) for what a model may receive, id, group, target, weight, meta or geometry for "
                   "what it must not; patterns such as B*_* are allowed")
    for col in tcols:
        used.add(_base(col))
        if acked(study, ack, f"M:{tag}:{col}"):
            continue
        chosen = _chosen(col, rows)
        if not acked(study, ack, f"M8:{tag}:{col}"):
            fixed = _roles(col, named)
            roles = _roles(col, rows)
            if "target" in fixed:
                rep.err("M8", f"{where} {col}: an experiment's contract names it as the target, but the model "
                              "receives it; drop it from the inputs")
            elif fixed and not chosen:
                rep.err("M8", f"{where} {col}: an experiment's contract names it as the id column, but the model "
                              "receives it; drop it, or if the design needs it (unit fixed effects), give it role "
                              "fixed_effect in the data dictionary")
            elif roles and not roles & INPUT:
                hint = (" Groups and weights go to the fit as groups= or sample_weight=, not in X."
                        if roles & {"group", "weight"} else "")
                rep.err("M8", f"{where} {col}: the data dictionary marks it {'/'.join(sorted(roles))}, but the model "
                              f"receives it.{hint} Drop it from the inputs, or capture X after the step that drops it")
            elif not roles and uses_roles:
                undeclared.append(col)
        if col.endswith("__missing") or acked(study, ack, f"M9:{tag}:{col}"):
            continue
        why = id_values(train["columns"].get(col))
        if chosen:
            if why:
                rep.info("M9", f"{where} {col}: {why}; the data dictionary declares it {'/'.join(sorted(chosen))}, "
                               "so it stays in")
        elif why:
            rep.err("M9", f"{where} {col}: {why}, so it identifies rows rather than describing them; a model can "
                          "memorise training rows by it and it means nothing on new data. Drop it; if it is a real "
                          "input (a time trend, a count), declare it in the data dictionary with role trend or "
                          "feature on its own row")
        elif id_name(col):
            soft("M9", f"{where} {col}: the name reads like an identifier; drop it, or declare it in the data "
                       "dictionary on its own row (role feature, or fixed_effect for unit or stratum codes)")
    if undeclared:
        soft("M8", f"{where}: {len(undeclared)} input column(s) not in the data dictionary: "
                   f"{', '.join(undeclared[:8])}{' ...' if len(undeclared) > 8 else ''}. Declare each one (a pattern "
                   "row covers many), or drop it from the inputs if the model should not have it")


def _k(v):
    return repr(round(v, 9)) if isinstance(v, float) else repr(v)
