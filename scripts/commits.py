"""Render a static pixel counter from GitHub's public commit search."""

import argparse
import base64
import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


# Original Moebooru digits, as used in journey-ad/Moe-Counter.
REV = "0d942bdd5b1903246a57e8e54a7088bf634f677b"
ART = f"https://raw.githubusercontent.com/journey-ad/Moe-Counter/{REV}/assets/theme/moebooru"


def fetch(url):
    request = Request(url, headers={"User-Agent": "GitHub-Profile-Commit-Counter"})
    with urlopen(request, timeout=15) as response:
        return response.read()


def public_commits(owner):
    # Match the clickable GitHub search in the README. Only the total is used.
    query = urlencode({"q": f"author:{owner} is:public", "per_page": 1})
    result = json.loads(fetch(f"https://api.github.com/search/commits?{query}"))
    count = result["total_count"]
    if result["incomplete_results"] or type(count) is not int or count < 0:
        raise ValueError("GitHub returned an incomplete commit count")
    return count


def render(count):
    digits = f"{count:07d}"
    width = 50 * len(digits)
    artwork = {}
    for digit in sorted(set(digits)):
        data = fetch(f"{ART}/{digit}.gif")
        if data[:6] not in (b"GIF87a", b"GIF89a") or data[6:10] != bytes([45, 0, 100, 0]):
            raise ValueError("Unexpected digit artwork")
        artwork[digit] = base64.b64encode(data).decode("ascii")

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{width}" height="130" viewBox="0 0 {width} 130" role="img">',
        f'<title>{count} public commits on default branches</title>',
        f'<!-- Moebooru artwork via https://github.com/journey-ad/Moe-Counter/tree/{REV}/assets/theme/moebooru -->',
        '<style>g{color:#585c7b}@media(prefers-color-scheme:dark){g{color:#ccd3e4}}</style>',
    ]
    for i, digit in enumerate(digits):
        svg.append(f'<image x="{i*50+2}" y="0" width="45" height="100" '
                   f'xlink:href="data:image/gif;base64,{artwork[digit]}"/>')
    svg.extend([
        f'<g transform="translate({width//2} 118)" fill="currentColor">',
        '<path d="M-113 0h6m10 0h6M91 0h6m10 0h6" stroke="currentColor" stroke-width="2"/>',
        '<circle cx="-102" r="5" fill="none" stroke="#eb5592" stroke-width="2.5"/>',
        '<circle cx="102" r="5" fill="none" stroke="#28b8cb" stroke-width="2.5"/>',
        '<text text-anchor="middle" y="5" font-family="monospace" font-size="15" '
        'font-weight="bold" letter-spacing="2">PUBLIC COMMITS</text>',
        '</g></svg>',
    ])
    return "\n".join(svg) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("owner")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    for attempt in range(3):
        try:
            count = public_commits(args.owner)
            image = render(count)
            break
        except (OSError, ValueError, KeyError):
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "public-commits.svg").write_text(image, encoding="utf-8", newline="\n")
    print(f"{count} public commits on default branches")
