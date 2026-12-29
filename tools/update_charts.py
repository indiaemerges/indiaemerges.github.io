"""Rebuild the "Chart of the day" block on the front page, the chart archive (a filterable grid of
thumbnails) and one page per chart at charts/YYYY-MM-DD/.

Reads charts/charts.json (newest entry = chart of the day). Each entry:
  {"date": "YYYY-MM-DD", "file": "image in charts/", "title": "...", "topic": "Trade", "caption": "...",
   "alt": "what the chart shows, for screen readers", "source": "...",
   "link": ["optional page, e.g. /trade/#since-1988", "link text"],
   "file_mobile": "optional portrait version shown on phones (e.g. 1080x1350)"}

Optional "interactive": a spec drawn by assets/cod.js, with the image as fallback.
  Time series (default): {"data", "x", "measures", ...}
  Ranked bars: {"type": "rank", "data", "name", "value", "kind", "groups", "counts", "ref",
                "short", "extra", "up", "down", "vname", "unit"} (see rank() in assets/cod.js)
  Lines (no controls): {"type": "line", "data", "x", "series": [[column, name, colour, endValue, short]], "kind", "hlines"}
  Dated points (irregular dates, long CSV): {"type": "tline", "data", "key", "date", "value", "tier", "src",
                "series": [[key, name, colour, short]], "gapDays", "ytitle", "unit"}  (filled dot = tier "official")
  Ribbons (many categories as shares of 100% over time): {"type": "ribbons", "data", "name", "group", "groups": [[sector, colour, "label"]],
                "ticks", "split", "ytitle", "hint"} (see ribbons() in assets/cod.js)
  Dumbbell: {"type": "dumbbell", "data", "name", "sub", "a": [column, name, colour], "b": [...], "gap", "gapName", "note", "max"}

Run: python tools/update_charts.py   (the GitHub Action runs it whenever charts/ changes)
"""
import datetime as dt
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHARTS = ROOT / "charts"
E = html.escape


def nice_date(d):
    d = dt.date.fromisoformat(d)
    return f"{d.day} {d:%B %Y}"


def load():
    items = json.loads((CHARTS / "charts.json").read_text(encoding="utf-8"))
    for it in items:
        for k in ("date", "file", "title", "alt"):
            if not it.get(k):
                sys.exit(f"charts.json: an entry is missing '{k}'")
        for k in ("file", "file_mobile"):
            if it.get(k) and not (CHARTS / it[k]).exists():
                sys.exit(f"charts.json: image charts/{it[k]} not found")
    return sorted(items, key=lambda x: x["date"], reverse=True)


def picture(it):
    img = f'<img src="/charts/{E(it["file"])}" alt="{E(it["alt"])}" loading="lazy">'
    if it.get("file_mobile"):
        img = f'<picture><source media="(max-width: 640px)" srcset="/charts/{E(it["file_mobile"])}">{img}</picture>'
    return f'<a href="/charts/{E(it["file"])}">{img}</a>'


def interactive(it):
    """Interactive version (title first, then controls, legend, chart); the static image is the fallback."""
    spec = dict(it["interactive"], title=it["title"])
    if not spec["data"].startswith("/"):
        spec["data"] = "/charts/" + spec["data"]
    return (f'<div class="cod-int" data-spec="{html.escape(json.dumps(spec, ensure_ascii=False), quote=True)}">'
            f'<h3>{E(it["title"])}</h3><div class="ctls cod-ui"></div><div class="legend cod-legend"></div>'
            f'<div class="plot"><div class="cod-fallback">{picture(it)}</div><div class="cod-plot"></div></div></div>')


def visual(it):
    return interactive(it) if it.get("interactive") else picture(it)


def more(it, cls=""):
    """Optional "link": ["/trade/#since-1988", "text"] shown after the caption."""
    if not it.get("link"):
        return ""
    url, text = it["link"]
    return f'<p{cls}><a href="{E(url)}">{E(text)} →</a></p>'


def front_block(it):
    src = f'<p class="cod-src">Source: {E(it["source"])}</p>' if it.get("source") else ""
    cap = (f'<p class="cod-cap">{E(it["caption"])}</p>' if it.get("caption") else "") + more(it, ' class="cod-cap"')
    sub = f'<p class="cod-sub">{E(it["subtitle"])}</p>' if it.get("subtitle") and it.get("interactive") else ""
    return f'''    <div class="sh"><h2 id="h-chart">Chart of the day</h2><a href="/charts/">All charts →</a></div>
    <figure class="cod">
      {visual(it)}
      <figcaption>
        <time datetime="{it["date"]}">{nice_date(it["date"])}</time>
        {sub}
        {cap}
        {src}
      </figcaption>
    </figure>'''


TOPIC_COLORS = {"Growth": "#F590C6", "Trade": "#6FD3EA", "Prices": "#F3E67C", "Markets": "#A99AF5",
                "Industry": "#F7A873", "Air quality": "#8FE39A", "Health": "#FFFFFF",
                "Agriculture": "#C9A27E", "Energy": "#FCB89E"}
HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="https://indiaemerges.com{path}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
{og}<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Sans+Condensed:wght@500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/ie.css">
<link rel="stylesheet" href="/assets/cod.css">
"""
FOOT = """  <footer class="sitefoot">An <a href="/">indiaemerges.com</a> page · Contact: <a href="mailto:forgingindia@indiaemerges.com">forgingindia@indiaemerges.com</a></footer>
</div>
"""
SCRIPTS = """<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"></script>
<script src="/assets/ie.js"></script>
<script src="/assets/cod.js"></script>
"""


def topic(it):
    return it.get("topic") or "Other"


def dot(t):
    return f'<i style="background:{TOPIC_COLORS.get(t, "#8E949A")}"></i>'


def thumb(it):
    """A small JPEG for the archive grid (charts/thumbs/). Without Pillow, an existing thumbnail or the full image is used."""
    src = CHARTS / it["file"]
    out = CHARTS / "thumbs" / (pathlib.Path(it["file"]).stem + ".jpg")
    try:
        from PIL import Image
    except ImportError:
        return "/charts/thumbs/" + out.name if out.exists() else "/charts/" + it["file"]
    if not out.exists():  # made once; delete the thumbnail if a chart's image is replaced
        out.parent.mkdir(exist_ok=True)
        im = Image.open(src).convert("RGB")
        w = 720
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        im.save(out, "JPEG", quality=82, optimize=True, progressive=True)
    return "/charts/thumbs/" + out.name


CHART_CSS = """<style>
.one{max-width:1100px;margin:22px 0 0}
.one .meta{display:flex;gap:14px;align-items:center;color:var(--ink3);font-size:15px;margin-bottom:10px}
.tag{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--ink2);display:inline-flex;align-items:center;gap:6px}
.tag i{width:9px;height:9px;border-radius:50%;display:inline-block}
.one .cod-int h3{font-size:clamp(26px,3.4vw,38px)}
.one .static h1{font-size:clamp(26px,3.4vw,38px);margin:0 0 14px}
.one img{width:100%;height:auto;display:block;border:1px solid var(--line);border-radius:10px}
.one p{color:var(--ink2);max-width:72ch;margin:14px 0 0;font-size:18px;line-height:1.6}
.one p.sub2{font-size:16px}
.one p.src{color:var(--ink3);font-size:15px;margin-top:8px}
.nbs{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;margin:40px 0 8px;max-width:1100px}
.nb{display:flex;flex-direction:column;gap:4px;padding:14px 16px;border:1px solid var(--line);border-radius:12px;background:var(--panel);text-decoration:none;color:var(--ink);min-width:0}
a.nb:hover{border-color:#777}
.nb span{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--ink3)}
.nb b{font-weight:500;line-height:1.3}
.nbs .nb.nx{text-align:right}
span.nb{border:0;background:none}
@media (max-width:600px){.nbs{grid-template-columns:minmax(0,1fr)}.nbs .nb.nx{text-align:left}span.nb{display:none}}
</style>
"""


def chart_page(it, newer, older):
    """One page per chart at /charts/YYYY-MM-DD/: the interactive chart, its text, and links to its neighbours."""
    d = it["date"]

    def nav(o, lab, cls):
        if not o:
            return '<span class="nb"></span>'
        return f'<a class="nb {cls}" href="/charts/{o["date"]}/"><span>{lab}</span><b>{E(o["title"])}</b></a>'

    og = (f'<meta property="og:title" content="{E(it["title"])}">\n'
          f'<meta property="og:image" content="https://indiaemerges.com/charts/{E(it["file"])}">\n'
          f'<meta property="og:url" content="https://indiaemerges.com/charts/{d}/">\n'
          '<meta name="twitter:card" content="summary_large_image">\n')
    head = HEAD.format(title=E(it["title"]) + " · indiaemerges", desc=E(it.get("subtitle") or it["title"]),
                       path=f"/charts/{d}/", og=og)
    body = visual(it) if it.get("interactive") else f'<div class="static"><h1>{E(it["title"])}</h1>{picture(it)}</div>'
    sub = f'<p class="sub2">{E(it["subtitle"])}</p>' if it.get("subtitle") and it.get("interactive") else ""
    cap = (f'<p>{E(it["caption"])}</p>' if it.get("caption") else "") + more(it)
    src = f'<p class="src">Source: {E(it["source"])}</p>' if it.get("source") else ""
    return (head + CHART_CSS + "</head>\n<body>\n<div class=\"wrap\">\n"
            '  <header class="top"><a class="home" href="/charts/">← All charts</a></header>\n'
            "  <main>\n"
            f'    <figure class="one" id="chart">\n'
            f'      <div class="meta"><time datetime="{d}">{nice_date(d)}</time><span class="tag">{dot(topic(it))}{E(topic(it))}</span></div>\n'
            f"      {body}\n      {sub}\n      {cap}\n      {src}\n    </figure>\n"
            f'    <nav class="nbs" aria-label="More charts">{nav(older, "← Previous chart", "pv")}{nav(newer, "Next chart →", "nx")}</nav>\n'
            "  </main>\n" + FOOT + SCRIPTS + "</body>\n</html>\n")


ARCHIVE_CSS = """<style>
.flt{display:flex;flex-wrap:wrap;gap:12px 16px;align-items:center;margin:22px 0 4px}
.flt input{font:inherit;font-size:16px;color:var(--ink);background:#000;border:1px solid var(--line2);border-radius:999px;padding:9px 16px;width:min(300px,100%);min-height:44px}
.flt input:focus{outline:2px solid var(--c1);outline-offset:1px}
.chips2{display:flex;flex-wrap:wrap;gap:8px}
.chips2 button{font:inherit;font-size:15px;color:var(--ink);background:#000;border:1px solid var(--line2);border-radius:999px;padding:7px 14px;cursor:pointer;display:inline-flex;align-items:center;gap:7px;min-height:44px}
.chips2 button:hover{border-color:#fff}
.chips2 button.on{background:#fff;color:#000;border-color:#fff}
.chips2 i{width:9px;height:9px;border-radius:50%;display:inline-block}
.chips2 small{font-size:13px;opacity:.6}
.mon h2{font-size:15px;letter-spacing:.08em;text-transform:uppercase;color:var(--ink3);font-weight:500;margin:34px 0 14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:18px}
.tile2{display:flex;flex-direction:column;border:1px solid var(--line);border-radius:12px;background:var(--panel);overflow:hidden;text-decoration:none;color:var(--ink);transition:border-color .15s,transform .15s;min-width:0}
.tile2:hover,.tile2:focus-visible{border-color:#777;transform:translateY(-2px)}
.tile2[hidden],.mon[hidden]{display:none}
.tile2 .th{display:block;aspect-ratio:16/10;overflow:hidden;background:#000;border-bottom:1px solid var(--line)}
.tile2 img{width:100%;height:100%;object-fit:cover;object-position:top left;display:block}
.tile2 .tx{display:flex;flex-direction:column;gap:8px;padding:14px 16px 16px;min-width:0}
.tile2 .mt{display:flex;justify-content:space-between;flex-wrap:wrap;gap:4px 10px;font-size:13px;color:var(--ink3)}
.tile2 .tag{align-self:flex-start}
.tag{letter-spacing:.06em;text-transform:uppercase;color:var(--ink2);display:inline-flex;align-items:center;gap:6px}
.tag i{width:9px;height:9px;border-radius:50%;display:inline-block}
.tile2 .tt{font-family:var(--disp);font-weight:600;font-size:20px;line-height:1.2;text-wrap:balance}
.none{color:var(--ink2);margin-top:30px;display:none}
@media (max-width:600px){.grid{grid-template-columns:minmax(0,1fr);gap:12px}.tile2{flex-direction:row}.tile2 .th{flex:0 0 38%;aspect-ratio:auto;border-bottom:0;border-right:1px solid var(--line)}.tile2 .tx{padding:10px 12px}.tile2 .tt{font-size:17px}.tile2 .mt{flex-direction:column}}
@media (prefers-reduced-motion:reduce){.tile2{transition:none}.tile2:hover{transform:none}}
</style>
"""
ARCHIVE_JS = r"""<script>
{
  /* old links pointed at #YYYY-MM-DD on this page; send them to the chart's own page */
  const h=location.hash.slice(1);if(/^\d{4}-\d{2}-\d{2}$/.test(h))location.replace('/charts/'+h+'/');
  const q=document.getElementById('q'),tp=document.getElementById('tp');let t='';
  const run=()=>{const s=q.value.trim().toLowerCase();let n=0;
    document.querySelectorAll('.mon').forEach(m=>{let k=0;m.querySelectorAll('.tile2').forEach(a=>{const ok=(!t||a.dataset.topic===t)&&(!s||a.dataset.text.includes(s));a.hidden=!ok;if(ok)k++;});m.hidden=!k;n+=k;});
    document.getElementById('none').style.display=n?'none':'block';};
  tp.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;t=b.dataset.t;tp.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));run();});
  q.addEventListener('input',run);
}
</script>
"""


def archive_page(items):
    count = lambda t: sum(topic(i) == t for i in items)
    topics = sorted({topic(it) for it in items}, key=lambda t: (-count(t), t))
    months = []
    for it in items:
        m = dt.date.fromisoformat(it["date"]).strftime("%B %Y")
        if not months or months[-1][0] != m:
            months.append((m, []))
        months[-1][1].append(it)
    blocks = []
    for m, its in months:
        tiles = []
        for it in its:
            text = " ".join([it["title"], topic(it), it.get("subtitle", ""), it.get("caption", "")]).lower()
            tiles.append(
                f'      <a class="tile2" href="/charts/{it["date"]}/" data-topic="{E(topic(it))}" data-text="{E(text)}">\n'
                f'        <span class="th"><img src="{thumb(it)}" alt="" loading="lazy"></span>\n'
                f'        <span class="tx"><span class="mt"><span class="tag">{dot(topic(it))}{E(topic(it))}</span>'
                f'<time datetime="{it["date"]}">{nice_date(it["date"])}</time></span>\n'
                f'        <span class="tt">{E(it["title"])}</span></span>\n      </a>')
        blocks.append(f'    <section class="mon"><h2>{m}</h2>\n    <div class="grid">\n' + "\n".join(tiles) + "\n    </div></section>")
    chips = (f'<button class="on" data-t="">All <small>{len(items)}</small></button>'
             + "".join(f'<button data-t="{E(t)}">{dot(t)}{E(t)} <small>{count(t)}</small></button>' for t in topics))
    head = HEAD.format(title="Charts · indiaemerges", desc="Every indiaemerges chart of the day: browse by topic or search.",
                       path="/charts/", og="")
    return (head + ARCHIVE_CSS + "</head>\n<body>\n<div class=\"wrap\">\n"
            '  <header class="top">\n    <a class="home" href="/">← <span class="fl">india</span><span class="em">emerges</span></a>\n'
            "    <h1>Charts</h1>\n"
            '    <p class="sub">Every chart of the day, newest first. Pick a topic or search, then open a chart to explore it.</p>\n'
            "  </header>\n  <main>\n"
            f'    <div class="flt"><input type="search" id="q" placeholder="Search charts" aria-label="Search charts"><div class="chips2" id="tp">{chips}</div></div>\n'
            + "\n".join(blocks)
            + '\n    <p class="none" id="none">No charts match.</p>\n  </main>\n' + FOOT + ARCHIVE_JS + "</body>\n</html>\n")


def main():
    items = load()
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    new, n = re.subn(r"(<!-- CHART:START -->\n).*?(\n\s*<!-- CHART:END -->)",
                     lambda m: m.group(1) + front_block(items[0]) + m.group(2), page, flags=re.S)
    if n != 1:
        sys.exit("CHART markers not found in index.html")
    if new != page:
        (ROOT / "index.html").write_text(new, encoding="utf-8")
    (CHARTS / "index.html").write_text(archive_page(items), encoding="utf-8")
    for i, it in enumerate(items):
        d = CHARTS / it["date"]
        d.mkdir(exist_ok=True)
        newer = items[i - 1] if i else None
        older = items[i + 1] if i + 1 < len(items) else None
        (d / "index.html").write_text(chart_page(it, newer, older), encoding="utf-8")
    print(f"Chart of the day: {items[0]['date']} {items[0]['title']} ({len(items)} in archive)")


if __name__ == "__main__":
    main()
