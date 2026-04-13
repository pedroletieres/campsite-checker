"""
Client for querying recreation.gov campsite availability.
Uses the undocumented but widely-known availability API endpoint.
"""

import logging
from datetime import datetime, timedelta
from typing import Any

import requests

logger = logging.getLogger(__name__)

BASE_URL = "https://www.recreation.gov"
AVAILABILITY_URL = BASE_URL + "/api/camps/availability/campground/{campground_id}/month"
CAMPGROUND_URL = BASE_URL + "/api/camps/campgrounds/{campground_id}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

INPUT_DATE_FMT = "%Y-%m-%d"
API_DATE_FMT = "%Y-%m-%dT00:00:00.000Z"
RESPONSE_DATE_FMT = "%Y-%m-%dT00:00:00Z"


def _first_of_month(dt: datetime) -> datetime:
    return dt.replace(day=1)


def _months_in_range(start: datetime, end: datetime) -> list[datetime]:
    """Return a list of first-of-month dates covering the range [start, end]."""
    months = []
    current = _first_of_month(start)
    while current <= end:
        months.append(current)
        # Advance to next month
        if current.month == 12:
            current = current.replace(year=current.year + 1, month=1)
        else:
            current = current.replace(month=current.month + 1)
    return months


def get_campground_name(campground_id: str) -> str:
    """Fetch the human-readable name of a campground."""
    url = CAMPGROUND_URL.format(campground_id=campground_id)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        return data.get("campground", {}).get("facility_name", f"Campground {campground_id}")
    except Exception as e:
        logger.warning("Could not fetch campground name for %s: %s", campground_id, e)
        return f"Campground {campground_id}"


def get_availability(campground_id: str, start_date: str, end_date: str) -> dict[str, Any]:
    """
    Fetch availability for a campground over a date range.

    Args:
        campground_id: The recreation.gov campground ID (from the URL).
        start_date: Start date as YYYY-MM-DD string.
        end_date: End date as YYYY-MM-DD string.

    Returns:
        Dict mapping campsite_id -> campsite info dict with keys:
          - site: site name/number
          - loop: loop name
          - campsite_type: e.g. "STANDARD NONELECTRIC"
          - type_of_use: e.g. "Overnight"
          - max_vehicle_length: int
          - min_num_people: int
          - max_num_people: int
          - available_dates: list of date strings (YYYY-MM-DD) that are available
          - campsite_reserve_type: e.g. "Site-Specific"
    """
    start_dt = datetime.strptime(start_date, INPUT_DATE_FMT)
    end_dt = datetime.strptime(end_date, INPUT_DATE_FMT)

    months = _months_in_range(start_dt, end_dt)
    all_campsites: dict[str, Any] = {}

    for month_dt in months:
        url = AVAILABILITY_URL.format(campground_id=campground_id)
        params = {"start_date": month_dt.strftime(API_DATE_FMT)}

        logger.debug("Fetching %s with params %s", url, params)

        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.error("Request failed for campground %s, month %s: %s",
                         campground_id, month_dt.strftime("%Y-%m"), e)
            continue

        data = resp.json()
        campsites = data.get("campsites", {})

        for site_id, site_data in campsites.items():
            availabilities = site_data.get("availabilities", {})

            # Find dates marked "Available" within our desired range
            available_dates = []
            for date_str, status in availabilities.items():
                try:
                    dt = datetime.strptime(date_str, RESPONSE_DATE_FMT)
                except ValueError:
                    continue
                if start_dt <= dt <= end_dt and status == "Available":
                    available_dates.append(dt.strftime(INPUT_DATE_FMT))

            if site_id not in all_campsites:
                all_campsites[site_id] = {
                    "site": site_data.get("site", ""),
                    "loop": site_data.get("loop", ""),
                    "campsite_type": site_data.get("campsite_type", ""),
                    "type_of_use": site_data.get("type_of_use", ""),
                    "max_vehicle_length": site_data.get("max_vehicle_length", 0),
                    "min_num_people": site_data.get("min_num_people", 0),
                    "max_num_people": site_data.get("max_num_people", 0),
                    "campsite_reserve_type": site_data.get("campsite_reserve_type", ""),
                    "campsite_id": site_id,
                    "available_dates": [],
                }

            all_campsites[site_id]["available_dates"].extend(available_dates)

    # Deduplicate and sort dates
    for site_id in all_campsites:
        all_campsites[site_id]["available_dates"] = sorted(
            set(all_campsites[site_id]["available_dates"])
        )

    return all_campsites
