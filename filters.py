"""
Filter campsite results based on user-defined criteria.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)


def apply_filters(
    campsites: dict[str, Any],
    filters: dict[str, Any],
) -> dict[str, Any]:
    """
    Filter campsites based on the given criteria.

    Args:
        campsites: Dict of campsite_id -> campsite info from recreation_client.
        filters: Dict of filter criteria from the config:
            - type_of_use: str or None (e.g. "Overnight", "Day")
            - campsite_type: str or None (e.g. "STANDARD NONELECTRIC")
            - min_vehicle_length: int or None (minimum vehicle length the site must support)
            - loop: str or None (specific loop name)
            - min_num_people: int or None
            - max_num_people: int or None
            - campsite_ids: list of str or None (specific site IDs to watch)

    Returns:
        Filtered dict of campsite_id -> campsite info (only sites with available_dates).
    """
    if not filters:
        # No filters: return only campsites that have available dates
        return {
            sid: info for sid, info in campsites.items()
            if info.get("available_dates")
        }

    filtered = {}

    for site_id, info in campsites.items():
        # Skip sites with no availability
        if not info.get("available_dates"):
            continue

        # Filter by specific campsite IDs
        campsite_ids = filters.get("campsite_ids")
        if campsite_ids and site_id not in campsite_ids:
            continue

        # Filter by type of use
        type_of_use = filters.get("type_of_use")
        if type_of_use and info.get("type_of_use", "").lower() != type_of_use.lower():
            continue

        # Filter by campsite type (substring match for flexibility)
        campsite_type = filters.get("campsite_type")
        if campsite_type:
            site_type = info.get("campsite_type", "").upper()
            if campsite_type.upper() not in site_type:
                continue

        # Filter by minimum vehicle length
        # Note: 0 means "not reported" by the API, so we include those sites
        min_vehicle_length = filters.get("min_vehicle_length")
        if min_vehicle_length is not None:
            site_max_length = info.get("max_vehicle_length", 0) or 0
            if site_max_length != 0 and site_max_length < min_vehicle_length:
                continue

        # Filter by loop
        loop = filters.get("loop")
        if loop and info.get("loop", "").lower() != loop.lower():
            continue

        # Filter by group size (min people)
        min_people = filters.get("min_num_people")
        if min_people is not None:
            site_max_people = info.get("max_num_people", 0) or 0
            if site_max_people < min_people:
                continue

        # Filter by group size (max people)
        max_people = filters.get("max_num_people")
        if max_people is not None:
            site_min_people = info.get("min_num_people", 0) or 0
            if site_min_people > max_people:
                continue

        filtered[site_id] = info

    return filtered
