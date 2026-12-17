
import os
import json
import html
import urllib.request
import urllib.error

from datetime import datetime, timedelta
from collections import Counter
from zoneinfo import ZoneInfo

USERNAME = "Aravindan-001"
TIMEZONE = ZoneInfo("Asia/Kolkata")
OUTPUT = "metrics-habits.svg"

WIDTH = 960
HEIGHT = 570

BG = "#0d1117"
CARD = "#161b22"
BORDER = "#30363d"
TEXT = "#e6edf3"
MUTED = "#8b949e"
GREEN = "#3fb950"
GREEN_DARK = "#238636"


def fetch_events():
    token = os.environ.get("GH_TOKEN")

    if not token:
        raise RuntimeError("GH_TOKEN is missing")

    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "Aravindan-GitHub-Habits",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    events = []

    for page in range(1, 4):
        url = (
            f"https://api.github.com/users/{USERNAME}/events"
            f"?per_page=100&page={page}"
        )

        request = urllib.request.Request(url, headers=headers)

        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                batch = json.loads(response.read().decode("utf-8"))

        except urllib.error.HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            raise RuntimeError(
                f"GitHub API error {error.code}: {details}"
            )

        except urllib.error.URLError as error:
            raise RuntimeError(f"Network error: {error}")

        if not isinstance(batch, list):
            raise RuntimeError("Invalid GitHub API response")

        events.extend(batch)

        if len(batch) < 100:
            break

    return events


def collect_activity(events):
    today = datetime.now(TIMEZONE).date()
    start_date = today - timedelta(days=13)

    daily = Counter()
    hourly = Counter()
    weekdays = Counter()

    push_events = 0
    valid_commits = 0

    for event in events:

        if not isinstance(event, dict):
            continue

        if event.get("type") != "PushEvent":
            continue

        created_at = event.get("created_at")

        if not isinstance(created_at, str):
            continue

        try:
            timestamp = datetime.fromisoformat(
                created_at.replace("Z", "+00:00")
            ).astimezone(TIMEZONE)

        except (ValueError, TypeError):
            continue

        activity_date = timestamp.date()

        if not start_date <= activity_date <= today:
            continue

        payload = event.get("payload")

        if not isinstance(payload, dict):
            payload = {}

        commits = payload.get("commits")

        if not isinstance(commits, list):
            commits = []

        valid_entries = [
            commit for commit in commits
            if isinstance(commit, dict)
        ]

        push_events += 1
        valid_commits += len(valid_entries)

        daily[activity_date] += 1
        hourly[timestamp.hour] += 1
        weekdays[timestamp.weekday()] += 1

    active_days = sum(1 for value in daily.values() if value > 0)

    return {
        "start_date": start_date,
        "today": today,
        "daily": daily,
        "hourly": hourly,
        "weekdays": weekdays,
        "push_events": push_events,
        "valid_commits": valid_commits,
        "active_days": active_days,
    }


def rect(x, y, width, height, fill, radius=5):
    return (
        f'<rect x="{x}" y="{y}" width="{width}" '
        f'height="{height}" rx="{radius}" fill="{fill}"/>'
    )


def draw_text(x, y, value, size=13, color=TEXT, weight="normal"):
    safe = html.escape(str(value))

    return (
        f'<text x="{x}" y="{y}" fill="{color}" '
        f'font-size="{size}" font-weight="{weight}" '
        f'font-family="Arial, sans-serif">{safe}</text>'
    )


def generate_svg(data):

    daily = data["daily"]
    hourly = data["hourly"]
    weekdays = data["weekdays"]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}">',

        rect(0, 0, WIDTH, HEIGHT, BG, 12),

        draw_text(28, 40, "CODING HABITS", 21, TEXT, "bold"),
        draw_text(
            28, 65,
            "Public GitHub push activity - Last 14 days",
            12, MUTED
        ),
        draw_text(820, 40, USERNAME, 12, GREEN, "bold"),
    ]

    # Summary cards
    cards = [
        ("PUSH EVENTS", data["push_events"]),
        ("VALID COMMITS", data["valid_commits"]),
        ("ACTIVE DAYS", data["active_days"]),
    ]

    card_positions = [28, 340, 652]

    for index, (label, value) in enumerate(cards):
        x = card_positions[index]

        parts.append(rect(x, 90, 280, 88, CARD, 9))
        parts.append(
            draw_text(x + 18, 119, label, 11, MUTED, "bold")
        )
        parts.append(
            draw_text(x + 18, 153, value, 27, GREEN, "bold")
        )

    # Daily activity
    parts.append(rect(28, 198, 904, 155, CARD, 9))
    parts.append(draw_text(48, 225, "DAILY ACTIVITY", 13, TEXT, "bold"))

    dates = [
        data["start_date"] + timedelta(days=i)
        for i in range(14)
    ]

    max_daily = max([daily[d] for d in dates] + [1])

    chart_x = 55
    chart_y = 245
    bar_width = 43
    gap = 17
    max_height = 65

    for index, date in enumerate(dates):
        count = daily[date]

        bar_height = max(
            4,
            int((count / max_daily) * max_height)
        )

        x = chart_x + index * (bar_width + gap)
        y = chart_y + max_height - bar_height

        fill = GREEN if count > 0 else BORDER

        parts.append(rect(x, y, bar_width, bar_height, fill, 4))

        parts.append(
            f'<text x="{x + bar_width / 2}" y="332" '
            f'text-anchor="middle" fill="{MUTED}" '
            f'font-size="10" font-family="Arial">'
            f'{date.strftime("%d")}</text>'
        )

    # Hourly activity
    parts.append(rect(28, 373, 440, 160, CARD, 9))
    parts.append(
        draw_text(48, 401, "ACTIVITY BY HOUR (IST)", 13, TEXT, "bold")
    )

    max_hour = max(list(hourly.values()) + [1])

    for hour in range(24):
        col = hour % 12
        row = hour // 12

        x = 50 + col * 31
        y = 420 + row * 43

        intensity = hourly[hour] / max_hour

        if intensity == 0:
            fill = BORDER
        elif intensity > 0.5:
            fill = GREEN
        else:
            fill = "#2ea043"

        parts.append(rect(x, y, 23, 23, fill, 4))

        if hour % 3 == 0:
            parts.append(
                f'<text x="{x + 11}" y="{y + 36}" '
                f'text-anchor="middle" fill="{MUTED}" '
                f'font-size="9" font-family="Arial">'
                f'{hour:02d}</text>'
            )

    # Weekday activity
    parts.append(rect(490, 373, 442, 160, CARD, 9))
    parts.append(
        draw_text(510, 401, "ACTIVITY BY WEEKDAY", 13, TEXT, "bold")
    )

    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    max_weekday = max(list(weekdays.values()) + [1])

    for index, name in enumerate(names):
        y = 425 + index * 14
        count = weekdays[index]

        bar_length = int((count / max_weekday) * 220)

        parts.append(draw_text(512, y + 10, name, 10, MUTED))
        parts.append(rect(558, y, 220, 8, BORDER, 3))

        if bar_length > 0:
            parts.append(rect(558, y, bar_length, 8, GREEN, 3))

        parts.append(draw_text(798, y + 10, count, 10, TEXT))

    # Footer
    parts.append(
        draw_text(
            28, 555,
            "Source: GitHub public Events API | Asia/Kolkata",
            10, MUTED
        )
    )

    parts.append(
        draw_text(820, 555, "14-DAY REPORT", 10, GREEN)
    )

    parts.append("</svg>")

    with open(OUTPUT, "w", encoding="utf-8") as file:
        file.write("\n".join(parts))


def main():
    print("Fetching GitHub public activity...")

    events = fetch_events()

    print(f"Retrieved {len(events)} events")

    data = collect_activity(events)

    print(f"Push events: {data['push_events']}")
    print(f"Valid commits: {data['valid_commits']}")
    print(f"Active days: {data['active_days']}")

    generate_svg(data)

    print(f"Successfully generated {OUTPUT}")


if __name__ == "__main__":
    main()
