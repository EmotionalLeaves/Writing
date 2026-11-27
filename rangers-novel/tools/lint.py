#!/usr/bin/env python3
"""Lint a chapter file. Usage: python3 -I tools/lint.py chapters/PP-CC.md [--quiet]"""
import os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from style_profile import profile, strip_md, QUOTE_RE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Part targets (words) and chapter counts, from bible §2
PARTS = {1: (60700, 12), 2: (54000, 11), 3: (67300, 13), 4: (60900, 12), 5: (84000, 17), 6: (59700, 12),
         7: (59700, 12), 8: (77200, 15), 9: (106000, 21), 10: (101400, 20), 11: (30200, 6)}
BANDS = {"avg_sentence": (11, 15.5), "dialogue_share": (0.13, 0.33), "avg_paragraph": (30, 50)}
CRUTCH = ["suddenly", "very", "really", "just", "couldn't help but", "didn't know he was holding",
          "didn't know she was holding"]
AI_TELLS = ["tapestry", "testament", "the weight of", "something shifted", "palpable", "visceral", "intricate",
            "delve", "a dance of", "echoed through", "jaw tightened", "a chill ran down", "breath he didn't know",
            "breath she didn't know", "let out a breath", "in that moment", "a reminder that", "the silence stretched",
            "hung in the air", "wash over", "washed over", "steeled himself", "steeled herself"]
EMO = re.compile(r"\b(felt|feel|feeling) (so )?(sad|angry|happy|afraid|scared|nervous|guilty|relieved|lonely)\b|\bwas (angry|sad|happy|afraid) ", re.I)
MORAL = re.compile(r"\blearned that\b|\ba Ranger always\b|\bthe lesson was\b|\bhe realized that\b", re.I)
NOTBUT = re.compile(r"\bnot [^.!?\n]{1,40}, but\b", re.I)
WASNT = re.compile(r"\b(wasn't|was not|isn't|weren't) [^.!?\n]{1,40}\. (It|He|She|They|This|That) (was|were)\b")


def words_of(t):
    return re.findall(r"[A-Za-z']+", t.lower())


def ngrams(t, n=4):
    w = words_of(t)
    return collections.Counter(" ".join(w[i:i + n]) for i in range(len(w) - n + 1))


def known_names():
    names = set()
    for p in [os.path.join(ROOT, "bible.md")] + glob.glob(os.path.join(ROOT, "notes", "*.md")):
        names |= set(re.findall(r"\b[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)*\b", open(p).read()))
    return names


COMMON = set("""I A The He She It They We You His Her Their Then When What Why How Where There This That These Those If As At In On
Of For With To From By Not No Yes Well Now So Still Even Perhaps Maybe Once Only After Before Again All Some One Two Three Four Five
Six Seven Eight Nine Ten Sir Lord Lady My Your Our Its Was Were Had Have Has Do Did Is Are Be Oh Ah Good Right Come Look Let Here
Who Or Nor Yet Into Over Under While Each Every Any Many Most Much More Less Too Very But And Because Though Although Until Unless
God Gods King Queen Prince Princess Baron Ranger Rangers Craftmaster Battlemaster Commandant Master Mistress Father Mother""".split())


def main(path, quiet=False):
    raw = open(path).read()
    text = strip_md(raw)
    m = re.search(r"(\d\d)-(\d\d)\.md$", path)
    part, ch = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    out = []
    pr = profile(raw)
    tgt = PARTS.get(part, (0, 1))
    ctarget = round(tgt[0] / tgt[1]) if part else 0
    out.append(f"WORDS {pr['words']} / target {ctarget} ({pr['words'] / ctarget:.0%})" if ctarget else f"WORDS {pr['words']}")
    if ctarget and not (4000 <= pr["words"] <= 6000):
        out.append("  !! chapter outside 4,000–6,000")
    for k, (lo, hi) in BANDS.items():
        v = pr.get(k, 0)
        flag = "" if lo <= v <= hi else "  !! out of band"
        out.append(f"STYLE {k} {v} (band {lo}–{hi}){flag}")
    out.append(f"STYLE paragraph_cv {pr.get('paragraph_cv')}" + ("  !! uniform" if pr.get("paragraph_cv", 1) < 0.6 else ""))
    # narration-only text (dialogue stripped)
    narr = QUOTE_RE.sub(" ", text)
    ex = narr.count("!")
    if ex:
        out.append(f"EXCLAIM outside dialogue: {ex}")
    low = text.lower()
    for c in CRUTCH:
        n = len(re.findall(r"\b" + re.escape(c) + r"\b", low))
        if n:
            out.append(f"CRUTCH '{c}': {n}")
    for c in AI_TELLS:
        n = low.count(c)
        if n:
            out.append(f"AI-TELL '{c}': {n}")
    for rx, lab in ((EMO, "NAMED-EMOTION"), (MORAL, "MORAL"), (NOTBUT, "NOT-X-BUT"), (WASNT, "WASNT-IT-WAS")):
        hits = [x.group(0) for x in rx.finditer(text)]
        if hits:
            out.append(f"{lab}: {len(hits)} e.g. {hits[:3]}")
    dashes = text.count("—") + text.count(" -- ")
    per = pr["words"] / dashes if dashes else float(pr["words"])
    out.append(f"EMDASH {dashes} (1 per {per:.0f} words)" + ("  !! dense" if dashes and per < 250 else ""))
    # triads: "X, Y and Z" adjective/clause groups
    triads = re.findall(r"\b\w+, \w+,? and \w+\b", narr)
    if len(triads) > pr["words"] / 700:
        out.append(f"TRIADS {len(triads)} (watch habitual threes) e.g. {triads[:3]}")
    # repeated 4-grams vs previous three chapters
    files = sorted(glob.glob(os.path.join(ROOT, "chapters", "[0-9][0-9]-[0-9][0-9].md")))
    files = [f for f in files if not f.endswith("-00.md")]
    if path in [os.path.abspath(f) for f in files] or os.path.abspath(path) in [os.path.abspath(f) for f in files]:
        idx = [os.path.abspath(f) for f in files].index(os.path.abspath(path))
        prev = files[max(0, idx - 3):idx]
    else:
        prev = files[-3:]
    mine = ngrams(text)
    stop4 = {"one of the", "out of the"}
    rep = collections.Counter()
    for f in prev:
        other = ngrams(strip_md(open(f).read()))
        for g in mine:
            if g in other and not set(g.split()) <= set("the a an of to and in on at he she it was had his her that with for as".split()):
                rep[g] += 1
    common = [g for g, _ in rep.most_common(12)]
    if common:
        out.append(f"REPEATED 4-GRAMS vs prev {len(prev)}: {common}")
    # within-chapter repeats
    self_rep = [g for g, n in mine.most_common(40) if n >= 3 and not set(g.split()) <= set("the a an of to and in on at he she it was had his her that with for as i you".split())]
    if self_rep:
        out.append(f"SELF-REPEATS (>=3): {self_rep[:10]}")
    # names
    kn = known_names() | COMMON
    caps = re.findall(r"(?<=[a-z,;:] )([A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)*)", text)
    unk = collections.Counter(c for c in caps if c not in kn)
    if unk:
        out.append(f"NAMES not in bible/notes: {dict(unk.most_common(25))}")
    # originality gates (source text is local-only; skipped if absent)
    if glob.glob("source/book_*.txt"):
        import subprocess
        here = os.path.dirname(os.path.abspath(__file__))
        ov = subprocess.run([sys.executable, "-I", os.path.join(here, "overlap.py"), "7", path], capture_output=True, text=True).stdout
        runs = [l.strip() for l in ov.splitlines() if l.startswith("    ")]
        if runs:
            out.append(f"!! SOURCE-OVERLAP runs>=7 words: {len(runs)} e.g. {runs[:6]}")
        ds = subprocess.run([sys.executable, "-I", os.path.join(here, "dialogue_sim.py"), "0.65", path], capture_output=True, text=True).stdout
        dl = [l.strip() for l in ds.splitlines() if l.startswith("   ") and "|" in l]
        if dl:
            out.append(f"!! SOURCE-DIALOGUE paraphrase >=0.65: {len(dl)} e.g. {dl[:4]}")
    print(f"== {os.path.basename(path)}")
    print("\n".join(out))


if __name__ == "__main__":
    for a in sys.argv[1:]:
        if not a.startswith("--"):
            main(a, "--quiet" in sys.argv)
