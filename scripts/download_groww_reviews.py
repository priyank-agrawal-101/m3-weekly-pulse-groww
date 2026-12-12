"""Bounded public Groww review download with anonymous, sanitized artifacts.

Google's public review RPC is parsed using google-play-scraper 1.2.7. Its
network defaults are replaced: verified TLS, timeout/size limits, no retries,
explicit errors, raw UTC timestamps, and bounded pagination. No store login.
Apple uses the public India review feed. These are observed samples, not
guarantees of store-wide completeness. Usage authorization is a separate concern.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import hmac
import importlib
import json
import os
import re
import secrets
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

PRODUCT = "Groww"
GOOGLE_APP_ID = "com.nextbillion.groww"
APPLE_APP_ID = "1404871703"
TIMEOUT = 20
MAX_BYTES = 4 * 1024 * 1024
UTC = dt.timezone.utc
IST = ZoneInfo("Asia/Kolkata")
FIELDS = ["review_ref", "store", "app_id", "storefront", "date", "rating", "title", "text", "app_version", "redacted"]


def request_bytes(url: str, data: bytes | None = None, headers: dict | None = None) -> bytes:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"play.google.com", "itunes.apple.com"}:
        raise ValueError("unexpected_source_host")
    request = urllib.request.Request(
        url, data=data, headers={"User-Agent": "Mozilla/5.0", **(headers or {})}
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT, context=ssl.create_default_context()) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("response_size_limit")
    return body


def sanitize(text: str, author: str = "") -> tuple[str, bool]:
    original = text
    # Remove reviewer display name if echoed inside the review itself.
    if len(author.strip()) >= 3:
        text = re.sub(r"(?<!\w)" + re.escape(author.strip()) + r"(?!\w)", "[redacted]", text, flags=re.I)
    patterns = [
        r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
        r"https?://[^\s<>]+",
        r"(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)",
        r"\b[A-Z]{5}\d{4}[A-Z]\b",
        r"\b[\w.-]+@(?:ok\w+|ybl|ibl|axl|paytm|upi|apl)\b",
        r"(?i)\b(?:account|customer|client|device|order|ticket)\s*(?:number|no\.?|id)\s*[:#=-]?\s*[A-Za-z0-9_-]{5,}\b",
    ]
    for pattern in patterns:
        text = re.sub(pattern, "[redacted]", text)
    text = re.sub(
        r"\b(?:My name is|I am|I'm|This is)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\b",
        "[redacted]", text,
    )
    return text.strip(), text != original


def record(store: str, source_id: str, date: dt.datetime, rating: int, title: str,
           text: str, version: str | None, author: str, key: bytes) -> dict[str, Any] | None:
    text, text_redacted = sanitize(text, author)
    title, title_redacted = sanitize(title, author)
    if not text or not 1 <= rating <= 5:
        return None
    fallback = f"{date.isoformat()}|{rating}|{text}"
    ref = hmac.new(key, f"{store}|{source_id or fallback}".encode(), hashlib.sha256).hexdigest()[:32]
    return {
        "review_ref": ref, "store": store,
        "app_id": GOOGLE_APP_ID if store == "google_play" else APPLE_APP_ID,
        "storefront": "in", "date": date.astimezone(UTC).isoformat(),
        "rating": rating, "title": title, "text": text,
        "app_version": version, "redacted": text_redacted or title_redacted,
    }


def google_reviews(args: argparse.Namespace, key: bytes, since: dt.datetime) -> tuple[list[dict], dict]:
    if args.client_dir:
        sys.path.insert(0, str(args.client_dir))
    # Restore TLS verification after importing the client's unsafe global default.
    verified_default = ssl._create_default_https_context
    try:
        module = importlib.import_module("google_play_scraper.features.reviews")
        elements = importlib.import_module("google_play_scraper.constants.element")
        scraper = importlib.import_module("google_play_scraper")
    finally:
        ssl._create_default_https_context = verified_default
    calls = 0

    def post_once(url: str, data: bytes | str, headers: dict) -> str:
        nonlocal calls
        if calls >= args.google_pages:
            raise ValueError("google_request_limit")
        calls += 1
        body = data.encode() if isinstance(data, str) else data
        return request_bytes(url, body, headers).decode("utf-8")

    module.post = post_once
    url = module.Formats.Reviews.build(lang="en", country="in")
    results: dict[str, dict] = {}
    token: Any = None
    stop = "request_limit"
    errors: list[dict] = []
    observed_dates: list[dt.datetime] = []
    raw_count = 0
    started = time.monotonic()
    for page in range(1, args.google_pages + 1):
        if time.monotonic() - started > args.max_seconds:
            stop = "duration_limit"
            break
        try:
            raw, next_token = module._fetch_review_items(
                url, GOOGLE_APP_ID, scraper.Sort.NEWEST.value, args.google_batch,
                None, None, token,
            )
            if not raw:
                stop = "empty_page"
                break
            page_dates = []
            for item in raw:
                raw_count += 1
                try:
                    # The source stores epoch seconds. Avoid the client's naive local datetime.
                    date = dt.datetime.fromtimestamp(item[5][0], UTC)
                    page_dates.append(date)
                    observed_dates.append(date)
                    if date < since:
                        continue
                    values = {name: spec.extract_content(item) for name, spec in elements.ElementSpecs.Review.items()}
                    row = record("google_play", values.get("reviewId", ""), date,
                                 int(values.get("score", 0)), "", values.get("content", ""),
                                 values.get("appVersion") or values.get("reviewCreatedVersion"),
                                 values.get("userName", ""), key)
                    if row:
                        results[row["review_ref"]] = row
                except (ValueError, TypeError, IndexError, KeyError):
                    errors.append({"category": "invalid_review_record", "page": page})
            print(json.dumps({"store": "google_play", "page": page, "downloaded_unique": len(results),
                              "earliest_observed": min(page_dates).isoformat() if page_dates else None}), flush=True)
            if page_dates and min(page_dates) < since:
                stop = "historical_boundary_reached"
                break
            if not next_token or isinstance(next_token, list):
                stop = "no_continuation"
                break
            if next_token == token:
                stop = "repeated_continuation"
                break
            token = next_token
            time.sleep(0.35)
        except Exception as error:
            errors.append({"page": page, "error_type": type(error).__name__,
                           "http_status": getattr(error, "code", None)})
            stop = "source_error"
            break
    return list(results.values()), {
        "source": "public_google_play_review_rpc", "requested_locale": "en_IN",
        "source_url": "https://play.google.com/store/apps/details?id=com.nextbillion.groww&hl=en_IN",
        "requests": calls, "records_observed": raw_count, "stop_reason": stop,
        "earliest_observed": min(observed_dates).isoformat() if observed_dates else None,
        "latest_observed": max(observed_dates).isoformat() if observed_dates else None,
        "errors": errors, "store_wide_completeness": "not_guaranteed",
        "client": "google-play-scraper==1.2.7 with verified-TLS/no-retry/bounded transport overrides",
    }


def apple_reviews(args: argparse.Namespace, key: bytes, since: dt.datetime) -> tuple[list[dict], dict]:
    results: dict[str, dict] = {}
    errors: list[dict] = []
    observed: list[dt.datetime] = []
    pages = []
    stop = "feed_page_limit"
    for page in range(1, 11):
        url = f"https://itunes.apple.com/in/rss/customerreviews/page={page}/id={APPLE_APP_ID}/sortby=mostrecent/json"
        try:
            feed = json.loads(request_bytes(url)).get("feed", {})
            entries = feed.get("entry", [])
            if isinstance(entries, dict):
                entries = [entries]
            reviews = [entry for entry in entries if "im:rating" in entry]
            if not reviews:
                stop = "empty_page"
                break
            dates = []
            for entry in reviews:
                try:
                    date = dt.datetime.fromisoformat(entry["updated"]["label"])
                    observed.append(date)
                    dates.append(date)
                    if date < since:
                        continue
                    row = record("app_store", entry.get("id", {}).get("label", ""), date,
                                 int(entry["im:rating"]["label"]), entry.get("title", {}).get("label", ""),
                                 entry.get("content", {}).get("label", ""), entry.get("im:version", {}).get("label"),
                                 entry.get("author", {}).get("name", {}).get("label", ""), key)
                    if row:
                        results[row["review_ref"]] = row
                except (ValueError, TypeError, KeyError):
                    errors.append({"page": page, "category": "invalid_review_record"})
            pages.append(page)
            print(json.dumps({"store": "app_store", "page": page, "downloaded_unique": len(results)}), flush=True)
            if dates and min(dates).astimezone(UTC) < since:
                stop = "historical_boundary_reached"
                break
            time.sleep(0.35)
        except Exception as error:
            errors.append({"page": page, "error_type": type(error).__name__, "http_status": getattr(error, "code", None)})
            stop = "source_error"
            break
    return list(results.values()), {
        "source": "public_apple_customer_review_feed", "storefront": "in",
        "source_url": "https://apps.apple.com/in/app/groww-stocks-mutual-fund-ipo/id1404871703",
        "pages_fetched": pages, "stop_reason": stop,
        "earliest_observed": min(observed).astimezone(UTC).isoformat() if observed else None,
        "latest_observed": max(observed).astimezone(UTC).isoformat() if observed else None,
        "errors": errors, "store_wide_completeness": "not_guaranteed_feed_limited",
        "date_semantics": "Apple entry updated timestamp, not a proven original creation date",
    }


def write_data(path: Path, rows: list[dict]) -> None:
    rows.sort(key=lambda row: row["date"], reverse=True)
    with path.with_suffix(".jsonl").open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    csv_dir = path.parent / "csv"
    csv_dir.mkdir(exist_ok=True)
    with (csv_dir / f"{path.name}.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            exported = dict(row)
            # Neutralize spreadsheet formula execution in the CSV view.
            for field in ("title", "text", "app_version"):
                value = exported.get(field)
                if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                    exported[field] = "'" + value
            writer.writerow(exported)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Data root for snapshots and private state")
    parser.add_argument("--output-dir", type=Path, help="Optional explicit new snapshot directory; existing directories are rejected")
    parser.add_argument("--snapshot-id", help="Optional snapshot name under data/normalized")
    parser.add_argument("--key-file", type=Path, help="Existing/private reference key; defaults to data/private/review-ref.key")
    parser.add_argument("--client-dir", type=Path)
    parser.add_argument("--google-pages", type=int, default=30)
    parser.add_argument("--google-batch", type=int, default=500)
    parser.add_argument("--max-seconds", type=int, default=300)
    parser.add_argument("--weeks", type=int, choices=range(8, 13), default=12)
    args = parser.parse_args()
    if not 1 <= args.google_pages <= 30 or not 1 <= args.google_batch <= 500:
        parser.error("bounded limits: 1–30 Google pages, 1–500 reviews per page")
    now = dt.datetime.now(IST)
    snapshot_id = args.snapshot_id or now.strftime("%Y-%m-%d_%H%M%S") + "_" + secrets.token_hex(3)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", snapshot_id):
        parser.error("snapshot ID must use only letters, digits, underscores, and hyphens")
    args.output_dir = args.output_dir or args.data_dir / "normalized" / snapshot_id
    if args.output_dir.exists():
        parser.error("snapshot directory already exists; use a new snapshot ID to preserve earlier downloads")
    current_monday = now.date() - dt.timedelta(days=now.weekday())
    reporting_start = current_monday - dt.timedelta(days=7)
    history_start = reporting_start - dt.timedelta(weeks=args.weeks - 1)
    since = dt.datetime.combine(history_start, dt.time.min, IST).astimezone(UTC)
    key_path = args.key_file or args.data_dir / "private" / "review-ref.key"
    if not key_path.exists() and any((args.data_dir / "normalized").glob("*/manifest.json")):
        parser.error("existing snapshots require their original reference key; restore it instead of regenerating references")
    key_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not key_path.exists():
        descriptor = os.open(key_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(secrets.token_bytes(32))
    key = key_path.read_bytes()
    if len(key) != 32:
        parser.error("reference key must contain 32 bytes")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    manifest: dict[str, Any] = {
        "product": PRODUCT, "retrieved_at": now.isoformat(), "history_start": since.isoformat(),
        "selected_reporting_week": {"start": reporting_start.isoformat(), "end_exclusive": current_monday.isoformat(), "timezone": "Asia/Kolkata"},
        "raw_reviews_or_reviewer_names_saved": False,
        "privacy_note": "Identity fields removed and detectable embedded PII redacted. Automated detection is not exhaustive; inspect evidence before publication.",
        "collection_mode": "one_time_bounded_public_download_requested_by_user", "sources": {},
        "snapshot_id": snapshot_id, "layout_version": 1,
        "files": {store: {"jsonl": f"{store}.jsonl", "csv": f"csv/{store}.csv"}
                  for store in ("google_play", "app_store", "combined")},
        "reference_key_path": str(key_path),
    }
    all_rows = []
    for store, fetch in (("google_play", google_reviews), ("app_store", apple_reviews)):
        rows, info = fetch(args, key, since)
        info.update({"saved_reviews": len(rows), "redacted_reviews": sum(row["redacted"] for row in rows),
                     "saved_date_min": min((row["date"] for row in rows), default=None),
                     "saved_date_max": max((row["date"] for row in rows), default=None)})
        manifest["sources"][store] = info
        write_data(args.output_dir / store, rows)
        all_rows.extend(rows)
        # Persist partial progress so a second-source failure does not lose the first download.
        (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    write_data(args.output_dir / "combined", all_rows)
    manifest["total_saved_reviews"] = len(all_rows)
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"output_dir": str(args.output_dir), "total_saved_reviews": len(all_rows),
                      "source_counts": {store: info["saved_reviews"] for store, info in manifest["sources"].items()}}), flush=True)
    return 1 if any(info["errors"] for info in manifest["sources"].values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
