"""lc numbers: the paper's numbers as a writer types them, a values comment above every paragraph that uses one, and
macros put in place of hand-typed literals.

A values comment shows what each macro will print, so a writer can write around it:
  % lc:values \\nSpatialAcc = 0.842 (accuracy under the spatial holdout)      (LaTeX)
  <!-- lc:values {{SpatialAcc}} = 0.842 (accuracy under the spatial holdout) -->   (Markdown, R Markdown, Quarto)
It is written by `lc numbers --annotate` from labcoat/numbers.json, never by hand; W3 flags one that went stale."""
import os
import re

from .util import md_prose, read_json, read_lines, write_text

VALUES = re.compile(r"^\s*(?:%\s*lc:values\b.*|<!--\s*lc:values\b.*-->\s*)$")


def items(study):
    """labcoat/numbers.json; failing that, the numbers file itself (a study whose scripts write numbers.tex without
    prov.Numbers): values, but no labels."""
    nums = read_json(study.p("numbers.json"), {}) or {}
    if nums:
        return nums
    path = study.r(study.config.get("numbers_file", "paper/numbers.tex"))
    if not os.path.exists(path):
        return {}
    text = "".join(read_lines(path))
    if path.endswith(".json"):
        return {k: {"value": str(v), "kind": "file"} for k, v in (read_json(path, {}) or {}).items()}
    pre = re.escape(study.config.get("numbers_prefix", "n"))
    out = {}
    for m in re.finditer(r"\\(?:re)?newcommand\{\\" + pre + r"([A-Z][A-Za-z]*)\}\{(.*)\}", text):
        v = re.sub(r"\\xspace|\$", "", m.group(2)).replace("\\%", "%").strip()
        out[m.group(1)] = {"value": v, "kind": "file", "file": study.rel(path)}
    return out


def is_md(path):
    return not path.endswith(".tex")


def token(study, key, md):
    return "{{%s}}" % key if md else "\\%s%s" % (study.config.get("numbers_prefix", "n"), key)


def describe(it):
    """What the number is: its label, else where it comes from."""
    if it.get("label"):
        return it["label"]
    if it.get("kind") == "cell":
        return f"{it.get('source')}: {it.get('selector')}"
    if it.get("kind") == "file":
        return "no label yet"
    return it.get("how") or "derived"


def gloss(it):
    """ " (what it is)" beside a value; nothing for an unlabelled number read from the numbers file."""
    return "" if it.get("kind") == "file" and not it.get("label") else f" ({describe(it)})"


def listing(study, md=False):
    """One line per key: how to type it, its value, what it is."""
    nums = items(study)
    if not nums:
        return ["no numbers yet: write paper/scripts/make_numbers.py with prov.Numbers().emit(..., label=...) and run it"]
    rows = [(token(study, k, md), it.get("value", ""), describe(it)) for k, it in sorted(nums.items())]
    w0 = max(len(r[0]) for r in rows)
    w1 = max(len(str(r[1])) for r in rows)
    return [f"{t:<{w0}}  {v:<{w1}}  {d}" for t, v, d in rows]


def _keys_in(study, prose, md, nums):
    pre = re.escape(study.config.get("numbers_prefix", "n"))
    pat = r"\{\{([A-Za-z]+)\}\}" if md else r"\\" + pre + r"([A-Z][A-Za-z]*)\b"
    out = []
    for k in re.findall(pat, prose):
        if k in nums and k not in out:
            out.append(k)
    return out


def _prose(lines, md):
    if md:
        return md_prose(lines)
    return [re.sub(r"(?<!\\)%.*", "", l) for l in lines]


def values_line(study, keys, md, nums):
    body = "; ".join(f"{token(study, k, md)} = {nums[k].get('value', '')}{gloss(nums[k])}" for k in keys)
    return f"<!-- lc:values {body} -->\n" if md else f"% lc:values {body}\n"


def _runs(lines):
    """[(start, end)] of the paragraphs: runs of non-blank lines, end exclusive."""
    out, start = [], None
    for i, l in enumerate(lines + ["\n"]):
        if l.strip() and start is None:
            start = i
        elif not l.strip() and start is not None:
            out.append((start, i))
            start = None
    return out


def annotated(study, path, nums=None):
    """(new lines, [(line number, problem)] for the values comments as they stand). Every paragraph that uses a macro
    gets one values comment, above its first line that does; a paragraph without macros gets none."""
    nums = items(study) if nums is None else nums
    md = is_md(path)
    lines = read_lines(path)
    # Take the values comments out; each one belongs to the line that follows it.
    kept, old = [], {}  # old: index in kept -> [(line number in the file, text)]
    for n, l in enumerate(lines, 1):
        if VALUES.match(l):
            old.setdefault(len(kept), []).append((n, l))
        else:
            kept.append(l)
    prose = _prose(kept, md)
    out, problems, insert, claimed = [], [], {}, set()
    for s, e in _runs(kept):
        keys, first = [], None
        for i in range(s, e):
            found = _keys_in(study, prose[i], md, nums)
            if found and first is None:
                first = i
            keys += [k for k in found if k not in keys]
        want = values_line(study, keys, md, nums) if keys else None
        if want:
            insert[first] = want
        have = [x for i in range(s, e) for x in old.get(i, [])]
        claimed.update(range(s, e))
        if have and not want:
            problems.append((have[0][0], "values comment above a paragraph with no number macros"))
        elif have and [l.strip() for _n, l in have] != [want.strip()]:
            problems.append((have[0][0], "values comment is stale (the numbers or their labels changed)"))
    for i, v in old.items():
        if i not in claimed:  # followed by a blank line or the end of the file
            problems.append((v[0][0], "values comment not attached to a paragraph"))
    for i, l in enumerate(kept):
        if i in insert:
            out.append(insert[i])
        out.append(l)
    return out, problems


def annotate(study, files):
    """Rewrite the values comments in each file. Returns the files that changed."""
    nums = items(study)
    changed = []
    for f in files:
        if not os.path.exists(f):
            continue
        new, _ = annotated(study, f, nums)
        if new != read_lines(f):
            write_text(f, "".join(new))
            changed.append(f)
    return changed


def _norm(lit):
    return re.sub(r"\s+", "", lit.replace("\\%", "%").replace("percent", "%"))


def by_value(nums):
    out = {}
    for k, it in nums.items():
        v = str(it.get("value", ""))
        if v:
            out.setdefault(_norm(v), []).append(k)
    return out


def matches(nums, literal, index=None):
    """Keys whose formatted value is this literal."""
    return sorted((index or by_value(nums)).get(_norm(literal), []))


def replace(study, files):
    """Put the macro in place of each prose literal that matches exactly one key. Returns (replaced, ambiguous):
    [(file, line, literal, key)] and [(file, line, literal, keys)]. Comments, code, tables and lit-ok lines are left
    alone."""
    nums = items(study)
    index = by_value(nums)
    lit = re.compile(study.config["literal_regex"])
    done, ambiguous = [], []
    for f in files:
        if not os.path.exists(f):
            continue
        md = is_md(f)
        lines = read_lines(f)
        prose = _prose(lines, md)
        in_tab, changed = 0, False
        for i, (orig, p) in enumerate(zip(lines, prose)):
            if "lit-ok" in orig:
                continue
            if re.search(r"\\begin\{(tabular|longtable|tabularx)\}", p):
                in_tab += 1
            if in_tab:
                if re.search(r"\\end\{(tabular|longtable|tabularx)\}", p):
                    in_tab -= 1
                continue
            if md and p != orig:  # part of the line is a comment or code: leave it to the writer
                continue
            code = p if md else re.sub(r"(?<!\\)%.*", "", orig.rstrip("\n"))
            rest = orig[len(code):] if not md else ""
            new = code
            for m in sorted({m.group(0) for m in lit.finditer(code) if m.group(0).strip()}, key=len, reverse=True):
                keys = matches(nums, m, index)
                if len(keys) == 1:
                    new = new.replace(m, token(study, keys[0], md))
                    done.append((f, i + 1, m.strip(), keys[0]))
                elif len(keys) > 1:
                    ambiguous.append((f, i + 1, m.strip(), keys))
            if new != code:
                lines[i] = new + rest if not md else new
                changed = True
        if changed:
            write_text(f, "".join(lines))
    return done, ambiguous
