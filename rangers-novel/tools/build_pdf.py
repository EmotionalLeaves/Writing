#!/usr/bin/env python3
"""Build the novel PDF: chapters/*.md -> HTML -> WeasyPrint -> output/<title>.pdf

Usage: python3 -I tools/build_pdf.py [--parts 1,2] [--out output/name.pdf]
"""
import os, re, sys, html, glob, time, argparse
import smartypants

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TITLE = "The Silver Oakleaf"
CREDIT = "Adapted from <i>Ranger’s Apprentice</i> by John Flanagan"
NUMWORDS = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"]

CSS = r"""
@font-face { font-family: "EBG"; src: url("FONTDIR/eb-garamond-latin-400-normal.woff"); font-weight: 400; font-style: normal; }
@font-face { font-family: "EBG"; src: url("FONTDIR/eb-garamond-latin-400-italic.woff"); font-weight: 400; font-style: italic; }
@font-face { font-family: "EBG"; src: url("FONTDIR/eb-garamond-latin-600-normal.woff"); font-weight: 600; font-style: normal; }
@font-face { font-family: "EBG"; src: url("FONTDIR/eb-garamond-latin-600-italic.woff"); font-weight: 600; font-style: italic; }
@page { size: 6in 9in; margin: 0.8in 0.75in 0.85in 0.875in;
        @bottom-center { content: counter(page); font-family: "EBG", "Liberation Serif", serif; font-size: 9.5pt; } }
@page :left  { margin-left: 0.75in;  margin-right: 0.875in; }
@page :right { margin-left: 0.875in; margin-right: 0.75in; }
@page front { @bottom-center { content: none; } }
@page partpage { @bottom-center { content: none; } }
@page :nth(1 of chA) { @bottom-center { content: none; } }
@page :nth(1 of chB) { @bottom-center { content: none; } }
html { font-family: "EBG", "Liberation Serif", "DejaVu Serif", serif; font-size: 11pt; line-height: 1.4; }
body { margin: 0; }
p { margin: 0; text-align: justify; hyphens: auto; text-indent: 1.2em; orphans: 2; widows: 2; }
p.first, p.afterbreak { text-indent: 0; }
.lead { text-transform: uppercase; font-size: 0.86em; letter-spacing: 0.06em; }
.front { page: front; break-after: page; text-align: center; }
.titlepage { padding-top: 2.2in; }
.titlepage h1 { font-size: 30pt; font-weight: 400; letter-spacing: 0.06em; margin: 0 0 0.35in 0; }
.titlepage .credit { font-size: 11.5pt; font-style: italic; }
.titlepage .rule { margin: 0.3in auto; width: 1.2in; border-top: 0.5pt solid #444; }
.toc { page: front; break-after: page; }
.toc h2 { text-align: center; font-weight: 400; font-size: 15pt; letter-spacing: 0.15em; margin: 0.4in 0 0.3in 0; }
.toc ul { list-style: none; margin: 0; padding: 0; }
.toc li { font-size: 9.6pt; line-height: 1.32; }
.toc li.tpart { margin-top: 8pt; font-size: 10.5pt; letter-spacing: 0.05em; }
.toc li a { color: black; text-decoration: none; }
.toc li a::after { content: leader('.') target-counter(attr(href), page); }
.part { page: partpage; break-before: page; break-after: page; text-align: center; padding-top: 2.6in; }
.part .pnum { font-size: 13pt; letter-spacing: 0.3em; text-transform: uppercase; }
.part h2 { font-size: 22pt; font-weight: 400; font-style: italic; margin-top: 0.25in; }
.chapter { break-before: page; }
.chapter.a { page: chA; }
.chapter.b { page: chB; }
.chapter h3 { text-align: center; font-weight: 400; font-size: 13pt; letter-spacing: 0.22em; margin: 1.1in 0 0.06in 0; text-transform: uppercase; }
.chapter .sub { text-align: center; font-style: italic; font-size: 12pt; margin: 0 0 0.45in 0; }
.break { text-align: center; margin: 0.6em 0; font-size: 11pt; }
"""


def md_inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    t = smartypants.smartypants(t, smartypants.Attr.q | smartypants.Attr.D | smartypants.Attr.e)
    t = t.replace("--", "—")
    return t


def chapter_html(path, cid):
    raw = open(path).read()
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    lines = [l.rstrip() for l in raw.split("\n")]
    pov, sub, body = "", "", []
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and lines[i].startswith("# "):
        pov = lines[i][2:].strip(); i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and re.fullmatch(r"\*[^*]+\*", lines[i].strip()):
        sub = lines[i].strip()[1:-1]; i += 1
    paras = []
    cur = []
    for l in lines[i:]:
        if not l.strip():
            if cur: paras.append(" ".join(cur)); cur = []
        else:
            cur.append(l.strip())
    if cur: paras.append(" ".join(cur))
    alt = "a" if int(cid[-2:]) % 2 else "b"
    out = [f'<section class="chapter {alt}" id="{cid}"><h3>{html.escape(pov)}</h3><div class="sub">{md_inline(sub)}</div>']
    first, after = True, False
    for p in paras:
        if p.strip() in ("⁂", "***", "* * *"):
            out.append('<div class="break">⁂</div>'); after = True; continue
        cls = "first" if first else ("afterbreak" if after else "")
        ph = md_inline(p)
        if first:
            m = re.match(r"^((?:\S+\s+){0,3}\S+)", ph)
            if m and "<" not in m.group(1):
                ph = f'<span class="lead">{m.group(1)}</span>' + ph[m.end():]
        out.append(f'<p class="{cls}">{ph}</p>' if cls else f"<p>{ph}</p>")
        first, after = False, False
    out.append("</section>")
    return pov, sub, "\n".join(out)


def build(parts=None, out=None):
    files = sorted(glob.glob(os.path.join(ROOT, "chapters", "[0-9][0-9]-[0-9][0-9].md")))
    if parts:
        files = [f for f in files if int(os.path.basename(f)[:2]) in parts]
    toc, body = [], []
    for f in files:
        pp, cc = int(os.path.basename(f)[:2]), int(os.path.basename(f)[3:5])
        if cc == 0:
            t = open(f).read()
            m = re.search(r"^## (.+)$", t, re.M)
            ptitle = m.group(1).strip() if m else ""
            pid = f"part{pp}"
            body.append(f'<section class="part" id="{pid}"><div class="pnum">Part {NUMWORDS[pp]}</div><h2>{md_inline(ptitle)}</h2></section>')
            toc.append(f'<li class="tpart"><a href="#{pid}">Part {NUMWORDS[pp]}: {md_inline(ptitle)}</a></li>')
        else:
            cid = f"c{pp:02d}{cc:02d}"
            pov, sub, h = chapter_html(f, cid)
            body.append(h)
            toc.append(f'<li><a href="#{cid}">{pp}.{cc} &#160;&#160;{html.escape(pov.title())} · <i>{md_inline(sub)}</i></a></li>')
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{TITLE}</title>
<style>{CSS.replace('FONTDIR', 'file://' + os.path.join(ROOT, 'tools', 'fonts'))}</style></head><body>
<section class="front titlepage"><h1>{TITLE}</h1><div class="rule"></div><div class="credit">{CREDIT}</div></section>
<section class="toc"><h2>CONTENTS</h2><ul>{''.join(toc)}</ul></section>
{''.join(body)}
</body></html>"""
    os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
    hp = os.path.join(ROOT, "output", "book.html")
    open(hp + ".tmp", "w").write(doc); os.replace(hp + ".tmp", hp)
    out = out or os.path.join(ROOT, "output", f"{TITLE}.pdf")
    from weasyprint import HTML
    t0 = time.time()
    HTML(filename=hp).write_pdf(out + ".tmp")
    os.replace(out + ".tmp", out)
    print(f"built {out} in {time.time() - t0:.0f}s")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts")
    ap.add_argument("--out")
    a = ap.parse_args()
    build({int(x) for x in a.parts.split(",")} if a.parts else None, a.out)
