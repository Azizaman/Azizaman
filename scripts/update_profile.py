"""Rebuild the live section of readme.md from the GitHub API. Standard library only."""

import json
import os
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGIN = os.environ.get("GITHUB_REPOSITORY_OWNER", "Azizaman")
DAYS = 90
MAX_REPOS = 5
START, END = "<!-- live:start -->", "<!-- live:end -->"
THEMES = {
    "dark": ["#2a313c", "#196c2e", "#2ea043", "#56d364"],
    "light": ["#d1d9e0", "#4ac26b", "#2da44e", "#116329"],
}
QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 20, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes { name description url primaryLanguage { name } }
    }
  }
}
"""


def fetch():
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body["data"]["user"]


def bars(counts, colors):
    peak = max(max(counts), 1)
    step = 880 / len(counts)
    rects = []
    for i, n in enumerate(counts):
        level = 0 if n == 0 else 1 + min(2, int(3 * (n - 1) / peak))
        rects.append(
            f'<rect x="{i * step:.1f}" width="{step - 3:.1f}" height="56" rx="2" fill="{colors[level]}"/>'
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 56" width="880" height="56">'
        + "".join(rects)
        + "</svg>\n"
    )


def cell(text):
    text = (text or "").replace("\n", " ")
    return re.sub(r"([\\|<>\[\]*_`])", r"\\\1", text)


def render(user):
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    counts = [d["contributionCount"] for w in weeks for d in w["contributionDays"]][-DAYS:]
    parts = []

    if any(counts):
        for theme, colors in THEMES.items():
            (ROOT / "assets" / f"activity-{theme}.svg").write_text(bars(counts, colors))
        total, active = sum(counts), sum(n > 0 for n in counts)
        summary = f"{total} contributions across {active} of the last {len(counts)} days"
        parts.append(
            "## Uptime\n\n<picture>\n"
            '  <source media="(prefers-color-scheme: dark)" srcset="./assets/activity-dark.svg">\n'
            f'  <img src="./assets/activity-light.svg" width="100%" alt="{summary}">\n'
            f"</picture>\n\n{summary}. One bar per day, today on the right."
        )

    repos = [r for r in user["repositories"]["nodes"] if r["name"].lower() != LOGIN.lower()]
    if repos:
        rows = ["## Latest pushes\n", "| Repo | What it is | Language |", "| :-- | :-- | :-- |"]
        for r in repos[:MAX_REPOS]:
            language = (r["primaryLanguage"] or {}).get("name", "")
            rows.append(f"| **[{r['name']}]({r['url']})** | {cell(r['description'])} | {language} |")
        parts.append("\n".join(rows))

    if parts:
        parts.append("<sub>Rebuilt daily by [a small script](./scripts/update_profile.py) in this repo.</sub>")
    return "\n\n".join(parts)


def main():
    readme = ROOT / "readme.md"
    text = readme.read_text(encoding="utf-8")
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    readme.write_text(f"{before}{START}\n\n{render(fetch())}\n\n{END}{after}", encoding="utf-8")


if __name__ == "__main__":
    main()
