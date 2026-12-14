"""``priority`` on scrape and map, why an async job failed, and ``queue_full``."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from conftest import json_response, make_async, make_sync, request_json
from crawlbrulee import (
    CrawlbruleeError,
    JobFailedError,
    QueueFullError,
    RateLimitError,
)
from test_map import _map_payload

URL = "https://example.com"

USAGE = {
    "total_credit_cost": 1,
    "engine_credit_cost": 1,
    "proxy_multiplier": 1,
    "screenshot_slicing_credit_cost": 0,
    "zero_data_retention_credit_cost": 0,
    "engine": "http",
    "proxy": "basic",
}


def _capture(payload: dict[str, Any], sent: list[dict[str, Any]]):
    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request_json(request))
        return json_response(payload)

    return handler


def test_scrape_sends_priority() -> None:
    sent: list[dict[str, Any]] = []
    client = make_sync(
        _capture({"url": URL, "requested_url": URL, "response_meta": {"usage": USAGE}}, sent)
    )
    client.scrape(URL, priority="high")
    assert sent[0]["priority"] == "high"


async def test_async_client_scrape_sends_priority() -> None:
    sent: list[dict[str, Any]] = []
    client = make_async(
        _capture({"url": URL, "requested_url": URL, "response_meta": {"usage": USAGE}}, sent)
    )
    await client.scrape(URL, priority="high")
    assert sent[0]["priority"] == "high"


def test_scrape_sends_no_priority_when_left_out() -> None:
    sent: list[dict[str, Any]] = []
    client = make_sync(
        _capture({"url": URL, "requested_url": URL, "response_meta": {"usage": USAGE}}, sent)
    )
    client.scrape(URL)
    assert "priority" not in sent[0]


def test_map_sends_priority() -> None:
    sent: list[dict[str, Any]] = []
    client = make_sync(_capture(_map_payload([URL], {}), sent))
    client.map(URL, priority="high")
    assert sent[0]["priority"] == "high"


def test_scrape_async_refuses_priority_at_the_call() -> None:
    client = make_sync(lambda r: json_response({"job_id": "j1"}))
    with pytest.raises(TypeError, match="priority"):
        client.scrape_async(URL, priority="high")  # pyright: ignore[reportCallIssue]


def test_queue_full_is_its_own_error_with_the_limit() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response(
            {
                "name": "queue_full",
                "message": "Your account has reached its limit of 1,500 async jobs waiting.",
                "details": {"error_name": "queue_full", "max_waiting_jobs": 1500},
            },
            429,
        )

    with pytest.raises(QueueFullError) as excinfo:
        make_sync(handler).scrape_async(URL)
    err = excinfo.value
    assert isinstance(err, CrawlbruleeError)
    assert not isinstance(err, RateLimitError)
    assert err.status == 429
    assert err.error_name == "queue_full"
    assert err.max_waiting_jobs == 1500


@pytest.mark.parametrize(
    "failure_type", ["queue_timeout", "insufficient_credits", "scrape_failed", "a_new_type"]
)
def test_wait_for_scrape_raises_job_failed_with_the_type(failure_type: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response(
            {
                "job_id": "j1",
                "status": "failed",
                "created_at": "t",
                "error": failure_type,
                "error_msg": f"text for {failure_type}",
            }
        )

    with pytest.raises(JobFailedError) as excinfo:
        make_sync(handler).wait_for_scrape("j1", interval=0.001)
    assert excinfo.value.error_name == "job_failed"
    assert excinfo.value.failure_type == failure_type
    assert excinfo.value.message == f"text for {failure_type}"


def test_status_carries_error_msg() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response(
            {
                "job_id": "j1",
                "status": "failed",
                "created_at": "t",
                "error": "queue_timeout",
                "error_msg": "The job waited too long to start, so it was not run.",
            }
        )

    job = make_sync(handler).get_scrape_status("j1")
    assert job.error == "queue_timeout"
    assert job.error_msg == "The job waited too long to start, so it was not run."


def test_get_scrape_result_reads_the_failure_type() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response(
            {
                "name": "job_failed",
                "message": "The job waited too long to start, so it was not run.",
                "details": {"error_name": "job_failed", "error": "queue_timeout"},
            },
            400,
        )

    with pytest.raises(JobFailedError) as excinfo:
        make_sync(handler).get_scrape_result("j1")
    assert excinfo.value.status == 400
    assert excinfo.value.failure_type == "queue_timeout"


def test_failed_webhook_gives_error_msg_and_type() -> None:
    body = {
        "event_id": "evt_1",
        "timestamp": "2026-06-13T12:00:00.000Z",
        "event": "scrape.complete",
        "data": {
            "job_id": "j1",
            "status": "failed",
            "url": URL,
            "completed_at": "2026-06-13T12:00:00.000Z",
            "error": "insufficient_credits",
            "error_msg": "Your account did not have enough credits left.",
        },
    }
    with pytest.raises(JobFailedError) as excinfo:
        make_sync(lambda r: json_response({})).fetch_scrape_result_from_webhook(body)
    assert excinfo.value.failure_type == "insufficient_credits"
    assert excinfo.value.message == "Your account did not have enough credits left."
