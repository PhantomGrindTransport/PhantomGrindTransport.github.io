"""
Fetches your VTC's statistics from TrucksBook and saves them to stats.json.
GitHub runs this automatically (see .github/workflows/update-stats.yml).

The only thing you need to change is COMPANY_ID below.
"""

import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from html import unescape

# ------------------------------------------------------------------
# CHANGE THIS: the number at the end of your TrucksBook company page,
# e.g. https://trucksbook.eu/company/187339  ->  "187339"
COMPANY_ID = "232708"
# ------------------------------------------------------------------

BASE = "https://trucksbook.eu"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (VTC website stats updater)",
    "Accept": "text/html,application/json",
    "X-Requested-With": "XMLHttpRequest",
}
MI_TO_KM = 1.609344


def get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


def parse_overview(html):
    """Pulls 'Distance' and 'Delivery count' out of the stats box."""
    text = unescape(re.sub(r"<[^>]+>", " ", html))
    text = re.sub(r"[   ]", " ", text)  # odd space characters
    text = re.sub(r"\s+", " ", text)

    dist = re.search(r"Distance\s+([\d ]+?)\s*(km|mi)\b", text)
    count = re.search(r"Delivery count\s+([\d ]+)", text)
    if not dist:
        raise ValueError("Could not find 'Distance' on the TrucksBook page")

    return {
        "distance": int(dist.group(1).replace(" ", "")),
        "unit": dist.group(2),
        "deliveries": int(count.group(1).replace(" ", "")) if count else 0,
    }


def game_stats(game):
    # game=1 is ETS2 (km), game=2 is ATS (mi); period=all means all-time
    url = f"{BASE}/company-game-overview/{COMPANY_ID}?game={game}&period=all&gameMode=truck"
    return parse_overview(get(url))


def employees():
    """The employee list comes in pages; keep reading until a page is empty."""
    everyone = []
    for page in range(1, 51):
        raw = get(f"{BASE}/company-employees/{COMPANY_ID}?page={page}").strip()
        batch = json.loads(raw) if raw else []
        if not batch:
            break
        everyone.extend(batch)
        time.sleep(1)  # be polite to TrucksBook
    return everyone


def main():
    if not COMPANY_ID.isdigit():
        sys.exit("Set COMPANY_ID at the top of update_stats.py first.")

    ets2 = game_stats(1)
    ats = game_stats(2)
    staff = employees()

    ets2_km = ets2["distance"] if ets2["unit"] == "km" else round(ets2["distance"] * MI_TO_KM)
    ats_km = ats["distance"] if ats["unit"] == "km" else round(ats["distance"] * MI_TO_KM)

    stats = {
        "total_km": ets2_km + ats_km,
        "ets2_km": ets2_km,
        "ats_mi": ats["distance"] if ats["unit"] == "mi" else round(ats["distance"] / MI_TO_KM),
        "deliveries": ets2["deliveries"] + ats["deliveries"],
        "employees": len(staff),
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }

    with open("stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
