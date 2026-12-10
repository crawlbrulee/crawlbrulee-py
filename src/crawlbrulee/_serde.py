"""(De)serialization between dataclass DTOs and the wire JSON.

``to_dict`` builds request bodies (omitting ``None`` so server defaults apply);
``from_dict`` builds response dataclasses from parsed JSON. Both honor an
optional ``__wire_aliases__`` class attribute mapping field names to wire keys.
"""

from __future__ import annotations

import dataclasses
import inspect
import types as _types
from collections.abc import Callable, Mapping
from functools import cache, wraps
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


def request_body(url: str, options: Mapping[str, Any]) -> dict[str, Any]:
    """Build a JSON body from ``url`` and the keyword arguments of a client method.

    ``None`` values are dropped and the server's defaults apply; the sdk never
    sends its own. ``cookies`` and ``actions`` may be any collection, not only a
    list or a tuple.
    """
    lists = {k: list(options[k]) for k in ("cookies", "actions") if options.get(k) is not None}
    return {"url": url, **to_dict({**options, **lists})}


def takes_options[**P, R](options_type: Any) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Make ``**options: Unpack[options_type]`` act like written-out parameters.

    ``Unpack`` only tells type checkers which arguments a method takes. At runtime
    this lists them in ``help()`` and ``inspect.signature``, and raises
    ``TypeError`` for any other, at the call (an async method does not wait for
    ``await``).
    """

    def decorate(method: Callable[P, R]) -> Callable[P, R]:
        signature = inspect.signature(method)
        params = [p for p in signature.parameters.values() if p.kind is not p.VAR_KEYWORD]
        params += [
            inspect.Parameter(name, inspect.Parameter.KEYWORD_ONLY, default=None, annotation=hint)
            for name, hint in get_type_hints(options_type).items()
        ]
        signature = signature.replace(parameters=params)

        @wraps(method)
        def call(*args: P.args, **kwargs: P.kwargs) -> R:
            for name in kwargs:
                if name not in signature.parameters:
                    raise TypeError(
                        f"{method.__qualname__}() got an unexpected keyword argument {name!r}"
                    )
            return method(*args, **kwargs)

        call.__signature__ = signature  # type: ignore[attr-defined]
        if inspect.iscoroutinefunction(method):
            inspect.markcoroutinefunction(call)
        return call

    return decorate
