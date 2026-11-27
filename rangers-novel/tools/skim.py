#!/usr/bin/env python3
"""Per-chapter skim of a source book: words, opening, closing, frequent names."""
import sys, re, collections
STOP = set("The A An And But He She It They We I You His Her Their Then When What Why How Where There This That These Those If As At In On Of For With To From By Not No Yes Well Now So Still Even Just Perhaps Maybe Once Only After Before Then Again All Some One Two Three Sir Lord Lady My Your Our Its Was Were Had Have Has Do Did Is Are Be Been Being Oh Ah Good Right Come Look Let Here Who Or Nor Yet Into Over Under While Each Every Any Many Most Much More Less Too Very Ranger Rangers Chapter".split())
def main(path, maxo=420, maxc=260):
    txt = open(path).read()
    for blk in re.split(r"\n## ", txt)[1:]:
        head, _, body = blk.partition("\n")
        paras = [p.strip() for p in body.split("\n") if p.strip()]
        w = sum(len(p.split()) for p in paras)
        names = collections.Counter(n for n in re.findall(r"\b[A-Z][a-z]{2,}(?:-[A-Z][a-z]+)?\b", body) if n not in STOP)
        o = " ".join(paras[:2])[:maxo]; c = paras[-1][-maxc:] if paras else ""
        print(f"[{head}] {w}w | {', '.join(n for n,_ in names.most_common(9))}\n  OPEN: {o}\n  END: …{c}")
if __name__ == "__main__":
    main(sys.argv[1])
