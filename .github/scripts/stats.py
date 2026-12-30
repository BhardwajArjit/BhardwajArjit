"""Generate assets/stats.svg: all-time GitHub stats, using only the standard library.

Needs GITHUB_TOKEN to be a personal token that can read private repos,
otherwise private commits would silently be missing from the total.
"""

import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

USER = "BhardwajArjit"
TITLE = "Arjit Bhardwaj's GitHub Stats"
OUTPUT = Path(__file__).resolve().parents[2] / "assets" / "stats.svg"


def get(path, **params):
    url = f"https://api.github.com/{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        "User-Agent": "profile-stats",
    })
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            # 403/429 are rate limits (search allows 30 requests a minute).
            if attempt == 3 or error.code not in (403, 429, 500, 502, 503, 504):
                raise
        except urllib.error.URLError:
            if attempt == 3:
                raise
        time.sleep(20 * (attempt + 1))


def search(kind, query, **params):
    result = get(f"search/{kind}", q=query, **params)
    if result["incomplete_results"]:
        sys.exit(f"GitHub returned incomplete results for: {query}")
    return result


def count(kind, query):
    return search(kind, query, per_page=1)["total_count"]


def search_all(kind, query):
    items, page = [], 1
    while True:
        result = search(kind, query, per_page=100, page=page)
        items += result["items"]
        # The search API never returns more than the first 1000 results.
        if len(items) >= min(result["total_count"], 1000) or not result["items"]:
            return items
        page += 1


def owned_repos():
    repos, page = [], 1
    while True:
        batch = get("user/repos", affiliation="owner", per_page=100, page=page)
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def contributed_repos():
    """Repos owned by others with my commits, PRs, issues or PR reviews."""
    others = f"-user:{USER}"
    repos = {c["repository"]["full_name"]
             for c in search_all("commits", f"author:{USER} {others}")}
    for query in (f"author:{USER} is:pr", f"author:{USER} is:issue",
                  f"reviewed-by:{USER} is:pr"):
        repos |= {i["repository_url"].split("/repos/")[1]
                  for i in search_all("issues", f"{query} {others}")}
    return repos


def fetch_stats():
    private_commits = count("commits", f"author:{USER} is:private")
    if private_commits == 0:
        sys.exit("No private commits visible: check the STATS_TOKEN secret.")
    repos = owned_repos()
    return {
        "stars": sum(r["stargazers_count"] for r in repos),
        "commits": count("commits", f"author:{USER} is:public") + private_commits,
        "prs": count("issues", f"author:{USER} is:pr is:public"),
        "issues": count("issues", f"author:{USER} is:issue is:public -user:{USER}"),
        "contribs": len(contributed_repos()),
        "followers": get(f"users/{USER}")["followers"],
        "repos": len(repos),
    }


def rank(s):
    """The original github-readme-stats grade. A lower score is better."""
    points = (s["commits"] * 1.65 + s["contribs"] * 1.65 + s["issues"]
              + s["stars"] * 0.75 + s["prs"] * 0.5 + s["followers"] * 0.45
              + s["repos"]) / 100
    score = 50 * (1 + math.erf((5.35 - points) / (231 * math.sqrt(2))))
    for limit, level in ((1, "S+"), (25, "S"), (45, "A++"), (60, "A+")):
        if score < limit:
            return level, score
    return "B+", score


ICONS = {
    "stars": "M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25zm0 2.445L6.615 5.5a.75.75 0 01-.564.41l-3.097.45 2.24 2.184a.75.75 0 01.216.664l-.528 3.084 2.769-1.456a.75.75 0 01.698 0l2.77 1.456-.53-3.084a.75.75 0 01.216-.664l2.24-2.183-3.096-.45a.75.75 0 01-.564-.41L8 2.694v.001z",
    "commits": "M1.643 3.143L.427 1.927A.25.25 0 000 2.104V5.75c0 .138.112.25.25.25h3.646a.25.25 0 00.177-.427L2.715 4.215a6.5 6.5 0 11-1.18 4.458.75.75 0 10-1.493.154 8.001 8.001 0 101.6-5.684zM7.75 4a.75.75 0 01.75.75v2.992l2.028.812a.75.75 0 01-.557 1.392l-2.5-1A.75.75 0 017 8.25v-3.5A.75.75 0 017.75 4z",
    "prs": "M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25zM11 2.5h-1V4h1a1 1 0 011 1v5.628a2.251 2.251 0 101.5 0V5A2.5 2.5 0 0011 2.5zm1 10.25a.75.75 0 111.5 0 .75.75 0 01-1.5 0zM3.75 12a.75.75 0 100 1.5.75.75 0 000-1.5z",
    "issues": "M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM0 8a8 8 0 1116 0A8 8 0 010 8zm9 3a1 1 0 11-2 0 1 1 0 012 0zm-.25-6.25a.75.75 0 00-1.5 0v3.5a.75.75 0 001.5 0v-3.5z",
    "contribs": "M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8zM5 12.25v3.25a.25.25 0 00.4.2l1.45-1.087a.25.25 0 01.3 0L8.6 15.7a.25.25 0 00.4-.2v-3.25a.25.25 0 00-.25-.25h-3.5a.25.25 0 00-.25.25z",
}

LABELS = {
    "stars": "Total Stars",
    "commits": "Total Commits",
    "prs": "Total PRs",
    "issues": "Total Issues",
    "contribs": "Contributed to",
}


def render(stats):
    level, score = rank(stats)
    circumference = 2 * math.pi * 40
    offset = circumference * score / 100
    rows = "".join(f"""
  <g class="row" style="animation-delay: {450 + 150 * i}ms" transform="translate(25, {55 + 25 * i})">
    <svg class="icon" viewBox="0 0 16 16" width="16" height="16"><path fill-rule="evenodd" d="{ICONS[key]}"/></svg>
    <text class="stat" x="25" y="12.5">{label}:</text>
    <text class="stat" x="150" y="12.5">{stats[key]:,}</text>
  </g>""" for i, (key, label) in enumerate(LABELS.items()))
    summary = ", ".join(f"{label}: {stats[key]:,}" for key, label in LABELS.items())
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="495" height="195" viewBox="0 0 495 195" fill="none" role="img" aria-labelledby="title desc">
  <title id="title">{TITLE}, grade {level}</title>
  <desc id="desc">{summary}</desc>
  <style>
    text {{ font-family: 'Segoe UI', Ubuntu, 'Helvetica Neue', sans-serif; }}
    .header {{ font-size: 18px; font-weight: 600; fill: #fe428e; animation: fade 0.8s ease-in-out; }}
    .stat {{ font-size: 14px; font-weight: 700; fill: #a9fef7; }}
    .icon {{ fill: #f8d847; }}
    .row {{ animation: fade 0.3s ease-in-out backwards; }}
    .grade {{ font-size: 24px; font-weight: 800; fill: #a9fef7; }}
    .rim, .ring {{ stroke: #fe428e; stroke-width: 6; }}
    .rim {{ opacity: 0.2; }}
    .ring {{ stroke-linecap: round; opacity: 0.8; animation: ring 1s ease-in-out; }}
    @keyframes fade {{ from {{ opacity: 0; }} }}
    @keyframes ring {{ from {{ stroke-dashoffset: {circumference:.2f}; }} }}
  </style>
  <rect x="0.5" y="0.5" rx="4.5" width="494" height="194" fill="#141321" stroke="#E4E2E2"/>
  <text class="header" x="25" y="35">{TITLE}</text>{rows}
  <circle class="rim" cx="390" cy="110" r="40"/>
  <circle class="ring" cx="390" cy="110" r="40" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{offset:.2f}" transform="rotate(-90 390 110)"/>
  <text class="grade" x="390" y="118" text-anchor="middle">{level}</text>
</svg>
"""


if __name__ == "__main__":
    stats = fetch_stats()
    # Totals only: Actions logs on this repo are public.
    print(stats, rank(stats))
    OUTPUT.write_text(render(stats), encoding="utf-8")
