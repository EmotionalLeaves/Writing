#!/usr/bin/env python3
"""Measure prose style: sentence length, dialogue share, paragraph length.

Usage:
  python3 -I tools/style_profile.py source/book_*.txt      # source profile
  python3 -I tools/style_profile.py chapters/01-01.md      # one chapter
Importable: profile(text) -> dict
"""
import re, sys, statistics

QUOTE_RE = re.compile(
    r"“[^”]*”"            # “…”
    r"|\"[^\"\n]*\""                      # "…"
    r"|(?:(?<=^)|(?<=[\s(—-]))[‘'](?=[A-Za-z0-9.…-])[^\n]*?[.,!?…—-][’'](?=\s|$|[),;:.—-])"  # ‘…’ / '…'
)
SENT_RE = re.compile(r"(?<=[.!?…])[\"'”’)]*\s+(?=[\"'“‘(]?[A-Z])")


def strip_md(text):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    lines = [l for l in text.split("\n") if not l.startswith("#") and l.strip() not in ("⁂", "***", "* * *")]
    return "\n".join(lines)


def paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n|\n", strip_md(text)) if p.strip() and len(p.split()) > 0]


def profile(text):
    paras = paragraphs(text)
    words = sum(len(p.split()) for p in paras)
    if not words:
        return {"words": 0}
    dlg = sum(len(m.group(0).split()) for p in paras for m in QUOTE_RE.finditer(p))
    sents = [s for p in paras for s in SENT_RE.split(p) if s.strip()]
    slen = [len(s.split()) for s in sents]
    plen = [len(p.split()) for p in paras]
    return {
        "words": words,
        "sentences": len(sents),
        "avg_sentence": round(statistics.mean(slen), 2),
        "dialogue_share": round(dlg / words, 3),
        "avg_paragraph": round(statistics.mean(plen), 2),
        "paragraph_cv": round(statistics.pstdev(plen) / statistics.mean(plen), 2) if len(plen) > 1 else 0,
        "paragraphs": len(paras),
    }


def main(paths):
    tot = []
    for p in paths:
        pr = profile(open(p).read())
        tot.append((p, pr))
        print(p, pr)
    if len(tot) > 1:
        # paragraph stats exclude book_01 (OCR: paragraphs fused)
        ok = [pr for p, pr in tot if not p.endswith("book_01.txt")]
        def w(key, rows):
            return round(sum(r[key] * r["words"] for r in rows) / sum(r["words"] for r in rows), 3)
        print("AGG avg_sentence", w("avg_sentence", ok), "dialogue_share", w("dialogue_share", ok),
              "avg_paragraph", w("avg_paragraph", ok), "paragraph_cv", w("paragraph_cv", ok))


if __name__ == "__main__":
    main(sys.argv[1:])
