"""Render a looping contribution snake from the public GitHub calendar."""

import argparse
import time
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "td" and "data-date" in data and "data-level" in data:
            self.days[date.fromisoformat(data["data-date"])] = int(data["data-level"])

    def grid(self):
        # Reject incomplete responses so a failed refresh leaves the old artwork intact.
        dates = sorted(self.days)
        if not 360 <= len(dates) <= 378 or (dates[-1] - dates[0]).days != len(dates) - 1:
            raise ValueError("Expected a complete year of public contributions")
        if set(self.days.values()) - set(range(5)):
            raise ValueError("Unexpected contribution intensity")
        start = (dates[0].weekday() + 1) % 7
        return {divmod(i, 7): self.days[d] for i, d in enumerate(dates, start)}


def route(grid):
    """Sweep occupied columns and weave through the empty stretches."""
    last = max(x for x, _ in grid)
    active = {x for (x, y), level in grid.items() if level}
    start_row = 0 if 0 in active else 3
    path = [(0, start_row)]

    def vertical(target):
        x, y = path[-1]
        step = 1 if target > y else -1
        path.extend((x, row) for row in range(y + step, target + step, step))

    for x in range(last + 1):
        if x:
            path.append((x, path[-1][1]))
        if x in active:
            # Each active week starts at a corner and crosses all seven days.
            vertical(6 - path[-1][1])
        elif x + 1 in active:
            vertical(0 if path[-1][1] <= 3 else 6)
        elif x % 5 == 2:
            vertical((2, 4, 5, 3, 1, 3)[(x // 5) % 6])

    # Use the lane above the calendar for the homeward leg.
    path.append((last + 1, path[-1][1]))
    vertical(-1)
    for x in reversed(range(last + 1)):
        path.append((x, -1))
    path.append((-1, -1))
    vertical(start_row)
    # Begin in motion near the first active week, even for a brand-new account.
    first = next((i for i, pos in enumerate(path) if grid.get(pos)), 18)
    cut = (first - 13) % len(path)
    return path[cut:] + path[:cut]


def render(grid, dark):
    path = route(grid)
    n = len(path)
    tick = 0.104
    width = (max(x for x, _ in grid) + 1) * 16
    colors = (["#212936", "#114742", "#107866", "#22b69b", "#78f7d2"] if dark else
              ["#eaeef4", "#9decd6", "#4dcca8", "#16a387", "#087064"])

    def pct(step):
        return f"{step * 100 / n:.4f}%"

    hits = [(i, grid[pos]) for i, pos in enumerate(path) if grid.get(pos)]
    assert len(hits) == sum(bool(v) for v in grid.values())
    end = hits[-1][0] if hits else 0
    reset = end + (n - end) * 0.62
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-21 -20 {width+42} 155" role="img">',
        '<title>Public contributions over the last year</title>',
        '<style>',
        f'.moving {{ animation-duration:{tick*n:.3f}s; animation-iteration-count:infinite; animation-timing-function:linear }}',
        '.segment { animation-name:slither }',
        '@keyframes slither {',
    ]
    for i, (x, y) in enumerate(path + path[:1]):
        out.append(f'{pct(i)}{{transform:translate({x*16+8}px,{y*16+8}px)}}')
    out.append('}')
    for i, _ in hits:
        out.append(f'@keyframes eat{i}{{0%,{pct(i-0.45)}{{opacity:1}}'
                   f'{pct(i+0.1)},{pct(reset)}{{opacity:0}}{pct(reset+6)},100%{{opacity:1}}}}')
    out.extend([
        '@media (prefers-reduced-motion:reduce){.moving{animation:none!important}.segment,.meter{display:none}}',
        '</style>',
        f'<g fill="{colors[0]}">',
    ])
    for x, y in grid:
        out.append(f'<rect x="{x*16+2}" y="{y*16+2}" width="12" height="12" rx="3"/>')
    out.append('</g>')
    for i, level in hits:
        x, y = path[i]
        out.append(f'<rect class="moving" style="animation-name:eat{i}" x="{x*16+2}" y="{y*16+2}" '
                   f'width="12" height="12" rx="3" fill="{colors[level]}"/>')
    if hits:
        out.append(f'<rect x="2" y="124" width="{width-4}" height="5" rx="2" fill="{colors[0]}"/>')
        unit = (width-4)/len(hits)
        for j, (i, level) in enumerate(hits):
            box = f'x="{2+j*unit:.2f}" y="124" width="{unit:.2f}" height="5"'
            out.append(f'<rect class="meter" {box} fill="{colors[level]}"/>')
            out.append(f'<rect class="moving meter" style="animation-name:eat{i}" {box} fill="{colors[0]}"/>')
    tail = ['#fb428a', '#e547b1', '#c24dd2', '#9b55ed', '#785ef3', '#5d91fc', '#41c7f3']
    for j in reversed(range(len(tail))):
        size = 15 - j * 1.25
        out.append(f'<g class="moving segment" style="animation-delay:{(j-n)*tick:.3f}s">'
                   f'<rect x="{-size/2}" y="{-size/2}" width="{size}" height="{size}" rx="4" fill="{tail[j]}"/>')
        if j == 0:
            out.append('<path d="M-4 -3h2.6v4H-4z M2 -3h2.6v4H2z" fill="#241338"/>')
        out.append('</g>')
    return '\n'.join(out + ['</svg>', ''])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("username")
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    request = Request(f"https://github.com/users/{args.username}/contributions",
                      headers={"User-Agent": "GitHub-Profile-Calendar"})
    for attempt in range(3):
        calendar = Calendar()
        try:
            with urlopen(request, timeout=30) as response:
                calendar.feed(response.read().decode("utf-8"))
            grid = calendar.grid()
            break
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))
    print(f"{len(grid)} days, {sum(bool(v) for v in grid.values())} active")
    args.output.mkdir(parents=True, exist_ok=True)
    for theme in ("light", "dark"):
        (args.output / f"snake-{theme}.svg").write_text(render(grid, theme == "dark"), encoding="utf-8", newline="\n")
