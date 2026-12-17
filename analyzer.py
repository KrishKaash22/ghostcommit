import json
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta
from itertools import combinations


def parse_github_url(url: str):
    parts = url.strip().rstrip("/").split("/")
    return parts[-2], parts[-1].replace(".git", "")


def fetch_json(url: str):
    req = urllib.request.Request(
        url, headers={"User-Agent": "GhostCommit-Hackathon-App"}
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def analyze_repo(repo_url: str, max_commits: int = 20):
    owner, repo = parse_github_url(repo_url)
    print(f"Scanning {owner}/{repo} (last {max_commits} commits)...")

    commits_url = f"https://api.github.com/repos/{owner}/{repo}/commits?per_page={max_commits}"
    commits = fetch_json(commits_url)

    file_authors = defaultdict(lambda: defaultdict(int))
    pair_counts = defaultdict(int)
    panic_commits = []

    panic_keywords = ("fix", "hotfix", "urgent", "bug", "wtf", "plz", "revert", "oops", "patch")

    for c in commits:
        sha = c["sha"]
        detail = fetch_json(f"https://api.github.com/repos/{owner}/{repo}/commits/{sha}")

        author = (
            c.get("author", {}).get("login")
            if c.get("author")
            else c["commit"]["author"]["name"]
        )
        message = c["commit"]["message"].splitlines()[0]
        raw_date = c["commit"]["author"]["date"]
        dt_utc = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
        dt_ist = dt_utc + timedelta(hours=5, minutes=30)

        files = [f["filename"] for f in detail.get("files", [])]

        for f in files:
            file_authors[f][author] += 1

        if 2 <= len(files) <= 15:
            for pair in combinations(sorted(set(files)), 2):
                pair_counts[pair] += 1

        is_late = 0 <= dt_ist.hour < 5
        has_keyword = any(k in message.lower() for k in panic_keywords)
        if is_late or has_keyword:
            panic_commits.append({
                "sha": sha[:7],
                "author": author,
                "message": message,
                "time_ist": dt_ist.strftime("%Y-%m-%d %I:%M %p IST"),
                "late_night": is_late,
                "files_touched": len(files),
            })

    bus_factor_risks = []
    for fname, authors in file_authors.items():
        total = sum(authors.values())
        top_author, top_count = max(authors.items(), key=lambda x: x[1])
        ownership_pct = round((top_count / total) * 100)
        if total >= 2 and ownership_pct >= 75:
            bus_factor_risks.append({
                "file": fname,
                "top_author": top_author,
                "ownership_pct": ownership_pct,
                "commits": total,
            })

    bus_factor_risks.sort(key=lambda x: (x["commits"], x["ownership_pct"]), reverse=True)

    spaghetti_links = [
        {"file_a": a, "file_b": b, "co_changes": count}
        for (a, b), count in pair_counts.items()
        if count >= 2
    ]
    spaghetti_links.sort(key=lambda x: x["co_changes"], reverse=True)

    return {
        "repo": f"{owner}/{repo}",
        "commits_scanned": len(commits),
        "bus_factor_risks": bus_factor_risks[:10],
        "spaghetti_links": spaghetti_links[:10],
        "panic_commits": panic_commits[:10],
    }


if __name__ == "__main__":
    test_url = "https://github.com/pallets/flask"
    result = analyze_repo(test_url, max_commits=20)
    print(json.dumps(result, indent=2))
