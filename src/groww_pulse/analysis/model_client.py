"""OpenAI/Groq structured JSON transport with shared, conservative reservations.

No SDK, arbitrary endpoint, .env loading or secret logging. Keys come only from
the environment. UTF-8 byte counts deliberately overestimate input tokens.
"""

import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Protocol, cast

from groww_pulse.config import Settings


class ModelError(ValueError):
    """Safe error code only; provider bodies may contain private review content."""


class Client(Protocol):
    def complete(
        self, system: str, payload: dict[str, Any], schema: dict[str, Any]
    ) -> dict[str, Any]: ...

    def usage(self) -> dict[str, Any]: ...


def input_estimate(system: str, payload: dict[str, Any], schema: dict[str, Any]) -> int:
    return len(json.dumps([system, payload, schema], ensure_ascii=False).encode()) + 256


INDEX_INSTRUCTION = (
    "\nTransport contract: return each supplied numeric index exactly once. "
    "Do not return store or review_ref; the application restores them. "
    "Prefer evidence=[] here; dedicated quote retrieval follows classification."
)


def prepare_request(
    system: str, payload: dict[str, Any], schema: dict[str, Any]
) -> tuple[str, dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    reviews = payload.get("reviews")
    indexed = (
        "assignments" in schema.get("properties", {})
        and isinstance(reviews, list)
        and bool(reviews)
        and all(isinstance(r, dict) and "review_ref" in r for r in reviews)
    )
    if not indexed:
        return system, payload, strict_schema(schema), []
    references = cast(list[dict[str, Any]], reviews)
    wire = {
        **payload,
        "reviews": [
            {**{k: v for k, v in r.items() if k != "review_ref"}, "index": i}
            for i, r in enumerate(references)
        ],
    }
    reduced: dict[str, Any] = json.loads(json.dumps(schema))
    props = reduced["$defs"]["Assignment"]["properties"]
    props.pop("store", None)
    props.pop("review_ref", None)
    props["index"] = {"type": "integer", "enum": list(range(len(references)))}
    return system + INDEX_INSTRUCTION, wire, strict_schema(reduced), references


def request_estimate(
    system: str, payload: dict[str, Any], schema: dict[str, Any]
) -> int:
    system, payload, schema, _ = prepare_request(system, payload, schema)
    return input_estimate(system, payload, schema)


def restore_references(
    result: dict[str, Any], references: list[dict[str, Any]]
) -> dict[str, Any]:
    if not references:
        return result
    rows = result.get("assignments")
    if not isinstance(rows, list) or len(rows) != len(references):
        raise ModelError("MODEL_REFERENCE_INDICES_INVALID")
    indices = [r.get("index") if isinstance(r, dict) else None for r in rows]
    if any(type(i) is not int for i in indices) or sorted(
        cast(list[int], indices)
    ) != list(range(len(references))):
        raise ModelError("MODEL_REFERENCE_INDICES_INVALID")
    restored = []
    for row in rows:
        if "store" in row or "review_ref" in row:
            raise ModelError("MODEL_REFERENCE_INDICES_INVALID")
        source = references[row["index"]]
        restored.append(
            {
                **{k: v for k, v in row.items() if k != "index"},
                "store": source["store"],
                "review_ref": source["review_ref"],
            }
        )
    return {"assignments": restored}


def strict_schema(schema: dict[str, Any]) -> dict[str, Any]:
    # Strict provider schemas require even nullable/default properties explicitly.
    result: dict[str, Any] = json.loads(json.dumps(schema))

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            node.pop("default", None)
            if node.get("type") == "object":
                node["additionalProperties"] = False
                node["required"] = list(node.get("properties", {}))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(result)
    return result


class Budget:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.started = time.monotonic()
        self.lock = threading.Lock()
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.cached_tokens = 0
        self.reserved = 0
        self.failed_allowance = 0
        self.reserved_cost = 0.0
        self.cost = 0.0
        self.failures = 0
        self.schema_rejection_candidates = 0
        self.next_request_at = self.started

    def wait_for_slot(self, incoming: int, outgoing: int) -> None:
        with self.lock:
            used = self.input_tokens + self.output_tokens + self.failed_allowance
            cost = self.price(incoming, outgoing)
            if (
                self.calls >= self.settings.max_calls
                or used + self.reserved + incoming + outgoing > self.settings.max_tokens
                or (
                    self.settings.max_cost_usd is not None
                    and self.cost + self.reserved_cost + cost
                    > self.settings.max_cost_usd
                )
            ):
                raise ModelError("BUDGET_EXHAUSTED")
            now = time.monotonic()
            scheduled = max(now, self.next_request_at)
            delay = scheduled - now
            if delay >= self.remaining_seconds():
                raise ModelError("BUDGET_EXHAUSTED")
            self.next_request_at = scheduled + self.settings.request_interval_seconds
        if delay:
            time.sleep(delay)

    def price(self, incoming: int, outgoing: int) -> float:
        return (
            incoming * (self.settings.input_usd_per_million or 0)
            + outgoing * (self.settings.output_usd_per_million or 0)
        ) / 1_000_000

    def remaining_seconds(self) -> float:
        return self.settings.max_seconds - (time.monotonic() - self.started)

    def reserve(self, incoming: int, outgoing: int) -> float:
        with self.lock:
            allowance = incoming + outgoing
            cost = self.price(incoming, outgoing)
            used = self.input_tokens + self.output_tokens + self.failed_allowance
            if (
                self.remaining_seconds() <= 0
                or self.calls >= self.settings.max_calls
                or used + self.reserved + allowance > self.settings.max_tokens
                or (
                    self.settings.max_cost_usd is not None
                    and self.cost + self.reserved_cost + cost
                    > self.settings.max_cost_usd
                )
            ):
                raise ModelError("BUDGET_EXHAUSTED")
            self.calls += 1
            self.reserved += allowance
            self.reserved_cost += cost
            return cost

    def finish(
        self,
        incoming: int,
        outgoing: int,
        cost: float,
        usage: dict[str, Any] | None,
    ) -> None:
        with self.lock:
            self.reserved -= incoming + outgoing
            self.reserved_cost -= cost
            if usage is None:
                # Unknown charged usage consumes the full reserved allowance.
                self.failures += 1
                self.failed_allowance += incoming + outgoing
                self.cost += cost
            else:
                self.input_tokens += usage["prompt_tokens"]
                self.output_tokens += usage["completion_tokens"]
                details = usage.get("prompt_tokens_details") or {}
                cached = (
                    details.get("cached_tokens", 0) if isinstance(details, dict) else 0
                )
                if type(cached) is int and cached >= 0:
                    self.cached_tokens += cached
                self.cost += self.price(
                    usage["prompt_tokens"], usage["completion_tokens"]
                )

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            priced = (
                self.settings.input_usd_per_million is not None
                and self.settings.output_usd_per_million is not None
            )
            return {
                "calls": self.calls,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "provider_cached_tokens": self.cached_tokens,
                "unknown_usage_reserved_tokens": self.failed_allowance,
                "transport_failures": self.failures,
                "schema_rejection_candidates": self.schema_rejection_candidates,
                "estimated_cost_usd": round(self.cost, 8) if priced else None,
                "cost_method": "configured list prices; no cache discount"
                if priced
                else "unknown; configure verified prices",
                "duration_seconds": time.monotonic() - self.started,
                "input_estimation": "UTF-8 bytes + schema + 256; conservative",
            }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        return None


class JSONClient:
    def __init__(self, settings: Settings):
        endpoints = {
            "openai": ("https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY"),
            "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY"),
        }
        if settings.provider not in endpoints or not settings.model:
            raise ModelError("MODEL_CONFIGURATION_REQUIRED")
        self.endpoint, variable = endpoints[settings.provider]
        self.key = os.environ.get(variable, "").strip()
        self.settings = settings
        self.budget = Budget(settings)
        self.deferred = False
        self.retry_after_seconds: float | None = None
        self.opener = urllib.request.build_opener(NoRedirect())

    def usage(self) -> dict[str, Any]:
        result = self.budget.snapshot()
        result["provider_deferred"] = self.deferred
        result["provider_retry_after_seconds"] = self.retry_after_seconds
        result["classification_transport"] = (
            "indexed-1; references restored and validated"
        )
        return result

    def complete(
        self, system: str, payload: dict[str, Any], schema: dict[str, Any]
    ) -> dict[str, Any]:
        if self.deferred:
            raise ModelError("MODEL_RETRY_DEFERRED")
        if not self.key:
            raise ModelError("MODEL_KEY_REQUIRED")
        system, payload, schema, references = prepare_request(system, payload, schema)
        incoming = input_estimate(system, payload, schema)
        outgoing = self.settings.response_tokens
        request_payload: dict[str, Any] = {
            "model": self.settings.model,
            "messages": [
                {"role": "system", "content": system},
                {
                    "role": "user",
                    "content": json.dumps(payload, ensure_ascii=False),
                },
            ],
            "max_completion_tokens": outgoing,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "review_analysis",
                    "strict": True,
                    "schema": schema,
                },
            },
        }
        if self.settings.reasoning_effort is not None:
            request_payload["reasoning_effort"] = self.settings.reasoning_effort
        body = json.dumps(request_payload).encode()
        for attempt in range(self.settings.max_retries + 1):
            self.budget.wait_for_slot(incoming, outgoing)
            cost = self.budget.reserve(incoming, outgoing)
            usage = None
            retry = False
            retry_delay = float(2**attempt)
            try:
                request = urllib.request.Request(
                    self.endpoint,
                    data=body,
                    headers={
                        "Authorization": "Bearer " + self.key,
                        "Content-Type": "application/json",
                        "User-Agent": "groww-pulse/0.3.0",
                    },
                )
                timeout = min(
                    self.settings.request_timeout, self.budget.remaining_seconds()
                )
                with self.opener.open(request, timeout=max(0.001, timeout)) as response:
                    raw = response.read(2 * 1024 * 1024 + 1)
                if len(raw) > 2 * 1024 * 1024:
                    raise ModelError("MODEL_RESPONSE_TOO_LARGE")
                envelope = json.loads(raw)
                reported = envelope.get("usage")
                if not isinstance(reported, dict) or any(
                    type(reported.get(k)) is not int or reported[k] < 0
                    for k in ("prompt_tokens", "completion_tokens")
                ):
                    raise ModelError("MODEL_USAGE_MISSING")
                usage = reported
                choice = envelope["choices"][0]
                if choice["finish_reason"] != "stop" or choice["message"].get(
                    "refusal"
                ):
                    raise ModelError("MODEL_INCOMPLETE_OR_REFUSED")
                result = json.loads(choice["message"]["content"])
                if not isinstance(result, dict):
                    raise ModelError("MODEL_INVALID_JSON")
                if (
                    reported["prompt_tokens"] > incoming
                    or reported["completion_tokens"] > outgoing
                    or self.budget.remaining_seconds() <= 0
                ):
                    raise ModelError("MODEL_RESOURCE_LIMIT")
                return restore_references(result, references)
            except urllib.error.HTTPError as exc:
                # Some provider schema rejections include a complete generated JSON
                # object. Do not repair values: allow the caller's strict Pydantic
                # contract and source-reference/span checks to validate it afresh.
                # Usage remains unknown and consumes the original reservation.
                if exc.code == 400:
                    try:
                        error = json.loads(exc.read(2 * 1024 * 1024)).get("error", {})
                        if error.get("code") == "json_validate_failed":
                            generated = error.get("failed_generation", "")
                            candidate = json.loads(generated)
                            if isinstance(candidate, dict):
                                with self.budget.lock:
                                    self.budget.schema_rejection_candidates += 1
                                return restore_references(candidate, references)
                    except (ValueError, TypeError, AttributeError):
                        pass
                retry = exc.code == 429 or 500 <= exc.code < 600
                try:
                    retry_delay = max(
                        retry_delay, float(exc.headers.get("Retry-After", 0))
                    )
                except (TypeError, ValueError):
                    pass
                if retry and retry_delay > self.settings.max_retry_wait_seconds:
                    self.deferred = True
                    self.retry_after_seconds = retry_delay
                    raise ModelError("MODEL_RETRY_DEFERRED") from None
                if not retry or attempt == self.settings.max_retries:
                    raise ModelError(f"MODEL_HTTP_{exc.code}") from None
            except (OSError, TimeoutError):
                raise ModelError("MODEL_TRANSPORT_FAILED") from None
            except (KeyError, IndexError, TypeError, json.JSONDecodeError):
                raise ModelError("MODEL_INVALID_RESPONSE") from None
            finally:
                self.budget.finish(incoming, outgoing, cost, usage)
            if retry:
                delay = min(retry_delay, max(0, self.budget.remaining_seconds()))
                time.sleep(delay)
        raise ModelError("MODEL_HTTP_FAILED")
