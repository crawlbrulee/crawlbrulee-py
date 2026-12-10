"""The ``actions`` list of a scrape: things to do on the page before it is read.

One dataclass per action, told apart by ``type``. An action with two modes
(scroll, hover, select) has one dataclass per mode, so a combination the api
refuses, such as ``pixels`` and ``to`` together, is not even a valid call. Fields
every action takes live on one private base, and ``type`` is set by the class,
never passed. Each has a plain-dict form with the same keys (``...Dict``).
"""

# No ``from __future__ import annotations`` here: it turns annotations into strings,
# and a TypedDict then misses ``NotRequired`` at runtime and reports every key as
# required.

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal, NotRequired, TypedDict


@dataclass(kw_only=True)
class _ScrapeActionBase:
    """Fields every action takes. Pass them by name."""

    #: When ``True``, a failure of this action does not stop the list: it is
    #: reported as ``skipped`` and the next action runs. A page that moves on
    #: to another page during the action still stops the list. Defaults to
    #: ``False``.
    optional: bool | None = None


@dataclass
class ScrapeWaitAction(_ScrapeActionBase):
    """Wait for a set time."""

    #: Milliseconds to wait, from 0 to 60 000.
    ms: int
    type: Literal["wait"] = field(default="wait", init=False)


@dataclass
class ScrapeScrollByAction(_ScrapeActionBase):
    """Scroll by a number of pixels."""

    #: Pixels to scroll down. Negative scrolls up.
    pixels: int
    #: How long the scroll takes, in milliseconds, up to 60 000. A slow scroll
    #: gives images further down the page time to load on the way; ``0`` jumps
    #: at once. Without it, the page scrolls at a steady pace, taking up to 5 s.
    duration_ms: int | None = None
    type: Literal["scroll"] = field(default="scroll", init=False)


@dataclass
class ScrapeScrollToAction(_ScrapeActionBase):
    """Scroll to an edge of the page or to an element."""

    #: ``top``, ``bottom``, ``left`` or ``right`` of the page, or a CSS
    #: selector, which brings the first match to the middle of the window. It
    #: waits up to 5 s for the element.
    to: Literal["top", "bottom", "left", "right"] | str
    #: How long the scroll takes, in milliseconds. See
    #: :attr:`ScrapeScrollByAction.duration_ms`.
    duration_ms: int | None = None
    type: Literal["scroll"] = field(default="scroll", init=False)


#: Scroll the page: by ``pixels``, or ``to`` a place. Use one of the two, not both.
type ScrapeScrollAction = ScrapeScrollByAction | ScrapeScrollToAction


@dataclass
class ScrapeWaitForAction(_ScrapeActionBase):
    """Wait for an element to appear."""

    #: CSS selector. The action waits until the first match is on the page and
    #: visible, for up to 10 s; after that it fails.
    selector: str
    type: Literal["wait_for"] = field(default="wait_for", init=False)


@dataclass
class ScrapeHoverElementAction(_ScrapeActionBase):
    """Move the mouse over an element. Desktop only: on a mobile device it is
    always ``skipped``."""

    #: CSS selector: the mouse goes to the first match, brought into view first.
    selector: str
    type: Literal["hover"] = field(default="hover", init=False)


@dataclass
class ScrapeHoverPointAction(_ScrapeActionBase):
    """Move the mouse to a point in the window. Desktop only: on a mobile device
    it is always ``skipped``."""

    #: Pixels from the left edge of the window, 0 to 10 000.
    x: int
    #: Pixels from the top edge of the window, 0 to 10 000.
    y: int
    type: Literal["hover"] = field(default="hover", init=False)


#: Move the mouse over an element, or to a point in the window.
type ScrapeHoverAction = ScrapeHoverElementAction | ScrapeHoverPointAction


@dataclass
class ScrapeClickAction(_ScrapeActionBase):
    """Click an element (a tap on a mobile device)."""

    #: CSS selector: the first match on the page itself (not inside a frame or
    #: a shadow root), brought into view first.
    selector: str
    type: Literal["click"] = field(default="click", init=False)


@dataclass
class ScrapeTypeAction(_ScrapeActionBase):
    """Type text into a field, such as a search box. To send the form,
    ``click`` its button next."""

    #: CSS selector of a field you can type into: the first match on the page
    #: itself (not inside a frame or a shadow root). A password field fails.
    selector: str
    #: The text, 1 to 200 characters, with no line breaks or tabs. Typing takes
    #: up to 90 ms a character, and that time counts toward the list's 60 s.
    #: Can be private, such as an email address, so it is left out of ``repr()``,
    #: which keeps it out of logs, test output and error trackers.
    text: str = field(repr=False)
    #: When ``True``, the field is emptied first. Defaults to ``False``.
    clear: bool | None = None
    type: Literal["type"] = field(default="type", init=False)


@dataclass
class ScrapeSelectByValueAction(_ScrapeActionBase):
    """Pick an option in a ``<select>`` dropdown by its value. A dropdown the
    page builds from other elements takes two ``click`` actions instead."""

    #: CSS selector of the ``<select>``: the first match on the page itself
    #: (not inside a frame or a shadow root).
    selector: str
    #: The option's value.
    value: str
    type: Literal["select"] = field(default="select", init=False)


@dataclass
class ScrapeSelectByLabelAction(_ScrapeActionBase):
    """Pick an option in a ``<select>`` dropdown by its label. A dropdown the
    page builds from other elements takes two ``click`` actions instead."""

    #: CSS selector of the ``<select>``: the first match on the page itself
    #: (not inside a frame or a shadow root).
    selector: str
    #: The option's text as the page shows it (spaces at either end do not count).
    label: str
    type: Literal["select"] = field(default="select", init=False)


#: Pick an option in a ``<select>`` dropdown, by ``value`` or by ``label``.
type ScrapeSelectAction = ScrapeSelectByValueAction | ScrapeSelectByLabelAction

#: One thing to do on the page before it is read. The list runs in order, up
#: to 12 actions and 60 s in total. See https://crawlbrulee.com/docs/scrape/actions.
type ScrapeAction = (
    ScrapeWaitAction
    | ScrapeScrollAction
    | ScrapeWaitForAction
    | ScrapeHoverAction
    | ScrapeClickAction
    | ScrapeTypeAction
    | ScrapeSelectAction
)

#: The ``type`` of a :data:`ScrapeAction`.
ScrapeActionType = Literal["wait", "scroll", "wait_for", "hover", "click", "type", "select"]


# Plain-dict forms, with the same keys as the dataclasses.


class _ScrapeActionDictBase(TypedDict):
    """Keys every action dict takes; see :class:`_ScrapeActionBase`."""

    optional: NotRequired[bool]


class ScrapeWaitActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeWaitAction`."""

    type: Literal["wait"]
    ms: int


class ScrapeScrollByActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeScrollByAction`."""

    type: Literal["scroll"]
    pixels: int
    duration_ms: NotRequired[int]


class ScrapeScrollToActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeScrollToAction`."""

    type: Literal["scroll"]
    to: Literal["top", "bottom", "left", "right"] | str
    duration_ms: NotRequired[int]


class ScrapeWaitForActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeWaitForAction`."""

    type: Literal["wait_for"]
    selector: str


class ScrapeHoverElementActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeHoverElementAction`."""

    type: Literal["hover"]
    selector: str


class ScrapeHoverPointActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeHoverPointAction`."""

    type: Literal["hover"]
    x: int
    y: int


class ScrapeClickActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeClickAction`."""

    type: Literal["click"]
    selector: str


class ScrapeTypeActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeTypeAction`."""

    type: Literal["type"]
    selector: str
    text: str
    clear: NotRequired[bool]


class ScrapeSelectByValueActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeSelectByValueAction`."""

    type: Literal["select"]
    selector: str
    value: str


class ScrapeSelectByLabelActionDict(_ScrapeActionDictBase):
    """The plain-dict form of :class:`ScrapeSelectByLabelAction`."""

    type: Literal["select"]
    selector: str
    label: str


#: The plain-dict form of a :data:`ScrapeAction`: one of the ``...ActionDict`` types.
type ScrapeActionDict = (
    ScrapeWaitActionDict
    | ScrapeScrollByActionDict
    | ScrapeScrollToActionDict
    | ScrapeWaitForActionDict
    | ScrapeHoverElementActionDict
    | ScrapeHoverPointActionDict
    | ScrapeClickActionDict
    | ScrapeTypeActionDict
    | ScrapeSelectByValueActionDict
    | ScrapeSelectByLabelActionDict
)

#: The ``actions`` list: each entry a :data:`ScrapeAction` dataclass or its
#: plain-dict form (:data:`ScrapeActionDict`). A list or a tuple works.
type ScrapeActions = Sequence[ScrapeAction | ScrapeActionDict]
