"""Draws the contribution calendar as assets/activity-{dark,light}.svg.

Usage: GITHUB_TOKEN=... python scripts/activity.py <github-login>
       python scripts/activity.py --file days.json   (list of [date, count])
"""
import base64, datetime as dt, json, os, pathlib, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
THEMES = {
    "dark": dict(bg="#101B2D", fg="#F3F6FA", mu="#A3B1C4", ac="#FF8A5C", p1="#FFFFFF", p2="#B9C4D4",
                 lv=["#1D2C45", "#5F382B", "#9A4C31", "#D8663C", "#FF9A70"]),
    "light": dict(bg="#E9F0F7", fg="#13213A", mu="#4C5D75", ac="#C4481B", p1="#13213A", p2="#5C6E88",
                  lv=["#D3DEEA", "#F3C3AC", "#EB9670", "#D95F31", "#A63810"]),
}
QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""


def fetch(login):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]]


def level(n):
    return 0 if n == 0 else 1 if n < 4 else 2 if n < 10 else 3 if n < 25 else 4


def font(name):
    return base64.b64encode((ROOT / "scripts/fonts" / name).read_bytes()).decode()


def render(days, theme):
    c = THEMES[theme]
    days = [(dt.date.fromisoformat(d), n) for d, n in days]
    first = days[0][0]
    offset = (first.weekday() + 1) % 7          # weeks start on Sunday
    x0, y0, step, size = 64, 134, 20.25, 15.5
    columns, months = {}, {}
    for d, n in days:
        i = (d - first).days + offset
        columns.setdefault(i // 7, []).append((i % 7, n))
        m = months.setdefault((d.year, d.month), [i // 7, 0, 0])
        m[1] += n
        m[2] += 1
    total = sum(n for _, n in days)
    active = sum(1 for _, n in days if n)
    sec = 14                                     # one flight across the year
    grid = ""
    for w, cells in columns.items():
        rects = "".join(f'<rect x="{x0 + w * step:.1f}" y="{y0 + r * step:.1f}" width="{size}" height="{size}" '
                        f'rx="4" fill="{c["lv"][level(n)]}"/>' for r, n in cells)
        # the plane reaches column w after this share of the flight
        delay = sec * (0.04 + 0.92 * w / 53) - sec
        grid += f'<g class="w" style="animation-delay:{delay:.2f}s">{rects}</g>'
    labels = ""
    for (y, m), (w, n, length) in months.items():
        if length < 14:                          # skip the cut-off month at the edge
            continue
        x = x0 + w * step
        labels += (f'<text x="{x:.1f}" y="306" class="t" font-size="19" fill="{c["mu"]}">{dt.date(y, m, 1):%b}</text>'
                   f'<text x="{x:.1f}" y="334" class="d" font-size="21" fill="{c["fg"]}">{n}</text>')
    fly = y0 + 3 * step + size / 2
    fb = ",-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 370" role="img" aria-label="{total:,} contributions on {active} days in the last 12 months"><style>@font-face{{font-family:D;src:url(data:font/woff2;base64,{font("InterDisplay-Bold.woff2")})}}@font-face{{font-family:T;src:url(data:font/woff2;base64,{font("Inter-Medium.woff2")})}}
.d{{font-family:D{fb};font-weight:700}}.t{{font-family:T{fb};font-weight:500}}
.w{{animation:w {sec}s linear infinite}}@keyframes w{{0%,3%,100%{{transform:none}}1%{{transform:translateY(-6px)}}}}
.p{{animation:p {sec}s linear infinite}}@keyframes p{{0%{{transform:translateX(0);opacity:0}}3%,97%{{opacity:1}}100%{{transform:translateX(1160px);opacity:0}}}}
@media(prefers-reduced-motion:reduce){{.w,.p{{animation:none}}.p{{opacity:0}}}}</style>
<rect width="1200" height="370" rx="20" fill="{c["bg"]}"/>
<text x="64" y="72" class="d" font-size="38" letter-spacing="-.6" fill="{c["ac"]}">{total:,}<tspan fill="{c["fg"]}" font-size="28" dx="12" letter-spacing="0">contributions in the last 12 months</tspan></text>
<text x="1136" y="72" text-anchor="end" class="t" font-size="22" fill="{c["mu"]}">{active} active days</text>
{grid}{labels}
<g class="p"><g transform="translate(20 {fly:.1f})"><path d="M30 0 L-22 -17 L-10 0 Z" fill="{c["p1"]}"/><path d="M30 0 L-22 17 L-10 0 Z" fill="{c["p2"]}"/></g></g></svg>'''


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--file":
        data = json.load(open(sys.argv[2]))
    elif len(sys.argv) == 2:
        data = fetch(sys.argv[1])
    else:
        sys.exit(__doc__)
    for name in THEMES:
        (ROOT / f"assets/activity-{name}.svg").write_text(render(data, name), encoding="utf-8")
