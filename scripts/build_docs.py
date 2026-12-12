# SPDX-License-Identifier: GPL-3.0-or-later
r"""Build the offline HTML manual from the Markdown documentation.

The Markdown files in docs/ (and README.md, CHANGELOG.md) stay the single
source. This script joins them, in reading order, into one HTML page with a
chapter list, and checks every link on the way.

    python scripts/build_docs.py                 write docs/manual/index.html
    python scripts/build_docs.py --check         fail if docs/manual/index.html is out of date
    python scripts/build_docs.py --standalone F  also write F, one file with the images embedded

Needs the Python package ``markdown``: pip install markdown==3.10.2 (the
version CI uses; another version may produce slightly different HTML). The
page uses no external fonts, scripts or styles and makes no network requests.
"""
import argparse
import base64
import html
import os
import re
import sys

try:
    import markdown
except ImportError:
    sys.exit("build_docs.py needs the 'markdown' package: python -m pip install markdown==3.10.2")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "manual", "index.html")
REPO_URL = "https://github.com/tiho-studio/All-In-One-Anims"
STUDIO_URL = "https://tiho.studio/"

# (file, key, title in the chapter list, group)
PAGES = [
    ("README.md", "overview", "Overview", "start"),
    ("docs/QUICK_START.md", "quick-start", "Quick start", "start"),
    ("docs/QUICK_SETUP.md", "quick-setup", "Quick setup", "start"),
    ("docs/QUICK_TUTORIAL.md", "quick-tutorial", "Quick tutorial", "start"),
    ("docs/MIXAMO_TUTORIAL.md", "mixamo-tutorial", "Mixamo tutorial", "learn"),
    ("docs/FULL_TUTORIAL.md", "full-tutorial", "Full tutorial", "learn"),
    ("docs/INSTALLATION.md", "installation", "Installation", "learn"),
    ("docs/USER_MANUAL.md", "user-manual", "User manual", "reference"),
    ("docs/TROUBLESHOOTING.md", "troubleshooting", "Troubleshooting", "reference"),
    ("docs/TECHNICAL_DOCUMENTATION.md", "technical", "Technical documentation", "developers"),
    ("docs/TEST_RESULTS.md", "test-results", "Test results", "developers"),
    ("CHANGELOG.md", "changelog", "Changelog", "developers"),
]
GROUPS = {
    "start": "Start here",
    "learn": "Learn",
    "reference": "Look up",
    "developers": "For developers",
}
PAGE_KEYS = {os.path.normcase(os.path.join(ROOT, f)): key for f, key, _, _ in PAGES}


def read_version():
    with open(os.path.join(ROOT, "addon", "blender_manifest.toml"), encoding="utf-8") as fh:
        return re.search(r'^version\s*=\s*"([^"]+)"', fh.read(), re.M).group(1)


def strip_byline(text, key):
    """Drop the repeated 'a free add-on by tiho.studio' line under each title.

    The page header carries the credit once; the overview keeps its own line.
    """
    if key == "overview":
        # The page header already shows the product name.
        text = re.sub(r"^# .*", "# Overview", text, count=1)
        # Status badges are images on the internet; the offline page loads nothing.
        text = re.sub(r"^\[!\[.*\n", "", text, flags=re.M)
        return re.sub(r"\nA free Blender add-on by \*\*\[tiho\.studio\]\([^)]*\)\*\*\.\n", "\n", text, count=1)
    lines = text.split("\n")
    for i, line in enumerate(lines[:4]):
        if line.startswith("**Game Character All in One**") and "tiho.studio" in line:
            rest = re.sub(r"^\*\*Game Character All in One\*\*[^.]*?tiho\.studio\]\([^)]*\)\.\s*", "", line)
            lines[i] = rest
            break
    return "\n".join(lines)


def render(path, key, problems, embed):
    with open(path, encoding="utf-8") as fh:
        text = strip_byline(fh.read(), key)
    md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists"],
                           extension_configs={"toc": {"permalink": False}})
    body = md.convert(text)
    base = os.path.dirname(path)
    headings = [(t["id"], t["name"]) for t in md.toc_tokens[0]["children"]] if md.toc_tokens else []
    title = html.unescape(md.toc_tokens[0]["name"]) if md.toc_tokens else key

    # Prefix every heading id with the page key so ids are unique on the page.
    body = re.sub(r'<(h[1-6]) id="([^"]+)"', lambda m: f'<{m.group(1)} id="{key}--{m.group(2)}"', body)
    body = re.sub(r'<h1 id="[^"]+"', f'<h1 id="{key}"', body, count=1)

    def fix_href(m):
        href = html.unescape(m.group(1))
        if re.match(r"^(https?:|mailto:)", href):
            return f'href="{html.escape(href)}"'
        target, _, anchor = href.partition("#")
        if not target:
            return f'href="#{key}--{anchor}"'
        full = os.path.normpath(os.path.join(base, target))
        if os.path.normcase(full) in PAGE_KEYS:
            other = PAGE_KEYS[os.path.normcase(full)]
            return f'href="#{other}--{anchor}"' if anchor else f'href="#{other}"'
        if not os.path.exists(full):
            problems.append(f"{os.path.relpath(path, ROOT)}: link to a missing file: {href}")
            return m.group(0)
        rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
        kind = "tree" if os.path.isdir(full) else "blob"
        if rel == "docs/manual/index.html":
            return f'href="#{PAGES[0][1]}"'
        return f'href="{REPO_URL}/{kind}/main/{rel}' + (f"#{anchor}" if anchor else "") + '"'

    body = re.sub(r'href="([^"]*)"', fix_href, body)

    def fix_img(m):
        src = html.unescape(m.group(1))
        full = os.path.normpath(os.path.join(base, src))
        if not os.path.isfile(full):
            problems.append(f"{os.path.relpath(path, ROOT)}: image not found: {src}")
            return m.group(0)
        if embed:
            with open(full, "rb") as fh:
                data = "data:image/png;base64," + base64.b64encode(fh.read()).decode("ascii")
            return f'src="{data}"'
        rel = os.path.relpath(full, os.path.dirname(OUT)).replace(os.sep, "/")
        return f'src="{rel}" loading="lazy"'

    body = re.sub(r'src="([^"]*)"', fix_img, body)
    # Images open full size in a new tab when clicked (only for the linked build).
    if not embed:
        body = re.sub(r'(<img [^>]*src="([^"]+)"[^>]*>)',
                      r'<a class="shot" href="\2" target="_blank" rel="noopener">\1</a>', body)
    # Wide tables scroll on small screens instead of breaking the layout.
    body = body.replace("<table>", '<div class="table"><table>').replace("</table>", "</table></div>")
    return title, headings, body


CSS = r"""
:root{
  --paper:#eef0f2; --sheet:#fbfcfd; --ink:#1d232a; --muted:#5a6470; --rule:#cfd5db;
  --track:#dde2e7; --strip-start:#c98a2e; --strip-ref:#3f6fa5; --strip-dev:#6b7684;
  --link:#2f5f95; --code:#e6eaee; --focus:#c98a2e;
  color-scheme: light dark;
}
@media (prefers-color-scheme: dark){
  :root{
    --paper:#24282d; --sheet:#2d3238; --ink:#e4e7ea; --muted:#a3acb6; --rule:#434a52;
    --track:#363c43; --strip-start:#d9963a; --strip-ref:#5a8cc4; --strip-dev:#7d8894;
    --link:#8db8e6; --code:#383f47;
  }
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:1rem}
@media (prefers-reduced-motion: reduce){html{scroll-behavior:auto}}
body{margin:0;background:var(--paper);color:var(--ink);
  font:16px/1.6 "Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif}
a{color:var(--link)}
a:focus-visible,summary:focus-visible{outline:2px solid var(--focus);outline-offset:2px;border-radius:2px}
.layout{display:grid;grid-template-columns:18rem minmax(0,1fr);min-height:100vh}
/* Chapter list, drawn like a track of NLA strips */
nav.tracks{position:sticky;top:0;height:100vh;overflow:auto;padding:1.25rem 1rem 2rem;
  background:var(--track);border-right:1px solid var(--rule)}
.brand{margin:0 0 1.25rem}
.brand .product{display:block;font-weight:700;font-size:1.05rem;line-height:1.3}
.brand .by{font-size:.85rem;color:var(--muted)}
.group{margin:1rem 0 .35rem;font-size:.8rem;font-weight:600;color:var(--muted)}
nav ol{list-style:none;margin:0;padding:0}
nav li{margin:0 0 .3rem}
.strip{display:block;text-decoration:none;color:var(--ink);background:var(--sheet);
  border-left:.4rem solid var(--strip-ref);border-radius:3px;padding:.3rem .6rem;font-size:.92rem;line-height:1.35}
.strip.start{border-left-color:var(--strip-start)}
.strip.developers{border-left-color:var(--strip-dev)}
.strip:hover{background:var(--paper)}
.strip[aria-current="true"]{font-weight:600;box-shadow:inset 0 0 0 1px var(--rule)}
/* The sections of the chapter being read unfold under its strip */
nav ol.subs{display:none;padding:.3rem 0 .3rem .6rem;border-left:1px dotted var(--rule);margin:.2rem 0 .4rem 1rem}
.strip[aria-current="true"] + ol.subs{display:block}
nav ol.subs a{display:block;font-size:.84rem;color:var(--muted);text-decoration:none;padding:.08rem .3rem;line-height:1.35}
nav ol.subs a:hover{color:var(--ink)}
main{min-width:0;padding:2.5rem clamp(1rem,4vw,3.5rem) 5rem}
.masthead{max-width:46rem;margin:0 0 3rem}
.masthead h1{font-size:clamp(2rem,4.2vw,3rem);line-height:1.1;margin:0 0 .6rem;font-weight:700;letter-spacing:-.01em}
.masthead p{margin:.2rem 0;color:var(--muted);max-width:40rem}
.masthead .facts{display:flex;flex-wrap:wrap;gap:.5rem 1.5rem;margin-top:1rem;font-size:.9rem}
section.page{background:var(--sheet);border:1px solid var(--rule);border-radius:4px;
  padding:1.75rem clamp(1rem,3vw,2.5rem) 2rem;margin:0 0 2rem;max-width:62rem}
section.page > :not(p:has(> a.shot)):not(p:has(> img)):not(.table){max-width:44rem}
section.page h1{font-size:1.75rem;line-height:1.2;margin:0 0 1rem;padding-bottom:.6rem;border-bottom:3px solid var(--strip-ref)}
section.page.start h1{border-bottom-color:var(--strip-start)}
section.page.developers h1{border-bottom-color:var(--strip-dev)}
h2{font-size:1.3rem;line-height:1.3;margin:2.2rem 0 .6rem}
h3{font-size:1.08rem;margin:1.6rem 0 .4rem}
p,li{max-width:44rem}
img{max-width:100%;height:auto;display:block;border:1px solid var(--rule);border-radius:3px;margin:.5rem 0}
a.shot{display:inline-block;cursor:zoom-in}
p:has(> a.shot) + p > em:only-child, p > em:only-child{color:var(--muted);font-size:.92rem}
code{font-family:ui-monospace,"Cascadia Mono",Consolas,monospace;font-size:.88em;background:var(--code);padding:.08em .3em;border-radius:3px}
pre{background:var(--code);padding:.8rem 1rem;border-radius:4px;overflow:auto;max-width:44rem}
pre code{padding:0;background:none}
.table{overflow-x:auto;margin:1rem 0}
table{border-collapse:collapse;font-size:.93rem}
th,td{border-bottom:1px solid var(--rule);padding:.45rem .7rem .45rem 0;text-align:left;vertical-align:top}
th{font-weight:600;border-bottom-width:2px}
footer{max-width:62rem;color:var(--muted);font-size:.88rem;border-top:1px solid var(--rule);padding-top:1rem}
.top{font-size:.85rem;display:inline-block;margin-top:1.5rem}
@media (max-width: 860px){
  .layout{display:block}
  nav.tracks{position:static;height:auto;border-right:0;border-bottom:1px solid var(--rule)}
  .strip[aria-current="true"] + ol.subs{display:none}
  main{padding-top:1.5rem}
}
@media print{
  body{background:#fff;color:#000;font-size:11pt}
  .layout{display:block}
  nav.tracks,.top{display:none}
  section.page{border:0;padding:0;page-break-before:always;max-width:none}
  a{color:#000}
  img{max-height:16cm;width:auto}
}
"""

SCRIPT = r"""
// Marks the chapter being read in the chapter list. Nothing else; no network.
(function(){
  var links = {};
  document.querySelectorAll('nav .strip').forEach(function(a){ links[a.getAttribute('href').slice(1)] = a; });
  if (!('IntersectionObserver' in window)) return;
  var io = new IntersectionObserver(function(entries){
    entries.forEach(function(e){
      if (!e.isIntersecting) return;
      Object.keys(links).forEach(function(k){ links[k].removeAttribute('aria-current'); });
      var a = links[e.target.id.replace(/^page-/, '')];
      if (a) a.setAttribute('aria-current', 'true');
    });
  }, {rootMargin: '0px 0px -70% 0px'});
  document.querySelectorAll('section.page').forEach(function(s){ io.observe(s); });
})();
"""


def build(embed=False):
    version = read_version()
    problems, sections, nav = [], [], []
    rendered = []
    for rel, key, label, group in PAGES:
        title, headings, body = render(os.path.join(ROOT, rel), key, problems, embed)
        rendered.append((rel, key, label, group, title, headings, body))

    # Every in-page link must land on an id that exists.
    all_html = "\n".join(r[6] for r in rendered)
    ids = set(re.findall(r'id="([^"]+)"', all_html)) | {r[1] for r in rendered}
    for rel, *_rest, body in rendered:
        for target in re.findall(r'href="#([^"]+)"', body):
            if target not in ids:
                problems.append(f"{rel}: link to a missing section: #{target}")
    if problems:
        sys.exit("Documentation problems:\n  " + "\n  ".join(problems))

    last_group = None
    for rel, key, label, group, title, headings, body in rendered:
        if group != last_group:
            if last_group is not None:
                nav.append("</ol>")
            nav.append(f'<p class="group">{GROUPS[group]}</p><ol>')
            last_group = group
        sub = "".join(f'<li><a href="#{key}--{hid}">{name}</a></li>' for hid, name in headings)
        details = f'<ol class="subs">{sub}</ol>' if sub else ""
        nav.append(f'<li><a class="strip {group}" href="#{key}">{html.escape(label)}</a>{details}</li>')
        sections.append(f'<section class="page {group}" id="page-{key}" aria-labelledby="{key}">\n{body}\n'
                        f'<a class="top" href="#contents">Back to the chapter list</a>\n</section>')
    nav.append("</ol>")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="scripts/build_docs.py">
<title>Game Character All in One {version} - Manual - tiho.studio</title>
<style>{CSS}</style>
</head>
<body>
<!-- Generated by scripts/build_docs.py from the Markdown files. Edit those, not this file. -->
<div class="layout">
<nav class="tracks" id="contents" aria-label="Chapters">
<p class="brand"><span class="product">Game Character All in One</span>
<span class="by">Manual for version {version} &middot; by <a href="{STUDIO_URL}">tiho.studio</a></span></p>
{"".join(nav)}
</nav>
<main>
<header class="masthead">
<h1>Game Character All in One</h1>
<p>One skinned T-pose character and a folder of animation files in, one FBX with one named take per file out. A free Blender add-on by <a href="{STUDIO_URL}">tiho.studio</a>.</p>
<p class="facts"><span>Version {version}</span><span>Blender 5.3 or newer</span><span>Free, GPL-3.0-or-later</span><span><a href="{REPO_URL}">Source on GitHub</a></span></p>
</header>
{chr(10).join(sections)}
<footer>
<p>Game Character All in One {version} by <a href="{STUDIO_URL}">tiho.studio</a>. Free software under the GNU General Public License v3.0 or later. This page works offline and loads nothing from the internet; links to tiho.studio and GitHub open only when you click them.</p>
</footer>
</main>
</div>
<script>{SCRIPT}</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="fail if docs/manual/index.html is out of date")
    ap.add_argument("--standalone", metavar="FILE", help="also write one self-contained HTML file")
    args = ap.parse_args()

    page = build()
    if args.check:
        try:
            with open(OUT, encoding="utf-8") as fh:
                current = fh.read()
        except FileNotFoundError:
            current = ""
        if current != page:
            sys.exit("docs/manual/index.html is out of date. Run: python scripts/build_docs.py")
        print("docs/manual/index.html is up to date; all links and images resolve.")
    else:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(page)
        print("Wrote", os.path.relpath(OUT, ROOT))
    if args.standalone:
        target = os.path.abspath(args.standalone)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(build(embed=True))
        print("Wrote", target)


if __name__ == "__main__":
    main()
