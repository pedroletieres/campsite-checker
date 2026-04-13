#!/usr/bin/env python3
"""
Recreation.gov Campsite Availability Checker

Polls recreation.gov for campsite availability based on a JSON config,
applies filters (site type, vehicle length, etc.), and sends notifications
via Email, Twilio SMS, and/or ntfy when openings are found.

Usage:
    python campsite_checker.py --config config.json
    python campsite_checker.py --config config.json --once   # single check, no loop
"""

import argparse
import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from recreation_client import get_availability, get_campground_name
from filters import apply_filters
from notifiers import build_notifiers, notify_all
from formatter import format_results, format_sms, format_subject

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("campsite_checker")

# Track previously seen availability to avoid duplicate notifications.
# Key: (search_name, campsite_id, date_str) -> True
_notified_cache: set[tuple[str, str, str]] = set()


def load_config(path: str) -> dict[str, Any]:
    """Load and validate the JSON config file."""
    config_path = Path(path)
    if not config_path.exists():
        logger.error("Config file not found: %s", path)
        sys.exit(1)

    with open(config_path) as f:
        config = json.load(f)

    # Basic validation
    if "searches" not in config or not config["searches"]:
        logger.error("Config must contain at least one entry in 'searches'.")
        sys.exit(1)

    for i, search in enumerate(config["searches"]):
        for key in ("campground_id", "start_date", "end_date"):
            if key not in search:
                logger.error("Search #%d is missing required field '%s'.", i + 1, key)
                sys.exit(1)

    return config


def check_search(search: dict[str, Any], notifiers: list) -> int:
    """
    Run a single search: fetch availability, filter, and notify.

    Returns the number of new matching sites found.
    """
    search_name = search.get("name", f"Search {search['campground_id']}")
    campground_id = str(search["campground_id"])
    start_date = search["start_date"]
    end_date = search["end_date"]
    filters = search.get("filters", {})

    logger.info("Checking: %s (campground %s, %s to %s)",
                search_name, campground_id, start_date, end_date)

    # Fetch availability from recreation.gov
    try:
        campsites = get_availability(campground_id, start_date, end_date)
    except Exception as e:
        logger.error("Failed to fetch availability for %s: %s", search_name, e)
        return 0

    if not campsites:
        logger.info("  No campsite data returned for %s.", search_name)
        return 0

    # Apply user filters
    matching = apply_filters(campsites, filters)

    if not matching:
        logger.info("  No matching available sites for %s.", search_name)
        return 0

    # Check for new availability (not previously notified)
    new_matching: dict[str, Any] = {}
    for site_id, info in matching.items():
        new_dates = []
        for d in info["available_dates"]:
            cache_key = (search_name, site_id, d)
            if cache_key not in _notified_cache:
                new_dates.append(d)
                _notified_cache.add(cache_key)

        if new_dates:
            new_info = dict(info)
            new_info["available_dates"] = new_dates
            new_matching[site_id] = new_info

    if not new_matching:
        logger.info("  %d matching site(s) but already notified.", len(matching))
        return 0

    # Get campground name for the notification
    campground_name = get_campground_name(campground_id)

    # Format and send notification
    subject = format_subject(search_name, len(new_matching))
    body_text, body_html = format_results(
        search_name, campground_name, campground_id,
        start_date, end_date, new_matching,
    )

    logger.info("  FOUND %d new matching site(s)! Sending notifications...", len(new_matching))
    print(f"\n{'=' * 60}")
    print(body_text)
    print(f"{'=' * 60}\n")

    sms_body = format_sms(search_name, campground_id, start_date, end_date, len(new_matching))
    notify_all(notifiers, subject, body_text, body_html, sms_body=sms_body)

    return len(new_matching)


def run_once(config: dict[str, Any]) -> int:
    """Run all searches once. Returns total new matches found."""
    notifiers = build_notifiers(config)
    total = 0
    for search in config["searches"]:
        total += check_search(search, notifiers)
        time.sleep(1)  # Small delay between searches to be polite
    return total


def run_loop(config: dict[str, Any]):
    """Run all searches in a polling loop."""
    interval = config.get("poll_interval_minutes", 5)
    logger.info("Starting polling loop (every %d minutes). Press Ctrl+C to stop.", interval)

    notifiers = build_notifiers(config)

    while True:
        logger.info("--- Poll cycle at %s ---", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

        for search in config["searches"]:
            try:
                check_search(search, notifiers)
            except Exception as e:
                logger.error("Error checking search '%s': %s",
                             search.get("name", "unknown"), e)
            time.sleep(1)  # Small delay between searches

        logger.info("Next check in %d minutes.", interval)
        time.sleep(interval * 60)


def main():
    parser = argparse.ArgumentParser(
        description="Recreation.gov Campsite Availability Checker"
    )
    parser.add_argument(
        "--config", "-c",
        default="config.json",
        help="Path to the JSON configuration file (default: config.json)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single check and exit (no polling loop).",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug-level logging.",
    )
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    config = load_config(args.config)

    logger.info("Loaded %d search(es) from %s", len(config["searches"]), args.config)

    if args.once:
        total = run_once(config)
        logger.info("Single check complete. Found %d new matching site(s).", total)
    else:
        try:
            run_loop(config)
        except KeyboardInterrupt:
            logger.info("\nStopped by user. Goodbye!")
            sys.exit(0)


if __name__ == "__main__":
    main()
