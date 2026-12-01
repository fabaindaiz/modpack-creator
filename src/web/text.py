"""How the panel says dates and counts (F2 task 1; spec P12, D3, D17).

A date is written once, by `ui.when` in _macros.html (and `when_html` for Python): these helpers give
it the ISO `datetime` and the UTC time it says without JavaScript. Whether a person asked for absolute
dates («Fechas» in Ajustes, the `dates` cookie) is set per request by `src.web.request_context` and
read here while the page renders. A count says its noun through `plural`, and zero has its own words.
"""
from contextvars import ContextVar
from datetime import datetime

from src.library.utils import as_utc

# Set for each rendered request from its `dates` cookie (src.web.request_context); a render outside
# a request (none today) says dates relative, the default.
ABSOLUTE_DATES: ContextVar[bool] = ContextVar("absolute_dates", default=False)


def dates_absolute() -> bool:
    """Whether this request asked for absolute dates (D17)."""
    return ABSOLUTE_DATES.get()


# Set the same way from the `tech` cookie («Detalles técnicos» in Ajustes, D16): off by default.
TECH_DETAILS: ContextVar[bool] = ContextVar("tech_details", default=False)


def tech_shown() -> bool:
    """Whether this request shows the technical details in line (D16); else `ui.more` keeps them
    behind «Ver más»."""
    return TECH_DETAILS.get()


def when_iso(value: datetime) -> str:
    """The `datetime` attribute: ISO with its offset. A naive value is UTC (MongoDB gives them back
    so); without the offset a browser would read it as local time."""
    return as_utc(value).isoformat()


def when_utc(value: datetime) -> str:
    """The date a page says without JavaScript: «2026-11-30 17:42 UTC»."""
    return as_utc(value).replace(tzinfo=None).isoformat(" ", "minutes") + " UTC"


def when_day(value: datetime) -> str:
    """Only the UTC day, «2026-11-30», where no markup fits (a `<select>`'s option)."""
    return as_utc(value).date().isoformat()


def plural(n: int, one: str, many: str, zero: str) -> str:
    """A count with its noun: `zero` alone for 0 («Sin builds»), else the number and `one` or `many`
    («1 build», «3 builds»)."""
    if n == 0:
        return zero
    return f"{n} {one if n == 1 else many}"
