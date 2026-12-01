"""How the panel shortens text that does not fit (F1, P8 of the redesign), and how it says dates and
counts (F2 task 1; spec P12, P19, D3, D17).

A version is cut in the middle, never at the end: `0.5.13+mc1.20.1` keeps its start and its end,
which is where versions differ. The full value stays in `title` and in the text for screen readers.

A date is written once, by `ui.when` (or `when_html` from Python): a `<time>` with its ISO
`datetime` and the UTC time said, so a page without JavaScript still reads «2026-11-30 17:42 UTC»;
app.js turns it into a relative date («hace 2 h», «ayer, 14:42») or, with `data-absolute`, the
absolute local one. With relative dates, the exact one opens from a button: pointer, finger and
keyboard, never only a `title` (P19). The `dates` cookie («Fechas» in Ajustes, D17) set to `absolute`
asks for the absolute date everywhere. A count says its noun through one helper, `plural`, and zero
has its word («Sin builds»).
"""
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from starlette.requests import Request

from src.web import STATIC_DIR, TEMPLATES_DIR, middle_ellipsis, request_context, templates
from src.web.text import plural
from tests.test_web_modpacks import BUNDLE_ID, card, row, setup

# Real versions from tests/fixtures/modrinth (Sodium and Iris).
SODIUM = "mc1.21.11-0.8.15-beta.1-fabric"
IRIS = "1.10.8+1.21.11-fabric"


def test_middle_ellipsis_keeps_both_ends() -> None:
    assert middle_ellipsis("1.20.1-0.5.13+mc1.20.1", 14) == "1.20.1-…1.20.1"
    cut = middle_ellipsis(SODIUM, 20)
    assert len(cut) == 20 and cut.startswith("mc1.21.11-") and cut.endswith("-fabric") and "…" in cut


def test_middle_ellipsis_leaves_short_values() -> None:
    assert middle_ellipsis("0.5.13", 14) == "0.5.13"
    assert middle_ellipsis("x" * 18) == "x" * 18


def test_version_cells_cut_in_the_middle() -> None:
    client, modpack, _ = setup()
    modpack.rows = [row("P1", "Sodium", build_version=SODIUM, newer_version=IRIS)]
    sodium = card(client.get(f"/modpacks/{BUNDLE_ID}").text, "P1")
    [cell] = re.findall(r'<span class="[^"]*font-mono[^"]*" title="([^"]*)">(.*?)</span>\s*</summary>', sodium, re.S)
    title, inner = cell
    full = f"{SODIUM} → {IRIS}"
    assert title == full
    assert f'<span class="sr-only">{full}</span>' in inner
    shown = re.findall(r'<span[^>]*aria-hidden="true"[^>]*>(.*?)</span>', inner, re.S)
    assert shown and all("…" in text and SODIUM not in text for text in shown)
    for text in shown:  # both ends of the build's version stay visible
        assert text.strip().startswith("mc1.21") and "abric → 1.10" in text and text.strip().endswith("bric")
    assert "truncate" not in re.search(r'<span class="([^"]*font-mono[^"]*)" title=', sodium).group(1)  # type: ignore[union-attr]


# --- Dates and plurals (F2 task 1) ----------------------------------------------------------------

AT = datetime(2026, 11, 30, 17, 42, 5, tzinfo=timezone.utc)
TIME = ('<time datetime="2026-11-30T17:42:05+00:00" data-when{} class="whitespace-nowrap tabular-nums">'
        '2026-11-30 17:42 UTC</time>')


def render(source: str, **context: Any) -> str:
    return templates.env.from_string('{% import "_macros.html" as ui %}' + source).render(**context)


def request_with(cookie: str = "") -> Request:
    headers = [(b"cookie", cookie.encode())] if cookie else []
    return Request({"type": "http", "method": "GET", "path": "/", "headers": headers, "query_string": b""})


def test_when_writes_utc_said_and_a_datetime() -> None:
    request_context(request_with())
    assert TIME.format("") in render("{{ ui.when(at) }}", at=AT)
    # MongoDB gives naive datetimes back, and they are UTC: the ISO says so, or the browser reads local.
    assert TIME.format("") in render("{{ ui.when(at) }}", at=AT.replace(tzinfo=None))


def test_a_relative_date_opens_the_exact_one_from_a_button() -> None:
    """P19: the relative date is the label of a button that shows the absolute local time beside it
    (app.js fills it): the finger and the keyboard reach it, not only the pointer's `title`."""
    request_context(request_with())
    text = render("<p>Hecho {{ ui.when(at) }}.</p>", at=AT)
    button = re.search(r'<button type="button" data-when-toggle aria-expanded="false"[^>]*>(.*?)</button>', text)
    assert button and button.group(1) == TIME.format("")
    assert re.search(r'</button><span data-when-exact hidden[^>]*></span>', text)
    assert "Hecho <" in text and "</span>.</p>" in text  # no stray whitespace around it


def test_an_absolute_date_has_no_button() -> None:
    request_context(request_with())
    text = render("{{ ui.when(at, absolute=True) }}", at=AT)
    assert text == TIME.format(" data-absolute")


def test_the_dates_cookie_asks_for_absolute_dates() -> None:
    """D17: `dates=absolute` makes every date absolute; anything else, or none, keeps them relative."""
    assert request_context(request_with("dates=absolute"))["dates"] == "absolute"
    assert render("{{ ui.when(at) }}", at=AT) == TIME.format(" data-absolute")
    for cookie in ("", "dates=relative", "dates=x"):
        assert request_context(request_with(cookie))["dates"] == "relative"
        assert "data-when-toggle" in render("{{ ui.when(at) }}", at=AT)


def test_when_html_is_the_macro_for_python() -> None:
    from src.web import when_html

    request_context(request_with())
    assert str(when_html(AT)) == render("{{ ui.when(at) }}", at=AT)
    assert str(when_html(AT, absolute=True)) == TIME.format(" data-absolute")


def test_when_without_a_value_says_so() -> None:
    assert render("{{ ui.when(None) }}") == '<span class="text-muted">Sin fecha</span>'


def test_plural_has_a_word_for_zero() -> None:
    assert plural(0, "build", "builds", "Sin builds") == "Sin builds"
    assert plural(1, "build", "builds", "Sin builds") == "1 build"
    assert plural(3, "build", "builds", "Sin builds") == "3 builds"
    assert render('{{ 2 | plural("mod", "mods", "Sin mods") }}') == "2 mods"
    assert render('{{ ui.count(n, "archivo", "archivos", "Sin archivos") }}', n=0) == "Sin archivos"
    assert render('{{ ui.count(n, "archivo", "archivos", "Sin archivos") }}', n=1) == "1 archivo"


def test_app_js_formats_when_on_load_and_after_swap() -> None:
    """Review focus 3: a fragment htmx swaps in later is converted too; P19: the button opens the exact date."""
    source = (STATIC_DIR / "app.js").read_text()
    assert "function formatWhen(" in source
    assert "RelativeTimeFormat" in source and "'es'" in source and "numeric: 'auto'" in source
    assert "hace un momento" in source
    assert re.search(r"addEventListener\('htmx:afterSwap'[^;]*?formatWhen", source, re.S)
    assert re.search(r"addEventListener\('htmx:oobAfterSwap'[^;]*?formatWhen", source, re.S)
    assert re.search(r"^  formatWhen\(document\);$", source, re.M)
    assert "data-when-toggle" in source and "aria-expanded" in source and "data-when-exact" in source


def test_audit_dates_are_absolute() -> None:
    """D3: the audit is read as a record, in absolute local time, as are the jobs' lists; there the
    date sits in a card's <summary>, where a button would be a control inside a control."""
    from tests.test_web_activity import event, setup as activity
    from tests.test_web_servers import job

    client, jobs, audit, _ = activity()
    audit.events = [event()]
    jobs.jobs = [job(status="done", active=False)]
    for page in (client.get("/audit").text, client.get("/jobs").text, client.get(f"/jobs/{jobs.jobs[0].id}/row").text):
        assert re.search(r"<time [^>]*data-when data-absolute", page)
        assert "data-when-toggle" not in page


# The controls a relative date's button may not sit in: a button inside one of them is a control
# inside a control (invalid HTML, and a click that both opens the date and follows the link).
CONTROLS = {"summary", "a", "button", "label"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}|\{#.*?#\}", re.S)


class _Nesting(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.open: list[str] = []
        self.found: list[tuple[int, list[str]]] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "x-when":
            if inside := [name for name in self.open if name in CONTROLS]:
                self.found.append((self.getpos()[0], inside))
        elif tag not in VOID:
            self.open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag != "x-when" and tag in self.open:
            while self.open.pop() != tag:
                pass


def relative_dates_in_controls(source: str) -> list[tuple[int, list[str]]]:
    """Each relative `ui.when` written inside a summary, a link, a button or a label: (line, those tags)."""
    def mark(match: re.Match[str]) -> str:
        tag = match.group()
        if re.match(r"\{\{-?\s*ui\.when\(", tag) and "absolute=True" not in tag:
            return "<x-when></x-when>"
        return re.sub(r"[^\n]", " ", tag)
    parser = _Nesting()
    parser.feed(JINJA.sub(mark, source))
    return parser.found


def test_a_relative_date_is_never_inside_another_control() -> None:
    assert relative_dates_in_controls('<a href="/x">{{ ui.when(at) }}</a>') == [(1, ["a"])]
    assert relative_dates_in_controls('<summary><span>{{ ui.when(at, absolute=True) }}</span></summary>') == []
    found = {str(path.relative_to(TEMPLATES_DIR)): hits for path in sorted(Path(TEMPLATES_DIR).rglob("*.html"))
             if (hits := relative_dates_in_controls(path.read_text()))}
    assert found == {}
