"""
Builds Sanjiv Batajoo's GitHub profile: README.md, every card in assets/, and the
interactive contribution page in site/. Styled after sanjivbatajoo.com: graph paper,
Archivo Expanded, a crosshair with a ring marker, hairline tables.

Run by .github/workflows/profile.yml once a day. To try it locally:
    pip install fonttools brotli
    python .github/profile/build.py --mock      # sample data, no network
    GITHUB_TOKEN=... python .github/profile/build.py

Everything you might want to edit is in CONFIG below.
"""
import base64, datetime as dt, io, json, math, os, random, re, sys, urllib.request
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

# ----------------------------------------------------------------------------
CONFIG = {
    "login": "Batajoo",
    "leetcode": "SanjivBatajo",
    "name": ["Sanjiv", "Batajoo"],          # the two lines of the big name
    "intro": ("Computer science student at UT Arlington. I build backend APIs with "
              "Node.js and MongoDB, and I'm learning machine learning with Python."),
    # Rows of the small table in the header.
    "facts": [
        ("Studying", "B.S. Computer Science, UT Arlington, class of 2028"),
        ("Based in", "Dallas, Texas"),
    ],
    "stack": [
        ("Backend", ["Node.js", "MongoDB", "REST APIs", "JavaScript", "TypeScript"]),
        ("Machine learning", ["Python", "PyTorch", "TensorFlow"]),
        ("Frontend", ["React", "Redux", "HTML", "CSS"]),
        ("Also", ["Java", "Git"]),
    ],
    # Left out of the languages card: notebook outputs count as code and swamp everything else.
    "ignore_languages": ["Jupyter Notebook"],
    # Where the interactive contribution chart is published (GitHub Pages).
    "site_url": "https://batajoo.github.io/Batajoo/",
    # The first link is drawn as the solid button.
    "links": [
        ("Visit my site", "https://www.sanjivbatajoo.com"),
        ("LinkedIn", "https://linkedin.com/in/sanjivbatajoo"),
        ("LeetCode", "https://leetcode.com/u/SanjivBatajo"),
    ],
}
# ----------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
FONTS = Path(__file__).resolve().parent / "fonts"
ICONS = Path(__file__).resolve().parent / "icons"
W = 840
GRID, MAJOR = 12, 60   # graph-paper spacing, in px

THEMES = {
    # Navy blueprint with a gold marker, as on the site's dark theme.
    "dark": dict(paper="#0B3254", cell="#0E3A60", minor="#13416A", major="#1F5180",
                 frame="#C6D4E3", rule="#2A5B86", text="#EEF3FA", sub="#C9D6E6",
                 muted="#8FA9C4", accent="#E9C15D", cross="#5F86AD", tile="#EEF3FA"),
    # Sage graph paper with a blue marker, as on the site's light theme.
    "light": dict(paper="#EDF2EA", cell="#FFFFFF", minor="#DAE5D6", major="#BFD3BA",
                  frame="#16201B", rule="#C9D8C5", text="#141F1A", sub="#2C3A33",
                  muted="#66736B", accent="#1747B3", cross="#8FA78A", tile="#FFFFFF"),
}

# ---------------------------------------------------------------- type tools
ROLES = {"D": "archivo-display", "B": "archivo-body", "M": "archivo-bodybold"}
_ADV = {}
for _r, _file in ROLES.items():
    _f = TTFont(FONTS / f"{_file}.woff2")
    _cmap, _hmtx, _upm = _f.getBestCmap(), _f["hmtx"], _f["head"].unitsPerEm
    _ADV[_r] = {ch: _hmtx[g][0] / _upm for ch, g in _cmap.items()}


def measure(s, size, role="B", tracking=0.0):
    adv = _ADV[role]
    return sum(adv.get(ord(ch), .6) for ch in s) * size + tracking * len(s)


def wrap(s, size, width, role="B", max_lines=3):
    lines, cur = [], ""
    for w in s.split():
        trial = (cur + " " + w).strip()
        if measure(trial, size, role) <= width:
            cur = trial
        else:
            lines.append(cur); cur = w
    if cur: lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and measure(last + "…", size, role) > width:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return lines


def _font_face(role, chars):
    f = TTFont(FONTS / f"{ROLES[role]}.woff2")
    opts = subset.Options(); opts.flavor = "woff2"; opts.layout_features = ["kern", "liga"]
    sub = subset.Subsetter(opts); sub.populate(text=chars or " "); sub.subset(f)
    buf = io.BytesIO(); f.flavor = "woff2"; f.save(buf)
    return (f'@font-face{{font-family:"A{role}";'
            f'src:url(data:font/woff2;base64,{base64.b64encode(buf.getvalue()).decode()}) format("woff2")}}')


def svg(width, height, title, body, css=""):
    used = {r for r in ROLES if f'font-family="A{r}"' in body}
    chars = "".join(sorted(set(re.sub(r'href="data:[^"]*"', "", body) + title)))
    faces = "".join(_font_face(r, chars) for r in sorted(used))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t">'
            f'<title id="t">{escape(title)}</title><style>{faces}{css}</style>{body}</svg>\n')


FALLBACK = {"D": "'Arial Black',Arial,sans-serif", "B": "Arial,sans-serif", "M": "Arial,sans-serif"}


def T(x, y, s, size, fill, role="B", anchor="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="A{role}" style="font-family:A{role},{FALLBACK[role]}" '
            f'font-size="{size}" fill="{fill}" text-anchor="{anchor}" {extra}>{escape(str(s))}</text>')


def paper(w, h, c, grid=True, uid="g"):
    """A framed panel of graph paper, like the hero on sanjivbatajoo.com."""
    if not grid:
        return (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" fill="{c["cell"]}" stroke="{c["frame"]}"/>')
    return (f'<defs><pattern id="{uid}m" width="{GRID}" height="{GRID}" patternUnits="userSpaceOnUse">'
            f'<path d="M{GRID} 0H0V{GRID}" fill="none" stroke="{c["minor"]}" stroke-width="1"/></pattern>'
            f'<pattern id="{uid}M" width="{MAJOR}" height="{MAJOR}" patternUnits="userSpaceOnUse">'
            f'<rect width="{MAJOR}" height="{MAJOR}" fill="url(#{uid}m)"/>'
            f'<path d="M{MAJOR} 0H0V{MAJOR}" fill="none" stroke="{c["major"]}" stroke-width="1"/></pattern></defs>'
            f'<rect width="{w}" height="{h}" fill="{c["paper"]}"/>'
            f'<rect width="{w}" height="{h}" fill="url(#{uid}M)"/>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" fill="none" stroke="{c["frame"]}"/>')


def ring(x, y, c, r=6):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="none" stroke="{c["accent"]}" stroke-width="1.5"/>'


# Real logos, from the CC0 "logos" set (Gil Barbara) and Simple Icons; see icons/icons-credits.json.
LOGOS = {"Node.js": "nodejs", "MongoDB": "mongodb", "JavaScript": "javascript", "TypeScript": "typescript",
         "Python": "python", "PyTorch": "pytorch", "TensorFlow": "tensorflow", "React": "react", "Redux": "redux",
         "HTML": "html-5", "CSS": "css", "Java": "java", "Git": "git-icon", "LinkedIn": "linkedin", "LeetCode": "leetcode"}


def logo(name, x, y, size):
    f = ICONS / f"{LOGOS.get(name, '')}.svg"
    if name not in LOGOS or not f.exists():
        return ""
    return (f'<image x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" '
            f'href="data:image/svg+xml;base64,{base64.b64encode(f.read_bytes()).decode()}"/>')


def write(name, make):
    for theme, c in THEMES.items():
        (ASSETS / f"{name}-{theme}.svg").write_text(make(c))


def pic(name, alt, width=None, href=None):
    w = f' width="{width}"' if width else ""
    tag = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
           f'<img src="assets/{name}-light.svg"{w} alt="{escape(alt)}"></picture>')
    return f'<a href="{href}">{tag}</a>' if href else tag

# ---------------------------------------------------------------- data


def gh_graphql(query, variables, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=30))
    if out.get("errors"):
        raise RuntimeError(out["errors"])
    return out["data"]


def gh_rest(path, token):
    req = urllib.request.Request(f"https://api.github.com{path}", headers={
        "Authorization": f"bearer {token}", "Accept": "application/vnd.github+json"})
    return json.load(urllib.request.urlopen(req, timeout=30))


QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions restrictedContributionsCount
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes { name stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes { ... on Repository { name description url stargazerCount primaryLanguage { name } } }
    }
  }
}"""


def fetch_leetcode(user):
    q = {"query": "query($u:String!){matchedUser(username:$u){submitStatsGlobal{acSubmissionNum{difficulty count}}}}",
         "variables": {"u": user}}
    req = urllib.request.Request("https://leetcode.com/graphql", data=json.dumps(q).encode(),
                                 headers={"Content-Type": "application/json", "Referer": "https://leetcode.com",
                                          "User-Agent": "Mozilla/5.0 profile-builder"})
    rows = json.load(urllib.request.urlopen(req, timeout=30))["data"]["matchedUser"]["submitStatsGlobal"]["acSubmissionNum"]
    d = {r["difficulty"]: r["count"] for r in rows}
    return {"easy": d.get("Easy", 0), "medium": d.get("Medium", 0), "hard": d.get("Hard", 0)}


def fetch(token):
    u = gh_graphql(QUERY, {"login": CONFIG["login"]}, token)["user"]
    cc = u["contributionsCollection"]
    days = [(d["date"], d["contributionCount"]) for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    langs = {}
    repos = [r for r in u["repositories"]["nodes"] if r["name"].lower() != CONFIG["login"].lower()]
    for r in repos:
        for e in r["languages"]["edges"]:
            if e["node"]["name"] in CONFIG.get("ignore_languages", []): continue
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    pinned = [{"name": p["name"], "description": p.get("description") or "", "url": p["url"],
               "stars": p["stargazerCount"], "language": (p.get("primaryLanguage") or {}).get("name")}
              for p in u["pinnedItems"]["nodes"] if p]
    events = []
    try:
        events = gh_rest(f"/users/{CONFIG['login']}/events/public?per_page=50", token)
    except Exception as e:
        print("events skipped:", e)
    lc = None
    if CONFIG.get("leetcode"):
        try:
            lc = fetch_leetcode(CONFIG["leetcode"])
        except Exception as e:
            print("leetcode skipped:", e)
    return {
        "days": days,
        "total": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": cc["totalPullRequestContributions"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "languages": langs, "pinned": pinned, "events": events, "leetcode": lc,
    }


def mock():
    rnd = random.Random(7)
    today = dt.date(2026, 11, 28)
    start = today - dt.timedelta(days=364 + (today.weekday() + 1) % 7)
    days, d = [], start
    while d <= today:
        season = 1.4 + math.sin((d.timetuple().tm_yday / 365) * 2 * math.pi * 2) + (1.2 if d.month in (1, 2, 6, 7) else 0)
        n = max(0, int(rnd.gauss(season, 2.2))) if rnd.random() > .3 else 0
        days.append((d.isoformat(), n)); d += dt.timedelta(days=1)
    days[-9:] = [(x, max(1, n)) for x, n in days[-9:]]
    now = dt.datetime(2026, 11, 28, 6)
    ev = lambda h, t, repo, **p: {"type": t, "repo": {"name": f"Batajoo/{repo}"},
                                  "created_at": (now - dt.timedelta(hours=h)).isoformat() + "Z", "payload": p}
    return {
        "days": days, "total": sum(n for _, n in days), "commits": 318, "prs": 24, "stars": 17,
        "languages": {"Python": 412000, "JavaScript": 288000, "TypeScript": 96000, "HTML": 41000, "CSS": 22000, "Java": 15000},
        "pinned": [
            {"name": "task-api", "description": "REST API for team task tracking with JWT auth, role-based access and paginated MongoDB queries.", "url": "#", "stars": 6, "language": "JavaScript"},
            {"name": "digit-classifier", "description": "Handwritten digit classifier trained from scratch in PyTorch, served behind a small Flask endpoint.", "url": "#", "stars": 4, "language": "Python"},
            {"name": "campus-events", "description": "Event listings for UTA student orgs.", "url": "#", "stars": 3, "language": "TypeScript"},
            {"name": "sanjivbatajoo.com", "description": "Personal site and portfolio.", "url": "#", "stars": 1, "language": "HTML"},
        ],
        "events": [
            ev(5, "PushEvent", "digit-classifier", size=3),
            ev(30, "PullRequestEvent", "task-api", action="closed", pull_request={"merged": True, "title": "Add cursor pagination to /tasks", "html_url": "#"}),
            ev(52, "CreateEvent", "campus-events", ref_type="repository"),
            ev(80, "PushEvent", "task-api", size=5),
            ev(130, "ReleaseEvent", "task-api", release={"tag_name": "v1.2.0", "html_url": "#"}),
        ],
        "leetcode": {"easy": 58, "medium": 41, "hard": 6},
    }

# ---------------------------------------------------------------- derived


def weekly(days):
    weeks = [days[i:i + 7] for i in range(0, len(days), 7)]
    return [(w[0][0], sum(n for _, n in w)) for w in weeks]


def streaks(days):
    longest = run = 0
    for _, n in days:
        run = run + 1 if n else 0
        longest = max(longest, run)
    cur, seq = 0, list(days)
    if seq and seq[-1][1] == 0:
        seq = seq[:-1]  # today isn't over yet
    for _, n in reversed(seq):
        if not n: break
        cur += 1
    return cur, longest


def fmt_date(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d:%b} {d.day}"

# ---------------------------------------------------------------- cards


def table(x, y, w, rows, c, label_w=96, size=14, pad=12, lead=20, accent_last=False):
    """Hairline table like the facts box on the site. Returns (svg, height)."""
    out, cy = "", y
    cells = []
    for i, (k, v) in enumerate(rows):
        lines = wrap(v, size, w - label_w - pad * 2, "B", 3)
        h = pad * 2 + lead * (len(lines) - 1) + size
        cells.append((k, lines, cy, h, accent_last and i == len(rows) - 1))
        cy += h
    total = cy - y
    out += f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{total - 1}" fill="{c["cell"]}" stroke="{c["frame"]}"/>'
    out += f'<line x1="{x + label_w + .5}" y1="{y}" x2="{x + label_w + .5}" y2="{y + total}" stroke="{c["rule"]}"/>'
    for i, (k, lines, ry, h, acc) in enumerate(cells):
        if i: out += f'<line x1="{x}" y1="{ry + .5}" x2="{x + w}" y2="{ry + .5}" stroke="{c["rule"]}"/>'
        out += T(x + pad, ry + pad + size - 2, k, size - 1, c["muted"])
        for j, ln in enumerate(lines):
            out += T(x + label_w + pad, ry + pad + size - 2 + j * lead, ln, size,
                     c["accent"] if acc else c["text"], "M" if acc else "B")
    return out, total


def card_header(c):
    H, cx, cy = 432, 444, 252
    l1, l2 = CONFIG["name"]
    body = paper(W, H, c, uid="h")
    body += (f'<line class="xv" x1="{cx + .5}" y1="0" x2="{cx + .5}" y2="{H}" stroke="{c["cross"]}"/>'
             f'<line class="xh" x1="0" y1="{cy + .5}" x2="{W}" y2="{cy + .5}" stroke="{c["cross"]}"/>')
    body += T(52, 128, l1, 104, c["text"], "D", extra='letter-spacing="-2"')
    body += T(52, 226, l2, 104, c["text"], "D", extra='letter-spacing="-2"')
    body += f'<g class="ring">{ring(cx + .5, cy + .5, c)}</g>'
    for i, ln in enumerate(wrap(CONFIG["intro"], 18, 440, "B", 4)):
        body += T(52, 296 + i * 27, ln, 18, c["text"])
    facts = CONFIG["facts"] + [("Plot", f"x {cx // GRID}, y {cy // GRID}")]
    tw = 330
    tsvg, th = table(W - tw, 0, tw, facts, c, accent_last=True)
    body += f'<g transform="translate(0 {H - th})">{tsvg}</g>'
    css = (".ring,.xv,.xh{transform-origin:%.1fpx %.1fpx}"
           ".xv{animation:ys 1s cubic-bezier(.6,0,.2,1) both}.xh{animation:xs 1s cubic-bezier(.6,0,.2,1) both}"
           "@keyframes xs{from{transform:scaleX(0)}}@keyframes ys{from{transform:scaleY(0)}}"
           ".ring{animation:pulse 2.4s ease-out .9s 2}"
           "@keyframes pulse{40%%{transform:scale(1.9);opacity:.4}100%%{transform:scale(1);opacity:1}}"
           "@media (prefers-reduced-motion:reduce){.ring,.xv,.xh{animation:none}}") % (cx + .5, cy + .5)
    title = f'{l1} {l2}. {CONFIG["intro"]} ' + ". ".join(f"{k}: {v}" for k, v in CONFIG["facts"])
    return svg(W, H, title, body, css)


def card_stats(data):
    cur, longest = streaks(data["days"])
    items = [("Commits, past year", f'{data["commits"]:,}'), ("Pull requests", f'{data["prs"]:,}'),
             ("Current streak", f"{cur} d"), ("Longest streak", f"{longest} d"),
             ("Stars earned", f'{data["stars"]:,}')]

    def make(c):
        H, col = 104, W / len(items)
        body = paper(W, H, c, grid=False)
        for i, (label, v) in enumerate(items):
            x = i * col
            if i: body += f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{H}" stroke="{c["rule"]}"/>'
            body += T(x + 18, 32, label, 13, c["muted"])
            body += T(x + 18, 78, v, 32, c["text"], "D", extra='letter-spacing="-.5"')
        return svg(W, H, "; ".join(f"{l}: {v}" for l, v in items), body)
    return make


def _smooth(pts, floor=1e9):
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, min(floor, p1[1] + (p2[1] - p0[1]) / 6))
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, min(floor, p2[1] - (p3[1] - p1[1]) / 6))
        d += f" C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d


def _nice_step(peak):
    raw = peak / 3
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    return int(next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)) or 1


def _summits(vals, peak_i, n=3, gap=5):
    chosen = [peak_i]
    for i in sorted(range(len(vals)), key=lambda k: -vals[k]):
        if len(chosen) > n or vals[i] == 0: break
        if all(abs(i - j) >= gap for j in chosen): chosen.append(i)
    return chosen[1:]


def card_ridge(data):
    wk = weekly(data["days"])
    vals = [n for _, n in wk]
    H, L, R, top, base = 336, 60, W - 24, 96, 288
    peak_v = max(vals + [1])
    step = _nice_step(peak_v)
    ymax = math.ceil(peak_v * 1.12 / step) * step
    xs = [L + i * (R - L) / (len(vals) - 1) for i in range(len(vals))]
    y = lambda v: base - v / ymax * (base - top)
    pi = max(range(len(vals)), key=lambda i: vals[i])
    sentence = f'{data["total"]:,} contributions in the past year'

    def make(c):
        body = paper(W, H, c, uid="r")
        body += T(24, 40, sentence, 22, c["text"], "D", extra='letter-spacing="-.3"')
        body += T(24, 64, "Weekly totals. The ring marks the busiest week.", 13, c["muted"])
        v = step
        while v <= ymax:
            body += T(L - 10, y(v) + 4, v, 11, c["muted"], anchor="end")
            v += step
        body += T(L - 10, base + 4, 0, 11, c["muted"], anchor="end")
        line = _smooth([(x, y(v)) for x, v in zip(xs, vals)], base)
        body += f'<path class="late" d="{line} L{R} {base} L{L} {base} Z" fill="{c["text"]}" fill-opacity=".10"/>'
        body += f'<path class="pen" pathLength="1" d="{line}" fill="none" stroke="{c["text"]}" stroke-width="1.75" stroke-linejoin="round"/>'
        body += f'<line x1="{L}" y1="{base + .5}" x2="{R}" y2="{base + .5}" stroke="{c["frame"]}"/>'
        body += '<g class="late">'
        for si in _summits(vals, pi):
            body += (f'<circle cx="{xs[si]:.1f}" cy="{y(vals[si]):.1f}" r="2.5" fill="{c["text"]}"/>'
                     + T(xs[si], y(vals[si]) - 9, vals[si], 11, c["text"], "M", anchor="middle"))
        px, py = xs[pi], y(vals[pi])
        body += (f'<line x1="{px:.1f}" y1="{top - 16}" x2="{px:.1f}" y2="{base}" stroke="{c["accent"]}"/>'
                 f'<line x1="{L}" y1="{py:.1f}" x2="{R}" y2="{py:.1f}" stroke="{c["accent"]}" stroke-dasharray="3 3"/>'
                 + f'<g class="ring">{ring(px, py, c)}</g>')
        # readout, flipped to stay inside the panel
        rw = 168
        rx = px + 14 if px + 14 + rw < R else px - 14 - rw
        rows = [("Week of", fmt_date(wk[pi][0])), ("Plot", f"{vals[pi]} contributions")]
        tsvg, _ = table(rx, top - 12, rw, rows, c, label_w=64, size=12, pad=8, lead=16, accent_last=True)
        body += tsvg + "</g>"
        last_x, prev = -99.0, None
        first_change = next((i for i, (d0, _) in enumerate(wk) if d0[:7] != wk[0][0][:7]), 0)
        if xs[first_change] - L < 40: prev = wk[0][0][:7]
        for i, (d0, _) in enumerate(wk):
            if d0[:7] != prev and xs[i] - last_x > 40 and xs[i] < R - 20:
                body += T(xs[i], base + 22, dt.date.fromisoformat(d0).strftime("%b"), 11, c["muted"])
                last_x = xs[i]
            prev = d0[:7]
        # Starting states live only in the keyframes, so a renderer without animation shows the finished chart.
        css = (".pen{stroke-dasharray:1;animation:draw 2.2s cubic-bezier(.55,0,.25,1) .2s both}"
               "@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
               ".late{animation:show .6s ease 2.3s both}@keyframes show{from{opacity:0}}"
               ".ring{transform-origin:%.1fpx %.1fpx;animation:pulse 2.4s ease-out 2.6s 2}"
               "@keyframes pulse{40%%{transform:scale(1.9);opacity:.4}100%%{transform:scale(1);opacity:1}}"
               "@media (prefers-reduced-motion:reduce){.pen,.late,.ring{animation:none}}") % (px, py)
        return svg(W, H, f"{sentence}. Busiest week: {fmt_date(wk[pi][0])}, {vals[pi]} contributions.", body, css)
    return make


def lang_shades(c, n):
    ops = [1, .72, .52, .36, .24, .14]
    return [(c["accent"], 1)] + [(c["text"], ops[i]) for i in range(1, n)]


def card_languages(data):
    total = sum(data["languages"].values()) or 1
    ranked = sorted(data["languages"].items(), key=lambda kv: -kv[1])
    top = ranked[:5]
    other = total - sum(v for _, v in top)
    rows = [(k, v / total) for k, v in top] + ([("Other", other / total)] if other / total >= .005 else [])

    def make(c):
        shades = lang_shades(c, len(rows))
        # lay out the legend first, wrapping to a new row when an item would run off the edge
        legend, lx, ly = "", 20.0, 72
        for i, (k, share) in enumerate(rows):
            col, op = shades[i]
            pct = f"{share * 100:.1f}%"
            kw = measure(k, 14, "M")
            iw = 24 + kw + measure(pct, 14)
            if lx > 20 and lx + iw > W - 20:
                lx, ly = 20.0, ly + 26
            legend += f'<rect x="{lx}" y="{ly - 10}" width="10" height="10" fill="{col}" fill-opacity="{op}"/>'
            legend += T(lx + 18, ly, k, 14, c["text"], "M")
            legend += T(lx + 24 + kw, ly, pct, 14, c["muted"])
            lx += iw + 28
        H = ly + 32
        body = paper(W, H, c, grid=False)
        x, gap, bw = 20.0, 2, W - 40
        for i, (k, share) in enumerate(rows):
            w = share * (bw - gap * (len(rows) - 1))
            col, op = shades[i]
            body += f'<rect x="{x:.1f}" y="22" width="{max(w, 1):.1f}" height="16" fill="{col}" fill-opacity="{op}"/>'
            x += w + gap
        body += legend
        return svg(W, H, ", ".join(f"{k} {s * 100:.1f}%" for k, s in rows), body)
    return make, [k for k, _ in top]


def card_project(p, color_idx, cw=412):
    ch, pad = 188, 20

    def make(c):
        body = paper(cw, ch, c, uid="p")
        name = p["name"]
        size = 20
        while measure(name, size, "D") > cw - pad * 2 and size > 13: size -= 1
        body += T(pad, 44, name, size, c["text"], "D", extra='letter-spacing="-.3"')
        for i, ln in enumerate(wrap(p["description"] or "No description yet.", 15, cw - pad * 2, "B", 3)):
            body += T(pad, 76 + i * 22, ln, 15, c["sub"])
        fy = ch - 40
        body += f'<rect x=".5" y="{fy + .5}" width="{cw - 1}" height="{ch - fy - 1}" fill="{c["cell"]}" stroke="{c["frame"]}"/>'
        if p.get("language"):
            col, op = lang_shades(c, 6)[min(color_idx, 5)] if color_idx is not None else (c["text"], .3)
            body += f'<rect x="{pad}" y="{fy + 15}" width="10" height="10" fill="{col}" fill-opacity="{op}"/>'
            body += T(pad + 18, fy + 25, p["language"], 13, c["text"])
        stars = p.get("stars") or 0
        body += T(cw - pad, fy + 25, f'{stars} star' + ("" if stars == 1 else "s"), 13, c["muted"], anchor="end")
        return svg(cw, ch, f'{p["name"]}: {p["description"]}', body)
    return make


def card_leetcode(lc):
    total = lc["easy"] + lc["medium"] + lc["hard"]
    rows = [("Easy", lc["easy"], .45), ("Medium", lc["medium"], .8), ("Hard", lc["hard"], None)]

    def make(c):
        H = 112
        body = paper(W, H, c, grid=False)
        body += f'<line x1="210.5" y1="0" x2="210.5" y2="{H}" stroke="{c["rule"]}"/>'
        body += T(20, 32, "Problems solved", 13, c["muted"]) + T(20, 84, total, 44, c["text"], "D", extra='letter-spacing="-1"')
        x0, x1 = 236, W - 70
        for i, (k, n, op) in enumerate(rows):
            yy = 26 + i * 28
            body += T(x0, yy + 10, k, 13, c["text"], "M")
            body += f'<rect x="{x0 + 74}" y="{yy}" width="{x1 - x0 - 74}" height="12" fill="{c["text"]}" fill-opacity=".08"/>'
            fill = f'fill="{c["accent"]}"' if op is None else f'fill="{c["text"]}" fill-opacity="{op}"'
            body += f'<rect x="{x0 + 74}" y="{yy}" width="{max((x1 - x0 - 74) * n / max(total, 1), 3):.1f}" height="12" {fill}/>'
            body += T(W - 20, yy + 10, n, 13, c["muted"], anchor="end")
        return svg(W, H, f"{total} LeetCode problems solved: " + ", ".join(f"{k} {n}" for k, n, _ in rows), body)
    return make


def card_stack(c):
    label_w, pad, size, lead, row_h = 190, 16, 15, 36, 60
    out, y, cells = "", 0, []
    for label, items in CONFIG["stack"]:
        chips, x, cy = [], label_w + pad, 0
        for it in items:
            iw = (34 if it in LOGOS else 0) + measure(it, size, "M")
            if x > label_w + pad and x + iw > W - pad:
                x, cy = label_w + pad, cy + lead
            chips.append((it, x, cy)); x += iw + 26
        h = row_h + cy
        cells.append((label, chips, y, h)); y += h
    out += f'<rect x=".5" y=".5" width="{W - 1}" height="{y - 1}" fill="{c["cell"]}" stroke="{c["frame"]}"/>'
    out += f'<line x1="{label_w + .5}" y1="0" x2="{label_w + .5}" y2="{y}" stroke="{c["rule"]}"/>'
    for i, (label, chips, ry, h) in enumerate(cells):
        if i: out += f'<line x1="0" y1="{ry + .5}" x2="{W}" y2="{ry + .5}" stroke="{c["rule"]}"/>'
        out += T(pad, ry + 35, label, 14, c["muted"])
        for it, x, cy in chips:
            mid = ry + 30 + cy
            if it in LOGOS:
                out += f'<rect x="{x:.1f}" y="{mid - 13:.1f}" width="26" height="26" rx="5" fill="{c["tile"]}" stroke="{c["rule"]}"/>'
                out += logo(it, x + 5, mid - 8, 16)
                x += 34
            out += T(x, mid + 5, it, size, c["text"], "M")
    rows = [(label, ", ".join(items)) for label, items in CONFIG["stack"]]
    return svg(W, y, "; ".join(f"{l}: {v}" for l, v in rows), out)


def card_link(label, solid):
    def make(c):
        tw = measure(label, 15, "M")
        if solid:
            w = math.ceil(tw + 70)
            body = (f'<rect width="{w}" height="44" rx="4" fill="{c["text"]}"/>' + T(22, 27.5, label, 15, c["paper"], "M")
                    + f'<path transform="translate({w - 38} 14) scale(.667)" d="M7 7h10v10M7 17L17 7" fill="none" '
                      f'stroke="{c["paper"]}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>')
        else:
            mark = logo(label, 0, 0, 18)
            x0 = 46 if mark else 22
            w = math.ceil(tw + x0 + 22)
            body = f'<rect x=".5" y=".5" width="{w - 1}" height="43" rx="4" fill="{c["paper"]}" stroke="{c["frame"]}"/>'
            if mark:
                body += (f'<rect x="16" y="11" width="22" height="22" rx="4" fill="{c["tile"]}"/>'
                         + logo(label, 18, 13, 18))
            body += T(x0, 27.5, label, 15, c["text"], "M")
        return svg(w, 44, label, body)
    return make


def write_site(data):
    """The interactive version of the contribution chart, published with GitHub Pages."""
    site = ROOT / "site"; site.mkdir(exist_ok=True)
    tpl = (Path(__file__).resolve().parent / "site.html").read_text()
    b64 = lambda r: base64.b64encode((FONTS / f"{ROLES[r]}.woff2").read_bytes()).decode()
    today = dt.date.today()
    payload = {"days": data["days"], "total": data["total"], "longest": streaks(data["days"])[1]}
    html = (tpl.replace("__FONT_D__", b64("D")).replace("__FONT_B__", b64("B")).replace("__FONT_M__", b64("M"))
               .replace("__DATA__", json.dumps(payload, separators=(",", ":")))
               .replace("__NAME__", escape(" ".join(CONFIG["name"]))).replace("__LOGIN__", CONFIG["login"])
               .replace("__UPDATED__", f"{today:%B} {today.day}, {today.year}"))
    (site / "index.html").write_text(html)

# ---------------------------------------------------------------- activity


def activity_rows(events):
    rows, seen = [], set()
    for e in events:
        repo = e["repo"]["name"]; short = repo.split("/")[-1]
        rlink = f"[{short}](https://github.com/{repo})"
        p, t = e.get("payload", {}), e["type"]
        if t == "PushEvent":
            n = p.get("size")
            text = f"Pushed {n} commit{'s' if n != 1 else ''} to {rlink}" if n else f"Pushed to {rlink}"
        elif t == "PullRequestEvent" and p.get("action") in ("opened", "closed"):
            pr = p.get("pull_request", {})
            verb = "Opened" if p["action"] == "opened" else ("Merged" if pr.get("merged") else None)
            if not verb: continue
            text = f"{verb} [{escape(pr.get('title', 'a pull request'))}]({pr.get('html_url', '#')}) in {rlink}"
        elif t == "CreateEvent" and p.get("ref_type") == "repository":
            text = f"Created {rlink}"
        elif t == "ReleaseEvent":
            rel = p.get("release", {})
            text = f"Released [{rel.get('tag_name', 'a new version')}]({rel.get('html_url', '#')}) of {rlink}"
        else:
            continue
        key = (t, repo, e["created_at"][:10])
        if key in seen: continue
        seen.add(key)
        rows.append(f"| {fmt_date(e['created_at'])} | {text} |")
        if len(rows) == 5: break
    return rows


# ---------------------------------------------------------------- main


def main():
    ASSETS.mkdir(exist_ok=True)
    if "--mock" in sys.argv:
        data = mock()
    else:
        token = os.environ.get("PROFILE_TOKEN") or os.environ["GITHUB_TOKEN"]
        data = fetch(token)

    for old in list(ASSETS.glob("project-*.svg")) + list(ASSETS.glob("link-*.svg")):
        old.unlink()

    write("header", card_header)
    write("stats", card_stats(data))
    write("contributions", card_ridge(data))
    write_site(data)
    write("stack", card_stack)
    make_langs, lang_order = card_languages(data)
    if data["languages"]:
        write("languages", make_langs)
    for i, p in enumerate(data["pinned"]):
        idx = lang_order.index(p["language"]) if p.get("language") in lang_order else 5
        write(f"project-{i + 1}", card_project(p, idx, W if len(data["pinned"]) == 1 else 412))
    if data["leetcode"]:
        write("leetcode", card_leetcode(data["leetcode"]))
    have_leetcode = (ASSETS / "leetcode-light.svg").exists()
    for i, (label, _) in enumerate(CONFIG["links"]):
        write(f"link-{i + 1}", card_link(label, i == 0))

    name = " ".join(CONFIG["name"])
    out = [pic("header", f'{name}. {CONFIG["intro"]}', 840), ""]
    out += ["<p>" + " ".join(pic(f"link-{i + 1}", l, None, h) for i, (l, h) in enumerate(CONFIG["links"])) + "</p>", ""]
    out += [pic("stats", "GitHub stats for the past year", 840), ""]
    out += [pic("contributions", "Weekly contributions over the past year. Opens an interactive version.", 840, CONFIG["site_url"]), "",
            f'<sub>Open the [interactive chart]({CONFIG["site_url"]}) to plot any week.</sub>', ""]
    out += ["### Stack", "", pic("stack", "Tools I use, grouped by area", 840), ""]
    if data["languages"]:
        out += ["### Languages", "", pic("languages", "Share of code by language across my public repositories", 840), ""]
    if data["pinned"]:
        out += ["### Projects", "", "<p>"]
        for i, p in enumerate(data["pinned"]):
            alt = f'{p["name"]}: {p["description"]}' if p["description"] else p["name"]
            out.append(pic(f"project-{i + 1}", alt, 840 if len(data["pinned"]) == 1 else "49%", p["url"]))
        out += ["</p>", ""]
    if have_leetcode:
        out += ["### Problem solving", "", pic("leetcode", "LeetCode problems solved by difficulty", 840, f'https://leetcode.com/u/{CONFIG["leetcode"]}'), ""]
    rows = activity_rows(data["events"])
    if rows:
        out += ["### Recent activity", "", "| Date | Activity |", "|:---|:---|", *rows, ""]
    today = dt.date.today()
    out += [f"<sub>Every card here is drawn by [a script in this repo](.github/profile/build.py) and refreshed daily. "
            f"Last updated {today:%B} {today.day}, {today.year}.</sub>", ""]
    (ROOT / "README.md").write_text("\n".join(out))
    print("built", len(list(ASSETS.glob('*.svg'))), "svgs")


if __name__ == "__main__":
    main()
