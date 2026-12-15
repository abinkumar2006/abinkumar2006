#!/usr/bin/env python3
"""Fetch real GitHub numbers into data/stats.json (standard library only).

Needs a token in GITHUB_TOKEN (the workflow's built-in token is enough).
"""
import datetime as dt
import json
import os
import sys
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""


def gql(token, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-squares"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GraphQL error: {body['errors']}")
    return body["data"]["user"]


def streaks(days):
    """days: list of (date, count) oldest first. Returns current and longest runs."""
    longest = {"days": 0, "start": None, "end": None}
    run_start, run = None, 0
    for d, c in days:
        if c > 0:
            run_start = d if run == 0 else run_start
            run += 1
            if run > longest["days"]:
                longest = {"days": run, "start": run_start, "end": d}
        else:
            run = 0
    # Current streak: today may still be empty, so start from yesterday then.
    i = len(days) - 1
    if i >= 0 and days[i][1] == 0:
        i -= 1
    cur_end = days[i][0] if i >= 0 else None
    n = 0
    while i >= 0 and days[i][1] > 0:
        n += 1
        i -= 1
    current = {"days": n, "start": days[i + 1][0] if n else None, "end": cur_end if n else None}
    return current, longest


def main():
    cfg = tomllib.loads((ROOT / "profile.toml").read_text())
    token = os.environ.get("GITHUB_TOKEN") or sys.exit("GITHUB_TOKEN is not set")

    user = gql(token, {"login": cfg["login"], "cursor": None})
    repos = user["repositories"]["nodes"]
    page = user["repositories"]["pageInfo"]
    while page["hasNextPage"]:
        more = gql(token, {"login": cfg["login"], "cursor": page["endCursor"]})["repositories"]
        repos += more["nodes"]
        page = more["pageInfo"]

    cc = user["contributionsCollection"]
    weeks = [[{"d": day["date"], "c": day["contributionCount"], "l": LEVEL.get(day["contributionLevel"], 0)}
              for day in w["contributionDays"]] for w in cc["contributionCalendar"]["weeks"]]
    flat = [(day["d"], day["c"]) for w in weeks for day in w]
    current, longest = streaks(flat)

    sizes = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    total = sum(sizes.values()) or 1
    langs = sorted(sizes.items(), key=lambda kv: -kv[1])
    top = [{"name": k, "pct": round(v * 100 / total, 1)} for k, v in langs[:5]]
    rest = round(100 - sum(t["pct"] for t in top), 1)
    if len(langs) > 5 and rest > 0:
        top.append({"name": "Other", "pct": rest})

    stats = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "sample": False,
        "totals": {
            "commits": cc["totalCommitContributions"],
            "prs": user["pullRequests"]["totalCount"],
            "issues": user["issues"]["totalCount"],
            "stars": sum(r["stargazerCount"] for r in repos),
            "repos": user["repositories"]["totalCount"],
        },
        "languages": top,
        "contributions": cc["contributionCalendar"]["totalContributions"],
        "current_streak": current,
        "longest_streak": longest,
        "weeks": weeks,
    }
    (ROOT / "data" / "stats.json").write_text(json.dumps(stats, separators=(",", ":")))
    print(f"stats: {stats['contributions']} contributions, {stats['totals']}")


if __name__ == "__main__":
    main()
