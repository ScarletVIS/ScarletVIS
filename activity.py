"""Draw a self-contained animated profile image from GitHub's contribution calendar."""
import json
import os
import subprocess
from datetime import date, timedelta
from pathlib import Path

QUERY = """
query($login:String!) {
  user(login:$login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date weekday contributionCount } }
      }
    }
  }
}
"""
PALETTE = ["#27252e", "#792337", "#bd2540", "#ef3650", "#ff8185"]


def route(points):
    """Visit the closest remaining active cell, one grid square at a time."""
    remaining = set(points)
    trail = [(-1, 3)]
    while remaining:
        x, y = trail[-1]
        col, row = min(remaining, key=lambda p: (abs(x-p[0])+abs(y-p[1]), p))
        while (x, y) != (col, row):
            if abs(col - x) > abs(row - y):
                x += 1 if x < col else -1
            else:
                y += 1 if y < row else -1
            trail.append((x, y))
            remaining.discard((x, y))
    return trail


def render(weeks):
    days = [day for week in weeks for day in week["contributionDays"]]
    last = date.fromisoformat(days[-1]["date"])
    first = last - timedelta(days=364)
    start = first - timedelta(days=(first.weekday()+1) % 7)
    counts = {}
    streak = best = 0
    for day in days:
        current = date.fromisoformat(day["date"])
        if first <= current <= last:
            point = ((current-start).days // 7, day["weekday"])
            count = day["contributionCount"]
            counts[point] = count
            streak = streak + 1 if count else 0
            best = max(best, streak)
    if len(counts) != 365:
        raise ValueError("Incomplete calendar")
    active = {p for p, n in counts.items() if n}
    total = sum(counts.values())
    peak = max(counts.values())
    trail = route(active)
    eaten = {p: trail.index(p) for p in active}
    duration = max(14, round(len(trail) * .127 + 5))
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="398" viewBox="0 0 1200 398">',
        f'<title>{total} contributions over {len(active)} active days. Longest streak: {best} days.</title>',
        '<style>text{font-family:Arial,Helvetica,sans-serif} .caption{font-size:21px;fill:#cec8d1} '
        '@media(prefers-reduced-motion:reduce){.motion{display:none}.still{opacity:1!important}}</style>',
        '<rect width="1200" height="398" fill="#0e0d12"/>',
    ]
    for i, (value, label) in enumerate([(total, "Contributions"), (len(active), "Active days"), (best, "Longest streak")]):
        x = 54 + 374*i
        svg.append(f'<text x="{x}" y="51" class="caption">{label}</text>')
        if i:
            svg.append(f'<path d="M{x-39} 35v86" stroke="#38303b" stroke-width="2"/>')
        unit = (' day' if best == 1 else ' days') if i == 2 else ''
        # Animate from zero while keeping the final count readable in static renderers.
        frames = min(value, 16)
        if frames:
            delay = .012*i
            for step in range(frames):
                n = value*step // frames
                t = (step/frames)*.105 + delay
                end = ((step+1)/frames)*.105 + delay
                svg.append(f'<text class="motion" x="{x-2}" y="108" fill="#fff9fa" font-size="53" font-weight="bold" opacity="0">{n:,}{unit}'
                           f'<animate attributeName="opacity" calcMode="discrete" values="0;1;0;0" keyTimes="0;{.001+t:.6f};{.001+end:.6f};1" dur="12s" repeatCount="indefinite"/></text>')
        svg.append(f'<text class="still" x="{x-2}" y="108" fill="#fff9fa" font-size="53" font-weight="bold">{value:,}{unit}')
        if frames:
            svg.append(f'<animate attributeName="opacity" calcMode="discrete" values="0;1;1" keyTimes="0;{.106+delay:.6f};1" dur="12s" repeatCount="indefinite"/>')
        svg.append('</text>')
        svg.append(f'<rect x="{x}" y="129" width="42" height="5" rx="2" fill="#ff3651"/>')
    svg.append(f'<text x="54" y="375" class="caption">Last 365 days · {last:%b %d, %Y}</text>')
    svg.append('<text x="927" y="375" class="caption">Less</text><text x="1097" y="375" class="caption">More</text>')
    for i, color in enumerate(PALETTE):
        svg.append(f'<rect x="{985+i*21}" y="359" width="17" height="17" rx="4" fill="{color}"/>')
    def xy(p):
        return 54 + p[0]*21, 175 + p[1]*21
    for point, count in counts.items():
        x, y = xy(point)
        cell = f'<rect x="{x}" y="{y}" width="17" height="17" rx="4"'
        svg.append(f'{cell} fill="{PALETTE[0]}"/>')
        if count:
            level = 1 + round(3*((count-1)/max(1, peak-1))**.45)
            when = .07 + .81 * eaten[point] / (len(trail)-1)
            svg.append(f'{cell} class="still" fill="{PALETTE[level]}">'
                       f'<animate attributeName="opacity" values="1;1;0;0;1;1" keyTimes="0;{when:.6f};{when+.003:.6f};.91;.96;1" dur="{duration}s" repeatCount="indefinite"/></rect>')
    if active:
        coords = ";".join(f"{x} {y}" for x, y in map(xy, trail))
        for i in range(5, -1, -1):
            pad = i
            delay = i * min(.008, .81 / (len(trail)-1))
            body = f'<rect x="{pad}" y="{pad}" width="{17-2*pad}" height="{17-2*pad}" rx="5" fill="{["#ffffff","#ffdadb","#ffabb0","#ff717b","#f24662","#ed2744"][i]}"/>'
            if i == 0:
                body += '<path d="M4 5h3v4H4zM10 5h3v4h-3z" fill="#2d1420"/>'
            svg.append(f'<g opacity="0" class="motion"><animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.055;.88;.91;1" dur="{duration}s" repeatCount="indefinite"/>'
                       f'<g>{body}<animateTransform attributeName="transform" type="translate" values="{coords.split(";")[0]};{coords};{coords.split(";")[-1]}" '
                       f'keyTimes="0;' + ";".join(f"{.07 + .81*j/(len(trail)-1) + delay:.6f}" for j in range(len(trail))) + f';1" dur="{duration}s" repeatCount="indefinite"/></g></g>')
    return "\n".join(svg + ["</svg>"])


if __name__ == "__main__":
    result = subprocess.check_output(["gh", "api", "graphql", "-f", "query="+QUERY,
                                      "-f", "login="+os.environ["GITHUB_REPOSITORY_OWNER"]])
    data = json.loads(result)["data"]["user"]["contributionsCollection"]
    Path("activity.svg").write_text(render(data["contributionCalendar"]["weeks"]))
