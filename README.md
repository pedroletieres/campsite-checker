# campsite-checker

## SMS Opt-In Policy

Users opt in to SMS alerts by enabling notifications within the app after configuring a campsite search.

Messages are only sent based on user-defined criteria and are strictly transactional.

Users can disable alerts at any time to stop receiving messages.

# Recreation.gov Campsite Availability Checker

A Python app that monitors recreation.gov for campsite availability and sends notifications via Email, SMS (Twilio), and/or push notifications (ntfy) when openings match your criteria.

## Features

- Poll recreation.gov every N minutes for campsite availability
- Multiple search queries with independent filters
- Filter by: site type, vehicle length, loop, group size, specific site IDs
- Notifications via Email (SMTP), Twilio SMS, and ntfy push notifications
- Deduplication: only notifies once per new opening (won't spam you)
- HTML-formatted emails with a table of matching sites and booking links

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Create your config

```bash
cp config.example.json config.json
```

Edit `config.json` with your searches and notification settings.

### 3. Find your campground ID

Go to [recreation.gov](https://www.recreation.gov), search for a campground, and look at the URL:

```
https://www.recreation.gov/camping/campgrounds/232447
                                                 ^^^^^^
                                                 This is your campground ID
```

### 4. Run it

```bash
# Continuous polling (every 5 minutes by default)
python campsite_checker.py --config config.json

# Single check and exit
python campsite_checker.py --config config.json --once

# Verbose logging
python campsite_checker.py --config config.json --verbose
```

## Configuration

### Searches

Each search entry specifies a campground, date range, and optional filters:

```json
{
  "name": "My Trip Name",
  "campground_id": "232447",
  "start_date": "2026-07-01",
  "end_date": "2026-07-05",
  "filters": {
    "type_of_use": "Overnight",
    "campsite_type": "STANDARD NONELECTRIC",
    "min_vehicle_length": 25,
    "loop": "Loop A",
    "min_num_people": null,
    "max_num_people": null,
    "campsite_ids": null
  }
}
```

#### Filter reference

| Filter | Type | Description |
|---|---|---|
| `type_of_use` | string | "Overnight" or "Day" |
| `campsite_type` | string | Substring match, e.g. "STANDARD NONELECTRIC", "GROUP", "RV" |
| `min_vehicle_length` | int | Only show sites that support at least this vehicle length (feet) |
| `loop` | string | Exact loop name |
| `min_num_people` | int | Site must accommodate at least this many people |
| `max_num_people` | int | Site minimum must not exceed this number |
| `campsite_ids` | list | Specific campsite IDs to monitor |

Set any filter to `null` to skip it.

### Notifications

#### Email (SMTP)

Works with Gmail (use an App Password), Outlook, or any SMTP server.

```json
"email": {
  "enabled": true,
  "smtp_server": "smtp.gmail.com",
  "smtp_port": 587,
  "username": "you@gmail.com",
  "password": "your-app-password",
  "from_addr": "you@gmail.com",
  "to_addrs": ["you@gmail.com", "friend@example.com"]
}
```

#### Twilio SMS

Requires a Twilio account. Get credentials from [twilio.com/console](https://www.twilio.com/console).

```json
"twilio": {
  "enabled": true,
  "account_sid": "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "auth_token": "your-auth-token",
  "from_number": "+15551234567",
  "to_numbers": ["+15559876543"]
}
```

#### ntfy (free push notifications)

Uses [ntfy.sh](https://ntfy.sh) for free push notifications to your phone. Install the ntfy app, subscribe to your topic, and you're set.

```json
"ntfy": {
  "enabled": true,
  "topic": "my-campsite-alerts",
  "server": "https://ntfy.sh",
  "token": null
}
```

## Running as a background service

### Using `nohup`

```bash
nohup python campsite_checker.py --config config.json > campsite.log 2>&1 &
```

### Using `systemd` (Linux)

Create `/etc/systemd/system/campsite-checker.service`:

```ini
[Unit]
Description=Recreation.gov Campsite Checker
After=network.target

[Service]
Type=simple
User=youruser
WorkingDirectory=/path/to/campsite-checker
ExecStart=/usr/bin/python3 campsite_checker.py --config config.json
Restart=on-failure
RestartSec=60

[Install]
WantedBy=multi-user.target
```

Then:

```bash
sudo systemctl enable campsite-checker
sudo systemctl start campsite-checker
```

## Notes

- The app uses recreation.gov's public availability API (no API key needed)
- Be respectful with polling intervals; 5 minutes is a good default
- The deduplication cache resets when you restart the app
- Dates in the config use `YYYY-MM-DD` format

