"""Draws assets/activity.svg and activity-mobile.svg. Run daily by GitHub Actions."""
import datetime as dt, json, os, random, urllib.request
from html import escape

USER = "AmiraDeef"
FONT = "font-family=\"'Segoe UI',-apple-system,Helvetica,Arial,sans-serif\""
QUERY = """query($u:String!){user(login:$u){
 contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){nodes{
  languages(first:12,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""
SKIP = {"Jupyter Notebook"}


def fetch():
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    if res.get("errors"):
        raise SystemExit(res["errors"])
    user = res["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    # Each repository counts equally, so one committed dependency folder cannot swamp the chart.
    langs = {}
    for repo in user["repositories"]["nodes"]:
        edges = [e for e in repo["languages"]["edges"] if e["node"]["name"] not in SKIP]
        whole = sum(e["size"] for e in edges)
        for e in edges:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"] / whole
    return days, cal["totalContributions"], langs


def streaks(days):
    longest = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    tail = days if days[-1][1] else days[:-1]  # today may still be empty
    current = 0
    for _, c in reversed(tail):
        if not c:
            break
        current += 1
    return current, longest


def text(x, y, s, size, fill="#ECF3FF", weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" {FONT} font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(str(s))}</text>'


def render(days, total, langs, mobile):
    w, h = (720, 860) if mobile else (1200, 500)
    rnd = random.Random(7)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
         '<defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#040813"/><stop offset="1" stop-color="#0B162E"/></linearGradient>'
         '<radialGradient id="a"><stop stop-color="#34E8BE" stop-opacity=".16"/><stop offset="1" stop-color="#34E8BE" stop-opacity="0"/></radialGradient></defs>',
         f'<rect width="{w}" height="{h}" rx="22" fill="url(#s)"/>',
         f'<ellipse cx="{w*.7}" cy="{h}" rx="{w*.6}" ry="{h*.45}" fill="url(#a)"/>']
    current, longest = streaks(days)
    figures = [(total, "contributions in the last year"), (current, "day current streak"), (longest, "day longest streak, last year")]
    for i, (n, label) in enumerate(figures):
        if mobile:
            y = 90 + i * 100
            o += [text(250, y, n, 66, "#34E8BE" if i == 0 else "#ECF3FF", 300, "end"), text(276, y - 8, label, 26, "#A0B4D6")]
        else:
            x = 60 + i * 380
            o += [text(x, 92, n, 58, "#34E8BE" if i == 0 else "#ECF3FF", 300), text(x, 124, label, 18, "#A0B4D6")]

    # every day is a star: brighter and larger means more contributions
    first = dt.date.fromisoformat(days[0][0])
    offset = (first.weekday() + 1) % 7
    shown = days[-182:] if mobile else days
    skip = (offset + len(days) - len(shown)) // 7
    step, x0, y0 = (24, 44, 410) if mobile else (20.6, 55, 185)
    peak = max([c for _, c in days] + [1])
    for i, (date, c) in enumerate(days):
        col, row = divmod(i + offset, 7)
        if col < skip:
            continue
        x, y = round(x0 + (col - skip) * step, 1), y0 + row * (24 if mobile else 19)
        if not c:
            o.append(f'<circle cx="{x}" cy="{y}" r="1.6" fill="#31456E"/>')
            continue
        level = (c / peak) ** .5
        color = "#4C7DF0" if level < .35 else "#56C8F5" if level < .55 else "#34E8BE" if level < .8 else "#ECF3FF"
        r = round(2.6 + 4.6 * level, 1)
        twinkle = f'<animate attributeName="opacity" values="1;.45;1" dur="{rnd.uniform(3,6):.1f}s" repeatCount="indefinite"/>' if level > .55 else ""
        o.append(f'<circle cx="{x}" cy="{y}" r="{r*2.1}" fill="{color}" opacity=".13"/><circle cx="{x}" cy="{y}" r="{r}" fill="{color}"><title>{date}: {c}</title>{twinkle}</circle>')
    caption_y = 602 if mobile else 340
    o.append(text(40 if mobile else 50, caption_y, f"Each star is a day{', last six months' if mobile else ''}. Brighter means busier.", 22 if mobile else 16, "#7F93B8"))

    top = sorted(langs.items(), key=lambda kv: -kv[1])[:6]
    whole = sum(v for _, v in top) or 1
    colors = ["#34E8BE", "#56C8F5", "#4C7DF0", "#9B7BFF", "#C8B8FF", "#ECF3FF"]
    bx, by, bw = (40, 668, 640) if mobile else (50, 408, 1100)
    o.append(text(bx, by - 18, "Top languages, averaged across public repositories", 26 if mobile else 19, weight=600))
    x = bx
    for (_, v), c in zip(top, colors):
        seg = bw * v / whole
        o.append(f'<rect x="{x:.1f}" y="{by}" width="{max(seg-3,2):.1f}" height="10" rx="5" fill="{c}"/>')
        x += seg
    for i, ((name, v), c) in enumerate(zip(top, colors)):
        lx, ly = (bx + (i % 2) * 340, by + 56 + (i // 2) * 42) if mobile else (bx + i * 185, by + 46)
        o += [f'<circle cx="{lx+6}" cy="{ly-6}" r="6" fill="{c}"/>', text(lx + 20, ly, f"{name} {100*v/whole:.1f}%", 24 if mobile else 16, "#C6D5F2")]
    updated = dt.date.fromisoformat(days[-1][0]).strftime("%d %b %Y")
    o.append(text(w - 40, h - 14 if not mobile else h - 22, f"Updated {updated}", 18 if mobile else 13, "#6C7FA5", anchor="end"))
    return "".join(o) + "</svg>"


def write(days, total, langs, folder="assets"):
    for mobile, name in [(False, "activity.svg"), (True, "activity-mobile.svg")]:
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            f.write(render(days, total, langs, mobile))


if __name__ == "__main__":
    write(*fetch())
