"""
Notification backends: Email (SMTP), Twilio SMS, and ntfy push notifications.
"""

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

import requests

logger = logging.getLogger(__name__)


class EmailNotifier:
    """Send notifications via SMTP email."""

    def __init__(self, config: dict[str, Any]):
        self.smtp_server = config["smtp_server"]
        self.smtp_port = config["smtp_port"]
        self.username = config["username"]
        self.password = config["password"]
        self.from_addr = config["from_addr"]
        self.to_addrs = config["to_addrs"]

    def send(self, subject: str, body_text: str, body_html: str | None = None, **kwargs):
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self.from_addr
        msg["To"] = ", ".join(self.to_addrs)

        msg.attach(MIMEText(body_text, "plain"))
        if body_html:
            msg.attach(MIMEText(body_html, "html"))

        try:
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.sendmail(self.from_addr, self.to_addrs, msg.as_string())
            logger.info("Email sent to %s", self.to_addrs)
        except Exception as e:
            logger.error("Failed to send email: %s", e)


class TwilioNotifier:
    """Send SMS notifications via Twilio."""

    TWILIO_API_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"

    def __init__(self, config: dict[str, Any]):
        self.account_sid = config["account_sid"]
        self.auth_token = config["auth_token"]
        self.from_number = config["from_number"]
        self.to_numbers = config["to_numbers"]

    def send(self, subject: str, body_text: str, **kwargs):
        # Extract just the summary portion for SMS (skip per-site details)
        sms_body = kwargs.get("sms_body", None)
        message = sms_body if sms_body else f"{subject}\n\n{body_text}"
        if len(message) > 1500:
            message = message[:1497] + "..."

        url = self.TWILIO_API_URL.format(sid=self.account_sid)

        for to_number in self.to_numbers:
            try:
                resp = requests.post(
                    url,
                    data={"From": self.from_number, "To": to_number, "Body": message},
                    auth=(self.account_sid, self.auth_token),
                    timeout=15,
                )
                if not resp.ok:
                    error_detail = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
                    logger.error("Twilio error for %s: %s", to_number, error_detail)
                    continue
                logger.info("SMS sent to %s", to_number)
            except Exception as e:
                logger.error("Failed to send SMS to %s: %s", to_number, e)


class NtfyNotifier:
    """Send push notifications via ntfy.sh (or self-hosted ntfy)."""

    def __init__(self, config: dict[str, Any]):
        self.server = config.get("server", "https://ntfy.sh").rstrip("/")
        self.topic = config["topic"]
        self.token = config.get("token")

    def send(self, subject: str, body_text: str, **kwargs):
        url = f"{self.server}/{self.topic}"
        headers = {
            "Title": subject,
            "Priority": "high",
            "Tags": "tent,camping",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        try:
            resp = requests.post(url, data=body_text, headers=headers, timeout=15)
            resp.raise_for_status()
            logger.info("ntfy notification sent to topic %s", self.topic)
        except Exception as e:
            logger.error("Failed to send ntfy notification: %s", e)


def build_notifiers(config: dict[str, Any]) -> list:
    """Build a list of active notifier instances from the config."""
    notifiers = []
    notif_config = config.get("notifications", {})

    email_cfg = notif_config.get("email", {})
    if email_cfg.get("enabled"):
        notifiers.append(EmailNotifier(email_cfg))
        logger.info("Email notifier enabled")

    twilio_cfg = notif_config.get("twilio", {})
    if twilio_cfg.get("enabled"):
        notifiers.append(TwilioNotifier(twilio_cfg))
        logger.info("Twilio SMS notifier enabled")

    ntfy_cfg = notif_config.get("ntfy", {})
    if ntfy_cfg.get("enabled"):
        notifiers.append(NtfyNotifier(ntfy_cfg))
        logger.info("ntfy notifier enabled")

    if not notifiers:
        logger.warning("No notifiers are enabled! Enable at least one in config.json.")

    return notifiers


def notify_all(notifiers: list, subject: str, body_text: str, body_html: str | None = None, sms_body: str | None = None):
    """Send a notification through all active notifiers."""
    for notifier in notifiers:
        try:
            notifier.send(subject, body_text, body_html=body_html, sms_body=sms_body)
        except Exception as e:
            logger.error("Notifier %s failed: %s", type(notifier).__name__, e)
