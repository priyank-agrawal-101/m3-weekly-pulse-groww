"""Normalize fields without semantic, language or minimum-length exclusions."""

import hashlib
import hmac
import json
import re
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from groww_pulse.ingestion.privacy import sanitize
from groww_pulse.models import Review

QUALITY_VERSION = "eligibility-1.1"
_GENERIC = {
    "best",
    "good",
    "nice",
    "excellent",
    "worst",
    "bad",
    "good app",
    "best app",
    "nice app",
    "very good",
    "awesome",
    "great",
    "super",
    "ok",
    "okay",
}
APP_IDS = {"google_play": "com.nextbillion.groww", "app_store": "1404871703"}


class RecordIssue(ValueError):
    def __init__(self, category: str, reason: str):
        super().__init__(reason)
        self.category = category
        self.reason = reason


def generic_feedback(text: str) -> bool:
    return text.casefold().strip(" .!\n") in _GENERIC or not any(
        character.isalnum() for character in text
    )


def parse_date(value: Any, timezone: str) -> tuple[datetime, bool]:
    if not isinstance(value, (str, date)):
        raise RecordIssue("invalid", "invalid_date")
    text = str(value)
    try:
        timestamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise RecordIssue("invalid", "invalid_date") from exc
    assumed = timestamp.tzinfo is None
    if assumed:
        timestamp = timestamp.replace(tzinfo=ZoneInfo(timezone))
        # Refuse ambiguous/nonexistent DST times instead of silently picking an offset.
        alternate = timestamp.replace(fold=1)
        if (
            alternate.utcoffset() != timestamp.utcoffset()
            or timestamp.astimezone(UTC).astimezone(ZoneInfo(timezone)) != timestamp
        ):
            raise RecordIssue("invalid", "ambiguous_local_date")
    return timestamp.astimezone(UTC), assumed


def reporting_window(
    week: date, timezone: str, history_weeks: int
) -> tuple[datetime, datetime, datetime]:
    zone = ZoneInfo(timezone)
    start = datetime.combine(week, time.min, zone)
    end = datetime.combine(week + timedelta(days=7), time.min, zone)
    history = datetime.combine(
        week - timedelta(weeks=history_weeks - 1), time.min, zone
    )
    return history.astimezone(UTC), start.astimezone(UTC), end.astimezone(UTC)


def normalize(
    raw: Any,
    mapping: dict[str, str],
    timezone: str,
    key: bytes | None,
    csv_input: bool = False,
) -> tuple[Review, dict[str, bool]]:
    if not isinstance(raw, dict):
        raise RecordIssue("invalid", "not_an_object")
    values = {field: raw[column] for field, column in mapping.items() if column in raw}
    store = values.get("store")
    if store not in APP_IDS:
        raise RecordIssue("invalid", "invalid_store")
    app_id = values.get("app_id") or APP_IDS[store]
    if app_id != APP_IDS[store]:
        raise RecordIssue("excluded", "different_product")
    text = values.get("text")
    title = values.get("title") or ""
    if not isinstance(text, str) or not isinstance(title, str):
        raise RecordIssue("invalid", "invalid_text")
    if not text.strip():
        raise RecordIssue("excluded", "empty_text")
    # Undo only the documented spreadsheet-safe prefix in Phase 0 CSV views.
    if csv_input:
        text = re.sub(r"^'(?=[=+@-])", "", text)
        title = re.sub(r"^'(?=[=+@-])", "", title)
    author = values.get("author", "")
    if not isinstance(author, str):
        raise RecordIssue("invalid", "invalid_author")
    safe_text, safe_title = sanitize(text, author), sanitize(title, author)
    if safe_text.uncertain or safe_title.uncertain:
        raise RecordIssue("uncertain", "privacy_uncertain")
    if "[redacted]" in safe_text.text and not re.sub(
        r"\[redacted\]|[\W_]", "", safe_text.text, flags=re.I
    ):
        raise RecordIssue("excluded", "no_usable_text")
    timestamp, assumed = parse_date(values.get("date"), timezone)
    rating = values.get("rating")
    if rating in (None, ""):
        rating = None
    elif isinstance(rating, bool) or not re.fullmatch(r"[1-5]", str(rating)):
        raise RecordIssue("invalid", "invalid_rating")
    else:
        rating = int(rating)
    version = values.get("app_version")
    if version in (None, ""):
        version = None
    elif not isinstance(version, str) or not re.fullmatch(r"[\w.+()-]{1,80}", version):
        raise RecordIssue("uncertain", "unsafe_version")
    reference = values.get("review_ref")
    fallback = False
    if reference in (None, ""):
        if key is None:
            raise RecordIssue("invalid", "missing_reference_key")
        source_id = values.get("source_id")
        if source_id is not None and not isinstance(source_id, (str, int)):
            raise RecordIssue("invalid", "invalid_source_id")
        fallback = source_id in (None, "")
        identity = (
            str(source_id)
            if not fallback
            else json.dumps(
                [timestamp.isoformat(), rating, safe_text.text, safe_title.text],
                ensure_ascii=False,
            )
        )
        reference = hmac.new(
            key, f"{store}|{identity}".encode(), hashlib.sha256
        ).hexdigest()[:32]
    if not isinstance(reference, str) or not re.fullmatch(r"[0-9a-f]{32}", reference):
        raise RecordIssue("invalid", "invalid_reference")
    redacted = values.get("redacted", False)
    if csv_input and isinstance(redacted, str):
        if redacted.lower() not in {"true", "false", ""}:
            raise RecordIssue("invalid", "invalid_redacted_flag")
        redacted = redacted.lower() == "true"
    if not isinstance(redacted, bool):
        raise RecordIssue("invalid", "invalid_redacted_flag")
    storefront = values.get("storefront") or "in"
    if not isinstance(storefront, str) or not re.fullmatch(r"[a-z]{2}", storefront):
        raise RecordIssue("invalid", "invalid_storefront")
    review = Review(
        review_ref=reference,
        store=store,
        app_id=app_id,
        storefront=storefront,
        date=timestamp,
        rating=rating,
        text=safe_text.text,
        title=safe_title.text,
        app_version=version,
        redacted=redacted or safe_text.changed or safe_title.changed,
    )
    generic = generic_feedback(safe_text.text)
    return review, {
        "assumed_timezone": assumed,
        "fallback_reference": fallback,
        "generic_feedback": generic,
    }
