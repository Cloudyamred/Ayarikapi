import concurrent.futures
import json
import re
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SNAPSHOT = Path(__file__).resolve().parents[1] / "profile-snapshot.json"
TODAY = datetime.now(ZoneInfo("Asia/Jakarta")).date()
DISPLAY_COUNT = r"[1-9]\d{0,2}(?:\.\d)?[KMB]|[1-9]\d{0,2}"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Ayarikapi-Profile-Snapshot/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Response is too large")
    return raw.decode("utf-8")


def youtube():
    payload = json.loads(fetch(
        "https://api.socialcounts.org/youtube-live-subscriber-count/UC7kRdS0oTQ8OqYzm_rzEAxg"
    ))
    count = payload["counters"]["api"]["subscriberCount"]
    if type(count) is not int or count < 1:
        raise ValueError("Invalid public YouTube subscriber count")
    for divisor, suffix in ((1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K")):
        if count >= divisor:
            return f"{count / divisor:.1f}".removesuffix(".0") + suffix, TODAY
    return str(count), TODAY


def tiktok():
    page = fetch("https://www.tiktok.com/embed/@ayarikapi")
    label = re.search(
        rf'Profile-userInfo-TUXText">\s*({DISPLAY_COUNT})\s*</span></a>\s*'
        r'<span[^>]*>\s*<span[^>]*>\s*Followers\s*</span>',
        page, re.IGNORECASE,
    )
    if not label or '"uniqueId":"ayarikapi"' not in page:
        raise ValueError("TikTok embed did not contain the expected public follower label")
    return label[1].upper(), TODAY


def instagram():
    badge = fetch("https://socialapis.io/badge/instagram/ayarikapi.svg")
    match = re.search(
        rf'({DISPLAY_COUNT}) instagram followers, as of ([A-Za-z]{{3}} \d{{1,2}})\.',
        badge, re.IGNORECASE,
    )
    if not match:
        raise ValueError("Instagram badge did not contain a dated follower count")
    observed = datetime.strptime(f"{match[2]} {TODAY.year}", "%b %d %Y").date()
    if observed > TODAY:
        observed = observed.replace(year=TODAY.year - 1)
    if (TODAY - observed).days > 7:
        raise ValueError("Instagram badge data is stale")
    return match[1].upper(), observed


def main():
    previous = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    sources = {"youtube": youtube, "tiktok": tiktok, "instagram": instagram}
    snapshot = dict(previous)
    successes = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(sources)) as pool:
        jobs = {pool.submit(source): name for name, source in sources.items()}
        for job in concurrent.futures.as_completed(jobs):
            name = jobs[job]
            try:
                count, observed = job.result()
                if not re.fullmatch(DISPLAY_COUNT, count):
                    raise ValueError(f"Unexpected {name} count format")
                if observed.isoformat() < previous[name]["date"]:
                    raise ValueError(f"Older {name} result")
            except (OSError, ValueError, KeyError, TypeError) as error:
                print(f"::warning::{name}: {error}. Keeping the previous snapshot.")
                continue
            snapshot[name] = {"count": count, "date": observed.isoformat()}
            print(f"{name}: {count} ({observed})")
            successes += 1

    if not successes:
        raise SystemExit("No platform returned a usable count")
    if snapshot != previous:
        SNAPSHOT.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
