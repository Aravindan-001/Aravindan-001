
import os
import json
import urllib.request
import urllib.error
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape

USERNAME = "Aravindan-001"
TOKEN = os.getenv("GH_TOKEN", "")
API = "https://api.github.com"

HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "GitHub-Profile-Stats",
}

if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"


def api_get(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def svg_header(title, subtitle):
    return f'''<svg xmlns="http://www.w3.org/2000/svg"
    width="900" height="460" viewBox="0 0 900 460">
    <rect width="900" height="460" rx="16" fill="#0d1117"/>
    <text x="40" y="55" fill="#f0f6fc"
    font-family="Arial" font-size="25" font-weight="bold">{escape(title)}</text>
    <text x="40" y="83" fill="#8b949e"
    font-family="Arial" font-size="13">{escape(subtitle)}</text>
    '''


def svg_footer():
    return "</svg>"


def create_languages():
    repositories = []
    page = 1

    while page <= 10:
        url = (
            f"{API}/users/{USERNAME}/repos"
            f"?type=owner&per_page=100&page={page}"
        )
        batch = api_get(url)

        if not batch:
            break

        repositories.extend(batch)
        page += 1

    totals = Counter()

    for repo in repositories:
        if repo.get("fork") or repo.get("archived"):
            continue

        try:
            languages = api_get(repo["languages_url"])
            totals.update(languages)
        except (urllib.error.URLError, KeyError, ValueError):
            continue

    total_bytes = sum(totals.values())

    if total_bytes == 0:
        raise RuntimeError("No public repository language data found.")

    sorted_languages = totals.most_common(8)

    palette = [
        "#58a6ff", "#3fb950", "#d2a8ff", "#f0883e",
        "#f778ba", "#79c0ff", "#a5d6ff", "#e3b341"
    ]

    svg = svg_header(
        "LANGUAGE DISTRIBUTION",
        "Aggregated language bytes across owned public repositories"
    )

    x = 40
    y = 125
    bar_width = 820

    for language, size in sorted_languages:
        percentage = size / total_bytes * 100
        width = bar_width * percentage / 100

        svg += f'''
        <text x="{x}" y="{y}" fill="#c9d1d9"
        font-family="Arial" font-size="15">{escape(language)}</text>
        <text x="860" y="{y}" text-anchor="end" fill="#8b949e"
        font-family="Arial" font-size="14">{percentage:.1f}%</text>
        <rect x="{x}" y="{y + 12}" width="{bar_width}" height="13"
        rx="6" fill="#21262d"/>
        <rect x="{x}" y="{y + 12}" width="{width:.2f}" height="13"
        rx="6" fill="{palette[sorted_languages.index((language, size))]}"/>
        '''
        y += 43

    svg += f'''
    <text x="40" y="425" fill="#8b949e"
    font-family="Arial" font-size="12">
    {len(repositories)} owned repositories scanned · Public repository data
    </text>
    '''

    svg += svg_footer()

    with open("metrics-languages.svg", "w", encoding="utf-8") as file:
        file.write(svg)


def create_streak():
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                date
              }
            }
          }
        }
      }
    }
    """

    payload = json.dumps({
        "query": query,
        "variables": {"login": USERNAME}
    }).encode("utf-8")

    request = urllib.request.Request(
        f"{API}/graphql",
        data=payload,
        headers={
            **HEADERS,
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    if result.get("errors"):
        raise RuntimeError(f"GitHub GraphQL error: {result['errors']}")

    calendar = (
        result["data"]["user"]["contributionsCollection"]
        ["contributionCalendar"]
    )

    days = [
        day
        for week in calendar["weeks"]
        for day in week["contributionDays"]
    ]

    dates = {
        day["date"]: day["contributionCount"]
        for day in days
    }

    today = datetime.now(timezone.utc).date()

    current_streak = 0
    longest_streak = 0
    running_streak = 0

    for day in days:
        if day["contributionCount"] > 0:
            running_streak += 1
            longest_streak = max(longest_streak, running_streak)
        else:
            running_streak = 0

    check_date = today

    if dates.get(check_date.isoformat(), 0) == 0:
        check_date -= timedelta(days=1)

    while dates.get(check_date.isoformat(), 0) > 0:
        current_streak += 1
        check_date -= timedelta(days=1)

    total = calendar["totalContributions"]

    svg = svg_header(
        "CONTRIBUTION STREAK",
        "GitHub contribution calendar · Current calendar year"
    )

    cards = [
        ("TOTAL CONTRIBUTIONS", str(total)),
        ("CURRENT STREAK", f"{current_streak} days"),
        ("LONGEST STREAK", f"{longest_streak} days"),
    ]

    positions = [40, 333, 626]

    for (label, value), x in zip(cards, positions):
        svg += f'''
        <rect x="{x}" y="135" width="265" height="145"
        rx="12" fill="#161b22" stroke="#30363d"/>
        <text x="{x + 20}" y="180" fill="#8b949e"
        font-family="Arial" font-size="13">{label}</text>
        <text x="{x + 20}" y="235" fill="#84cc16"
        font-family="Arial" font-size="31" font-weight="bold">{value}</text>
        '''

    svg += '''
    <text x="40" y="350" fill="#8b949e"
    font-family="Arial" font-size="13">
    Based on GitHub contribution calendar data.
    </text>
    <text x="40" y="375" fill="#8b949e"
    font-family="Arial" font-size="12">
    Contributions include eligible GitHub activity, not just commits.
    </text>
    '''

    svg += svg_footer()

    with open("metrics-streak.svg", "w", encoding="utf-8") as file:
        file.write(svg)


if __name__ == "__main__":
    create_languages()
    create_streak()
    print("Both statistics SVGs generated successfully.")

