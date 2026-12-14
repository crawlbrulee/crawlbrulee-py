"""What a background job's status means, shared by both clients. Nothing here makes a
request, so the sync and the async client can use the same code."""

from __future__ import annotations

import time
from typing import Any

from ._errors import CrawlbruleeError, JobFailedError
from ._serde import from_dict
from ._util import require_job_id
from .types.async_ import AsyncJobStatusResponse
from .types.webhooks import ScrapeCompleteWebhook


class JobWait:
    """The part of ``wait_for_scrape`` that does not depend on sync or async: when
    to give up, and what a job status means."""

    def __init__(self, job_id: str, timeout: float) -> None:
        self._job_id = require_job_id(job_id)
        self._timeout = timeout
        self._deadline = time.monotonic() + timeout if timeout and timeout > 0 else None

    def check_deadline(self) -> None:
        """Raise when the overall wait is over."""
        if self._deadline is not None and time.monotonic() >= self._deadline:
            raise CrawlbruleeError(
                f"Timed out after {self._timeout}s waiting for async scrape job {self._job_id}.",
                status=0,
                error_name="request_timeout",
            )

    def is_done(self, job: AsyncJobStatusResponse) -> bool:
        """``True`` when the result is ready, ``False`` to keep waiting. Raises when
        the job failed."""
        if job.status == "done":
            return True
        if job.status in ("pending", "running"):
            return False
        if job.status == "failed":
            raise job_failed(self._job_id, job.error, job.error_msg)
        message = f"Async scrape job {self._job_id} returned unexpected status {job.status!r}."
        raise CrawlbruleeError(message, status=0, error_name="job_failed")


def finished_job_id(webhook: ScrapeCompleteWebhook | dict[str, Any]) -> str:
    """The ``job_id`` of a ``scrape.complete`` webhook whose job succeeded. Raises for
    another event, or a job that did not succeed."""
    if not isinstance(webhook, ScrapeCompleteWebhook):
        webhook = from_dict(ScrapeCompleteWebhook, webhook)
    if webhook.event != "scrape.complete":
        raise CrawlbruleeError(
            f"Expected a 'scrape.complete' webhook, got {webhook.event!r}.",
            status=0,
            error_name=None,
        )
    data = webhook.data
    if data.status == "success":
        return data.job_id
    if data.status == "failed":
        raise job_failed(data.job_id, data.error, data.error_msg)
    if data.status == "cancelled":
        message = f"Async scrape job {data.job_id} was cancelled."
    else:
        message = f"Async scrape job {data.job_id} has unexpected status {data.status!r}."
    raise CrawlbruleeError(message, status=0, error_name=None)


def job_failed(job_id: str, error: str | None, error_msg: str | None) -> JobFailedError:
    """The error for a job that ended ``failed``, from its status or its webhook. The api
    sends the failure type in ``error`` and the text in ``error_msg``. An older api sent
    only the text, in ``error``: then that text is the message and there is no type."""
    if error_msg is not None:
        return JobFailedError(error_msg, status=0, failure_type=error)
    return JobFailedError(error or f"Async scrape job {job_id} failed.", status=0)
