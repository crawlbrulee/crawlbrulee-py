"""The asynchronous :class:`AsyncCrawlbrulee` client."""

from __future__ import annotations

import asyncio
from types import TracebackType
from typing import Any, Self, Unpack

from ._http import AsyncTransport
from ._jobs import JobWait, finished_job_id
from ._serde import from_dict, request_body, takes_options
from ._util import (
    require_api_key,
    require_env_api_key,
    require_job_id,
    scrape_result_path,
    scrape_status_path,
)
from .types.account import UsageResponse, WhoamiResponse
from .types.async_ import AsyncJobStatusResponse, AsyncScrapeResponse
from .types.common import RequestPriority
from .types.map import MapOptions, MapResponse
from .types.scrape import ScrapeAsyncOptions, ScrapeOptions, ScrapeResponse
from .types.webhooks import ScrapeCompleteWebhook


class AsyncCrawlbrulee:
    """Asynchronous client for the crawlbrulee API.

    Example::

        from crawlbrulee import AsyncCrawlbrulee

        async with AsyncCrawlbrulee(api_key="cwbl_…") as client:
            page = await client.scrape(
                url="https://example.com",
                extract=ScrapeExtract(markdown=True, links=True),
            )
            print(page.markdown)
    """

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str | None = None,
        timeout: float | None = None,
        transport: AsyncTransport | None = None,
    ) -> None:
        key = require_api_key(api_key)
        self._transport = transport or AsyncTransport(
            api_key=key, base_url=base_url, timeout=timeout
        )
        #: Resolved base URL (trailing slash stripped).
        self.base_url = self._transport.base_url

    @classmethod
    def from_env(cls, **overrides: Any) -> Self:
        """Build a client reading the API key from ``CRAWLBRULEE_API_KEY``.

        Any other constructor option can be passed via keyword arguments.
        """
        return cls(require_env_api_key("AsyncCrawlbrulee"), **overrides)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Release the underlying HTTP connection pool."""
        await self._transport.aclose()

    # ------------------------------------------------------------------
    # Scraping
    # ------------------------------------------------------------------

    @takes_options(ScrapeOptions)
    async def scrape(
        self,
        url: str,
        *,
        timeout: float | None = None,
        priority: RequestPriority | None = None,
        **options: Unpack[ScrapeOptions],
    ) -> ScrapeResponse:
        """Scrape a URL and return the extracted content.

        Returns once the scrape finishes. For long-running jobs
        prefer :meth:`scrape_async` so the connection isn't held open.

        A page the site served is returned whatever its status -- a 404 page
        is a normal result with ``page_status_code == 404``, not an exception.
        Raises :class:`~crawlbrulee.TargetUnreachableError` when the site could
        not be reached at all.

        ``priority`` (``"normal"`` or ``"high"``) matters only when every concurrency slot
        of your plan is in use, for example when you run async jobs at your account's
        maximum concurrency. ``"normal"`` (the default) then fails at once with
        :class:`~crawlbrulee.UsageAllocationError` (``429``,
        ``reason == "concurrency_limit"``). ``"high"`` waits up to 30 seconds for a free
        slot, ahead of your waiting async jobs, instead; if none frees up in that time, it
        fails the same way. Same price. A ``"high"`` call can take up to 30 seconds longer,
        so give a ``timeout`` you set that much more room. ``scrape_async`` doesn't take it.
        See https://crawlbrulee.com/docs/rate-limits#priority.

        Every other keyword argument is described in
        :class:`~crawlbrulee.ScrapeOptions`.
        """
        body = request_body(url, {**options, "priority": priority})
        data = await self._transport.request("POST", "/api/scrape", body=body, timeout=timeout)
        return from_dict(ScrapeResponse, data)

    @takes_options(ScrapeAsyncOptions)
    async def scrape_async(
        self, url: str, *, timeout: float | None = None, **options: Unpack[ScrapeAsyncOptions]
    ) -> AsyncScrapeResponse:
        """Submit a background scrape job and return its ``job_id``.

        Takes the same arguments as :meth:`scrape`, plus ``webhook``, which sends
        you a signed ``scrape.complete`` POST when the job finishes. They are
        described in :class:`~crawlbrulee.ScrapeAsyncOptions`.
        """
        body = request_body(url, options)
        data = await self._transport.request(
            "POST", "/api/scrape/async", body=body, timeout=timeout
        )
        return from_dict(AsyncScrapeResponse, data)

    async def get_scrape_status(
        self, job_id: str, *, timeout: float | None = None
    ) -> AsyncJobStatusResponse:
        """Look up the current status of an async scrape job."""
        require_job_id(job_id)
        data = await self._transport.request("GET", scrape_status_path(job_id), timeout=timeout)
        return from_dict(AsyncJobStatusResponse, data)

    async def get_scrape_result(
        self, job_id: str, *, timeout: float | None = None
    ) -> ScrapeResponse:
        """Fetch the result of a completed async scrape job.

        Raises if the job hasn't finished yet -- call :meth:`get_scrape_status`
        first, or use :meth:`wait_for_scrape` to poll-then-fetch.
        """
        require_job_id(job_id)
        data = await self._transport.request("GET", scrape_result_path(job_id), timeout=timeout)
        return from_dict(ScrapeResponse, data)

    async def wait_for_scrape(
        self, job_id: str, *, interval: float = 2.0, timeout: float = 300.0
    ) -> ScrapeResponse:
        """Poll an async scrape job until terminal, then return its result.

        Raises :class:`JobFailedError` if the job fails: its message says what
        went wrong and what to do, and ``failure_type`` says why
        (``queue_timeout``, ``insufficient_credits`` or ``scrape_failed``).
        Raises :class:`CrawlbruleeError` with ``error_name='request_timeout'``
        if the overall wait exceeds ``timeout`` (pass ``timeout=0`` to wait
        indefinitely).
        """
        wait = JobWait(job_id, timeout)
        while True:
            wait.check_deadline()
            if wait.is_done(await self.get_scrape_status(job_id)):
                return await self.get_scrape_result(job_id)
            await asyncio.sleep(interval)

    async def fetch_scrape_result_from_webhook(
        self,
        webhook: ScrapeCompleteWebhook | dict[str, Any],
        *,
        timeout: float | None = None,
    ) -> ScrapeResponse:
        """Fetch the scrape result referenced by a ``scrape.complete`` webhook.

        Pass the parsed webhook body -- either a :class:`ScrapeCompleteWebhook`
        or the plain ``dict`` you decoded from the request -- and this returns
        the completed scrape via :meth:`get_scrape_result`.

        Verify the delivery's signature with
        :func:`crawlbrulee.verify_webhook_signature` *before* calling this.

        Raises :class:`CrawlbruleeError` when the event isn't ``scrape.complete``,
        or when the job ``failed`` (carrying ``data.error``) or was ``cancelled``.
        HTTP errors from the result fetch propagate unchanged.
        """
        return await self.get_scrape_result(finished_job_id(webhook), timeout=timeout)

    # ------------------------------------------------------------------
    # Mapping
    # ------------------------------------------------------------------

    @takes_options(MapOptions)
    async def map(
        self, url: str, *, timeout: float | None = None, **options: Unpack[MapOptions]
    ) -> MapResponse:
        """Build (or return a cached) link map of a site from its sitemaps, plus
        the links on its home page. Every link has ``url``, ``type`` (``"page"``,
        ``"sitemap"`` or ``"sitemap_index"``) and ``lastmod``.

        A plain map reads the site's top sitemap files and two levels of nested
        ones, and returns its pages. Every other keyword argument is optional and
        described in :class:`~crawlbrulee.MapOptions`. How to map a very large or
        deep site in several calls, step by step:
        https://crawlbrulee.com/docs/map/sitemaps#map-a-very-large-or-deep-site-in-several-calls.

        When the site answers ``429`` for the file in ``sitemap_url``, for its
        robots.txt or for one of its top sitemap files, the map
        raises :class:`~crawlbrulee.RateLimitError` and is not billed.
        """
        body = request_body(url, options)
        data = await self._transport.request("POST", "/api/map", body=body, timeout=timeout)
        return from_dict(MapResponse, data)

    # ------------------------------------------------------------------
    # Account
    # ------------------------------------------------------------------

    async def usage(self, *, timeout: float | None = None) -> UsageResponse:
        """Return the current billing-cycle usage snapshot."""
        data = await self._transport.request("GET", "/api/usage", timeout=timeout)
        return from_dict(UsageResponse, data)

    async def whoami(self, *, timeout: float | None = None) -> WhoamiResponse:
        """Return the organization + token identity behind the API key."""
        data = await self._transport.request("GET", "/api/whoami", timeout=timeout)
        return from_dict(WhoamiResponse, data)
