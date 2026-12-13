"""Measure local combined and separate secondary passes; no inference benchmark."""

import argparse
import json
import platform
import statistics
import time
from pathlib import Path

from groww_pulse import __version__
from groww_pulse.analysis.contracts import digest
from groww_pulse.analysis.feature_requests import product_labels
from groww_pulse.analysis.journeys import journey
from groww_pulse.analysis.secondary import classify, load_snapshot
from groww_pulse.analysis.sentiment import SECONDARY_VERSION, text_sentiment
from groww_pulse.config import load_settings
from groww_pulse.integrations.google_docs import private_write
from groww_pulse.storage import Store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--analysis", action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    settings = load_settings(args.config)
    store = Store(settings.database)
    try:
        reviews = [
            review
            for identifier in args.analysis
            for review in load_snapshot(store, settings, identifier).reviews.values()
        ]
        combined, separate, equal = [], [], []
        for _ in range(5):
            started = time.perf_counter()
            labels = [classify(review) for review in reviews]
            combined.append(time.perf_counter() - started)
            started = time.perf_counter()
            sentiments = [text_sentiment(review)[0] for review in reviews]
            journeys = [journey(review)[0] for review in reviews]
            products = [
                product_labels(review, sentiment)[:3]
                for review, sentiment in zip(reviews, sentiments, strict=True)
            ]
            separate.append(time.perf_counter() - started)
            equal.append(
                all(
                    (
                        label.sentiment,
                        label.journey,
                        label.feedback_types,
                        label.request_groups,
                        label.positive_experiences,
                    )
                    == (sentiment, stage, *product)
                    for label, sentiment, stage, product in zip(
                        labels, sentiments, journeys, products, strict=True
                    )
                )
            )
        result = {
            "mode": "local_rules_only",
            "code_version": __version__,
            "policy_version": SECONDARY_VERSION,
            "runtime": platform.python_version(),
            "machine": platform.machine(),
            "analysis_ids": args.analysis,
            "corpus_hash": digest(
                [review.model_dump(mode="json") for review in reviews]
            ),
            "reviews": len(reviews),
            "iterations": 5,
            "combined_seconds": combined,
            "separate_seconds": separate,
            "combined_median_seconds": statistics.median(combined),
            "separate_median_seconds": statistics.median(separate),
            "all_labels_equal": all(equal),
            "model_calls": 0,
            "external_writes": False,
            "limitation": "Combined includes contract/source validation; separate "
            "passes measure label computation. Not equivalent validation workloads "
            "or an LLM pass comparison. No human quality acceptance or tail "
            "latency claim.",
        }
        args.output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        private_write(args.output, json.dumps(result, indent=2) + "\n")
        print(
            json.dumps(
                {
                    k: result[k]
                    for k in (
                        "reviews",
                        "combined_median_seconds",
                        "separate_median_seconds",
                        "all_labels_equal",
                        "model_calls",
                    )
                }
            )
        )
    finally:
        store.close()


if __name__ == "__main__":
    main()
