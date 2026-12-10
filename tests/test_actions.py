"""actions: the request types and body, the per-action report on the response, and
the deprecated screenshot ``actions_before``. Mirrors ``test/actions.test.ts`` in
crawlbrulee-js.

The ``# type: ignore`` lines below must each be needed: pyright reports one that
is not, so they check that the types reject what the api refuses.
"""

# pyright: reportUnnecessaryTypeIgnoreComment=true

from __future__ import annotations

import contextlib
from typing import get_args

import httpx
import pytest

from conftest import json_response, make_async, make_sync, request_json, scrape_body
from crawlbrulee import (
    ScrapeAction,
    ScrapeActionDict,
    ScrapeActionResult,
    ScrapeActions,
    ScrapeActionStatus,
    ScrapeActionType,
    ScrapeClickAction,
    ScrapeHoverElementAction,
    ScrapeHoverPointAction,
    ScrapeScrollByAction,
    ScrapeScrollToAction,
    ScrapeSelectByLabelAction,
    ScrapeSelectByValueAction,
    ScrapeTypeAction,
    ScrapeTypeActionDict,
    ScrapeWaitAction,
    ScrapeWaitForAction,
    ScrapeWarningCode,
    ScreenshotBeforeAction,
    ScreenshotRequest,
    ScreenshotScrollAction,
    ScreenshotWaitAction,
)
from crawlbrulee._serde import to_dict

URL = "https://shop.example.com/books/"

SEARCH_ACTIONS: list[ScrapeAction] = [
    ScrapeClickAction(selector="button.close-newsletter", optional=True),
    ScrapeTypeAction(selector="input[name=q]", text="night garden", clear=True),
    ScrapeClickAction(selector="form.search button"),
    ScrapeWaitForAction(selector="article.book"),
    ScrapeScrollToAction(to="bottom", duration_ms=2000),
    ScrapeScrollByAction(pixels=-400),
    ScrapeHoverElementAction(selector="nav .menu"),
    ScrapeHoverPointAction(x=10, y=20),
    ScrapeSelectByValueAction(selector="select#sort", value="price"),
    ScrapeSelectByLabelAction(selector="select#size", label="Large"),
    ScrapeWaitAction(ms=500),
]

#: The same list as the api takes it, and as plain dicts.
SEARCH_WIRE: list[ScrapeActionDict] = [
    {"type": "click", "selector": "button.close-newsletter", "optional": True},
    {"type": "type", "selector": "input[name=q]", "text": "night garden", "clear": True},
    {"type": "click", "selector": "form.search button"},
    {"type": "wait_for", "selector": "article.book"},
    {"type": "scroll", "to": "bottom", "duration_ms": 2000},
    {"type": "scroll", "pixels": -400},
    {"type": "hover", "selector": "nav .menu"},
    {"type": "hover", "x": 10, "y": 20},
    {"type": "select", "selector": "select#sort", "value": "price"},
    {"type": "select", "selector": "select#size", "label": "Large"},
    {"type": "wait", "ms": 500},
]

RESULT = {
    "url": "https://shop.example.com/books/?q=night+garden",
    "requested_url": URL,
    "page_status_code": 200,
    "markdown": "# Results",
    "actions": [
        {"type": "click", "status": "skipped"},
        {"type": "type", "status": "ok"},
        {"type": "click", "status": "ok"},
        {"type": "wait_for", "status": "failed"},
        {"type": "scroll", "status": "not_run"},
    ],
    "warnings": ["actions_incomplete"],
    "response_meta": {
        "usage": {
            "total_credit_cost": 3,
            "engine": "browser",
            "proxy": "basic",
            "screenshot_slicing_credit_cost": 0,
        }
    },
}


def _capture(seen: list[dict], payload: object):
    def handler(request: httpx.Request) -> httpx.Response:
        body = request_json(request) if request.content else None
        seen.append({"path": request.url.path, "body": body})
        return json_response(payload)

    return handler


# -- request ----------------------------------------------------------------


def test_scrape_sends_the_top_level_actions_as_the_api_takes_them() -> None:
    seen: list[dict] = []
    make_sync(_capture(seen, RESULT)).scrape(URL, actions=SEARCH_ACTIONS)

    assert seen == [{"path": "/api/scrape", "body": {"url": URL, "actions": SEARCH_WIRE}}]


def test_plain_dicts_send_the_same_body_as_dataclasses() -> None:
    assert scrape_body(URL, actions=SEARCH_WIRE) == {
        "url": URL,
        "actions": SEARCH_WIRE,
    }


def test_dataclasses_and_dicts_mix_in_one_tuple() -> None:
    actions: ScrapeActions = (ScrapeWaitAction(ms=0), {"type": "click", "selector": "a"})
    body = scrape_body(URL, actions=actions)
    assert body["actions"] == [{"type": "wait", "ms": 0}, {"type": "click", "selector": "a"}]


def test_no_actions_sends_no_key() -> None:
    assert "actions" not in scrape_body(URL)


def test_scrape_async_sends_the_top_level_actions() -> None:
    seen: list[dict] = []
    make_sync(_capture(seen, {"job_id": "job-act"})).scrape_async(URL, actions=SEARCH_ACTIONS)

    assert seen[0]["path"] == "/api/scrape/async"
    assert seen[0]["body"]["actions"] == SEARCH_WIRE


async def test_async_client_sends_actions_on_both_scrape_calls() -> None:
    seen: list[dict] = []
    async with make_async(_capture(seen, {"job_id": "job-act"})) as client:
        with contextlib.suppress(Exception):  # stub reply is no full result; only the body counts
            await client.scrape(URL, actions=SEARCH_WIRE)
        await client.scrape_async(URL, actions=SEARCH_ACTIONS)

    assert [s["path"] for s in seen] == ["/api/scrape", "/api/scrape/async"]
    assert all(s["body"]["actions"] == SEARCH_WIRE for s in seen)


def test_action_type_lists_every_action() -> None:
    assert set(get_args(ScrapeActionType)) == {
        "wait",
        "scroll",
        "wait_for",
        "hover",
        "click",
        "type",
        "select",
    }
    # every dataclass's type is one of them
    assert {to_dict(a)["type"] for a in SEARCH_ACTIONS} == set(get_args(ScrapeActionType))


def test_types_reject_the_combinations_the_api_refuses() -> None:
    # each line is a type error; pyright checks that every ignore is needed
    rejected = [
        # scroll takes pixels or to, not both
        lambda: ScrapeScrollByAction(pixels=1, to="top"),  # type: ignore
        # hover takes a selector or x and y, not both
        lambda: ScrapeHoverPointAction(selector="a", x=1, y=2),  # type: ignore
        # hover needs y with x
        lambda: ScrapeHoverPointAction(x=1),  # type: ignore
        # select takes value or label, not both
        lambda: ScrapeSelectByValueAction(selector="s", value="a", label="b"),  # type: ignore
        # click needs a selector
        lambda: ScrapeClickAction(),  # type: ignore
        # type needs text
        lambda: ScrapeTypeAction(selector="input"),  # type: ignore
        # the class sets type: it is never passed
        lambda: ScrapeWaitAction(ms=1, type="wait"),  # type: ignore
        # optional is passed by name only
        lambda: ScrapeClickAction("a", True),  # type: ignore
    ]
    # the plain-dict forms reject the same, one dict at a time
    d1: ScrapeActionDict = {"type": "scroll", "pixels": 1, "to": "top"}  # type: ignore
    d2: ScrapeActionDict = {"type": "hover", "x": 1}  # type: ignore
    d3: ScrapeActionDict = {"type": "select", "selector": "s"}  # type: ignore
    d4: ScrapeActionDict = {"type": "click"}  # type: ignore
    d5: ScrapeActionDict = {"type": "scroll", "duration_ms": 500}  # type: ignore
    dicts = [d1, d2, d3, d4, d5]
    assert len(rejected) == 8
    assert len(dicts) == 5


def test_type_is_fixed_and_optional_comes_from_the_shared_base() -> None:
    click = ScrapeClickAction("a", optional=True)
    assert click.type == "click"
    assert to_dict(click) == {"optional": True, "selector": "a", "type": "click"}
    # every action takes optional, as a dataclass and as a dict
    assert all(hasattr(a, "optional") for a in SEARCH_ACTIONS)
    d: ScrapeActionDict = {"type": "wait", "ms": 1, "optional": True}
    assert to_dict(d) == {"type": "wait", "ms": 1, "optional": True}
    for fn in (
        lambda: ScrapeWaitAction(1, None),  # type: ignore
        lambda: ScrapeWaitAction(ms=1, type="scroll"),  # type: ignore
    ):
        with pytest.raises(TypeError):
            fn()


def test_type_text_is_left_out_of_repr() -> None:
    action = ScrapeTypeAction(selector="input[name=email]", text="jane@example.com")
    assert "jane@example.com" not in repr(action)
    assert "input[name=email]" in repr(action)
    # the text is still sent
    assert to_dict(action)["text"] == "jane@example.com"


# -- deprecated -------------------------------------------------------------


def test_screenshot_actions_before_takes_the_same_list() -> None:
    shot = ScreenshotRequest(type="viewport", actions_before=SEARCH_ACTIONS)
    assert to_dict(shot)["actions_before"] == SEARCH_WIRE


def test_deprecated_action_classes_work_as_released() -> None:
    old: list[ScreenshotBeforeAction] = [
        ScreenshotWaitAction(500),
        ScreenshotWaitAction(ms=500, type="wait"),
        ScreenshotScrollAction(800, "scroll"),
    ]
    shot = ScreenshotRequest(type="viewport", actions_before=old)
    assert to_dict(shot)["actions_before"] == [
        {"type": "wait", "ms": 500},
        {"type": "wait", "ms": 500},
        {"type": "scroll", "pixels": 800},
    ]


def test_action_dicts_require_the_right_keys_at_runtime() -> None:
    # tools that validate against a TypedDict at runtime read these
    for action in get_args(ScrapeActionDict.__value__):
        assert "type" in action.__required_keys__
        assert "optional" in action.__optional_keys__
    assert ScrapeTypeActionDict.__required_keys__ == {"type", "selector", "text"}
    assert ScrapeTypeActionDict.__optional_keys__ == {"optional", "clear"}


# -- response ---------------------------------------------------------------


def test_scrape_returns_what_happened_to_each_action() -> None:
    page = make_sync(_capture([], RESULT)).scrape(URL, actions=SEARCH_ACTIONS[:5])

    assert page.actions == [
        ScrapeActionResult(type="click", status="skipped"),
        ScrapeActionResult(type="type", status="ok"),
        ScrapeActionResult(type="click", status="ok"),
        ScrapeActionResult(type="wait_for", status="failed"),
        ScrapeActionResult(type="scroll", status="not_run"),
    ]
    assert page.warnings == ["actions_incomplete"]


def test_get_scrape_result_returns_the_actions_report() -> None:
    page = make_sync(_capture([], RESULT)).get_scrape_result("job-act")

    assert page.actions is not None
    assert [a.status for a in page.actions] == ["skipped", "ok", "ok", "failed", "not_run"]


def test_wait_for_scrape_returns_the_actions_report() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/scrape/status/job-act":
            return json_response({"job_id": "job-act", "status": "done", "created_at": "t"})
        if request.url.path == "/api/scrape/result/job-act":
            return json_response(RESULT)
        raise AssertionError(request.url.path)

    page = make_sync(handler).wait_for_scrape("job-act", interval=0.001)

    assert page.actions is not None
    assert len(page.actions) == 5
    assert page.warnings == ["actions_incomplete"]


def test_a_page_without_actions_has_none() -> None:
    page = make_sync(_capture([], {"url": URL, "requested_url": URL})).scrape(URL)
    assert page.actions is None


def test_status_and_warning_literals() -> None:
    assert set(get_args(ScrapeActionStatus)) == {"ok", "failed", "skipped", "not_run"}
    assert "actions_incomplete" in get_args(ScrapeWarningCode)
