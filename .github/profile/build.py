"""
Builds Sanjiv Batajoo's GitHub profile: README.md plus every card in assets/.

Run by .github/workflows/profile.yml once a day. To try it locally:
    pip install fonttools brotli
    python .github/profile/build.py --mock      # sample data, no network
    GITHUB_TOKEN=... python .github/profile/build.py

Everything you might want to edit is in CONFIG below.
"""
import base64, datetime as dt, io, json, math, os, random, sys, urllib.request
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

# ----------------------------------------------------------------------------
CONFIG = {
    "login": "Batajoo",
    "leetcode": "SanjivBatajo",
    "name": "Sanjiv Batajoo",
    "role": "Backend developer, learning machine learning",
    "meta": "Computer Science at UT Arlington, class of 2028",
    "intro": (
        "I build the server side of web applications: REST APIs in Node.js, backed by "
        "MongoDB. Now I'm working toward machine learning in Python, so the models I train "
        "can run behind the same kind of APIs I already write."
    ),
    # Rows of the stack card. The first two rows get the crimson and blue pennants.
    "stack": [
        ("Backend", ["Node.js", "MongoDB", "REST APIs", "JavaScript", "TypeScript"]),
        ("Machine learning", ["Python", "PyTorch", "TensorFlow"]),
        ("Frontend", ["React", "Redux", "HTML", "CSS"]),
        ("Also", ["Java", "Git"]),
    ],
    # Where the interactive contribution chart is published (GitHub Pages).
    "site_url": "https://batajoo.github.io/Batajoo/",
    "links": [
        ("Website", "https://www.sanjivbatajoo.com"),
        ("LinkedIn", "https://linkedin.com/in/sanjivbatajoo"),
        ("LeetCode", "https://leetcode.com/u/SanjivBatajo"),
        # ("Email", "mailto:you@example.com"),
    ],
}
# ----------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
FONTS = Path(__file__).resolve().parent / "fonts"
W = 840

THEMES = {
    "light": dict(text="#141B2D", sub="#3A4257", muted="#6B7387", line="#D9DFE9",
                  red="#B8102D", blue="#2347A8", blue2="#6F8BD8", red2="#D9677A",
                  slate="#9AA3B5", soft="#E3E9F6", bg_dot="#FFFFFF"),
    "dark": dict(text="#EEF1F6", sub="#C3C9D6", muted="#8C94A8", line="#2B3445",
                 red="#F0576C", blue="#8FA8EE", blue2="#4F6CC4", red2="#A8394C",
                 slate="#5A6478", soft="#1B2540", bg_dot="#0D1117"),
}

# ---------------------------------------------------------------- type tools
_FONT = {w: TTFont(FONTS / f"bricolage-grotesque-latin-{w}-normal.woff2") for w in (400, 600)}
_ADV = {}
for _w, _f in _FONT.items():
    _cmap, _hmtx, _upm = _f.getBestCmap(), _f["hmtx"], _f["head"].unitsPerEm
    _ADV[_w] = ({c: _hmtx[g][0] / _upm for c, g in _cmap.items()}, 0.55)


def measure(s, size, weight=400, tracking=0.0):
    adv, fallback = _ADV[weight]
    return sum(adv.get(ord(ch), fallback) for ch in s) * size + tracking * len(s)


def wrap(s, size, width, weight=400, max_lines=2):
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if measure(trial, size, weight) <= width:
            cur = trial
        else:
            lines.append(cur); cur = w
    if cur: lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and measure(last + "…", size, weight) > width:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return lines


def _font_face(weight, chars):
    f = TTFont(FONTS / f"bricolage-grotesque-latin-{weight}-normal.woff2")
    opts = subset.Options(); opts.flavor = "woff2"; opts.layout_features = ["kern", "liga"]
    sub = subset.Subsetter(opts); sub.populate(text=chars or " "); sub.subset(f)
    buf = io.BytesIO(); f.flavor = "woff2"; f.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f'@font-face{{font-family:"BG";font-weight:{weight};src:url(data:font/woff2;base64,{b64}) format("woff2")}}'


def svg(width, height, title, body, css=""):
    chars = "".join(sorted(set(body + title)))
    faces = _font_face(400, chars) + _font_face(600, chars)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t">'
            f'<title id="t">{escape(title)}</title>'
            f'<style>{faces} text{{font-family:"BG","Helvetica Neue",Arial,sans-serif}} {css}</style>'
            f'{body}</svg>\n')


def T(x, y, s, size, fill, weight=400, anchor="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(str(s))}</text>')


def pennant(x, y, size, fill):
    """Small right-pointing pennant, the identity's recurring marker."""
    return f'<path d="M{x} {y} L{x + size * 1.2:.1f} {y + size} L{x} {y + size} Z" fill="{fill}"/>'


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


def card_header(c):
    up, low = "M0 0 L52 44 L0 44 Z", "M0 54 L64 108 L0 108 Z"
    css = (".p{transform:scaleX(0);animation:raise .7s cubic-bezier(.2,.8,.2,1) forwards}"
           ".p1{animation-delay:.25s}.p2{animation-delay:.55s}@keyframes raise{to{transform:scaleX(1)}}"
           "@media (prefers-reduced-motion:reduce){.p{transform:none;animation:none}}")
    body = (f'<g transform="translate(4 30)"><path class="p p1" d="{up}" fill="{c["red"]}"/>'
            f'<path class="p p2" d="{low}" fill="{c["blue"]}"/></g>'
            + T(112, 78, CONFIG["name"], 60, c["text"], 600, extra='letter-spacing="-1.8"')
            + T(114, 116, CONFIG["role"], 23, c["sub"], extra='letter-spacing="-.2"')
            + T(114, 146, CONFIG["meta"], 16, c["muted"]))
    return svg(W, 168, f'{CONFIG["name"]}. {CONFIG["role"]}. {CONFIG["meta"]}.', body, css)


def card_stats(data):
    cur, longest = streaks(data["days"])
    items = [(f'{data["commits"]:,}', "Commits, past year"), (f'{data["prs"]:,}', "Pull requests"),
             (str(cur), "Day streak, current"), (str(longest), "Day streak, longest"),
             (f'{data["stars"]:,}', "Stars on my repos")]
    def make(c):
        col = W / len(items); body = ""
        for i, (v, label) in enumerate(items):
            x = i * col + (0 if i == 0 else 24)
            if i: body += f'<line x1="{i * col:.1f}" y1="14" x2="{i * col:.1f}" y2="86" stroke="{c["line"]}"/>'
            body += T(x, 52, v, 38, c["text"], 600, extra='letter-spacing="-1"') + T(x, 80, label, 14, c["muted"])
        return svg(W, 100, "; ".join(f"{label}: {v}" for v, label in items), body)
    return make


def _smooth(pts, floor=1e9):
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        c1, c2 = (c1[0], min(c1[1], floor)), (c2[0], min(c2[1], floor))
        d += f" C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d


def _nice_step(peak):
    raw = peak / 3
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    return int(next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)) or 1


def _summits(vals, peak_i, n=3, gap=5):
    """The tallest weeks after the peak, kept apart so their labels don't collide."""
    chosen = [peak_i]
    for i in sorted(range(len(vals)), key=lambda k: -vals[k]):
        if len(chosen) > n or vals[i] == 0: break
        if all(abs(i - j) >= gap for j in chosen): chosen.append(i)
    return chosen[1:]


def card_ridge(data):
    wk = weekly(data["days"])
    vals = [n for _, n in wk]
    back = [max(vals[max(0, i - 3): i + 4]) for i in range(len(vals))]
    top, base, H = 64, 196, 232
    peak = max(back + [1])
    xs = [i * W / (len(vals) - 1) for i in range(len(vals))]
    y = lambda v: base - (v / peak) * (base - top)
    pi = max(range(len(vals)), key=lambda i: vals[i])
    sentence = f'{data["total"]:,} contributions in the past year'
    busiest = f"Busiest week: {fmt_date(wk[pi][0])}, {vals[pi]} contributions"

    def make(c):
        back_d = _smooth([(x, y(v)) for x, v in zip(xs, back)], base) + f" L{W} {base} L0 {base} Z"
        front_d = _smooth([(x, y(v)) for x, v in zip(xs, vals)], base) + f" L{W} {base} L0 {base} Z"
        step = _nice_step(peak)
        grid = ""
        v = step
        while v < peak:
            grid += (f'<line x1="0" y1="{y(v):.1f}" x2="{W}" y2="{y(v):.1f}" stroke="{c["line"]}" stroke-dasharray="2 4"/>'
                     + T(W, y(v) - 5, str(v), 11, c["muted"], anchor="end"))
            v += step
        summits = ""
        for si in _summits(vals, pi):
            sx, sy = xs[si], y(vals[si])
            summits += (f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="3" fill="{c["bg_dot"]}" stroke="{c["text"]}" stroke-width="1.3"/>'
                        + T(sx, sy - 9, str(vals[si]), 12, c["text"], 600, anchor="middle"))
        px, py = xs[pi], y(vals[pi])
        flag = (f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{py - 26:.1f}" stroke="{c["text"]}" stroke-width="1.5"/>'
                + pennant(px, py - 26, 10, c["red"])
                + T(px - 6, py - 14, str(vals[pi]), 12, c["text"], 600, anchor="end"))
        months, last_x, prev = "", -99.0, None
        # Skip a partial first month whose label would collide with the next one.
        first_change = next((i for i, (d0, _) in enumerate(wk) if d0[:7] != wk[0][0][:7]), 0)
        if xs[first_change] < 44:
            prev = wk[0][0][:7]
        for i, (d0, _) in enumerate(wk):
            m = d0[:7]
            if m != prev and xs[i] - last_x > 44 and xs[i] < W - 30:
                months += T(xs[i], 220, dt.date.fromisoformat(d0).strftime("%b"), 12, c["muted"])
                last_x = xs[i]
            prev = m
        body = (T(0, 24, sentence, 22, c["text"], 600, extra='letter-spacing="-.4"')
                + T(W, 24, busiest, 14, c["muted"], anchor="end")
                + grid
                + f'<path d="{back_d}" fill="{c["soft"]}" fill-opacity=".85"/>'
                + f'<path d="{front_d}" fill="{c["blue"]}"/>'
                + summits
                + f'<line x1="0" y1="{base}" x2="{W}" y2="{base}" stroke="{c["line"]}"/>'
                + flag + months)
        return svg(W, H, f"{sentence}. {busiest}.", body)
    return make


def lang_colors(c):
    return [c["blue"], c["red"], c["blue2"], c["red2"], c["slate"]]


def card_languages(data):
    total = sum(data["languages"].values()) or 1
    ranked = sorted(data["languages"].items(), key=lambda kv: -kv[1])
    top = ranked[:5]
    other = total - sum(v for _, v in top)
    rows = [(k, v / total) for k, v in top] + ([("Other", other / total)] if other / total >= .005 else [])

    def make(c):
        cols = lang_colors(c) + [c["line"]]
        body, x, gap = f'<clipPath id="r"><rect x="0" y="0" width="{W}" height="14" rx="7"/></clipPath><g clip-path="url(#r)">', 0.0, 3
        for i, (k, share) in enumerate(rows):
            w = share * (W - gap * (len(rows) - 1))
            body += f'<rect x="{x:.1f}" y="0" width="{max(w, 1):.1f}" height="14" fill="{cols[i if k != "Other" else -1]}"/>'
            x += w + gap
        body += "</g>"
        lx = 0.0
        for i, (k, share) in enumerate(rows):
            label, pct = k, f"{share * 100:.1f}%"
            body += pennant(lx, 38, 10, cols[i if k != "Other" else -1])
            body += T(lx + 18, 48, label, 15, c["sub"], 600)
            lw = measure(label, 15, 600)
            body += T(lx + 24 + lw, 48, pct, 15, c["muted"])
            lx += 24 + lw + measure(pct, 15) + 30
        return svg(W, 62, ", ".join(f"{k} {s * 100:.1f}%" for k, s in rows), body)
    return make, [k for k, _ in top]


def card_project(p, color_idx):
    cw, ch, pad = 410, 156, 24

    def make(c):
        col = (lang_colors(c) + [c["slate"]])[min(color_idx, 5)] if color_idx is not None else c["slate"]
        lines = wrap(p["description"] or "No description yet.", 15, cw - pad * 2)
        body = (f'<rect x=".5" y=".5" width="{cw - 1}" height="{ch - 1}" rx="10" fill="none" stroke="{c["line"]}"/>'
                + T(pad, 44, p["name"], 21, c["text"], 600, extra='letter-spacing="-.3"'))
        for i, ln in enumerate(lines):
            body += T(pad, 74 + i * 22, ln, 15, c["sub"])
        meta_y = ch - 22
        if p.get("language"):
            body += pennant(pad, meta_y - 10, 10, col) + T(pad + 18, meta_y, p["language"], 14, c["muted"])
        if p.get("stars"):
            s = f'{p["stars"]} star' + ("" if p["stars"] == 1 else "s")
            body += T(cw - pad, meta_y, s, 14, c["muted"], anchor="end")
        return svg(cw, ch, f'{p["name"]}: {p["description"]}', body)
    return make


def card_leetcode(lc):
    total = lc["easy"] + lc["medium"] + lc["hard"]
    rows = [("Easy", lc["easy"], "blue2"), ("Medium", lc["medium"], "blue"), ("Hard", lc["hard"], "red")]

    def make(c):
        body = T(0, 46, str(total), 46, c["text"], 600, extra='letter-spacing="-1.2"') + T(0, 74, "problems solved", 14, c["muted"])
        x0, bw = 220, W - 220 - 90
        for i, (k, n, ck) in enumerate(rows):
            yy = 14 + i * 26
            body += T(x0, yy + 9, k, 14, c["sub"], 600)
            body += f'<rect x="{x0 + 72}" y="{yy}" width="{bw - 72}" height="10" rx="5" fill="{c["soft"]}"/>'
            body += f'<rect x="{x0 + 72}" y="{yy}" width="{max((bw - 72) * n / max(total, 1), 4):.1f}" height="10" rx="5" fill="{c[ck]}"/>'
            body += T(W, yy + 9, str(n), 14, c["muted"], anchor="end")
        return svg(W, 84, f"{total} LeetCode problems solved: " + ", ".join(f"{k} {n}" for k, n, _ in rows), body)
    return make


def card_stack(c):
    body, y, label_w = "", 0, 170
    marks = [c["red"], c["blue"], c["muted"], c["muted"]]
    for r, (label, items) in enumerate(CONFIG["stack"]):
        body += pennant(0, y + 10, 10, marks[min(r, 3)]) + T(18, y + 20, label, 15, c["text"], 600)
        x = label_w
        for it in items:
            w = measure(it, 14) + 26
            if x + w > W:
                x = label_w; y += 40
            body += (f'<rect x="{x + .5:.1f}" y="{y + .5}" width="{w:.1f}" height="29" rx="14.5" fill="none" stroke="{c["line"]}"/>'
                     + T(x + w / 2, y + 19.5, it, 14, c["sub"], anchor="middle"))
            x += w + 8
        y += 44
    title = "; ".join(f"{l}: {', '.join(i)}" for l, i in CONFIG["stack"])
    return svg(W, y - 14, title, body)


def card_link(label):
    def make(c):
        w = measure(label, 15, 600) + 50
        body = (f'<rect x=".5" y=".5" width="{w - 1:.1f}" height="39" rx="20" fill="none" stroke="{c["line"]}"/>'
                + pennant(18, 15, 9, c["red"]) + T(34, 25.5, label, 15, c["text"], 600))
        return svg(int(math.ceil(w)), 40, label, body)
    return make

def write_site(data):
    """The interactive version of the contribution ridge, published with GitHub Pages."""
    site = ROOT / "site"; site.mkdir(exist_ok=True)
    tpl = (Path(__file__).resolve().parent / "site.html").read_text()
    b64 = lambda w: base64.b64encode((FONTS / f"bricolage-grotesque-latin-{w}-normal.woff2").read_bytes()).decode()
    today = dt.date.today()
    payload = {"days": data["days"], "total": data["total"], "longest": streaks(data["days"])[1]}
    html = (tpl.replace("__FONT400__", b64(400)).replace("__FONT600__", b64(600))
               .replace("__DATA__", json.dumps(payload, separators=(",", ":")))
               .replace("__NAME__", escape(CONFIG["name"])).replace("__LOGIN__", CONFIG["login"])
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

    write("header", card_header)
    write("stats", card_stats(data))
    write("contributions", card_ridge(data))
    write_site(data)
    write("stack", card_stack)
    make_langs, lang_order = card_languages(data)
    if data["languages"]:
        write("languages", make_langs)

    for old in ASSETS.glob("project-*.svg"):
        old.unlink()
    for i, p in enumerate(data["pinned"]):
        idx = lang_order.index(p["language"]) if p.get("language") in lang_order else 5
        write(f"project-{i + 1}", card_project(p, idx))

    if data["leetcode"]:
        write("leetcode", card_leetcode(data["leetcode"]))
    have_leetcode = (ASSETS / "leetcode-light.svg").exists()

    for label, _ in CONFIG["links"]:
        write(f"link-{label.lower()}", card_link(label))

    # ------------------------------------------------------------ README
    out = [pic("header", f'{CONFIG["name"]}. {CONFIG["role"]}. {CONFIG["meta"]}.', 840), "", CONFIG["intro"], ""]
    out += [pic("stats", "GitHub stats for the past year", 840), "", pic("contributions", "Weekly contributions over the past year. Opens an interactive version.", 840, CONFIG["site_url"]), "",
            f'<sub>Open the [interactive version]({CONFIG["site_url"]}) to read any week.</sub>', ""]
    out += ["### Stack", "", pic("stack", "Tools I use, grouped by area", 840), ""]
    if data["languages"]:
        out += ["### Languages", "", pic("languages", "Share of code by language across my public repositories", 840), ""]
    if data["pinned"]:
        out += ["### Projects", "", "<p>"]
        for i, p in enumerate(data["pinned"]):
            out.append(pic(f"project-{i + 1}", f'{p["name"]}: {p["description"]}', "49%", p["url"]))
        out += ["</p>", ""]
    if have_leetcode:
        out += ["### Problem solving", "", pic("leetcode", "LeetCode problems solved by difficulty", 840, f'https://leetcode.com/u/{CONFIG["leetcode"]}'), ""]
    rows = activity_rows(data["events"])
    if rows:
        out += ["### Recent activity", "", "| Date | Activity |", "|:---|:---|", *rows, ""]
    out += ["### Contact", "", "<p>" + " ".join(pic(f"link-{l.lower()}", l, None, h) for l, h in CONFIG["links"]) + "</p>", ""]
    out += [f"<sub>Every card on this page is drawn by [a script in this repo](.github/profile/build.py) and refreshed daily. "
            f"Last updated {dt.date.today():%B} {dt.date.today().day}, {dt.date.today().year}.</sub>", ""]
    (ROOT / "README.md").write_text("\n".join(out))
    print("built", len(list(ASSETS.glob('*.svg'))), "svgs")


if __name__ == "__main__":
    main()
