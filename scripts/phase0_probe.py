"""Read-only Phase 0 checks; persist metadata/aggregates, never raw reviews.

Run with the selected Python 3.13 interpreter. This is a feasibility utility,
not the production importer, an RSS-use permission grant, or an MCP client.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import csv
import datetime as dt
import hashlib
import importlib.metadata
import io
import json
import re
import shutil
import statistics
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

MAX_RESPONSE_BYTES = 12 * 1024 * 1024
MAX_CSV_BYTES = 32 * 1024 * 1024
TIMEOUT_SECONDS = 20
URLS = {
    "apple_json_page1": "https://itunes.apple.com/in/rss/customerreviews/page=1/id=1404871703/sortby=mostrecent/json",
    "apple_xml_page1": "https://itunes.apple.com/in/rss/customerreviews/page=1/id=1404871703/sortby=mostrecent/xml",
    "apple_json_page10": "https://itunes.apple.com/in/rss/customerreviews/page=10/id=1404871703/sortby=mostrecent/json",
    "kaggle_review_catalog": "https://www.kaggle.com/api/v1/datasets/list?search=groww%20reviews&page=1",
    "kaggle_stock_export": "https://www.kaggle.com/api/v1/datasets/download/codingloading/stock-trading-app-reviews-zerodha-groww-etc",
    "kaggle_dated_export": "https://www.kaggle.com/api/v1/datasets/download/jaiprakashsiyyadri/groww-100k-reviews-13-feb-2024",
    "hf_dataset_metadata": "https://huggingface.co/api/datasets/Avaneeshkarthik/groww-app-reviews",
    "apple_terms": "https://www.apple.com/legal/internet-services/itunes/us/terms.html",
    "google_bulk_reports": "https://support.google.com/googleplay/android-developer/answer/6135870?hl=en",
    "pypi_mcp": "https://pypi.org/pypi/mcp/json",
    "pypi_pydantic": "https://pypi.org/pypi/pydantic/json",
    "pypi_openai": "https://pypi.org/pypi/openai/json",
    "pypi_workspace_mcp": "https://pypi.org/pypi/workspace-mcp/json",
    "openai_models": "https://developers.openai.com/api/docs/models",
    "anthropic_models": "https://platform.claude.com/docs/en/about-claude/models/overview",
    "gemini_models": "https://ai.google.dev/gemini-api/docs/models",
}


def local_inventory() -> dict[str, Any]:
    packages: dict[str, str | None] = {}
    for name in ("mcp", "pydantic", "openai", "httpx", "pytest", "ruff", "mypy"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    # Inspect only configuration table names; never serialize credentials/URLs.
    config = Path.home() / ".codex" / "config.toml"
    names = []
    if config.is_file():
        names = re.findall(r'^\[mcp_servers\.([^\].]+)\]$', config.read_text(), re.M)
    return {
        "python_version": sys.version.split()[0],
        "uv_available": shutil.which("uv") is not None,
        "installed_packages": packages,
        "configured_mcp_server_names": names,
        "google_server_named_in_config": any(
            any(word in name.lower() for word in ("google", "gmail", "workspace", "docs"))
            for name in names
        ),
        "note": "Config names do not prove runtime connection or authentication.",
    }


def inspect_csv_archive(body: bytes) -> dict[str, Any]:
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        entries = [entry for entry in archive.infolist() if entry.filename.lower().endswith(".csv")]
        if len(entries) != 1:
            raise ValueError("expected_one_csv_in_export")
        entry = entries[0]
        if entry.file_size > MAX_CSV_BYTES:
            raise ValueError("csv_uncompressed_size_limit")
        with archive.open(entry) as stream:
            reader = csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig"))
            headers = reader.fieldnames or []
            total = 0
            groww = 0
            app_counts: collections.Counter[str] = collections.Counter()
            dates: list[str] = []
            for row in reader:
                total += 1
                # Only retain fixed product labels and dates, never review values.
                app = row.get("app")
                is_groww = app == "Groww" or app is None
                if app == "Groww":
                    app_counts["Groww"] += 1
                elif app is not None:
                    app_counts["other_apps"] += 1
                if is_groww:
                    groww += 1
                    for key in ("at", "date", "review_date", "reviewDate"):
                        if row.get(key):
                            dates.append(row[key])
                            break
        return {
            "filename": entry.filename,
            "uncompressed_bytes": entry.file_size,
            "headers": headers,
            "row_count": total,
            "groww_row_count": groww,
            "app_counts": dict(app_counts),
            "has_date_column": any(key in headers for key in ("at", "date", "review_date", "reviewDate")),
            "date_min_observed": min(dates) if dates else None,
            "date_max_observed": max(dates) if dates else None,
            "date_bounds_note": "Lexical bounds in this observed uniform export format; not a completeness guarantee.",
        }


def inspect_body(name: str, body: bytes) -> dict[str, Any]:
    if name.startswith("apple_json"):
        feed = json.loads(body).get("feed", {})
        entries = feed.get("entry", [])
        if isinstance(entries, dict):
            entries = [entries]
        reviews = [entry for entry in entries if "im:rating" in entry]
        dates = [entry.get("updated", {}).get("label") for entry in reviews]
        dates = [value for value in dates if value]
        lengths = [len(entry.get("content", {}).get("label", "").split()) for entry in reviews]
        return {
            "entry_count": len(entries),
            "review_count": len(reviews),
            "review_field_names": sorted(reviews[0]) if reviews else [],
            "earliest_observed": min(dates) if dates else None,
            "latest_observed": max(dates) if dates else None,
            "rating_counts": {
                str(rating): sum(entry.get("im:rating", {}).get("label") == str(rating) for entry in reviews)
                for rating in range(1, 6)
            },
            "word_lengths": {
                "min": min(lengths), "median": statistics.median(lengths), "max": max(lengths)
            } if lengths else {},
            "pagination_relations": [link.get("attributes", {}).get("rel") for link in feed.get("link", [])],
            "coverage_status": "partial_boundary_probe_not_all_pages",
        }
    if name.startswith("apple_xml"):
        if b"<!DOCTYPE" in body.upper() or b"<!ENTITY" in body.upper():
            raise ValueError("xml_external_definition_rejected")
        root = ET.fromstring(body)
        namespaces = {"a": "http://www.w3.org/2005/Atom", "im": "http://itunes.apple.com/rss"}
        entries = root.findall("a:entry", namespaces)
        return {
            "root_tag": root.tag,
            "entry_count": len(entries),
            "review_count": sum(entry.find("im:rating", namespaces) is not None for entry in entries),
        }
    if name.endswith("_export"):
        return inspect_csv_archive(body)
    if name.startswith("pypi_"):
        info = json.loads(body)["info"]
        return {
            "package": info["name"], "version": info["version"],
            "requires_python": info.get("requires_python"),
            "requires_dist": info.get("requires_dist"),
        }
    if name == "kaggle_review_catalog":
        fields = ("ref", "title", "lastUpdated", "licenseName", "totalBytes")
        return {"datasets": [{key: item.get(key) for key in fields} for item in json.loads(body)[:8]]}
    if name == "hf_dataset_metadata":
        data = json.loads(body)
        return {
            "id": data.get("id"), "last_modified": data.get("lastModified"),
            "card_data": data.get("cardData"),
            "files": [item.get("rfilename") for item in data.get("siblings", [])],
        }
    text = body.decode("utf-8", "replace")
    text = re.sub(r"<script\b[^>]*>[\s\S]*?</script>", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))
    if name == "apple_terms":
        phrase = "You may not use any software, device, automated process"
        offset = text.find(phrase)
        return {
            "automated_use_restriction_found": offset >= 0,
            "restriction_excerpt": text[offset:offset + 550] if offset >= 0 else None,
            "rss_specific_permission_verified": False,
        }
    if name == "google_bulk_reports":
        return {"private_developer_bucket_mentioned": "private Google Cloud Storage bucket" in text}
    patterns = {
        "openai_models": r"gpt-[\w.\-]+",
        "anthropic_models": r"claude-[\w.\-]+",
        "gemini_models": r"gemini-[\w.\-]+",
    }
    return {
        "catalog_model_tokens": list(dict.fromkeys(re.findall(patterns[name], text)))[:20],
        "note": "Catalog text tokens are not authenticated model-access or capability tests.",
    }


def probe(item: tuple[str, str]) -> dict[str, Any]:
    name, url = item
    started = time.monotonic()
    result: dict[str, Any] = {"probe": name, "url": url}
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "GrowwPulse-Phase0/0.1 read-only-feasibility"})
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            result.update({"http_status": response.status, "content_type": response.headers.get("Content-Type")})
        if len(body) > MAX_RESPONSE_BYTES:
            raise ValueError("response_size_limit")
        result.update({"response_bytes": len(body), "response_sha256": hashlib.sha256(body).hexdigest()})
        result["observations"] = inspect_body(name, body)
    except urllib.error.HTTPError as error:
        result["error"] = {"type": "HTTPError", "status": error.code}
    except (urllib.error.URLError, TimeoutError) as error:
        # Do not serialize response bodies, request headers, or local credentials.
        result["error"] = {"type": type(error).__name__, "category": "network_unavailable_or_timeout"}
    except Exception as error:
        result["error"] = {"type": type(error).__name__, "category": "response_contract_or_limit_failure"}
    result["duration_seconds"] = round(time.monotonic() - started, 3)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Metadata-only JSON report path")
    parser.add_argument("--offline", action="store_true", help="Collect local inventory without public HTTP reads")
    args = parser.parse_args()
    timestamp = dt.datetime.now(ZoneInfo("Asia/Kolkata")).isoformat()
    report: dict[str, Any] = {
        "checked_at": timestamp,
        "purpose": "phase0_feasibility_not_application_ingestion",
        "raw_review_content_persisted": False,
        "local_inventory": local_inventory(),
        "public_probes": [],
    }
    if not args.offline:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            report["public_probes"] = list(pool.map(probe, URLS.items()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    failed = sum("error" in item for item in report["public_probes"])
    print(json.dumps({"report": str(args.output), "probes": len(report["public_probes"]), "failed_probes": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
