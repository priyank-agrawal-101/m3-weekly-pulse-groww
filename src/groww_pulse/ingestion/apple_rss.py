"""Optional bounded Apple public feed adapter using its JSON representation."""

import json
import ssl
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from groww_pulse.ingestion.normalization import RecordIssue, normalize

MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class FixedFeedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        raise ValueError("feed redirect refused")


def download_apple(
    destination: Path,
    key: bytes,
    since: datetime,
    max_pages: int = 10,
    max_seconds: int = 120,
) -> dict[str, Any]:
    if not 1 <= max_pages <= 10 or max_seconds <= 0 or len(key) != 32:
        raise ValueError("invalid feed limits/key")
    if destination.exists():
        raise ValueError("snapshot destination must be new")
    if since.tzinfo is None:
        raise ValueError("feed cutoff must be timezone aware")
    started = time.monotonic()
    opener = urllib.request.build_opener(
        FixedFeedRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()),
    )
    rows: dict[str, dict[str, Any]] = {}
    pages: list[int] = []
    errors: list[dict[str, Any]] = []
    excluded = 0
    stop = "feed_page_limit"
    mapping = {
        name: name
        for name in (
            "store",
            "source_id",
            "date",
            "rating",
            "title",
            "text",
            "app_version",
            "author",
        )
    }
    for page in range(1, max_pages + 1):
        remaining = max_seconds - (time.monotonic() - started)
        if remaining <= 0:
            stop = "runtime_limit"
            break
        url = f"https://itunes.apple.com/in/rss/customerreviews/page={page}/id=1404871703/sortby=mostrecent/json"
        try:
            with opener.open(url, timeout=min(10, remaining)) as response:
                data = response.read(MAX_RESPONSE_BYTES + 1)
                if len(data) > MAX_RESPONSE_BYTES:
                    raise ValueError("feed page exceeds byte limit")
            entries = json.loads(data)["feed"].get("entry", [])
            if isinstance(entries, dict):
                entries = [entries]
            if not isinstance(entries, list) or len(entries) > 100:
                raise ValueError("invalid feed entries")
            pages.append(page)
            review_entries = [
                item
                for item in entries
                if isinstance(item, dict) and "im:rating" in item
            ]
            if not review_entries:
                stop = "empty_page"
                break
            reached_boundary = False
            for entry in review_entries:
                try:
                    raw = {
                        "store": "app_store",
                        "source_id": entry["id"]["label"],
                        "date": entry["updated"]["label"],
                        "rating": entry["im:rating"]["label"],
                        "title": entry.get("title", {}).get("label", ""),
                        "text": entry["content"]["label"],
                        "app_version": entry.get("im:version", {}).get("label"),
                        "author": entry.get("author", {})
                        .get("name", {})
                        .get("label", ""),
                    }
                    review, _ = normalize(raw, mapping, "Asia/Kolkata", key)
                    if review.date < since:
                        reached_boundary = True
                        excluded += 1
                        continue
                    rows[review.review_ref] = review.model_dump(mode="json")
                except RecordIssue as issue:
                    errors.append(
                        {
                            "page": page,
                            "category": issue.category,
                            "reason": issue.reason,
                        }
                    )
                except (ValueError, TypeError, KeyError):
                    errors.append(
                        {
                            "page": page,
                            "category": "invalid",
                            "reason": "invalid_feed_record",
                        }
                    )
            if reached_boundary:
                stop = "historical_boundary_reached"
                break
        except (OSError, ValueError, TypeError, KeyError):
            stop = "source_error"
            errors.append({"page": page, "category": "source_error"})
            break
    manifest = {
        "snapshot_id": destination.name,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "sources": {
            "app_store": {
                "saved_reviews": len(rows),
                "pages_fetched": pages,
                "stop_reason": stop,
                "errors": errors,
                "excluded_before_cutoff": excluded,
                "store_wide_completeness": "not_guaranteed_feed_limited",
                "date_semantics": "Apple updated timestamp",
            }
        },
        "raw_reviews_or_reviewer_names_saved": False,
        "total_saved_reviews": len(rows),
    }
    destination.mkdir(parents=True, exist_ok=False)
    with (destination / "app_store.jsonl").open("w") as stream:
        for row in sorted(
            rows.values(),
            key=lambda item: (item["date"], item["review_ref"]),
            reverse=True,
        ):
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return {
        "saved_reviews": len(rows),
        "pages_fetched": pages,
        "stop_reason": stop,
        "errors": errors,
        "coverage_complete": False,
    }
