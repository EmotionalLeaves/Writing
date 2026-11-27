"""Flag runs of >=N identical words shared between a chapter and the source books (originality check)."""
import re, sys, glob
N = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 7
files = [a for a in sys.argv[1:] if not a.isdigit()] or sorted(glob.glob('chapters/[0-9]*.md'))
tok = lambda t: re.findall(r"[a-z0-9']+", t.lower().replace('’', "'"))
src = set()
for f in glob.glob('source/book_*.txt'):
    w = tok(open(f, errors='ignore').read())
    src.update(tuple(w[i:i+N]) for i in range(len(w)-N+1))
total = 0
for f in files:
    t = re.sub(r'<!--.*?-->', '', open(f).read(), flags=re.S)
    w = tok(t); hits = []; i = 0
    while i <= len(w)-N:
        if tuple(w[i:i+N]) in src:
            j = i+N
            while j < len(w) and tuple(w[j-N+1:j+1]) in src: j += 1
            hits.append(' '.join(w[i:j])); i = j
        else: i += 1
    total += len(hits)
    print(f"== {f}: {len(hits)} runs >= {N} words")
    for h in hits: print('   ', h)
print('TOTAL', total)
