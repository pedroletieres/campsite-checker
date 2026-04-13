"""
Format availability results into human-readable text and HTML for notifications.
"""

from typing import Any


def format_results(
    search_name: str,
    campground_name: str,
    campground_id: str,
    start_date: str,
    end_date: str,
    matching_sites: dict[str, Any],
) -> tuple[str, str]:
    """
    Format matching campsites into plain-text and HTML notification bodies.

    Returns:
        Tuple of (plain_text, html_body)
    """
    count = len(matching_sites)
    campground_url = f"https://www.recreation.gov/camping/campgrounds/{campground_id}"

    # Plain text
    lines = [
        f"Campsite Alert: {search_name}",
        f"{'=' * 50}",
        f"Campground: {campground_name}",
        f"Dates: {start_date} to {end_date}",
        f"Matching available sites: {count}",
        f"Book now: {campground_url}",
        "",
    ]

    for site_id, info in matching_sites.items():
        dates_str = ", ".join(info["available_dates"][:10])
        if len(info["available_dates"]) > 10:
            dates_str += f" (+{len(info['available_dates']) - 10} more)"
        lines.append(f"  Site {info['site']}")
        lines.append(f"    Type: {info['campsite_type']} | Use: {info['type_of_use']}")
        if info.get("max_vehicle_length"):
            lines.append(f"    Max vehicle length: {info['max_vehicle_length']} ft")
        if info.get("loop"):
            lines.append(f"    Loop: {info['loop']}")
        lines.append(f"    Available: {dates_str}")
        lines.append("")

    plain_text = "\n".join(lines)

    # HTML
    html_parts = [
        f"<h2>Campsite Alert: {search_name}</h2>",
        f"<p><strong>Campground:</strong> {campground_name}<br>",
        f"<strong>Dates:</strong> {start_date} to {end_date}<br>",
        f"<strong>Matching sites:</strong> {count}<br>",
        f'<a href="{campground_url}">Book on Recreation.gov</a></p>',
        "<table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse;'>",
        "<tr><th>Site</th><th>Type</th><th>Use</th><th>Max Vehicle</th><th>Loop</th><th>Available Dates</th></tr>",
    ]

    for site_id, info in matching_sites.items():
        dates_str = ", ".join(info["available_dates"][:10])
        if len(info["available_dates"]) > 10:
            dates_str += f" (+{len(info['available_dates']) - 10} more)"
        veh = f"{info['max_vehicle_length']} ft" if info.get("max_vehicle_length") else "-"
        html_parts.append(
            f"<tr>"
            f"<td>{info['site']}</td>"
            f"<td>{info['campsite_type']}</td>"
            f"<td>{info['type_of_use']}</td>"
            f"<td>{veh}</td>"
            f"<td>{info.get('loop', '-')}</td>"
            f"<td>{dates_str}</td>"
            f"</tr>"
        )

    html_parts.append("</table>")
    html_body = "\n".join(html_parts)

    return plain_text, html_body


def format_sms(
    search_name: str,
    campground_id: str,
    start_date: str,
    end_date: str,
    count: int,
) -> str:
    """Format a short SMS-friendly message (summary only, no per-site details)."""
    campground_url = f"https://www.recreation.gov/camping/campgrounds/{campground_id}"
    return (
        f"Campsite Alert: {search_name}\n"
        f"Dates: {start_date} to {end_date}\n"
        f"Matching available sites: {count}\n"
        f"Book now: {campground_url}"
    )


def format_subject(search_name: str, count: int) -> str:
    """Create a notification subject line."""
    return f"[Campsite Alert] {count} site(s) available - {search_name}"
