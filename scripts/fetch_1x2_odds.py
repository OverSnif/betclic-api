#!/usr/bin/env python3
"""
Fetch 1X2 (match result) odds for today's football matches on Betclic
and export them to CSV and JSON.

Usage:
    python scripts/fetch_1x2_odds.py
    python scripts/fetch_1x2_odds.py --sport football --date 2026-08-30
    python scripts/fetch_1x2_odds.py --output out/odds --sleep 0.5
"""

import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from betclic_api import BetclicClient
from betclic_api.client import MARKET_CODES
from betclic_api.models import Match, Market


def _match_date(match: Match) -> str | None:
    return match.date[:10] if match.date else None


def fetch_matches_for_date(client: BetclicClient, sport: str, target_date: str) -> list[Match]:
    """Fetch every match for `sport`, paginating until exhausted, filtered to `target_date`."""
    matches: list[Match] = []
    offset = 0
    while True:
        result = client.get_matches(sport, offset=offset)
        page = result["matches"]
        if not page:
            break
        matches.extend(page)
        offset += len(page)
        if offset >= result["total"]:
            break
    return [m for m in matches if _match_date(m) == target_date]


def fetch_1x2_market(client: BetclicClient, match_id: int) -> tuple[Match, Market | None]:
    """Fetch the "result" (1X2) market bundle for a single match."""
    detail = client.get_match(match_id, MARKET_CODES["result"])
    market = next((m for m in detail.markets if m.selections), None)
    return detail, market


def build_row(match: Match, market: Market | None) -> dict:
    row = {
        "match_id": match.id,
        "match_name": match.name,
        "competition": match.competition,
        "date": match.date,
        "is_live": match.is_live,
        "market_name": market.name if market else None,
        "market_suspended": market.suspended if market else None,
    }
    labels = ["1", "X", "2"]
    if market:
        for i, sel in enumerate(market.selections):
            label = labels[i] if i < len(labels) else f"sel_{i + 1}"
            row[f"{label}_name"] = sel.name
            row[f"{label}_odds"] = sel.odds
    return row


def write_json(rows: list[dict], path: Path) -> None:
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csv(rows: list[dict], path: Path) -> None:
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sport", default="football", help="Sport key (default: football)")
    parser.add_argument("--date", default=None, help="Target date YYYY-MM-DD (default: today, UTC)")
    parser.add_argument("--output", default="odds_1x2", help="Output file prefix, no extension (default: odds_1x2)")
    parser.add_argument("--sleep", type=float, default=0.3, help="Delay in seconds between per-match requests (default: 0.3)")
    args = parser.parse_args()

    target_date = args.date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    client = BetclicClient()

    print(f"Fetching {args.sport} matches for {target_date}...")
    todays_matches = fetch_matches_for_date(client, args.sport, target_date)
    print(f"Found {len(todays_matches)} match(es).")

    rows = []
    for i, match in enumerate(todays_matches, 1):
        label = match.name or f"#{match.id}"
        print(f"[{i}/{len(todays_matches)}] {label} ...", end=" ", flush=True)
        try:
            detail, market = fetch_1x2_market(client, match.id)
        except Exception as exc:
            print(f"error: {exc}")
            continue
        if market is None:
            print("no 1X2 market found")
            continue
        rows.append(build_row(detail, market))
        print(f"ok ({len(market.selections)} selections)")
        time.sleep(args.sleep)

    if not rows:
        print("No odds collected, nothing written.")
        return

    json_path = Path(f"{args.output}.json")
    csv_path = Path(f"{args.output}.csv")
    write_json(rows, json_path)
    write_csv(rows, csv_path)
    print(f"\nWrote {len(rows)} rows to {json_path} and {csv_path}")


if __name__ == "__main__":
    main()
