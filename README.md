# 🍮 crawlbrulee python sdk

[![pypi](https://img.shields.io/pypi/v/crawlbrulee?style=flat-square&label=pypi)](https://pypi.org/project/crawlbrulee/)
[![python](https://img.shields.io/pypi/pyversions/crawlbrulee?style=flat-square&label=python)](https://pypi.org/project/crawlbrulee/)
[![license](https://img.shields.io/pypi/l/crawlbrulee?style=flat-square&label=license)](./LICENSE)

**EU-native web scraping for AI agents & developers.**

the official python sdk for [crawlbrulee](https://crawlbrulee.com), published to PyPI as [`crawlbrulee`](https://pypi.org/project/crawlbrulee/). one call turns any url into clean markdown, screenshots, metadata and links, with per-request usage on every response. typed sync and async clients with auth and error mapping built in.

- **everything runs in the EU.** the fetch, the render, the cache and your result never leave EU servers. the proxy exit is the one hop you choose: pick an EU exit and nothing leaves at all. gdpr-aligned, with a data processing agreement.
- **output made for models.** markdown with ads, popups and cookie banners removed and the links kept, ready for the prompt. full-page screenshots can come back as tiles sized for an image model.
- **the hard parts, handled.** headless Chrome when a page needs it, rotating proxies with country selection, automatic retries, ad and cookie-banner removal, caching, background jobs and signed webhooks.
- **start free.** 750 credits, no credit card.

**get a free api key** → [dashboard.crawlbrulee.com](https://dashboard.crawlbrulee.com)

the sdk:

- fully typed (ships `py.typed`).
- sync **and** async clients (`Crawlbrulee` / `AsyncCrawlbrulee`).
- one runtime dependency: [`httpx`](https://www.python-httpx.org/).
- Python 3.12+.

this readme covers the sdk itself — the clients, the types, and the python-side ergonomics.
for how the api behaves — endpoints, parameters, and error semantics — please see our
[api docs](https://crawlbrulee.com/docs).

---

## install

```bash
pip install crawlbrulee
# or: uv add crawlbrulee
```

## quickstart

```python
from crawlbrulee import Crawlbrulee, ScrapeExtract

client = Crawlbrulee(api_key="cwbl_…")
# or read CRAWLBRULEE_API_KEY from the environment:
client = Crawlbrulee.from_env()

page = client.scrape(
    url="https://example.com",
    extract=ScrapeExtract(markdown=True, links=True),
)

print(page.page_status_code)  # what the site answered, e.g. 200 or 404
print(page.markdown)
print(len(page.links or []), "links found")
print(page.metadata.title if page.metadata else None)

# Per-request billing + routing usage rides along on every success:
if page.response_meta:
    usage = page.response_meta.usage
    print(usage.total_credit_cost, usage.engine, usage.proxy)
```

### async

the async client mirrors the sync one method-for-method:

```python
import asyncio
from crawlbrulee import AsyncCrawlbrulee


async def main() -> None:
    async with AsyncCrawlbrulee.from_env() as client:
        page = await client.scrape(url="https://example.com")
        print(page.markdown)


asyncio.run(main())
```

### configuration

| option     | default                        | description                                                                  |
| ---------- | ------------------------------ | ---------------------------------------------------------------------------- |
| `api_key`  | —                              | sent as `Authorization: Bearer …`. **required** — or use `from_env()`.       |
| `base_url` | `https://api.crawlbrulee.com`  | override the target host (local dev / staging). trailing slashes stripped.   |
| `timeout`  | `None` (no timeout)            | per-request timeout in **seconds**. a per-call `timeout=` overrides it.      |

`Crawlbrulee.from_env(**overrides)` reads the key from `CRAWLBRULEE_API_KEY` and
forwards any other option through. keys are minted in the dashboard; see
[authentication](https://crawlbrulee.com/docs/authentication) for how the api consumes them.

both clients support context managers (`with` / `async with`) and expose
`close()` / `aclose()` to release the connection pool.

---

## request inputs

top-level request fields are plain keyword arguments. nested structures are typed
dataclasses (importable from `crawlbrulee`) — or plain `dict`s, if you prefer:

```python
from crawlbrulee import ScrapeCleanup, ScrapeExtract, ScreenshotRequest

client.scrape(
    url="https://news.example.com/article-1",
    extract=ScrapeExtract(
        markdown=True,
        metadata=True,
        links=True,
        screenshot=ScreenshotRequest(type="full_page", device_mode="desktop"),
    ),
    # Shapes every output: markdown, cleaned_html, raw_html, metadata, links,
    # images, elements, the screenshot and the pdf. Runs before any actions.
    cleanup=ScrapeCleanup(
        ads_and_popups=True,
        exclude_selectors=["nav", "footer"],
    ),
    require_js=True,
    proxy="advanced",
    cache={"max_age": 3600},  # dataclass or dict, your call
    location={"country": "US"},
)
```

`None`-valued options are omitted from the request entirely, so the server's
defaults apply.

**notes:**

- **`proxy` defaults to `auto`** when omitted. we start with the lightest way to
  get the page and step up our effort on our own when a site needs more: a
  stronger proxy, a real browser, or both. billed at the delivered tier. pass
  `"basic"` or `"advanced"` to pin a tier. `require_js=True` goes straight to a
  browser; without it, a page that needs one still gets one. see
  [proxies & location](https://crawlbrulee.com/docs/proxies) for what each tier does.
- **screenshots.** in rare cases a screenshot can't be captured; when you also requested
  other outputs, those still arrive and the screenshot is simply left out, so
  `page.screenshot` is `None` — guard for it (`page.screenshot and page.screenshot.url`).
  the `url` of the screenshot and of every slice is a signed link that expires 24 hours
  after the scrape, so download the image and keep the file, not the link.
  a screenshot-**only** request that can't deliver fails instead — `422`
  `unsupported_screenshot_output` when the content type can't be screenshotted, `500` on
  a capture failure — and isn't billed. an async job like that ends `failed`, also not
  billed (see [`get_scrape_result`](#scraping)). custom `viewport.width`/`height` are
  integers in `[16, 10000]` and `device_scale_factor` is in `[1, 3]` (fractional
  allowed); out-of-range values are rejected with a `400`. set `color_scheme="dark"` to
  ask the site for its dark theme (see [dark mode](#dark-mode)). full capture options:
  [screenshots](https://crawlbrulee.com/docs/scrape/screenshots).
- **`extract.images`** urls preserve their query string and resolve document-relative
  `src`s against the full page url (browser parity) — the same rules as `links`.
  every extract field is documented under
  [extraction](https://crawlbrulee.com/docs/scrape/extraction).

for the complete request contract — every field, its defaults, and its constraints — see the
[scrape endpoint](https://crawlbrulee.com/docs/scrape) reference.

---

## api reference

every method returns a typed dataclass and accepts a per-call `timeout=` (seconds).

### scraping

| method | description |
| --- | --- |
| `scrape(url, **opts)` | scrape a url synchronously; blocks until done. |
| `scrape_async(url, **opts)` | submit a background job; returns `{ job_id }` immediately. |
| `get_scrape_status(job_id)` | current job state — `pending` / `running` / `done` / `failed`. |
| `get_scrape_result(job_id)` | result of a completed job (raises if not finished). |
| `wait_for_scrape(job_id, interval=2.0, timeout=300.0)` | poll until terminal, then return the result. |

```python
job = client.scrape_async(url="https://example.com")
page = client.wait_for_scrape(job.job_id, interval=2.0, timeout=300.0)
```

`wait_for_scrape` raises a `JobFailedError` if the job fails (its `message` is the job's
`error_msg`, its `failure_type` the job's `error`), or a `CrawlbruleeError` with
`error_name="request_timeout"` if the wait expires (`timeout=0` waits
forever). the job lifecycle itself — states, retention, and when to prefer async over
sync — is documented under [async scrape](https://crawlbrulee.com/docs/scrape/async).

a job that asked only for a screenshot, only for a pdf, or for both and nothing else, and
got no capture, ends `failed` and is not billed. its status says `failed`, and
`get_scrape_result` raises: `ValidationError` (`422` `unsupported_screenshot_output` or
`unsupported_pdf_output`) when the page's content type can't be captured, or a
`JobFailedError` (`400`, `error_name="job_failed"`) otherwise. a job that got its
capture completes as usual.

when a job is `failed`, its status's `error` says why and `error_msg` says what went
wrong and what to do, in words:

| `error` | meaning |
| --- | --- |
| `"queue_timeout"` | the job waited too long to start, so it was not run. not billed. submit it again when fewer jobs are waiting. |
| `"insufficient_credits"` | your account didn't have enough credits left when the job was about to start, so it was not run. not billed. |
| `"scrape_failed"` | any other failure. |

more values may come later: treat one you don't know as `"scrape_failed"`. reading a
failed job's result raises `JobFailedError` with the same value in `failure_type`.

when your account already has as many jobs waiting to start as it may hold,
`scrape_async` raises `QueueFullError` (`429`, `queue_full`, with the limit in
`max_waiting_jobs`). nothing was created or billed. wait for some of your jobs to
start, then submit again: retrying at once won't help.

a job's status and result are available for 24 hours after you submit it. after that,
`get_scrape_status` and `get_scrape_result` raise `NotFoundError`, the same as for an
unknown `job_id`. screenshot links in the result expire at the same moment, however
late you fetch it.

#### the scrape response

a successful `scrape` / `get_scrape_result` returns a `ScrapeResponse`:

- `url` — the url that was actually scraped, after any redirects, in normalized
  form — the base that `links`, `images`, and `internal` labels are computed against.
- `requested_url` — the url you requested, echoed verbatim — before any redirects.
- `page_status_code` — the http status the target site answered with for the final page,
  after redirects (in the browser: the main document, not images or scripts). see
  [a 404 page is a result](#a-404-page-is-a-result) below. `None` on an older api version
  that does not send it.
- `metadata` — extracted page metadata (`title`, `description`, OG/Twitter
  tags, …), present when `extract.metadata` is on (the default).
- `elements` — the values you asked for in `extract.elements`, under the same names.
  see [reading parts of the page](#reading-parts-of-the-page).
- `pdf` — the pdf of the page, when `extract.pdf` asked for one and it could be made: a
  signed `url` and its size in `bytes`. see [pdf](#pdf).
- `response_meta.usage` — per-request billing + routing usage. the parts always add up:
  `total_credit_cost == engine_credit_cost * proxy_multiplier + screenshot_slicing_credit_cost + zero_data_retention_credit_cost`.
  - `total_credit_cost` — credits charged for this request. `0` when nothing is billed: a
    page whose status is not billed, or a cache hit (a cache hit that cuts new screenshot
    slices still costs the `1` slicing add-on).
  - `engine_credit_cost` — the engine base, before the proxy multiplier: `1` for `http`,
    `3` for `browser`, `5` for `screenshot`, `0` for `cache`. also `0` when the page is
    not billed.
  - `proxy_multiplier` — `1` for `basic`, `5` for `advanced`. reported even when the
    engine cost is `0`.
  - `screenshot_slicing_credit_cost` — `1` when the screenshot was cut into slices on this
    request (a flat +1, outside the proxy multiplier, however many slices), else `0`.
  - `zero_data_retention_credit_cost` — `1` when `zero_data_retention` added its credit, else `0`.
    `None` on an older api version.
  - `engine` — the delivered billing base: `"http"`, `"browser"`, `"screenshot"`,
    or `"cache"`. use `engine == "cache"` to identify a cache hit.
  - `proxy` — the proxy tier that actually ran: `"basic"` or `"advanced"` (the
    **resolved** tier — `"auto"` is decided server-side and is never echoed
    here).
- `warnings` — a list of stable string codes flagging something worth noting on an
  otherwise-successful scrape. an output hit a cap and was truncated —
  loudly, never silently — so the payload is partial but still usable:
  - `screenshot_truncated` — a long page exceeded the scrolling-screenshot height cap.
  - `links_truncated` — the page had more than 30 000 links.
  - `inline_images_truncated` — the page had more than 10 000 inline images.
  - `raw_html_truncated` — the serialized body html exceeded 10 000 000 characters.
  - `elements_truncated` — at least one `elements` value hit a limit.
  - `pdf_single_page_overflow` — a `single_page` pdf was taller than 15 000 px, so it goes
    on over more pages.

  or one section's extraction failed, so that field comes back omitted or empty while the
  rest of the scrape succeeds — which is how you tell "the page had none" from "we
  couldn't read them":
  - `links_unavailable` — link extraction failed.
  - `inline_images_unavailable` — image extraction failed.
  - `metadata_unavailable` — metadata extraction failed.
  - `screenshot_unavailable` — a screenshot was asked for, but the page came back from the
    `http` engine without one.
  - `pdf_unavailable` — a pdf was asked for, but the page came back without one.

  one more code is about what the request sent, not about the page:
  - `custom_user_agent` — the request set its own `User-Agent` header; this can lower the
    success rate.

  and one is about [actions](#actions):
  - `actions_incomplete` — at least one action failed or never ran. `page.actions` says
    which.

  `metadata_truncated` is retired and no longer sent. it can still show up on results
  stored before that change.

  the page body has no such code: if it can't be extracted the scrape fails outright
  rather than returning a hollow `200`, and isn't billed.

  safe to switch on — the `ScrapeWarningCode` literal gives you the known set, while the
  field itself stays `list[str]` so a code added later still deserializes. warnings are
  stored with the result, so cache hits and async result fetches report them too,
  filtered to the outputs you asked for.
- `unsupported_fields` — if you request an extract that doesn't apply to the content type
  (e.g. `elements` of a JSON page), that field name comes back here and the rest of your payload is
  still returned.

```python
page = client.scrape(url="https://example.com")
if page.response_meta and page.response_meta.usage.engine == "cache":
    print("served from cache —", page.response_meta.usage.total_credit_cost, "credits")
```

#### a 404 page is a result

if the site really served a page, you get it back — whatever its status. a `404`, `410`,
`401`, `403` (when it is not a bot block), `451` or `503` page comes back as a normal
`ScrapeResponse` with its content, and `page_status_code` tells you what the site said.
the sdk does not raise for it, so check the status yourself when it matters to you:

```python
page = client.scrape(url="https://example.com/old-post")
if page.page_status_code and page.page_status_code >= 400:
    print("the site answered", page.page_status_code)
```

billing follows `page_status_code`: `2xx` and `4xx` pages are billed, except `403`, `407`,
`408`, `429`, `444` and `451`. `5xx` pages are never billed. a page that is not billed has every
cost part at `0`. errors (below) are never billed.

the sdk raises when we could not return the page — for example
`TargetUnreachableError` when the site could not be reached, or `AntibotBlockedError`
when a bot check blocked us. see [errors](#errors).

### sharing options between calls

the keyword arguments of `scrape`, `scrape_async` and `map` are also types:
`ScrapeOptions`, `ScrapeAsyncOptions` and `MapOptions`. keep the ones you reuse in a dict:

```python
from crawlbrulee import ScrapeOptions

shared: ScrapeOptions = {"require_js": True, "location": {"country": "US"}}

client.scrape("https://example.com", **shared)
client.scrape("https://example.com/about", **shared)
```

### actions

`actions` is a list of things to do on the page, in order, before we read it: wait,
scroll, wait for an element, hover, click, type text into a field and select an option of
a dropdown. every output, the screenshot and the pdf included, shows the page as the
actions left it.

```python
from crawlbrulee import (
    ScrapeClickAction,
    ScrapeExtract,
    ScrapeScrollToAction,
    ScrapeTypeAction,
    ScrapeWaitForAction,
    ScreenshotRequest,
)

page = client.scrape(
    url="https://shop.example.com/books/",
    actions=[
        ScrapeClickAction(selector="button.close-newsletter", optional=True),
        ScrapeTypeAction(selector="input[name=q]", text="night garden"),
        ScrapeClickAction(selector="form.search button"),
        ScrapeWaitForAction(selector="article.book"),
        ScrapeScrollToAction(to="bottom"),
    ],
    extract=ScrapeExtract(markdown=True, screenshot=ScreenshotRequest(type="full_page")),
)

page.actions  # [ScrapeActionResult(type='click', status='skipped'), ...]
page.warnings  # ['actions_incomplete'] when an action failed or never ran
```

there is one dataclass per action: `ScrapeWaitAction`, `ScrapeScrollByAction` (by
`pixels`) or `ScrapeScrollToAction` (`to` an edge or an element), `ScrapeWaitForAction`,
`ScrapeHoverElementAction` or `ScrapeHoverPointAction` (`x` and `y`), `ScrapeClickAction`,
`ScrapeTypeAction`, and `ScrapeSelectByValueAction` or `ScrapeSelectByLabelAction`. every
one takes `optional`. a plain dict works in place of any of them, for example
`{"type": "click", "selector": "form.search button"}` (typed as `ScrapeActionDict`). if
you build the list first and pass it in later, annotate it as `ScrapeActions` so type
checkers accept it.

- up to 12 actions, and 60 s for the whole list, waits, scroll durations and typing
  included.
- a list with an action that does something runs in a browser, so it is billed as a
  browser scrape, and it never reads from or writes to the cache. the actions themselves
  cost no extra credits.
- the actions run after `cleanup`, so with `ads_and_popups` on (the default), ads, popups
  and cookie banners are already gone. a popup that opens later can still be in the way of
  a click: click its close button first. an element you remove with
  `cleanup.exclude_selectors` can't be clicked.
- an action that fails stops the list. the page still comes back as it is then, billed as
  usual, with the `actions_incomplete` warning, and `page.actions` reports `ok`, `failed`,
  `skipped` or `not_run` for each action. mark an action `optional=True` to go on past it.
- a click (or a type or select whose page sends the form) that loads a new page is
  followed: you get that page, and the rest of the list runs there. a click that opens a
  new tab is ignored.
- if a try fails and we try again, the actions run again from the start. don't use them
  for anything that must happen only once, such as an order.
- `ScrapeTypeAction` fails on anything you can't type into, and on a password field.
- a request that types has a lower rate limit of its own.

`extract.screenshot.actions_before` takes the same list but is deprecated and will be
removed on 2027-02-01. see [actions](https://crawlbrulee.com/docs/scrape/actions).

### reading parts of the page

`extract.elements` reads named values from the page by CSS selector. each name is yours to
pick. a plain selector string returns the text of the first match. a `ScrapeElementSpec`
can return html or an attribute, every match (`all=True`), or an object per match
(`fields`, read inside that match; `:scope` reads the match itself). it costs no extra credits.

```python
from crawlbrulee import ScrapeElementSpec, ScrapeExtract

page = client.scrape(
    url="https://shop.example.com/books/",
    extract=ScrapeExtract(
        elements={
            "heading": "h1",
            "books": ScrapeElementSpec(
                selector="article.book",
                all=True,
                fields={
                    "title": ScrapeElementSpec(
                        selector="h3 a", output="attribute", attribute="title"
                    ),
                    "price": ".price",
                },
            ),
        }
    ),
)
print(page.elements)
# {'heading': 'Books',
#  'books': [{'title': 'The Night Garden', 'price': '€18.90'}, ...]}
```

a name with no match is `None` (`[]` with `all=True`). a plain dict with the same keys
works in place of a `ScrapeElementSpec`, for example
`{"selector": "h3 a", "output": "attribute", "attribute": "title"}` (typed as
`ScrapeElementSpecDict`). if you build the map first and pass it in later, annotate it
as `ScrapeElements` (`specs: ScrapeElements = {"title": {"selector": "h1"}}`) so type
checkers accept it. limits and selector rules: see
[targeted extraction](https://crawlbrulee.com/docs/scrape/targeted-extraction).

### pdf

`extract.pdf` saves the page as a pdf: a real document with selectable text and working
links, backgrounds printed, and no header or footer added. `PdfRequest()` takes every
default. it costs what a screenshot costs, and a pdf and a screenshot in one request are
billed once.

```python
from crawlbrulee import PdfRequest, ScrapeExtract

page = client.scrape(
    url="https://example.com/report",
    extract=ScrapeExtract(
        markdown=False,
        metadata=False,
        pdf=PdfRequest(paper="letter", landscape=True),  # or PdfRequest() for every default
    ),
)
if page.pdf:
    print(page.pdf.url)  # signed link, expires 24 hours after the scrape
    print(page.pdf.bytes)  # size of the file
```

the options are `layout` (`"pages"`, the default, on sheets of paper, or `"single_page"`,
one tall page up to 15 000 px), `paper` (`"a4"`, the default, or `"letter"`) and
`landscape` (both only with `"pages"`), and `media` (`"screen"`, the default, or
`"print"`, the site's own print style). a plain dict works too:
`extract={"pdf": {}}`.

- the `url` is a signed link that expires 24 hours after the scrape, like a screenshot
  link. download the file and keep it, not the link.
- when the pdf can't be made, `page.pdf` is `None`, `warnings` carries `pdf_unavailable`,
  and the rest of the scrape still comes back. the request then costs what it costs
  without the pdf.
- a pdf-only request, like the one above, turns every other format off. if its content
  type can't be made into a pdf, it raises `ValidationError` (`422`
  `unsupported_pdf_output`), not billed. an async pdf-only job in that case, or one that
  got no pdf, ends `failed` and is not billed (see [`get_scrape_result`](#scraping)).
- a cached copy of the page answers only when it has a pdf made with the same settings.
  `cache={"max_age": 0}` always makes a new one.

### dark mode

set `color_scheme="dark"` on the screenshot to ask the site for its dark theme. a site
without one looks the same as with `"light"`, the default. it costs no extra credits.

```python
from crawlbrulee import PdfRequest, ScrapeExtract, ScreenshotRequest

page = client.scrape(
    url="https://example.com",
    extract=ScrapeExtract(
        screenshot=ScreenshotRequest(type="full_page", color_scheme="dark"),
        pdf=PdfRequest(),  # the pdf shows the dark theme too
    ),
)
```

a pdf in the same request is made from the same page, so it is dark too. a pdf on its own
is made with the light theme: the pdf has no color setting of its own.

### zero data retention

pass `zero_data_retention=True` to `scrape`, `scrape_async` or `map` (sync and async client) to keep the result out of the shared cache. anything stored to deliver it is kept for 24 hours, then deleted. it adds 1 credit and must be enabled for your organization. see [zero data retention](https://crawlbrulee.com/docs/zero-data-retention).

```python
page = client.scrape(url="https://example.com", zero_data_retention=True)
print(page.response_meta.usage.zero_data_retention_credit_cost)  # 1
```

if it is not enabled, the sdk raises `ZeroDataRetentionNotEnabledError` (`403`, not billed).

### priority

pass `priority="high"` to `scrape` or `map` (sync and async client) when no concurrency
slot may be free, for example when you run async jobs at your account's maximum
concurrency. the default, `"normal"`, then fails at once with `UsageAllocationError`
(`429`, `reason == "concurrency_limit"`). `"high"` waits up to 30 seconds for a free slot,
ahead of your waiting async jobs, instead. same price. if no slot frees up in 30 seconds,
it fails the same way. a `"high"` call can take up to 30 seconds longer, so give a
`timeout` you set that much more room. `scrape_async` doesn't take it: a background job
waits its turn. see [priority](https://crawlbrulee.com/docs/rate-limits#priority).

```python
page = client.scrape(url="https://example.com", priority="high")
```

### headers and cookies

pass `headers` and `cookies` to `scrape` or `scrape_async` (sync and async client) to send
your own http headers and cookies to the site, for example an api key or a fixed `User-Agent`
that a site has on its allowlist.

```python
from crawlbrulee import ScrapeCookie

page = client.scrape(
    url="https://app.example.com/orders",
    headers={"Authorization": "Bearer …", "X-Tenant-Id": "acme"},
    cookies=[ScrapeCookie(name="session_id", value="a1b2c3")],
)
```

- headers go only to the origin of `url` (same scheme, host and port), or to its https
  version when `url` is http, and not on a redirect to another origin. cookies go only to
  the host of `url`.
- a request with headers or cookies **never reads from or writes to the cache**, so every
  call is a fresh scrape. it costs the same as any fresh scrape, with no extra fee.
- on a plain `http://` url they travel unencrypted.
- your own `User-Agent` can lower the success rate, and the response then carries the
  `custom_user_agent` warning. never put secrets in the `User-Agent`.
- a header that can't be set here (for example `Cookie`, or `Accept-Language`: use
  `location.locale`) raises `ValidationError` with a message that names it.

a plain dict works in place of a `ScrapeCookie`, for example
`{"name": "session_id", "value": "a1b2c3"}` (typed as `ScrapeCookieDict`). if you build the
list first and pass it in later, annotate it as `ScrapeCookies` so type checkers accept it.
limits and rules: see [headers and cookies](https://crawlbrulee.com/docs/scrape/custom-headers-and-cookies).

### mapping

a map lists a site's links from its sitemaps, plus the links on its home page. a plain
map reads the site's top sitemap files and two levels of nested ones, and returns its
pages.

```python
result = client.map(
    url="https://example.com",
    sitemap_only=False,
    types={"internal": True, "external": False},
    max_results=5_000,
    page=1,
    limit=1_000,
)
for link in result.links:
    # type: "page", "sitemap" or "sitemap_index"; lastmod: UTC, or None
    print(link.url, link.type, link.lastmod)
print(result.response_meta.pagination.total_pages, "pages of results")
usage = result.response_meta.usage
print(usage.total_credit_cost, "credits", "(cache hit)" if usage.engine == "cache" else "")
```

every argument is optional. leave one out and the server's default applies; the sdk
never sends one of its own.

- `max_results`: the most entries the map finds, default **5000** (maximum 100000). it
  counts only the kind you ask for in `entries`.
- `limit`: the page size, default **5000** (maximum 10000).
- `entries`: `"pages"` (the default), `"sitemaps"` (sitemap files, of type `"sitemap"` or
  `"sitemap_index"`) or `"all"` (both).
- `sitemap_url`: start from this sitemap file instead of the site's own top sitemap
  files. it must be on the same site as `url`, or on a host the site's robots.txt
  names, such as a CDN.
- `depth`: how many levels of nested sitemaps to follow: `0` to `3`, default `3`. the sdk
  passes the number through; a higher value raises `ValidationError`. `depth=1` with
  `entries="sitemaps"` lists the site's top sitemap files and every file they list, in one
  call. to go deeper, read a listed file with `sitemap_url`, or ask with a higher depth.
- `modified_since`: a date such as `"2026-11-01"` (the start of that day in UTC), or an
  ISO 8601 date and time with a zone, such as `"2026-11-01T08:00:00+01:00"`. only entries whose `lastmod` is at or after it come back, so
  an entry with no `lastmod` is left out. every sitemap file is read whatever its own
  `lastmod`, and each entry returned, a page or a sitemap file, is judged by its own
  `lastmod`: with `entries="sitemaps"`, a file comes back when its own `lastmod` matches,
  not when a page in it does, so ask with `entries="pages"` to find the pages that changed.
  such a map is always fresh, so `cache.max_age` does nothing. see
  [find what changed since a date](https://crawlbrulee.com/docs/map/sitemaps#find-what-changed-since-a-date).
- `max_urls` and `truncation.total_before_max_urls` are the old names of `max_results` and
  `truncation.total_before_max_results`. they still work and always match the new ones,
  and the api removes them on 2027-02-01. when you send both, only `max_results` is used.

every link has `url`, `type` and `lastmod`. `type` is `"page"`, `"sitemap"` or
`"sitemap_index"`. a `"sitemap_index"` is a sitemap file that this map found to be a
sitemap index (a file that lists other sitemap files), whether it read all of it, part of
it, or only its start; it can also be in `unread_sitemaps` when the map did not read all
of it. any other sitemap file is a `"sitemap"`: one that lists pages, or one whose kind the
map did not learn (past `depth`, or it could not be read). you can read either kind with
`sitemap_url` in another call (on another site, only when the site's robots.txt names its
host). a link found on the home
page is a `"page"` with `lastmod` `None`. the site root is listed only when a sitemap lists
it. a map with `modified_since` or `sitemap_url` never adds home page links. returned
urls are normalized, matching the `url` that `scrape` returns.

`max_results` is a crawl budget, not a slice taken at the end: discovery stops as soon as
that many entries are found, so a smaller value is a faster, lighter map. a map that hit
the budget has `response_capped` still `False`. the signal that the site has more is
`discovery_cap_reason`:

```python
t = result.response_meta.truncation
if t.discovery_cap_reason == "max_results":
    print("more pages exist: ask again with a higher max_results")
elif t.discovery_cap_reason == "unread_files":
    # a sitemap file could not be read whole this time. asking again later can return more.
    print("some sitemap files could not be read: try again later")
elif t.discovery_capped:
    # "depth", "time", "file_budget" or "file_size": try the files the map did not
    # read whole with sitemap_url, in more calls
    print("discovery stopped early:", t.discovery_cap_reason, t.unread_sitemaps)
```

`result.response_meta` carries map usage (`total_credit_cost`, `engine_credit_cost`,
`proxy_multiplier`, `zero_data_retention_credit_cost`, billed `engine`, resolved `proxy`) alongside
the `pagination` and `truncation` blocks. a map has no `page_status_code` and no slicing cost.
an empty map is free when the site answered only with statuses we don't bill (a `5xx`, for example), or not at all.
when the site answers `429` for the file in `sitemap_url`, for its robots.txt or for one
of its top sitemap files, the map raises
`RateLimitError` and is not billed. `truncation` has:

| field | meaning |
| --- | --- |
| `storage_capped` | the map found more than 100000 urls, the most one map holds, so some were left out. |
| `response_capped` | more links were eligible than `max_results`, so the list was trimmed. normally only true when home-page links pushed the total past it. |
| `total_before_max_results` | links found before `max_results` was applied. |
| `total_detected_before_storage_cap` | urls found, before the 100000-url limit of one map. |
| `discovery_capped` | discovery stopped before reading every sitemap file it found — the site has more pages than this map lists. |
| `sitemaps_skipped` | how many sitemap files were skipped or only partly read. |
| `unread_sitemaps` | the sitemap files this map knew about but did not read whole (up to 1000). read each one with `sitemap_url` in another call, except a file that says it is over the size limit: no call reads that one. empty when every file was read. |
| `discovery_cap_reason` | which limit stopped discovery first, or `None`: `max_results` (ask again with a higher one), `depth` (there are files past the `depth` you asked for: the answer to your `depth`, not a fault; read them with `sitemap_url`, or ask with a higher depth), `time`, `file_budget`, `file_size` (a sitemap file was too large: a file of pages that turns out too large while it is read gives the links in its first part; a file that says up front that it is over the size limit, or any other file that turns out too large, gives nothing and is in `unread_sitemaps`) or `unread_files` (a file could not be read whole this time; when its download broke off, the links received before the break are returned and the file is in `unread_sitemaps`; asking again later can return more). |

against an older server, the fields it predates come back as their defaults (`False`,
`0`, `[]`, `None`, and `"page"` for a link's `type`) rather than raising. see the
[map endpoint](https://crawlbrulee.com/docs/map) for discovery rules and pagination
semantics.

the async **status** response (`get_scrape_status`) also gains a `response_meta.usage`
once the job is `done`:

```python
status = client.get_scrape_status(job_id)
if status.status == "done" and status.response_meta:
    print("job cost", status.response_meta.usage.total_credit_cost, "credits")
```

#### a large site, in several calls

a very large or deep site is mapped in several calls: list its sitemap files with
`depth=1` and `entries="sitemaps"`. then read each link of type `"sitemap"` with
`sitemap_url`, plus each `"sitemap_index"` link that is also in `unread_sitemaps` (an index
this map read only in part). the files of an index read whole are already in
your list. a listed file shows as `"sitemap"` until a map opens it,
even when it is a sitemap index itself; reading it then follows its own files, and its own
`unread_sitemaps` names the files to read next. the full walk-through is in
[map a very large or deep site in several calls](https://crawlbrulee.com/docs/map/sitemaps#map-a-very-large-or-deep-site-in-several-calls).

```python
tree = client.map(url="https://example.com", depth=1, entries="sitemaps")

unread = set(tree.response_meta.truncation.unread_sitemaps)
to_read = [
    link
    for link in tree.links
    if link.type == "sitemap" or (link.type == "sitemap_index" and link.url in unread)
]

for file in to_read:
    part = client.map(url="https://example.com", sitemap_url=file.url)
    print(len(part.links), part.response_meta.truncation.unread_sitemaps)
```

### account

| method | description |
| --- | --- |
| `usage()` | current billing-cycle snapshot — credits, quota %, concurrency, reset time. |
| `whoami()` | organization + token identity behind the api key. |

what a call costs, and how credits are counted, is documented under
[credits & pricing](https://crawlbrulee.com/docs/credits-and-pricing).

---

## webhooks

if you configure a webhook endpoint, the api POSTs a `scrape.complete` delivery
when an async scrape job reaches a terminal state. each delivery is signed with
HMAC-SHA256 in the `X-Cwbl-Signature` header (`t=<unix_seconds>,v1=<hex>`), over
the `{timestamp}.{raw_body}` payload.

the delivery contract and payload shape live under
[webhooks](https://crawlbrulee.com/docs/scrape/webhooks); the signature scheme is specified in
[webhook verification](https://crawlbrulee.com/docs/webhook-verification). what follows is how
this sdk helps you consume them.


### triggering a webhook

pass `webhook=` to `scrape_async` to tell the api where to deliver the
`scrape.complete` POST for that job. this is **async-only** — the sync `scrape()`
response *is* the result, so it has no `webhook` parameter.

```python
from crawlbrulee import Crawlbrulee, ScrapeWebhook

client = Crawlbrulee.from_env()

job = client.scrape_async(
    url="https://example.com",
    webhook=ScrapeWebhook(
        url="https://your-app.example.com/webhooks/crawlbrulee",  # HTTPS in production
        metadata={"order_id": "abc-123"},  # optional, dict or omit
    ),
)
# or pass a plain dict:
# webhook={"url": "https://your-app.example.com/webhooks/crawlbrulee"}
```

- `url` — http/https endpoint (max 2048 chars). **https is required in production.**
- `metadata` — opaque metadata object, echoed back verbatim in the webhook
  payload's `data.metadata` (max 2048 bytes serialized). use it to route
  deliveries without keeping your own `job_id` mapping.

the delivered `scrape.complete` payload carries the echoed object on
`data.metadata`. when `data.status` is `"success"` it also carries
`data.page_status_code` (what the site answered — a `404` page is a successful job) and
`data.response_meta.usage` (the same usage fields as a scrape) for the finished job:

```python
webhook = ScrapeCompleteWebhook(...)  # parsed from the delivery (see below)
print(webhook.data.metadata)  # {"order_id": "abc-123"}
print(webhook.data.page_status_code)  # e.g. 200 or 404
if webhook.data.response_meta:
    print("job cost", webhook.data.response_meta.usage.total_credit_cost, "credits")
```

deliveries are signed with your **organization** webhook secret (configured in the
dashboard under account → webhooks); there is no per-request secret. verify and
consume them as shown below.

**verify the signature first**, using the **raw** request body (the exact bytes
you received — not re-serialized json). `verify_webhook_signature` is pure crypto
(no network, no extra dependency) and **returns** a result instead of raising, so
a forged or replayed delivery is normal control flow:

```python
import json
from fastapi import FastAPI, Request, Response
from crawlbrulee import Crawlbrulee, verify_webhook_signature

app = FastAPI()
client = Crawlbrulee.from_env()
WEBHOOK_SECRET = "whsec_…"  # your current signing secret


@app.post("/webhooks/crawlbrulee")
async def crawlbrulee_webhook(request: Request) -> Response:
    raw = await request.body()  # raw bytes — do NOT re-encode the parsed JSON
    result = verify_webhook_signature(
        payload=raw,
        headers=request.headers,  # case-insensitive lookup
        secret=WEBHOOK_SECRET,
    )
    if not result.verified:
        return Response(status_code=400)  # result.reason explains why

    webhook = json.loads(raw)
    page = client.fetch_scrape_result_from_webhook(webhook)
    print(page.markdown)
    return Response(status_code=200)
```

(in Flask, the equivalent is `request.get_data()` for the raw body and
`request.headers` for the lookup.)

`fetch_scrape_result_from_webhook(webhook)` accepts the parsed webhook as either
the decoded `dict` or a `ScrapeCompleteWebhook` dataclass. on a `success` job it
fetches the result via `get_scrape_result`; on `failed` it raises a
`JobFailedError` with the job's `error_msg` as its message and `error` as its
`failure_type`, and on
`cancelled` it raises indicating cancellation.

**secret rotation.** during a rotation grace window the api also sends an
`X-Cwbl-Signature-Rotated` header signed with the *previous* secret. keep passing
your current secret — `verify_webhook_signature` checks the primary header first,
then the rotated one, and reports which matched via `result.signed_with`
(`"primary"` or `"rotated"`).

**replay protection** is on by default: deliveries whose timestamp differs from
now by more than `tolerance_seconds` (default `300`) are rejected with
`reason="timestamp_out_of_tolerance"`. pass `tolerance_seconds=0` to disable it.

---

## errors

every failure raised by the sdk subclasses `CrawlbruleeError`:

| class | when |
| --- | --- |
| `AuthenticationError` | 401 / 403 (missing, invalid, or unauthorized key). a 401 or 403 *page* from the target site is not an error — it comes back with `page_status_code`. |
| `AntibotBlockedError` | 403 `antibot_blocked` — the target site's bot protection blocked us. not a key problem. |
| `TooManyRedirectsError` | 422 `too_many_redirects` — the target site redirected in a loop. not a bad request; retrying rarely helps. |
| `PageTooLargeError` | 422 `page_too_large` — the page's html was too large to process. terminal; do not retry it. |
| `RateLimitError` | 429. exposes `retry_after_ms` and `limited_by` when provided. |
| `QueueFullError` | 429 `queue_full` on `scrape_async`: your account already has as many jobs waiting to start as it may hold. exposes `max_waiting_jobs`. not a `RateLimitError`: wait for jobs to start, then submit again. |
| `JobFailedError` | an async job ended `failed`. exposes `failure_type` (`queue_timeout`, `insufficient_credits`, `scrape_failed`). |
| `UsageAllocationError` | plan limit hit. exposes `reason` and `usage`. |
| `ValidationError` | bad request (`invalid_url`, `url_too_long`, `blocked_url`, …). |
| `NotFoundError` | 404 for one of the api's own resources (e.g. an unknown async `job_id`, or one submitted more than 24 hours ago). never a target page — a 404 page is a result. |
| `TargetUnreachableError` | 502 `target_unreachable` — we could not reach the target site at all. not billed; retrying may help. |
| `ZeroDataRetentionNotEnabledError` | 403 `zero_data_retention_not_enabled` — the request sent `zero_data_retention=True` but it is not enabled for your organization. not billed. |
| `ServiceUnavailableError` | 503 (`service_unavailable`). transient infrastructure failure on our side — retry it. |
| `TransportError` | network failure, timeout, or non-json response. |
| `CrawlbruleeError` | base class — any other api error. always has `status`, `error_name`, `message`. |

```python
import time
from crawlbrulee import (
    Crawlbrulee,
    RateLimitError,
    ServiceUnavailableError,
    TargetUnreachableError,
    UsageAllocationError,
)

client = Crawlbrulee.from_env()
try:
    client.scrape(url="https://example.com")
except RateLimitError as err:
    time.sleep((err.retry_after_ms or 1000) / 1000)
    # retry…
except ServiceUnavailableError:
    time.sleep(1)
    # retry with backoff — nothing about the request needs changing
except TargetUnreachableError:
    # no page came back and nothing was billed. the site may be down for a moment —
    # try again later
    ...
except UsageAllocationError as err:
    print("Plan limit hit:", err.reason, err.usage)
```

**`AntibotBlockedError` is not an auth problem either.** a `403` carrying `antibot_blocked`
means the *target site* blocked the request, not that your key was rejected. retrying the same
request rarely helps — use a higher proxy tier (`proxy="advanced"`) or skip the site. both
`scrape` and `map` can return it. only a `403` with an unrecognized name still falls back to
`AuthenticationError`.

**`TooManyRedirectsError` is the target's doing too.** a `422` carrying `too_many_redirects`
means the site redirected the request in a loop, or through more hops than the api follows. it
is not a `ValidationError`, because nothing about your request was wrong. retrying rarely helps.
both `scrape` and `map` can return it.

**a `422` `unsupported_screenshot_output` or `unsupported_pdf_output` is a
`ValidationError`.** the request asked only for a screenshot, or only for a pdf, and the
content type can't be made into one. a request with only a screenshot and a pdf gets
`unsupported_screenshot_output`. ask for another format too to get the rest of the page.
not billed. an async job like that ends `failed`, and reading its result raises the same
`422`.

**`PageTooLargeError` is about the page, not the request.** a `422` carrying `page_too_large`
means the page's html was too large to process. it is not a `ValidationError`, because nothing
about your request was wrong. it is terminal: the same url will fail the same way, so do not
retry it — scrape a smaller page instead. `scrape` returns it; `map` does not.

**`TargetUnreachableError` means there was no page.** a `502` carrying `target_unreachable`
means we could not reach the target site at all — for example it timed out or its tls
certificate was bad. the message is always "Could not reach the target site." and there are
no `details`. it is never billed, and retrying may help, since the site may only be down for
a moment. the sdk does not retry it for you (it never retries on its own). both `scrape` and
`map` can raise it; an async job that hits it ends `failed`. do not count on it for a domain
that does not exist: that can also come back as a `500`. it is different from a page error —
a page the site served, even a `5xx` page, is a result with `page_status_code`.

**`ServiceUnavailableError` is not an auth problem.** a `503` means a piece of our
infrastructure failed while handling your request — the request never reached a verdict
about your key or your page. it is transient and retryable, and **not** a reason to rotate
an api key. a key that is genuinely unknown or expired still comes back as a `401`
`invalid_credentials` (an `AuthenticationError`), which is the only failure worth
re-checking your credentials over.

for exhaustive branching, switch on `err.error_name`. the api docs carry the canonical
[error reference](https://crawlbrulee.com/docs/errors) — every `error_name`, what causes it,
and how to recover.

---

## timeouts

per-call `timeout=` is in **seconds** and overrides the constructor `timeout`; the default
is `None`, so a request has **no ceiling** and a slow page can hang indefinitely — pass
`timeout=` when you need one. a request that exceeds it raises a `TransportError` with
`error_name="request_timeout"`. with the async client, standard asyncio cancellation
applies — cancelling the awaiting task cancels the in-flight request.

(note `wait_for_scrape(timeout=…)` is different — that's the overall polling budget for a
job, not an http timeout.)

---

## notes on the wire format

the sdk mirrors the api's json shapes faithfully. every endpoint — including the
async job **status** response (`job_id`, `created_at`) — is snake_case on the
wire, and the sdk field names match it 1:1.

---

## development

```bash
uv sync --locked        # the exact tool versions in uv.lock, the same as CI
uv run ruff check . && uv run ruff format --check .
uv run pyright
uv run pytest
```

the sdk keeps a single runtime dependency (`httpx`) on purpose — please keep it that
way when contributing.

## part of the crawlbrulee toolkit

one api, many ways to call it:

- **[js/ts sdk](https://github.com/crawlbrulee/crawlbrulee-js)** — `@crawlbrulee/sdk`
- **[python sdk](https://github.com/crawlbrulee/crawlbrulee-py)** — `crawlbrulee` on pypi (this one)
- **[cli](https://github.com/crawlbrulee/crawlbrulee-cli)** — `npx crawlbrulee`
- **[mcp server](https://github.com/crawlbrulee/crawlbrulee-mcp)** — `@crawlbrulee/mcp`, for ai agents
- **[agent skills](https://github.com/crawlbrulee/crawlbrulee-skills)** — for skills-aware coding agents

docs: [crawlbrulee.com/docs](https://crawlbrulee.com/docs) · dashboard: [dashboard.crawlbrulee.com](https://dashboard.crawlbrulee.com)

## license

[Apache-2.0](./LICENSE)
