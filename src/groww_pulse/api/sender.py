"""A dedicated MCP capability; never calls the unrestricted owner Gmail tools."""

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx2 as httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from groww_pulse.api.delivery import INDIA, DeliveryStore
from groww_pulse.integrations.mcp_client import quiet_sdk_logs


class ReportEmailSender:
    def __init__(self, endpoint: str, token: str):
        self.endpoint, self.token = endpoint, token

    async def call(self, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        with quiet_sdk_logs():
            async with asyncio.timeout(40):
                async with httpx.AsyncClient(
                    headers={"Authorization": "Bearer " + self.token},
                    trust_env=False,
                    follow_redirects=False,
                    timeout=15,
                ) as client:
                    async with streamable_http_client(
                        self.endpoint,
                        http_client=client,
                        terminate_on_close=False,
                        max_sse_event_size=65536,
                    ) as (read, write):
                        async with ClientSession(read, write) as session:
                            await session.initialize()
                            result = await session.call_tool(tool, args)
                            value = result.structured_content
                            if result.is_error or not isinstance(value, dict):
                                return {"operation_state": "uncertain"}
                            return value

    async def ready(self) -> None:
        result = await self.call("report_email_ready", {})
        if result.get("ready") is not True:
            raise ValueError("M3_REPORT_EMAIL_CONNECTOR_NOT_READY")

    async def send(self, row: dict[str, Any]) -> dict[str, Any]:
        return await self.call(
            "report_email_send",
            {
                "recipient": row["recipient"],
                "week": row["week"],
                "report_version": row["version"],
                "markdown": row["body"],
                "day": row["day"],
                "operation_key": row["id"],
            },
        )

    async def status(self, row: dict[str, Any]) -> dict[str, Any]:
        return await self.call("report_email_status", {"operation_key": row["id"]})


def confirmed_state(value: dict[str, Any], row: dict[str, Any]) -> str:
    if value.get("report_version") != row["version"]:
        return "UNKNOWN"
    if (
        value.get("operation_state") == "succeeded"
        and isinstance(value.get("message_id"), str)
        and value["message_id"]
    ):
        return "SENT"
    if value.get("operation_state") == "failed" and value.get("no_send") is True:
        return "FAILED"
    return "UNKNOWN"


async def delivery_worker(store: DeliveryStore, sender: ReportEmailSender) -> None:
    store.recover(datetime.now(UTC))
    next_reconcile = 0.0
    while True:
        now = datetime.now(UTC)
        if now.timestamp() >= next_reconcile:
            store.purge(now)
            for uncertain_row in store.unknown():
                try:
                    value = await sender.status(uncertain_row)
                    store.finish(
                        uncertain_row["id"],
                        confirmed_state(value, uncertain_row),
                        datetime.now(UTC),
                    )
                except Exception:
                    pass  # A status failure must never cause another send.
            next_reconcile = now.timestamp() + 60
        row = store.claim(datetime.now(UTC))
        if row:
            # Both the worker and connector fence midnight rollover.
            if row["day"] != str(datetime.now(INDIA).date()):
                store.finish(row["id"], "EXPIRED", datetime.now(UTC))
                continue
            try:
                value = await sender.send(row)
                store.finish(row["id"], confirmed_state(value, row), datetime.now(UTC))
            except Exception:
                store.finish(row["id"], "UNKNOWN", datetime.now(UTC))
        else:
            await asyncio.sleep(1)
