"""(De)serialization between dataclass DTOs and the wire JSON.

``to_dict`` builds request bodies (omitting ``None`` so server defaults apply);
``from_dict`` builds response dataclasses from parsed JSON. Both honor an
optional ``__wire_aliases__`` class attribute mapping field names to wire keys.
"""

from __future__ import annotations

import dataclasses
import types as _types
from collections.abc import Mapping
from functools import cache
from typing import Any, TypeAliasType, Union, get_args, get_origin, get_type_hints


@cache
def _type_hints(cls: type) -> dict[str, Any]:
    """Resolved type hints for ``cls``, cached -- ``get_type_hints`` is costly
    and a response class's hints never change for the life of the process."""
    return get_type_hints(cls)


def to_dict(obj: Any) -> Any:
    """Recursively convert a dataclass / list / mapping to a JSON-ready value,
    omitting ``None`` fields. Any ``Mapping`` becomes a plain ``dict``. Plain
    values pass through unchanged."""
    if obj is None:
        return None
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        aliases: dict[str, str] = getattr(type(obj), "__wire_aliases__", {})
        out: dict[str, Any] = {}
        for f in dataclasses.fields(obj):
            value = getattr(obj, f.name)
            if value is None:
                continue
            out[aliases.get(f.name, f.name)] = to_dict(value)
        return out
    if isinstance(obj, (list, tuple)):
        return [to_dict(v) for v in obj]
    if isinstance(obj, Mapping):
        return {k: to_dict(v) for k, v in obj.items() if v is not None}
    return obj


def from_dict[T](cls: type[T], data: Any) -> T:
    """Construct a dataclass of type ``cls`` from a parsed-JSON ``dict``.

    Handles ``Optional``, ``list[X]``, and nested dataclasses. Unknown keys in
    ``data`` are ignored, so new server fields don't break older SDK versions.
    """
    hints = _type_hints(cls)
    aliases: dict[str, str] = getattr(cls, "__wire_aliases__", {})
    kwargs: dict[str, Any] = {}
    for f in dataclasses.fields(cls):  # type: ignore[arg-type]
        wire_key = aliases.get(f.name, f.name)
        if wire_key not in data:
            continue
        kwargs[f.name] = _convert(hints.get(f.name, Any), data[wire_key])
    return cls(**kwargs)


def _convert(hint: Any, value: Any) -> Any:
    # A wire null maps to None regardless of the declared type. This also guards
    # the list/nested-dataclass branches below against a server sending null for
    # a field the schema types as required (non-Optional).
    if value is None:
        return None

    # A ``type X = ...`` alias hides what it stands for: look through it.
    while isinstance(hint, TypeAliasType):
        hint = hint.__value__

    origin = get_origin(hint)

    # Optional[X] / Union[...] / X | Y
    if origin is Union or origin is _types.UnionType:
        non_none = [a for a in get_args(hint) if a is not type(None)]
        if len(non_none) == 1:
            return _convert(non_none[0], value)
        # Ambiguous union (e.g. int | str) -- pass the raw value through.
        return value

    # list[X] / tuple[X, ...]
    if origin in (list, tuple):
        args = get_args(hint)
        item_hint = args[0] if args else Any
        return [_convert(item_hint, v) for v in value]

    # Nested dataclass
    if dataclasses.is_dataclass(hint) and isinstance(hint, type):
        return from_dict(hint, value)

    # Primitive, Literal, Any, etc.
    return value


def _build_body(fields: dict[str, Any]) -> dict[str, Any]:
    """Drop ``None``-valued fields so the server's defaults apply."""
    return {k: v for k, v in fields.items() if v is not None}


def scrape_body(
    url: str,
    extract: Any,
    cache: Any,
    require_js: bool | None,
    cleanup: Any,
    proxy: str | None,
    location: Any,
    zero_data_retention: bool | None = None,
    headers: Any = None,
    cookies: Any = None,
) -> dict[str, Any]:
    """Build the JSON body for ``/api/scrape`` and ``/api/scrape/async``.

    ``headers`` is any ``Mapping`` and becomes a JSON object. ``cookies`` is a
    list or tuple of ``ScrapeCookie`` dataclasses or ``{name, value}`` mappings,
    and becomes a JSON array of objects.
    """
    return _build_body(
        {
            "url": url,
            "extract": to_dict(extract),
            "cache": to_dict(cache),
            "require_js": require_js,
            "cleanup": to_dict(cleanup),
            "proxy": proxy,
            "location": to_dict(location),
            "zero_data_retention": zero_data_retention,
            "headers": to_dict(headers),
            "cookies": None if cookies is None else [to_dict(c) for c in cookies],
        }
    )


def async_scrape_body(
    url: str,
    extract: Any,
    cache: Any,
    require_js: bool | None,
    cleanup: Any,
    proxy: str | None,
    location: Any,
    webhook: Any,
    zero_data_retention: bool | None = None,
    headers: Any = None,
    cookies: Any = None,
) -> dict[str, Any]:
    """Build the JSON body for ``/api/scrape/async``.

    Same as :func:`scrape_body` plus the async-only ``webhook`` field. The sync
    ``/api/scrape`` schema rejects ``webhook``, so it lives only here.
    """
    body = scrape_body(
        url,
        extract,
        cache,
        require_js,
        cleanup,
        proxy,
        location,
        zero_data_retention,
        headers=headers,
        cookies=cookies,
    )
    serialized = to_dict(webhook)
    if serialized is not None:
        body["webhook"] = serialized
    return body


def map_body(
    url: str,
    proxy: str | None,
    sitemap_only: bool | None,
    types: Any,
    cache: Any,
    max_urls: int | None,
    page: int | None,
    limit: int | None,
    location: Any,
    zero_data_retention: bool | None = None,
    *,
    sitemap_url: str | None = None,
    depth: int | None = None,
    entries: str | None = None,
    modified_since: str | None = None,
    max_results: int | None = None,
) -> dict[str, Any]:
    """Build the JSON body for ``/api/map``.

    ``None`` fields are dropped, so the server's defaults apply -- notably
    ``max_results`` (5000), ``limit`` (5000) and ``depth`` (3). The SDK never
    substitutes its own, and it does not check ``depth`` against a maximum:
    the api answers a value it does not accept.
    """
    return _build_body(
        {
            "url": url,
            "proxy": proxy,
            "sitemap_only": sitemap_only,
            "types": to_dict(types),
            "cache": to_dict(cache),
            "sitemap_url": sitemap_url,
            "depth": depth,
            "entries": entries,
            "modified_since": modified_since,
            "max_results": max_results,
            "max_urls": max_urls,
            "page": page,
            "limit": limit,
            "location": to_dict(location),
            "zero_data_retention": zero_data_retention,
        }
    )
