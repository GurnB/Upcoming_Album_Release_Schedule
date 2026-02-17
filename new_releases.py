"""
new_releases.py
============================
Scrapes the upcoming album release calendar from:
  https://www.metacritic.com/browse/albums/release-date/coming-soon/date

Outputs a CSV with columns: release_date, artist, title, notes
Sorted by: date ascending → artist A-Z, with TBA releases appended at the end.

Requirements:
    pip install requests beautifulsoup4 lxml

Usage:
    python new_releases.py
    python new_releases.py --output my_albums.csv
"""

import csv
import re
import sys
import argparse
from datetime import datetime

import requests
from bs4 import BeautifulSoup

# Get the current date and time
current_datetime = datetime.now()

# Format the date to YYYY-MM-DD
# The strftime() method is used to format datetime objects into strings
date_suffix = current_datetime.strftime("%Y-%m-%d")

# Define the original filename components
folder = "C:\\folder\\"    # Folder Location of extract report
original_name = "New_Release_Schedule"  # name of the extract report
extension = ".csv"  # file extension of the extract report



# ── Config 
URL = "https://www.metacritic.com/browse/albums/release-date/coming-soon/date"
DEFAULT_OUTPUT = f"{folder}{original_name}_{date_suffix}{extension}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.google.com/",
}

CSV_FIELDS = ["release_date", "artist", "title", "notes"]

# Matches dates like "13 February 2026" or "1 May 2026"
DATE_RE = re.compile(
    r"^\d{1,2}\s+"
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{4}$",
    re.IGNORECASE,
)

MONTHS = {
    "january":1,"february":2,"march":3,"april":4,"may":5,"june":6,
    "july":7,"august":8,"september":9,"october":10,"november":11,"december":12
}


# ── Helpers 
def clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def parse_date(raw: str) -> datetime | None:
    raw = clean(raw)
    for fmt in ("%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


# ── Fetch 
def fetch(url: str) -> BeautifulSoup:
    try:
        r = requests.get(url, headers=HEADERS, timeout=20)
        r.raise_for_status()
    except requests.RequestException as e:
        sys.exit(f"[ERROR] Could not fetch page: {e}")
    return BeautifulSoup(r.text, "lxml")


# ── Parse 
def parse(soup: BeautifulSoup) -> tuple[list[dict], list[dict]]:
    """
    Returns (confirmed, anticipated) lists.

    Metacritic's layout uses a <table> with:
      - Date header rows: single <td> spanning all columns, text = "DD Month YYYY"
      - Release rows:     3 <td>s → artist, title, notes
      - Then a second table for "Anticipated Future Releases" (no firm dates)
    """
    confirmed   = []
    anticipated = []

    tables = soup.find_all("table")
    if not tables:
        print("[WARN] No tables found — page structure may have changed.")
        return confirmed, anticipated

    # ── Main dated releases table
    main_table = tables[0]
    current_date_raw = ""
    current_date_dt  = None

    for row in main_table.find_all("tr"):
        cells = row.find_all(["td", "th"])
        if not cells:
            continue

        first_text = clean(cells[0].get_text())

        # Date header: single spanning cell matching date pattern
        if len(cells) == 1 or cells[0].get("colspan"):
            if DATE_RE.match(first_text):
                current_date_raw = first_text
                current_date_dt  = parse_date(first_text)
                continue

        # Release row: expect at least 2 cells (artist, title)
        if len(cells) < 2 or not current_date_raw:
            continue

        artist = clean(cells[0].get_text())
        title  = clean(cells[1].get_text())
        notes  = clean(cells[2].get_text()).lstrip("[").rstrip("]") if len(cells) > 2 else ""

        if not artist or not title:
            continue

        confirmed.append({
            "release_date": current_date_raw,
            "artist":       artist,
            "title":        title,
            "notes":        notes,
            "_dt":          current_date_dt,
        })

    # ── Anticipated releases table (2nd table on page) 
    if len(tables) > 1:
        ant_table = tables[1]
        for row in ant_table.find_all("tr"):
            cells = row.find_all(["td", "th"])
            if len(cells) < 2:
                continue

            artist = clean(cells[0].get_text())
            title  = clean(cells[1].get_text())
            notes  = clean(cells[2].get_text()).lstrip("[").rstrip("]") if len(cells) > 2 else ""

            if not artist or not title:
                continue
            # Skip empty/nav rows
            if len(artist) > 100:
                continue

            anticipated.append({
                "release_date": "TBA",
                "artist":       artist,
                "title":        title,
                "notes":        notes,
                "_dt":          None,
            })

    return confirmed, anticipated


# ── Sort & write 
def write_csv(confirmed: list[dict], anticipated: list[dict], path: str) -> None:
    confirmed.sort(key=lambda r: (r["_dt"] or datetime.max, r["artist"].lower()))
    anticipated.sort(key=lambda r: r["artist"].lower())

    all_records = confirmed + anticipated

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(all_records)

    print(f"[OK] {len(all_records)} releases written to '{path}'")
    print(f"     {len(confirmed)} with confirmed dates | {len(anticipated)} anticipated (TBA)")


# ── Main 
def main():
    parser = argparse.ArgumentParser(description="Scrape Metacritic upcoming album releases.")
    parser.add_argument("--output", "-o", default=DEFAULT_OUTPUT, help="Output CSV filename")
    parser.add_argument("--url", default=URL, help="Override target URL")
    args = parser.parse_args()

    print(f"[INFO] Fetching {args.url} …")
    soup = fetch(args.url)

    print("[INFO] Parsing …")
    confirmed, anticipated = parse(soup)

    if not confirmed and not anticipated:
        print("[WARN] No records found. Page structure may have changed.")
        sys.exit(1)

    write_csv(confirmed, anticipated, args.output)


if __name__ == "__main__":
    main()
