# changelog

all notable changes to the `crawlbrulee` python sdk are documented here.

this project follows [Semantic Versioning](https://semver.org). while on `0.x`, minor versions may include breaking changes.

## unreleased

## 1.9.0 (2026-12-14)

### added

- **`priority`** on `scrape` and `map` (sync and async client): `"normal"` (the default) or `"high"`. when no concurrency slot is free, for example when you run async jobs at your account's maximum concurrency, `"normal"` fails at once with `UsageAllocationError` (`reason == "concurrency_limit"`) and `"high"` waits up to 30 seconds for a free slot, ahead of your waiting async jobs. same price. on `scrape` it is its own keyword argument, so a `ScrapeOptions` dict still works for `scrape_async`, which doesn't take it. new type `RequestPriority`.
- **why an async job failed.** `AsyncJobStatusResponse.error` and the `scrape.complete` webhook's `data.error` are now the failure type, `"queue_timeout"`, `"insufficient_credits"` or `"scrape_failed"` (see `AsyncJobErrorType`; treat a value you don't know as `"scrape_failed"`), and the new `error_msg` says what went wrong and what to do.
- **`JobFailedError`**, raised by `wait_for_scrape`, `get_scrape_result` and `fetch_scrape_result_from_webhook` when a job ended `failed`. `failure_type` holds the failure type and the message the job's `error_msg`. it subclasses `CrawlbruleeError` and keeps `error_name == "job_failed"`.
- **`QueueFullError`** (`429`, `queue_full`) on `scrape_async`, when your account already has as many jobs waiting to start as it may hold. `max_waiting_jobs` gives the limit. it is not a `RateLimitError`: wait for jobs to start, then submit again. new detail types `JobFailedErrorDetails` and `QueueFullErrorDetails`.

### changed

- a failed job now raises `JobFailedError` instead of a plain `CrawlbruleeError` (`type(err).__name__` changes). `isinstance(err, CrawlbruleeError)` and `err.error_name == "job_failed"` still hold.
- **for code that shows `error` to a person:** `error` on a failed job's status is now a short type such as `scrape_failed`; the sentence is in `error_msg`. show `error_msg`, branch on `error`.

## 1.8.0 (2026-12-10)

### added

- **`actions`** on `scrape` and `scrape_async` (sync and async client): things to do on the page, in order, before it is read. new request type `ScrapeAction`, one dataclass per action: `ScrapeWaitAction`, `ScrapeScrollByAction` (by `pixels`) or `ScrapeScrollToAction` (`to` an edge or an element), both with `duration_ms`, `ScrapeWaitForAction`, `ScrapeHoverElementAction` or `ScrapeHoverPointAction` (`x` and `y`), `ScrapeClickAction`, `ScrapeTypeAction` (text into a field, with `clear`) and `ScrapeSelectByValueAction` or `ScrapeSelectByLabelAction`. every action takes `optional`, by name only, and sets its own `type`. each has a plain-dict form (`ScrapeActionDict`), and `ScrapeActions` types the list. an action with two modes has one dataclass per mode, so type checkers reject the combinations the api refuses, such as `pixels` and `to` together. up to 12 actions and 60 s for the whole list; a list that does something runs in a browser and skips the cache. no extra credits.
- **`ScrapeResponse.actions`**: what happened to each action, as `ScrapeActionResult` (`type` and a `ScrapeActionStatus`: `ok`, `failed`, `skipped` or `not_run`). also on `get_scrape_result` and `wait_for_scrape`.
- **`actions_incomplete`** in `ScrapeWarningCode`: at least one action failed or never ran. the page still comes back, as the actions left it.
- **`ScrapeOptions`, `ScrapeAsyncOptions` and `MapOptions`**: the keyword arguments of `scrape`, `scrape_async` and `map` as types. keep options in a dict of that type and pass `**options` to share them between calls. the methods take the same arguments as before.

### changed

- **`cleanup` now shapes every output**, `raw_html` and `metadata` included, and runs before the actions. this is a change in the api; the sdk updates its docstrings, with no type changes. to get the page without cleanup, turn `ads_and_popups` off and send no `exclude_selectors`.
- **`raw_html` keeps the page's JSON-LD blocks** (`application/ld+json`), up to 100 KB per page, and shows the page after the actions. also a change in the api, with no type changes.

### deprecated

- **`extract.screenshot.actions_before`**: use the top-level `actions`, which takes the same list. sending a non-empty list in both is a `400`. the field will be removed on 2027-02-01. it now takes every action type (`ScrapeActions`).
- **`ScreenshotWaitAction`, `ScreenshotScrollAction` and `ScreenshotBeforeAction`**: use `ScrapeWaitAction`, `ScrapeScrollByAction` and `ScrapeAction`. the old classes work as before in `actions_before`.

## 1.7.0 (2026-12-10)

### changed

- **python 3.12 or newer is required.** python 3.10 is past its end of life. on 3.10 or 3.11, pip keeps installing the last version that supports them. python 3.14 and 3.15 are now tested too.
- **`ScrapeElementSelector`, `ScrapeElements`, `ScrapeElementValue` and `ScrapeCookies` are `type` aliases.** annotations work as before. code that inspects one at runtime, for example with `typing.get_args`, reads its `__value__` first.

## 1.6.0 (2026-11-20)

### added

- **`MapLinkType` has `"sitemap_index"`.** a sitemap file the map found to be a sitemap index now comes back with `type="sitemap_index"`. the readme shows how to map a large site in several calls, starting with `depth=1` and `entries="sitemaps"`.

### changed

- **a `444` page is not billed.** the `page_status_code` docs and the readme list it with 403, 407, 408, 429 and 451. text only, no change to the types.
- **`proxy` and `require_js` docs.** `auto`, the default, starts with the lightest way to get the page and steps up on its own when a site needs more: a stronger proxy, a real browser, or both. `require_js=True` goes straight to a browser; without it, a page that needs one still gets one. text only, no change to the types.

## 1.5.0 (2026-11-18)

### added

- **`extract.pdf`** on `scrape` and `scrape_async` (sync and async client): save the page as a pdf, with selectable text and working links. new request type `PdfRequest` (`layout`, `paper`, `landscape`, `media`, typed as `PdfLayout`, `PdfPaper` and `PdfMedia`); `PdfRequest()` takes every default. the pdf comes back on the new `ScrapeResponse.pdf` (`PdfResult`: a signed `url` that expires 24 hours after the scrape, and its size in `bytes`). it costs what a screenshot costs, and a pdf and a screenshot in one request are billed once.
- **`pdf_unavailable`** and **`pdf_single_page_overflow`** in `ScrapeWarningCode`: a pdf was asked for but could not be made (the rest of the scrape still comes back), or a `single_page` pdf was taller than 15 000 px and goes on over more pages.
- **`unsupported_pdf_output`** in `ApiErrorName`: a pdf-only request for a content type that can't be made into a pdf (`422`, not billed). it raises `ValidationError`, like `unsupported_screenshot_output`.
- **`ScreenshotRequest.color_scheme`**: `"light"` (the default) or `"dark"`, typed as `ScreenshotColorScheme`. `dark` asks the site for its dark theme; a pdf in the same request shows it too. no extra credits.
- **map: `sitemap_url`, `depth`, `entries`, `modified_since` and `max_results`** on `map` (sync and async client). `sitemap_url` starts from one sitemap file, so a very large site can be mapped in several calls; `depth` sets how many levels of nested sitemaps to follow (`0` to `3`, default `3`); `entries` picks what comes back (`MapEntries`: `"pages"`, the default, `"sitemaps"` or `"all"`); `modified_since` returns only entries whose `lastmod` is at or after a date and time; `max_results` is the new name of `max_urls`. see [map](https://crawlbrulee.com/docs/map).
- **map links carry `type` and `lastmod`.** every `MapLinkItem` now has `url`, `type` (`MapLinkType`: `"page"` or `"sitemap"`) and `lastmod` (a UTC date and time, or `None`). against an older api, `type` reads as `"page"`.
- **`MapTruncation.total_before_max_results`** and **`MapTruncation.unread_sitemaps`**: the sitemap files a map knew about but did not read whole, so a next call can read them with `sitemap_url`, except a file that says it is over the size limit: no call reads that one (`[]` on an older api version). each total fills in the other, so both read right when the api sends only one.

### changed

- **docs only.** the `ScrapeExtract` docstrings give the api's new default: a scrape with no `extract`, or with flags left out, returns `markdown` + `metadata`, not `cleaned_html` + `metadata`. naming other formats keeps the two defaults on; set `markdown=False` or `metadata=False` to turn one off.
- **docs only.** the `screenshot` docstring says what a screenshot-only request is: every other format off, `markdown` and `metadata` included, and no `elements`.
- **`DiscoveryCapReason`**: `"max_urls"` became `"max_results"`, the value the api now sends.
- **`MapTruncation.total_before_max_urls` and `total_detected_before_storage_cap` have defaults** (`0`), so a response without them still parses. their place in the field order is unchanged.
- **docs only.** the `screenshot` and `pdf` docstrings and the readme say what happens to an async job that asked only for a screenshot or a pdf and got none: it ends `failed` and is not billed, and reading its result raises `ValidationError` (`422`) for a content type that can't be captured, or `job_failed` (`400`) otherwise.

### deprecated

- **`map(max_urls=...)`**: use `max_results`, which means the same. when both are sent, only `max_results` is used. the api removes `max_urls` on 2027-02-01.
- **`MapTruncation.total_before_max_urls`**: use `total_before_max_results`, which always has the same value. the api removes it on 2027-02-01.

## 1.4.0 (2026-11-06)

### added

- **`headers` and `cookies`** on `scrape` and `scrape_async` (sync and async client): send your own http headers and cookies to the site, for example an `Authorization` header or a fixed `User-Agent` that a site has on its allowlist. `headers` is any `Mapping[str, str]`. `cookies` is a list of `ScrapeCookie` or the same cookie as a plain dict (`ScrapeCookieDict`), typed as `ScrapeCookies`. headers go only to the origin of `url` (or its https version, for an http url), and cookies only to its host. a request with either never reads from or writes to the cache. see [headers and cookies](https://crawlbrulee.com/docs/scrape/custom-headers-and-cookies).
- **`custom_user_agent`** in `ScrapeWarningCode`: the request set its own `User-Agent` header; this can lower the success rate.
- **`:scope` in `fields`.** the docs for `fields` say that the selector `:scope` reads the match itself, for example the matched element's own `href`. a field without it is still read inside the match only.

### changed

- **docs only.** the readme examples use a made-up shop (`shop.example.com`), instead of a scraping sandbox run by another company.

## 1.3.1 (2026-10-09)

### changed

- **docs only.** the readme and the `cleaned_html` comment say what cleanup removes: scripts, styles, ads, popups and cookie banners. the menu and the footer stay unless you exclude them with css selectors. before, they said the menu and the footer were removed too. no code changes.

## 1.3.0 (2026-10-09)

### added

- **`extract.elements`**: read named values from the page by CSS selector. `ScrapeExtract.elements` (a `ScrapeElements` map) takes a selector string, a `ScrapeElementSpec` or the same spec as a plain dict (`ScrapeElementSpecDict`) per name (with `ScrapeElementOutput` and `ScrapeElementSelector`). any `Mapping` works for the map and for `fields`. the values come back on `ScrapeResponse.elements` (typed as `ScrapeElementValue`) from `scrape`, `get_scrape_result` and `wait_for_scrape`. `ScrapeWarningCode` gains `"elements_truncated"`. see [elements](https://crawlbrulee.com/docs/scrape/elements).
- **`screenshot_unavailable`** in `ScrapeWarningCode`: a screenshot was asked for, but the page came back from the `http` engine without one.

### deprecated

- **`metadata_truncated`** is retired and no longer sent (metadata has no size limit of its own now). it stays in `ScrapeWarningCode` because results stored before that change can still carry it.

### changed

- **docs only.** the `ScrapeCleanup.exclude_selectors` and `ScrapeCache` notes no longer say that selectors skip the cache. requests with different `exclude_selectors` now each have their own cache entry.

## 1.2.1 (2026-10-07)

### changed

- **docs only.** screenshot and slice `url`s are signed links that expire 24 hours after the scrape (for an async scrape, 24 hours after it was submitted), so download the image and keep the file, not the link. an async job's status and result are available for 24 hours after you submit it; after that `get_scrape_status` and `get_scrape_result` raise `NotFoundError`. the field comments and the readme say so. no code changes.

## 1.2.0 (2026-10-05)

### added

- **zero data retention.** `zero_data_retention` on `scrape`, `scrape_async` and `map` (sync and async client), `zero_data_retention_credit_cost` on `Usage` and `MapUsage` (`None` on an older api version, like the other cost parts), and `ZeroDataRetentionNotEnabledError` for the `403` (`ApiErrorName` gains `"zero_data_retention_not_enabled"`). it keeps the result out of the shared cache and must be enabled for your organization. see [zero data retention](https://crawlbrulee.com/docs/zero-data-retention).
- the totals now include it: `total_credit_cost == engine_credit_cost * proxy_multiplier + screenshot_slicing_credit_cost + zero_data_retention_credit_cost` for a scrape, and without the slicing part for a map.

### removed

- **`credits` and `screenshot_slices`** are gone from `Usage`, and `credits` from `MapUsage`. they were deprecated in 1.1.0. read `total_credit_cost` and `screenshot_slicing_credit_cost`, which always had the same values. a response that still carries the old names parses fine; they are ignored.

## 1.1.0 (2026-09-30)

### added

- **`page_status_code` on every scrape result.** `ScrapeResponse.page_status_code` is the http
  status the target site answered with for the final page, after redirects. it is on `scrape`,
  `get_scrape_result` and `wait_for_scrape`, and on the `scrape.complete` webhook as
  `ScrapeCompleteWebhookData.page_status_code` (only when `status` is `"success"`).
- **a 404 page is a result, not an error.** with the api that sends `page_status_code`, a page
  the site really served comes back as a normal result whatever its status: a `404`, `410`,
  `401`, `403` (when it is not a bot block), `451` or `503` page arrives with its content. the
  sdk does not raise for it; check `page_status_code` when it matters to you. billing follows
  that status: `2xx` and `4xx` pages are billed, except `403`, `407`, `408`, `429` and `451`;
  `5xx` pages are never billed.
- **`TargetUnreachableError`** — a `502` with `name: "target_unreachable"` raises its own class.
  it means we could not reach the target site at all, so there is no page. it is never billed
  and retrying may help. the sdk does not retry it for you. both `scrape` and `map` can raise
  it. `ApiErrorName` gains `"target_unreachable"`.
- **usage shows the parts of the price.** `Usage` gains `total_credit_cost`,
  `engine_credit_cost`, `proxy_multiplier` and `screenshot_slicing_credit_cost`. they always add
  up: `total_credit_cost == engine_credit_cost * proxy_multiplier + screenshot_slicing_credit_cost`.
  `MapUsage` gains the same fields minus the slicing cost. a page that is not billed has every
  cost part at `0`.

### deprecated

- **`Usage.credits` and `MapUsage.credits`** — use `total_credit_cost` (same value).
- **`Usage.screenshot_slices`** — use `screenshot_slicing_credit_cost` (same value; it was
  always a `0`/`1` charge, not a count of slices).
- both still work and still carry their values, even once the api stops sending them: the sdk
  fills them in from the new fields. they will be removed from the sdk in a future version.

### changed

- **`NotFoundError` only means one of the api's own resources**, like an unknown async
  `job_id`. it never means the target page was not found.

### compatibility

- an older api that does not send the new fields still parses. `page_status_code` is then
  `None`. `total_credit_cost` and `screenshot_slicing_credit_cost` are filled in from `credits`
  and `screenshot_slices`, and `engine_credit_cost` and `proxy_multiplier` are `None`.
- `page_status_code` is added as the last field of `ScrapeResponse` and
  `ScrapeCompleteWebhookData`, so code that builds them by position keeps working.

## 1.0.1 (2026-09-21)

### changed

- **readme and package description rewritten.** they now lead with what crawlbrulee is: EU-native web
  scraping for AI agents & developers. new pypi keywords. no code or api changes.

## 1.0.0 (2026-09-21)

### changed

- **first stable release.** no code or api changes since 0.16.1. from here on, breaking changes
  only come in a new major version.
- **license changed from AGPL-3.0-only to Apache-2.0.** no code or api changes.
- **readme: the beta status note is gone.** the sdk is stable, and the pypi development status is
  now `5 - Production/Stable`.

## 0.16.1 (2026-09-20)

### added

- **`DiscoveryCapReason` gains `unread_files`.** the api already returns `"unread_files"` as a
  map's `response_meta.truncation.discovery_cap_reason`; the type was missing it. it means a
  sitemap file the site publishes could not be read at all this time. it is often temporary,
  so asking again later can return a fuller map. for `time`, `file_budget`, `depth` and
  `file_size` a retry will not help, and only `max_urls` is yours to change. this is a
  type-only fix: the value already parsed fine, so no code change is needed.

## 0.16.0 (2026-09-17)

### changed (breaking)

- **the `http` engine replaces `text`.** `response_meta.usage.engine` now reports `"http"` when the
  plain fetch engine delivered the result (no JavaScript ran). it used to report `"text"`.
  `BillingEngine` is now `Literal["http", "browser", "screenshot", "cache"]` and
  `MapBillingEngine` is `Literal["http", "cache"]`. the credit base is unchanged (1 credit before
  the proxy multiplier). update any code that compares `engine` to `"text"`.

## 0.15.0 (2026-09-13)

### added

- **`MapTruncation` gains three discovery fields** — `discovery_capped` (sitemap discovery
  stopped before reading every sitemap file it found, so the site has more pages than the map
  lists), `sitemaps_skipped` (how many sitemap files were skipped or only partly read), and
  `discovery_cap_reason` (which limit stopped discovery first, or `None`). the new
  `DiscoveryCapReason` type is exported: `"max_urls" | "time" | "file_budget" | "depth" |
  "file_size"`. only `max_urls` is actionable — ask again with a higher `max_urls`. a server
  that omits these fields parses as `False` / `0` / `None`, so older servers still work.
- **`max_urls` is a crawl budget, not a trim.** discovery now stops at the caller's
  `max_urls`, so a capped map returns exactly `max_urls` links with `response_capped` still
  `False`; `discovery_cap_reason == "max_urls"` is the signal that more exists.

### changed

- **server-side map defaults dropped to 5000.** `max_urls` now defaults to `5000` (was
  `100000`) and `limit` to `5000` (was `10000`); the maximums are unchanged at `100000` and
  `10000`. the sdk sends no defaults of its own, so this needs no code change — only the
  docs moved.
- **map link URLs match `scrape`'s returned `url`.** both come back in the same normalized
  form.

- **`AntibotBlockedError`** — a `403` with `name: "antibot_blocked"` (the target site's bot
  protection blocked the request) now raises its own class instead of `AuthenticationError`,
  so callers can branch on it (raise the proxy tier, or skip the site) without mistaking it
  for a credentials problem. returned by both `scrape` and `map`. a `403` with an
  unrecognized name still falls back to `AuthenticationError`.
- **`TooManyRedirectsError`** — a `422` with `name: "too_many_redirects"` (the target site
  redirected the request in a loop, or through more hops than the api follows) raises its own
  class. target-side like `AntibotBlockedError`: not a key problem and not a bad request, so it
  is neither `AuthenticationError` nor `ValidationError`. returned by both `scrape` and `map`.
- **`PageTooLargeError`** — a `422` with `name: "page_too_large"` (the page's html was too large
  to process) raises its own class. about the page, not your request, so it is neither
  `AuthenticationError` nor `ValidationError`. it is terminal: the same url fails the same way,
  so do not retry it. returned by `scrape`.

## 0.13.0 (2026-09-02)

### changed (breaking)

- **map usage no longer exposes `screenshot_slices`.** the exported `MapUsage` type contains
  only `credits`, `engine`, and `proxy`; scrape, async, and webhook usage retain the slice
  field. `MapUsage.engine` is narrowed to `Literal["text", "cache"]`.

## 0.12.0 (2026-08-30)

### changed (breaking)

- **`response_meta.usage` now mirrors engine-aware billing.** `Usage.cache_hit` is removed.
  use `usage.engine == "cache"` to identify a cache hit. every successful scrape, map,
  terminal async status, and successful completion webhook now reports
  `credits`, `engine`, `proxy`, and `screenshot_slices`.
- **credits reflect the delivered engine.** `engine` is `text` (1-credit base), `browser`
  (3), `screenshot` (5), or `cache` (0). the resolved `advanced` proxy tier multiplies
  that base by 5. `screenshot_slices` is `1` when this request produced slices and adds
  one flat credit outside the proxy multiplier; otherwise it is `0`.

## 0.11.1 (2026-08-17)

### changed (docs)

- improved the ``advanced`` proxy tier description to focus on its higher retrieval success rate.
  no request behavior, type, or response shape changed.

## 0.11.0 (2026-08-14)

### added

- **`ServiceUnavailableError` — a `503` is no longer disguised as a bad key.** when an
  infrastructure failure interrupted the api-token lookup, the api used to answer `401`
  `invalid_credentials`, which reads as "your key is wrong" and invites a pointless key
  rotation. every authenticated route now answers `503` `service_unavailable` for that
  case instead, and the sdk raises the new `ServiceUnavailableError` for it — mapped both
  by name and as the `status == 503` fallback. it is transient and retryable: retry with
  backoff, and leave your api key alone. a genuinely unknown or expired key still raises
  `AuthenticationError` on a `401`, unchanged.
- **`service_unavailable`** joins `ApiErrorName`.
- **four more `warnings` codes.** an extract that hits a per-page cap is truncated loudly
  rather than silently, and says so: `links_truncated` (more than 30 000 links),
  `inline_images_truncated` (more than 10 000 inline images), `raw_html_truncated`
  (serialized body html past 10 000 000 characters), and `metadata_truncated` (serialized
  head html past 2 000 000 characters). they join the pre-existing
  `screenshot_truncated`.
- **three `*_unavailable` warning codes**: `links_unavailable`, `inline_images_unavailable`
  and `metadata_unavailable`. the `*_truncated` codes mean you got output that was capped;
  these mean that section's extraction failed outright, so the field comes back omitted or
  empty while the rest of the scrape succeeds. the distinction is the point — an empty
  ``links`` carrying ``links_unavailable`` is not a page without links, it is a page whose
  links we could not read. the page body has no such code: if it cannot be extracted the
  scrape fails rather than returning a hollow ``200``, and is not billed.
- **`ScrapeWarningCode`** — a literal alias of all eight codes, for callers that want to
  match them exhaustively. `ScrapeResponse.warnings` itself stays `list[str]` so a code
  added later still deserializes.

### changed (docs)

- **`viewport.device_scale_factor` is capped at `3`, not `4`.** the api lowered the cap on
  2026-08-11 (raster and stitch memory scale with the square of it); the sdk's docstring
  still described the old ceiling. values above `3` are rejected with a `400`. this is a
  documentation correction only — the sdk never validated the field client-side.
- `extract.links`, `extract.images`, `extract.raw_html` and `extract.metadata` now document
  their per-page caps and the warning code each one emits when truncated.
- **`warnings` is no longer documented as fresh-scrapes-only.** the api used to compute them
  on the sync scrape path and drop them everywhere else. they are now stored with the result,
  so cache hits and async result fetches report the same codes, filtered to the outputs you
  requested (``raw_html_truncated`` always surfaces, since a truncated body also feeds
  ``markdown`` and ``cleaned_html``).

## 0.10.0 (2026-08-03)

### removed (breaking)

- **`overage_hard_cap` is no longer part of `UsageAllocationReason`.** the api used to return two
  reason codes for one condition: `credit_limit` when a plan had no headroom, `overage_hard_cap`
  when it did. they were mutually exclusive by plan — no org could ever see both — and meant the
  same thing to you: no credits left, refused until the cycle resets, same status and same remedy.
  they are now reported as `credit_limit` for every plan.

  if you branch on `overage_hard_cap`, fold that branch into your `credit_limit` case. type
  checkers will flag comparisons against the removed literal, which is the intended prompt to look.

## 0.9.0 (2026-07-28)

### fixed

- **`ScrapeResponse.requested_url` — the field finally reaches you.** the api sends
  `requested_url` (the url you requested, echoed verbatim — before any redirects) on every
  scrape success, but the sdk's deserializer drops keys its models don't declare, so the field
  was silently unreachable at runtime. it is now a required field on `ScrapeResponse`, on both
  the sync `scrape()` response and the async `get_scrape_result()` / `wait_for_scrape()` result.
- `__version__` (and the user-agent built from it) had drifted — 0.8.0 shipped still reporting
  `0.7.0`. both now track the release version again.

### added

- **`unsupported_screenshot_output`** joins `ApiErrorName`, and `create_api_error` maps it to
  `ValidationError` — the same class as `unsupported_content`. raised as a `422` when a
  screenshot was the *only* requested output and the content type can't be screenshotted.

### changed (docs)

- **screenshot failure contract, stated precisely.** the "rest of your outputs still arrive and
  `page.screenshot` is `None`" behavior only applies when other outputs were requested. a
  screenshot-**only** request that can't deliver fails instead — `422`
  `unsupported_screenshot_output` when the content type can't be screenshotted, `500` on a
  capture failure — and isn't billed.
- **cache billing wording.** `credits` is `0` on a *fully* cached result; only parts still
  computed fresh (e.g. a newly produced screenshot-slice variant) are charged. `cache_hit`
  no longer claims a cache hit always costs `0`.
- **link semantics documented.** `PageLink.href` is the link as written on the page, resolved
  to an absolute url — verbatim otherwise (query string, fragment, and duplicates preserved);
  non-http(s) hrefs are dropped. `PageLink.internal` means same domain, where `www` and the
  bare domain count as the same and other subdomains are external.
- `ScrapeResponse.url` is documented more precisely: the url actually scraped, after any
  redirects, in normalized form — the base that
  `links`, `images`, and `internal` labels are computed against.

## 0.8.0 (2026-07-27)

### removed

- **`ScrapeCache.ignore_query_params` is gone**, because the api no longer accepts it — `cache` is
  strict, so a request carrying the field is rejected. `max_age` is now the only cache control.
  if you were setting it, drop it and send the url you actually want cached: urls that differ
  in their query string are cached separately.

### changed

- the ``url`` field is documented more precisely: it comes back in normalized form.

## 0.7.0 (2026-07-15)

### changed

- **proxy tier types now match the supported API surface.** `ProxyTier` is
  `Literal["basic", "advanced", "auto"]` and `ResolvedProxyTier` is
  `Literal["basic", "advanced"]`. this is a type-only change — no runtime behaviour is
  affected, and any value outside these was already rejected by the api.

## 0.6.0 (2026-07-14)

### changed

- **screenshots.** in the rare case a screenshot can't be captured, we still return the rest of
  your requested outputs and leave out the screenshot, so `page.screenshot` is `None`.
  `ScrapeResponse.screenshot` was already `Optional`; the docstring and README now say so
  explicitly — guard with `page.screenshot and page.screenshot.url`.
- **custom screenshot viewport is bounded.** `ScreenshotViewport.width`/`height` are integers in
  `[16, 10000]`; `device_scale_factor` is in `[1, 4]` and now **accepts fractional values** (type
  widened from `int` to `float`). out-of-range values are rejected with a `400`. the returned
  `ScreenshotViewportInfo.device_scale_factor` is likewise typed `float`.
- **`extract.images` output.** image urls now preserve their query string and resolve
  document-relative `src`s against the full page url (browser parity) — the same rules as the
  links extractor. output-only change; `PageInlineImage` is unchanged, and its docstring notes
  the new behavior.

## 0.5.0 (2026-07-13)

### fixed

- **async status fields now deserialize correctly.** `AsyncJobStatusResponse.job_id` and
  `.created_at` were being read from the pre-June camelCase wire keys (`jobId`, `createdAt`) and
  came back unset against the live snake_case api. the sdk now mirrors the snake_case wire 1:1
  (no case mapping). public attribute names are unchanged, so this is invisible to callers — the
  fields simply populate again.

### changed (docs)

- default proxy tier is now `auto` (tries the basic tier first, escalates to advanced on failure;
  billed at the delivered tier) instead of `basic`. docstring-only — the client still omits
  `proxy` when unset and lets the server apply the default.

## 0.4.0 (2026-07-03)

### added

- **`response_meta.usage` on every success.** `ScrapeResponse` and `MapResponse` now expose a
  `response_meta.usage` block (`Usage`) with the per-request billing + routing details:
  - `credits` — credits charged (`0` on a cache hit).
  - `proxy` — the proxy tier that actually ran (`"basic"` / `"advanced"`). this is the
    **resolved** tier; `"auto"` is decided server-side and is never echoed back
    (`ResolvedProxyTier`).
  - `cache_hit` — whether the result was served from cache.
- **async status usage.** `AsyncJobStatusResponse` gains an optional `response_meta`
  (`AsyncStatusMeta`) carrying `usage`, present once the job reaches `done`.
- **webhook usage.** the `scrape.complete` delivery's `data` gains a `response_meta`
  (`ScrapeCompleteWebhookMeta`) carrying `usage` for the finished job.
- new public types: `Usage`, `ResolvedProxyTier`, `ScrapeResponseMeta`, `AsyncStatusMeta`,
  `ScrapeCompleteWebhookMeta`.

## 0.3.0 (2026-06-15)

### added

- initial public beta.
