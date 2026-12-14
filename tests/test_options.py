"""The keyword arguments are defined once, in ``ScrapeOptions`` and its siblings,
and both clients take the same ones."""

from __future__ import annotations

import inspect
from typing import Any

import httpx
import pytest

from conftest import json_response, make_async, make_sync, scrape_body
from crawlbrulee import (
    AsyncCrawlbrulee,
    Crawlbrulee,
    MapOptions,
    ScrapeAsyncOptions,
    ScrapeCookie,
    ScrapeOptions,
)

URL = "https://example.com"
METHODS = [("scrape", ScrapeOptions), ("scrape_async", ScrapeAsyncOptions), ("map", MapOptions)]


def _never(request: httpx.Request) -> httpx.Response:
    raise AssertionError("no request should be sent")


@pytest.mark.parametrize(("name", "options"), METHODS)
def test_signature_lists_every_option_on_both_clients(name: str, options: Any) -> None:
    sync = inspect.signature(getattr(Crawlbrulee, name)).parameters
    # ``scrape`` takes ``priority`` as its own argument, so ``ScrapeOptions`` stays shareable
    # with ``scrape_async``, which doesn't take it.
    own = {"priority"} if name == "scrape" else set()
    assert set(sync) == {"self", "url", "timeout"} | own | options.__optional_keys__
    assert all(p.kind is p.KEYWORD_ONLY for n, p in sync.items() if n not in ("self", "url"))
    assert list(sync) == list(inspect.signature(getattr(AsyncCrawlbrulee, name)).parameters)


@pytest.mark.parametrize("name", ["scrape", "scrape_async", "map"])
async def test_a_misspelled_argument_raises_at_the_call(name: str) -> None:
    message = rf"Crawlbrulee\.{name}\(\) got an unexpected keyword argument 'requires_js'"
    with pytest.raises(TypeError, match=message):
        getattr(make_sync(_never), name)(URL, requires_js=True)
    async with make_async(_never) as client:
        with pytest.raises(TypeError, match=message):
            getattr(client, name)(URL, requires_js=True)  # not awaited


@pytest.mark.parametrize("name", ["scrape", "scrape_async", "map"])
def test_async_methods_are_still_seen_as_coroutine_functions(name: str) -> None:
    assert inspect.iscoroutinefunction(getattr(AsyncCrawlbrulee, name))
    assert inspect.iscoroutinefunction(getattr(AsyncCrawlbrulee("key"), name))
    assert not inspect.iscoroutinefunction(getattr(Crawlbrulee, name))


@pytest.mark.parametrize("options", [ScrapeOptions, ScrapeAsyncOptions, MapOptions])
def test_every_option_is_described_where_help_shows_it(options: Any) -> None:
    doc = options.__doc__ + (ScrapeOptions.__doc__ or "")
    assert [name for name in options.__optional_keys__ if f"``{name}``\n" not in doc] == []


def test_options_can_be_kept_in_a_dict_and_reused() -> None:
    shared: ScrapeOptions = {"require_js": True, "proxy": None}
    assert scrape_body(URL, **shared) == {"url": URL, "require_js": True}

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.content.decode())
        return json_response({"job_id": "job-1"})

    make_sync(handler).scrape_async(URL, **shared, webhook={"url": "https://hooks.example.com"})
    assert '"require_js": true' in seen[0]
    assert "proxy" not in seen[0]


def test_any_collection_of_cookies_becomes_a_list() -> None:
    jar = {"a": ScrapeCookie(name="a", value="1")}
    body = scrape_body(URL, cookies=jar.values())  # type: ignore[arg-type]
    assert body["cookies"] == [{"name": "a", "value": "1"}]


def test_metadata_that_is_not_json_still_raises() -> None:
    class Pairs:
        def __iter__(self) -> Any:
            return iter([("a", 1)])

    with pytest.raises(TypeError, match="not JSON serializable"):
        make_sync(_never).scrape_async(
            URL, webhook={"url": "https://hooks.example.com", "metadata": {"m": Pairs()}}
        )
