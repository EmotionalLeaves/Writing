"""Flag lines of dialogue that closely paraphrase a line of source dialogue.
Usage: python3 -I tools/dialogue_sim.py [threshold] chapters/PP-CC.md ...
For each quoted speech in the chapter (>=6 words), finds the most similar quoted speech in the
source books (3-gram shingle retrieval, then difflib ratio on words) and prints those >= threshold."""
import re, sys, glob, difflib
from collections import defaultdict
args = sys.argv[1:]
TH = float(args.pop(0)) if args and re.match(r'^0?\.\d+$', args[0]) else 0.55
QUOTE = re.compile(r'[“"]([^”"]{12,}?)[”"]')
tok = lambda t: re.findall(r"[a-z0-9']+", t.lower().replace('’', "'"))
src_q = []
for f in sorted(glob.glob('source/book_*.txt')):
    for m in QUOTE.finditer(open(f, errors='ignore').read()):
        w = tok(m.group(1))
        if len(w) >= 5: src_q.append((f[-6:-4], w))
idx = defaultdict(set)
for i, (_, w) in enumerate(src_q):
    for j in range(len(w) - 2): idx[tuple(w[j:j+3])].add(i)
grand = 0
for f in args:
    t = re.sub(r'<!--.*?-->', '', open(f).read(), flags=re.S)
    hits = []
    for m in QUOTE.finditer(t):
        w = tok(m.group(1))
        if len(w) < 6: continue
        cand = defaultdict(int)
        for j in range(len(w) - 2):
            for i in idx.get(tuple(w[j:j+3]), ()): cand[i] += 1
        best = (0, None)
        for i, _ in sorted(cand.items(), key=lambda x: -x[1])[:25]:
            r = difflib.SequenceMatcher(None, w, src_q[i][1]).ratio()
            if r > best[0]: best = (r, i)
        if best[0] >= TH:
            hits.append((best[0], ' '.join(w), src_q[best[1]][0], ' '.join(src_q[best[1]][1])))
    grand += len(hits)
    print(f"== {f}: {len(hits)} dialogue lines >= {TH}")
    for r, a, b, s in sorted(hits, reverse=True):
        print(f"   {r:.2f} | {a[:110]}\n        B{b}: {s[:110]}")
print('TOTAL', grand)
