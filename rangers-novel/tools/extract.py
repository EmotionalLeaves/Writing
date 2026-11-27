#!/usr/bin/env python3
"""Extract the source books to clean text: source/book_NN.txt + source/report.md.

Usage: python3 -I tools/extract.py ORIGINALS_DIR SOURCE_DIR [NN ...]
"""
import os, re, sys, subprocess, collections
from bs4 import BeautifulSoup, Comment

BOOKS = {  # canonical number -> (title, content signature)
    1: ("The Ruins of Gorlan", "RUINS OF GORLAN"),
    2: ("The Burning Bridge", "Burning Bridge"),
    3: ("The Icebound Land", "Icebound Land"),
    4: ("The Battle for Skandia", "Battle for Skandia"),
    5: ("The Sorcerer of the North", "Sorcerer of the North"),
    6: ("The Siege of Macindaw", "Siege of Macindaw"),
    7: ("Erak's Ransom", "ERAK'S RANSOM"),
    8: ("The Kings of Clonmel", "KINGS OF CLONMEL"),
    9: ("Halt's Peril", "Halt's Peril"),
    10: ("The Emperor of Nihon-Ja", "Emperor of Nihon-Ja"),
    11: ("The Lost Stories", "Lost Stories"),
}
NUMWORDS = ("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
            "sixteen seventeen eighteen nineteen twenty").split()
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}
LOST_STORIES = ["DEATH OF A HERO", "THE INKWELL AND THE DAGGER", "THE ROAMERS", "PURPLE PROSE",
                "DINNER FOR FIVE", "THE BRIDAL DANCE", "THE WOLF", "AND ABOUT TIME TOO"]


def word2num(w):
    w = w.lower().strip()
    if w in NUMWORDS:
        return NUMWORDS.index(w) + 1
    m = re.fullmatch(r"(twenty|thirty|forty|fifty|sixty)(?:[- ](\w+))?", w)
    if m:
        base = TENS[m.group(1)]
        if m.group(2):
            if m.group(2) not in NUMWORDS[:9]:
                return None
            base += NUMWORDS.index(m.group(2)) + 1
        return base
    return None


def raw_text(path):
    if path.lower().endswith(".pdf"):
        r = subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True)
        t = r.stdout
        if len(t.split()) < 1000:  # fallback
            from pypdf import PdfReader
            t = "\n".join((p.extract_text() or "") for p in PdfReader(path).pages)
        return t, True
    data = open(path, "rb").read()
    try:
        raw = data.decode("utf-8")
    except UnicodeDecodeError:
        raw = data.decode("cp1252", "replace")
    s = BeautifulSoup(raw, "html.parser")
    title = s.title.get_text() if s.title else ""
    for tg in s(["script", "style", "nav", "header", "footer", "aside", "form", "title"]):
        tg.decompose()
    for c in s.find_all(string=lambda x: isinstance(x, Comment)):
        c.extract()
    for br in s.find_all("br"):
        br.replace_with("\n")
    for tg in s.find_all(["p", "div", "h1", "h2", "h3", "h4", "li", "hr", "tr"]):
        tg.insert_before("\n\n")
        tg.insert_after("\n\n")
    return title + "\n\n" + s.get_text(), False


def identify(text):
    """Pick the book whose title (or a unique content marker) dominates the text."""
    tl = text.lower().replace("’", "'").replace("&#8217;", "'")
    if "the inkwell and the dagger" in tl and "death of a hero" in tl:
        return 11
    scores = {n: tl.count(sig.lower()) for n, (_, sig) in BOOKS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else None


def heading_num(line):
    l = line.strip()
    m = re.fullmatch(r"(?:chapter\s+)?(\d{1,2})", l, re.I)
    if m:
        return int(m.group(1))
    m = re.fullmatch(r"(?:chapter\s+)?([A-Za-z]+(?:[- ][A-Za-z]+)?)", l, re.I)
    if m:
        return word2num(m.group(1))
    return None


def is_text_start(lines, i):
    """Next non-blank line after i looks like the start of narrative."""
    for j in range(i + 1, min(i + 300, len(lines))):
        s = lines[j].strip()
        if not s:
            continue
        if heading_num(s) is not None:
            return False
        return bool(re.match(r"[^a-z\s]", s)) and len(s) > 3
    return False


def prev_ends_sentence(lines, i):
    for j in range(i - 1, max(i - 40, -1), -1):
        s = lines[j].strip()
        if s:
            return bool(re.search(r"[.!?\"'”’…)\-—]$", s)) or s.isupper()
    return True


def caps_start(lines, i):
    """Next non-blank line opens with >=3 upper-case words (US-edition chapter openings)."""
    for j in range(i + 1, min(i + 300, len(lines))):
        s = lines[j].strip()
        if not s:
            continue
        ws = re.findall(r"[A-Za-z']+", s)[:3]
        return len(ws) >= 2 and all(w.isupper() for w in ws) and heading_num(s) is None
    return False


def find_chapters(lines, start=0, end=None, caps=None):
    """Sequentially locate headings 1..N. Returns list of (line_index, number)."""
    end = end or len(lines)
    if caps is None:
        cands = [i for i in range(start, end) if heading_num(lines[i]) is not None]
        caps = sum(caps_start(lines, i) for i in cands) >= 8
    found, want, i = [], 1, start
    while i < end:
        n = heading_num(lines[i])
        if n == want:
            ok = caps_start(lines, i) if caps else (
                is_text_start(lines, i) and (n == 1 or prev_ends_sentence(lines, i)))
            if ok:
                found.append((i, n))
                want += 1
        i += 1
    return found


def pdf_pages(path):
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", path], capture_output=True, text=True).stdout).group(1))
    t = subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True).stdout
    pages = t.split("\f")
    if len(pages) < n * 0.9:
        pages = [subprocess.run(["pdftotext", "-f", str(k), "-l", str(k), path, "-"], capture_output=True, text=True).stdout for k in range(1, n + 1)]
    out = []
    for k, pg in enumerate(pages[:n]):
        if len(pg.strip()) < 20:  # OCR near-empty pages that may hold text as images
            try:
                img = f"/tmp/ocr_{os.getpid()}_{k}"
                subprocess.run(["pdftoppm", "-r", "300", "-f", str(k + 1), "-l", str(k + 1), "-png", path, img], check=True, capture_output=True)
                import glob
                for g in glob.glob(img + "*.png"):
                    o = subprocess.run(["tesseract", g, "-"], capture_output=True, text=True).stdout
                    os.remove(g)
                    if len(o.split()) > 30:
                        pg = o
            except Exception:
                pass
        out.append(pg)
    return out


def outline_starts(path):
    from pypdf import PdfReader
    r = PdfReader(path)
    acc = []
    def walk(o, d=0):
        for x in o:
            if isinstance(x, list):
                walk(x, d + 1)
            else:
                try:
                    acc.append((d, x.title.strip(), r.get_destination_page_number(x)))
                except Exception:
                    pass
    walk(r.outline)
    return acc


RUNHEAD = re.compile(r"^\d{0,3}\s*(RANGER.?S\s*APPRENTICE|THE\s*RUINS\s*OF\s*GORLAN|JOHN\s*FLANAGAN|HALT.S PERIL|THE KINGS OF CLONMEL|ERAK.S RANSOM)\s*\d{0,3}$", re.I)


def clean_lines(lines):
    # drop repeated running headers/footers (short lines seen many times)
    cnt = collections.Counter(l.strip() for l in lines if 0 < len(l.strip()) < 60)
    junk = {k for k, v in cnt.items() if v >= 15 and heading_num(k) is None and not re.search(r"[.?!\"”]$", k)}
    out = []
    for l in lines:
        s = l.strip()
        if s in junk or RUNHEAD.match(s):
            continue
        out.append(l.rstrip())
    return out, junk


def to_paragraphs(lines, wrapped):
    """Join lines into paragraphs. HTML: blank lines separate paragraphs (lines inside are joined).
    Wrapped (PDF/hard-wrapped HTML): use line-length heuristic."""
    paras, cur = [], []
    lens = [len(l.strip()) for l in lines if len(l.strip()) > 20]
    width = sorted(lens)[int(len(lens) * 0.9)] if lens else 80
    for l in lines:
        s = l.strip()
        if not s:
            if cur and not wrapped:
                paras.append(" ".join(cur)); cur = []
            continue
        if re.fullmatch(r"\d{1,3}", s):  # stray page numbers
            continue
        if cur and cur[-1].endswith("-") and re.match(r"[a-z]", s):
            cur[-1] = cur[-1][:-1] + s
        else:
            cur.append(s)
        if wrapped and len(s) < width * 0.82 and re.search(r"[.!?\"'”’:…—]$", s):
            paras.append(" ".join(cur)); cur = []
    if cur:
        paras.append(" ".join(cur))
    return [re.sub(r"\s+", " ", p).strip() for p in paras if p.strip()]


def extract_book(path):
    text, is_pdf = raw_text(path)
    num = identify(text)
    text = text.replace("\f", "\n").replace("\r", "").replace("\xa0", " ").replace("­", "")
    lines = text.split("\n")
    lines, junk = clean_lines(lines)
    # hard-wrapped HTML? (Gorlan): many lines without blank separation
    nonblank = [l for l in lines if l.strip()]
    blank_ratio = (len(lines) - len(nonblank)) / max(1, len(lines))
    wrapped = is_pdf or (blank_ratio < 0.25)
    chapters = []  # (heading, [lines])
    if is_pdf and num in (10, 11):
        pages = [pg.replace("\r", "").replace("\xa0", " ") for pg in pdf_pages(path)]
        if num == 11:
            ol = outline_starts(path)
            marks, story = [], None
            for d, title, pg in ol:
                if d == 0:
                    story = title
                    if title.upper().startswith(("FOREWORD",)):
                        marks.append((pg, "Frame (foreword)"))
                    elif title.upper().startswith("AND ABOUT TIME TOO"):
                        marks.append((pg, "And About Time Too"))
                    elif title.upper().startswith(("AFTERWORD", "ALSO BY")):
                        marks.append((pg, None))
                else:
                    marks.append((pg, f"{story.title()} {title.split()[-1]}"))
            marks.sort()
        else:
            marks = []
            n = 0
            for k, pg in enumerate(pages):
                ls = [l for l in pg.split("\n") if l.strip()]
                if not ls or k < 12:
                    continue
                first = ls[0].strip()
                if re.match(r"(Acknowledgements|About the author)", first):
                    marks.append((k, None)); break
                if 20 <= len(ls) <= 30 and re.match(r"[A-Z\u2018']", first):
                    prev = [l for l in pages[k - 1].split("\n") if l.strip()]
                    if not prev or re.search(r"[.!?\u2019\u201d'\"\u2026]$", prev[-1].strip()) or len(prev) < 30:
                        marks.append((k, "?"))
            # merge false splits (chapter-end pages that look like openings): < 600 words
            def wc(a, b):
                return len(" ".join(pages[a:b]).split())
            merged = []
            for j, (pg, h) in enumerate(marks):
                nxt = marks[j + 1][0] if j + 1 < len(marks) else len(pages)
                if h == "?" and merged and wc(pg, nxt) < 600:
                    continue
                merged.append((pg, h))
            marks, n = [], 0
            for pg, h in merged:
                if h == "?":
                    n += 1
                    h = f"Chapter {n}"
                marks.append((pg, h))
            if n > 54:  # last split is the epilogue
                last = max(i for i, (pg, h) in enumerate(marks) if h and h.startswith("Chapter"))
                marks[last] = (marks[last][0], "Epilogue")
        for j, (pg, h) in enumerate(marks):
            if h is None:
                continue
            end = marks[j + 1][0] if j + 1 < len(marks) else len(pages)
            ls = "\n".join(pages[pg:end]).split("\n")
            ls, _ = clean_lines(ls)
            ls = [l for l in ls if not re.fullmatch(r"\s*(Chapter \d+|[A-Z][A-Z ,.'\u2019!?-]{6,})\s*", l) or len(l.split()) > 8]
            chapters.append((h, ls))
    elif num == 11:
        # story titles in caps, then numbered chapters inside each story
        idxs = []
        for t in LOST_STORIES:
            cands = [i for i, l in enumerate(lines) if l.strip().upper().startswith(t)]
            cands = [i for i in cands if is_text_start(lines, i) or any(heading_num(lines[k]) == 1 for k in range(i + 1, min(i + 12, len(lines))))]
            if cands:
                idxs.append((cands[-1] if len(cands) > 1 else cands[0], t))
        idxs.sort()
        # the "AFTERWORD" ends the book
        aft = [i for i, l in enumerate(lines) if l.strip() == "AFTERWORD"]
        bookend = aft[-1] if aft else len(lines)
        # prologue (frame) = from first "Redmont" frame text up to first story
        for k, (si, title) in enumerate(idxs):
            se = idxs[k + 1][0] if k + 1 < len(idxs) else bookend
            subs = find_chapters(lines, si + 1, se)
            if not subs:
                chapters.append((title.title(), lines[si + 1:se]))
            else:
                if subs[0][0] - si > 3:
                    chapters.append((f"{title.title()} (preface)", lines[si + 1:subs[0][0]]))
                for j, (ci, n) in enumerate(subs):
                    ce = subs[j + 1][0] if j + 1 < len(subs) else se
                    chapters.append((f"{title.title()} {n}", lines[ci + 1:ce]))
        frame_start = idxs[0][0] if idxs else 0
        pre = lines[:frame_start]
        # keep framing prologue text after the contents list (heuristic: last 'Prologue'-ish long run)
        long_idx = [i for i, l in enumerate(pre) if len(l.strip()) > 60]
        if long_idx:
            chapters.insert(0, ("Frame (prologue)", pre[long_idx[0]:]))
    elif num == 1:
        # OCR'd scan: chapter numbers collide with page numbers, so split on the
        # US-edition small-caps chapter openings instead (>=4 upper-case words).
        opens = []
        for i, l in enumerate(lines):
            st = l.strip()
            ws = re.findall(r"[A-Za-z']+", st)[:4]
            if len(ws) >= 4 and all(w.isupper() for w in ws) and len(st) > 25 \
                    and not re.search(r"RANGER.S APPRENTICE|GORLAN|PHILOMEL", st):
                opens.append(i)
        bookend = len(lines)
        for k, oi in enumerate(opens):
            h = "Prologue" if k == 0 else ("Epilogue" if k == len(opens) - 1 else f"Chapter {k}")
            be = opens[k + 1] if k + 1 < len(opens) else bookend
            seg = lines[oi:be]
            # drop the trailing chapter-number / page-number line before the next opening
            while seg and (not seg[-1].strip() or re.fullmatch(r"[\dA-Z ]{1,12}", seg[-1].strip())):
                seg.pop()
            chapters.append((h, seg))
    else:
        found = find_chapters(lines)
        # end of book: epilogue or last chapter, cut back matter
        endmarks = [i for i, l in enumerate(lines) if re.fullmatch(r"\s*(ABOUT THE AUTHOR|About the Author|Also by John Flanagan.*|Acknowledgements|ACKNOWLEDGMENTS|Excerpt.*|Read on for.*|Sneak peek.*|The Ranger.s Apprentice Epic.*|THE RANGER.S APPRENTICE EPIC.*)\s*", l)]
        epi = [i for i, l in enumerate(lines) if re.fullmatch(r"\s*(Chapter\s+)?(Epilogue|EPILOGUE)\s*", l) and is_text_start(lines, i)]
        pro = [i for i, l in enumerate(lines) if re.fullmatch(r"\s*(Prologue|PROLOGUE)\s*", l) and is_text_start(lines, i)]
        bounds = []
        if pro and found and pro[-1] < found[0][0]:
            bounds.append((pro[-1], "Prologue"))
        bounds += [(i, f"Chapter {n}") for i, n in found]
        last_epi = None
        if epi and found and epi[-1] > found[-1][0]:
            last_epi = epi[-1]
            bounds.append((last_epi, "Epilogue"))
        tail_start = bounds[-1][0] if bounds else 0
        ends = [e for e in endmarks if e > tail_start]
        bookend = ends[0] if ends else len(lines)
        for k, (bi, h) in enumerate(bounds):
            be = bounds[k + 1][0] if k + 1 < len(bounds) else bookend
            chapters.append((h, lines[bi + 1:be]))
    out_ch = []
    for h, ls in chapters:
        out_ch.append((h, to_paragraphs(ls, wrapped)))
    # trim back matter that slipped into the final chapter
    if out_ch:
        h, ps = out_ch[-1]
        for k, para in enumerate(ps):
            if re.match(r"(About the author|John Flanagan.s bestselling|Also by John Flanagan|THE RANGER.S APPRENTICE EPIC)", para, re.I) or "rangersapprentice.com" in para:
                out_ch[-1] = (h, ps[:k]); break
    return num, out_ch, {"junk": sorted(junk)[:15], "wrapped": wrapped, "pdf": is_pdf}


BOILER = re.compile(r"copyright|all rights reserved|subscribe|https?://|www\.|sneak peek|isbn", re.I)


def main():
    orig, outdir = sys.argv[1], sys.argv[2]
    only = {int(x) for x in sys.argv[3:]}
    os.makedirs(outdir, exist_ok=True)
    report = ["# Extraction report\n"]
    rows = []
    for fn in sorted(os.listdir(orig)):
        path = os.path.join(orig, fn)
        try:
            num, chs, meta = extract_book(path)
        except Exception as e:
            report.append(f"## FAILED {fn}: {e}\n"); continue
        if num is None:
            report.append(f"## UNIDENTIFIED {fn}\n"); continue
        if only and num not in only:
            continue
        title = BOOKS[num][0]
        body = [f"# {title}\n"]
        for h, ps in chs:
            body.append(f"\n## {h}\n")
            body.extend(p + "\n" for p in ps)
        txt = "\n".join(body)
        dst = os.path.join(outdir, f"book_{num:02d}.txt")
        open(dst + ".tmp", "w").write(txt)
        os.replace(dst + ".tmp", dst)
        words = sum(len(p.split()) for _, ps in chs for p in ps)
        rows.append((num, title, words, len(chs)))
        report.append(f"## Book {num:02d} — {title}\nfile: {fn}\nwords: {words} | chapters: {len(chs)} | pdf: {meta['pdf']} | wrapped: {meta['wrapped']}\n")
        report.append("removed running lines: " + "; ".join(meta["junk"]) + "\n")
        report.append("| chapter | words | paras |\n|---|---|---|")
        nums = []
        for h, ps in chs:
            w = sum(len(p.split()) for p in ps)
            flag = " ⚠ short" if w < 800 else (" ⚠ long" if w > 9000 else "")
            report.append(f"| {h} | {w}{flag} | {len(ps)} |")
            m = re.search(r"(\d+)$", h)
            if m and not h.startswith(tuple(t.title() for t in LOST_STORIES)):
                nums.append(int(m.group(1)))
        gaps = [n for n in range(1, (max(nums) if nums else 0) + 1) if n not in nums]
        report.append(f"\nheading gaps: {gaps or 'none'}")
        allw = " ".join(p for _, ps in chs for p in ps).split()
        report.append(f"first 30: {' '.join(allw[:30])}")
        report.append(f"last 30: {' '.join(allw[-30:])}")
        hits = [p[:100] for _, ps in chs for p in ps if BOILER.search(p)]
        report.append(f"boilerplate hits: {len(hits)} " + (" || ".join(hits[:5]) if hits else "") + "\n")
    report.insert(1, "| book | title | words | chapters |\n|---|---|---|---|\n" +
                  "\n".join(f"| {n} | {t} | {w} | {c} |" for n, t, w, c in sorted(rows)) + "\n")
    rp = os.path.join(outdir, "report.md")
    open(rp + ".tmp", "w").write("\n".join(report))
    os.replace(rp + ".tmp", rp)
    print("\n".join(f"{n:2d} {t:28s} {w:7d} words {c:3d} ch" for n, t, w, c in sorted(rows)))


if __name__ == "__main__":
    main()
