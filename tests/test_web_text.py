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
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterator

import pytest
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
    assert text == EL + TIME.format(" data-absolute")


def test_the_dates_cookie_asks_for_absolute_dates() -> None:
    """D17: `dates=absolute` makes every date absolute; anything else, or none, keeps them relative."""
    assert request_context(request_with("dates=absolute"))["dates"] == "absolute"
    assert render("{{ ui.when(at) }}", at=AT) == EL + TIME.format(" data-absolute")
    for cookie in ("", "dates=relative", "dates=x"):
        assert request_context(request_with(cookie))["dates"] == "relative"
        assert "data-when-toggle" in render("{{ ui.when(at) }}", at=AT)


def test_when_html_is_the_macro_for_python() -> None:
    from src.web import when_html

    request_context(request_with())
    assert str(when_html(AT)) == render("{{ ui.when(at) }}", at=AT)
    assert str(when_html(AT, absolute=True)) == EL + TIME.format(" data-absolute")
    assert str(when_html(AT, absolute=True, article=False)) == TIME.format(" data-absolute")
    assert str(when_html(AT, article="del")) == render('{{ ui.when(at, article="del") }}', at=AT)


# «el» before an absolute day (owner, 2026-12-01): «Revisado en Modrinth el 12 nov», never «… 12 nov»;
# «hace 2 h», «ayer, 14:42» and «hace un momento» take none. The server writes the day's form (its
# text without JavaScript is the absolute UTC date); app.js swaps in `data-relative` when it says the
# date relative. After a «de» the article is «del» («el escaneo del 12 nov», «… de hace 2 h»), and a
# column or a label with a colon takes none (`article=False`).
EL = '<span data-when-article data-day="el " data-relative="">el </span>'
DEL = '<span data-when-article data-day="del " data-relative="de ">del </span>'


def said(text: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", text).split())


def test_an_absolute_day_takes_el() -> None:
    request_context(request_with())
    text = render("<p>Revisado en Modrinth {{ ui.when(at) }}.</p>", at=AT)
    assert text.startswith("<p>Revisado en Modrinth " + EL + "<button type=\"button\" data-when-toggle")
    assert said(text).startswith("Revisado en Modrinth el 2026-11-30 17:42 UTC")
    request_context(request_with("dates=absolute"))
    assert said(render("<p>creado {{ ui.when(at) }}</p>", at=AT)) == "creado el 2026-11-30 17:42 UTC"
    request_context(request_with())


def test_a_column_or_a_label_takes_no_article() -> None:
    request_context(request_with())
    assert render("{{ ui.when(at, absolute=True, article=False) }}", at=AT) == TIME.format(" data-absolute")
    assert render("{{ ui.when(at, article=False) }}", at=AT).startswith('<button type="button" data-when-toggle')
    assert "data-when-article" not in render("{{ ui.when(None) }}")


def test_after_de_the_article_is_del() -> None:
    request_context(request_with())
    text = render('<p>el escaneo {{ ui.when(at, article="del") }} tiene</p>', at=AT)
    assert text.startswith("<p>el escaneo " + DEL + "<button")
    assert said(text) == "el escaneo del 2026-11-30 17:42 UTC tiene"


def test_app_js_says_the_article_only_before_a_day() -> None:
    """The article's text comes from its attributes on every pass (a swap reads the page again), so
    it never piles up: the day's form when the date is absolute or older than yesterday, else the
    relative one."""
    source = (STATIC_DIR / "app.js").read_text()
    assert "data-when-article" in source and "'data-day'" in source and "'data-relative'" in source
    assert "function isDay(" in source


# A sentence's own «el» or «de» right before a date doubles the macro's («el el 12 nov», «de el 12 nov»):
# the date says it (`article="del"` after «de»), or the call says `article=False`.
WHEN_CALL = re.compile(r"ui\.when\((?:[^()]|\([^()]*\))*\)")
OWN_ARTICLE = re.compile(r"\b(?:el|de|del)\s*(?:\{\{-?\s*|\"\s*\)?\s*~\s*)$", re.I)


def own_article_before_when(source: str) -> list[str]:
    return [call.group() for call in WHEN_CALL.finditer(source)
            if "article=False" not in call.group() and OWN_ARTICLE.search(source[:call.start()])]


def test_no_sentence_says_its_own_article_before_a_date() -> None:
    assert own_article_before_when("<p>Revertido el {{ ui.when(at) }}</p>") == ["ui.when(at)"]
    assert own_article_before_when('<p>el escaneo de {{ ui.when(x.at, article="del") }}</p>')
    assert own_article_before_when('{{ ui.notice("lista de " ~ ui.when(p.at), "warning") }}')
    assert own_article_before_when('{{ ui.notice(("a" if x else "lista de ") ~ ui.when(p.at), "w") }}')
    assert own_article_before_when("<p>Última revisión: {{ ui.when(at, article=False) }}</p>") == []
    assert own_article_before_when("<p>escaneado {{ ui.when(at) }}</p>") == []
    assert own_article_before_when("en cola desde {{ ui.when(at) }}") == []  # «desde el 12 nov», «desde hace 2 h»
    found = {str(path.relative_to(TEMPLATES_DIR)): hits for path in sorted(Path(TEMPLATES_DIR).rglob("*.html"))
             if (hits := own_article_before_when(path.read_text()))}
    assert found == {}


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
        assert "data-when-article" not in page, "una columna de fechas no lleva «el»"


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
        if re.match(r"\{\{-?\s*ui\.when\(", tag) and "absolute=True" not in tag and "control=False" not in tag:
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


@pytest.fixture(autouse=True)
def reset_overrides() -> Iterator[None]:
    """The page tests here borrow other modules' setups, which override the container's services: reset
    them after each test, or a later module runs against these fakes (review A, I-3)."""
    yield
    import main

    for name, provider in main.container.providers.items():
        if name.endswith("Service"):
            provider.reset_override()
    request_context(request_with())


# --- Controls inside controls, on the rendered pages (review A, I-1) ------------------------------
# A template read alone does not see a <summary> a macro builds (`ui.card`): the pages are rendered
# through the app with the other modules' fakes, and no date's button and no «Ver más» may sit inside
# a summary, a link, a button or a label.

class _RenderedNesting(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.open: list[str] = []
        self.found: list[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        names = {name for name, _ in attrs}
        if tag in ("button", "details") or names & {"data-when-toggle", "data-more"}:
            if inside := [name for name in self.open if name in CONTROLS]:
                self.found.append(f"<{tag} {' '.join(sorted(names))}> dentro de {inside}")
        if tag not in VOID:
            self.open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in self.open:
            while self.open.pop() != tag:
                pass


def controls_in_controls(page: str) -> list[str]:
    parser = _RenderedNesting()
    parser.feed(page)
    return parser.found


def rendered_pages() -> dict[str, str]:
    from tests.test_web_activity import event, setup as activity
    from tests.test_web_base import client as home_client
    from tests.test_web_servers import SERVER_ID, job, setup as servers

    from tests._actors import EDITOR
    pages ={"/": home_client(EDITOR).get("/").text}
    modpacks, _, _ = setup()
    pages[f"/modpacks/{BUNDLE_ID}"] = modpacks.get(f"/modpacks/{BUNDLE_ID}").text
    pages["/modpacks"] = modpacks.get("/modpacks").text
    server_client, _ = servers()
    pages["/servers"] = server_client.get("/servers").text
    pages[f"/servers/{SERVER_ID}"] = server_client.get(f"/servers/{SERVER_ID}").text
    activity_client, jobs, audit, _ = activity()
    audit.events = [event()]
    jobs.jobs = [job(status="done", active=False)]
    pages["/jobs"] = activity_client.get("/jobs").text
    pages["/audit"] = activity_client.get("/audit").text
    return pages


def test_the_parser_sees_a_date_inside_a_summary_a_macro_built() -> None:
    request_context(request_with())
    card = render('{% call(part) ui.card("x") %}{% if part == "summary" %}{{ ui.when(at) }}{% endif %}{% endcall %}',
                  at=AT)
    assert controls_in_controls(card), "el parser no ve el botón de la fecha dentro del <summary> del macro"
    more = render('<a href="/x">{% call ui.more("m") %}x{% endcall %}</a>')
    assert controls_in_controls(more)


def test_no_date_button_nor_more_sits_inside_another_control_on_the_rendered_pages() -> None:
    request_context(request_with())
    pages = rendered_pages()
    assert any("data-when" in page for page in pages.values()), "ninguna página trae fechas: la prueba no prueba nada"
    found = {path: hits for path, page in pages.items() if (hits := controls_in_controls(page))}
    assert found == {}


def test_a_date_without_control_says_it_relative_with_no_button() -> None:
    """For a place that is itself a control (a card's summary): the relative text and its `title`; the
    card's body says the exact date, so the keyboard and the finger reach it (P19)."""
    request_context(request_with())
    text = render("{{ ui.when(at, control=False, article=False) }}", at=AT)
    assert text == TIME.format("")
    assert "<button" not in render("{{ ui.when(at, control=False) }}", at=AT)


def test_the_dashboard_cards_say_the_exact_date_in_their_body() -> None:
    from tests._actors import EDITOR
    from tests.test_web_base import T0, client as home_client

    request_context(request_with())
    text = home_client(EDITOR).get("/").text
    body = re.search(r'<details\b[^>]*id="build-card-[^"]*".*?</summary>(.*?)</details>', text, re.S)
    assert body and re.search(rf'<time datetime="{re.escape(T0.isoformat())}"[^>]*data-absolute', body.group(1)), \
        "el cuerpo de la tarjeta no dice la fecha exacta"


def test_the_polled_job_line_keeps_its_relative_date() -> None:
    """Owner, 2026-12-01: «actualizado hace 3 s», «en cola desde hace 2 h», in fragments polled every 2-3 s;
    app.js keeps an opened date open and its focus across the swap (review A, I-4; node test below)."""
    source = (TEMPLATES_DIR / "_job_progress.html").read_text()
    assert "absolute=True" not in source and "control=False" not in source


# --- app.js in node (review A, M-6, M-8, I-4) -----------------------------------------------------

FAKE_DOM = r"""
var doc;
function El(tag, attrs, children) {
  this.tagName = tag; this.attrs = attrs || {}; this.children = []; this.parentElement = null;
  this.textContent = ''; this.title = ''; this.hidden = 'hidden' in this.attrs;
  var self = this; (children || []).forEach(function (c) { self.append(c); });
}
El.prototype.append = function (c) { c.parentElement = this; this.children.push(c); return c; };
El.prototype.hasAttribute = function (n) { return n in this.attrs; };
El.prototype.getAttribute = function (n) { return n in this.attrs ? this.attrs[n] : null; };
El.prototype.setAttribute = function (n, v) { this.attrs[n] = String(v); };
El.prototype.focus = function () { doc.activeElement = this; };
El.prototype.matches = function (sel) {
  var self = this;
  return sel.split(',').some(function (one) {
    var m = /^([a-z]*)(.*)$/.exec(one.trim());
    if (m[1] && m[1] !== self.tagName) return false;
    var re = /\[([\w-]+)(?:="([^"]*)")?\]/g, a;
    while ((a = re.exec(m[2]))) { if (!(a[1] in self.attrs) || (a[2] !== undefined && self.attrs[a[1]] !== a[2])) return false; }
    return true;
  });
};
El.prototype.closest = function (sel) { var e = this; while (e) { if (e.matches(sel)) return e; e = e.parentElement; } return null; };
El.prototype.querySelectorAll = function (sel) {
  var out = []; (function walk(e) { e.children.forEach(function (c) { if (c.matches(sel)) out.push(c); walk(c); }); })(this);
  return out;
};
El.prototype.querySelector = function (sel) { return this.querySelectorAll(sel)[0] || null; };
Object.defineProperty(El.prototype, 'previousElementSibling', {get: function () {
  var s = this.parentElement.children; return s[s.indexOf(this) - 1] || null; }});
Object.defineProperty(El.prototype, 'nextElementSibling', {get: function () {
  var s = this.parentElement.children; return s[s.indexOf(this) + 1] || null; }});
// One date as ui.when writes it: the article, the button with its <time>, the exact date.
function when(iso, day, relative) {
  return [new El('span', {'data-when-article': '', 'data-day': day || 'el ', 'data-relative': relative || ''}),
          new El('button', {'data-when-toggle': '', 'aria-expanded': 'false'}, [new El('time', {datetime: iso, 'data-when': ''})]),
          new El('span', {'data-when-exact': '', hidden: ''})];
}
"""


def run_dates_js(script: str, tmp_path: Path) -> Any:
    source = (STATIC_DIR / "app.js").read_text()
    block = source[source.index("  var RELATIVE = "):source.index("  formatWhen(document);")]
    harness = tmp_path / "dates.js"
    harness.write_text(FAKE_DOM + block + script)
    run = subprocess.run(["node", str(harness)], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(run.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's dates")
def test_relative_when_says_each_age_in_spanish(tmp_path: Path) -> None:
    said = run_dates_js("""
var now = new Date(2026, 11, 1, 15, 0);
function ago(ms) { return new Date(now.getTime() - ms); }
console.log(JSON.stringify([
  relativeWhen(ago(30e3), now), relativeWhen(ago(5 * 60e3), now), relativeWhen(ago(2 * 3600e3), now),
  relativeWhen(new Date(2026, 10, 30, 14, 42), now), relativeWhen(new Date(2026, 10, 12, 9, 0), now),
  relativeWhen(new Date(2025, 10, 12, 9, 0), now),
  isDay(new Date(2026, 10, 30, 14, 42), now), isDay(new Date(2026, 10, 12, 9, 0), now)]));
""", tmp_path)
    assert said[0] == "hace un momento"
    assert said[1] == "hace 5 min" and said[2] == "hace 2 h"
    assert said[3] == "ayer, 14:42"
    assert said[4] == "12 nov" and said[5] == "12 nov 2025"
    assert said[6:] == [False, True]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's dates")
def test_format_when_says_el_only_before_a_day_and_points_the_button_at_the_exact_date(tmp_path: Path) -> None:
    said = run_dates_js("""
var old = when(new Date(Date.now() - 20 * 86400e3).toISOString());
var fresh = when(new Date(Date.now() - 2 * 3600e3).toISOString(), 'del ', 'de ');
var root = new El('div', {}, old.concat(fresh));
doc = {activeElement: null, querySelectorAll: function (s) { return root.querySelectorAll(s); }};
formatWhen(root); formatWhen(root);
console.log(JSON.stringify({
  old: old[0].textContent, fresh: fresh[0].textContent + fresh[1].children[0].textContent,
  controls: old[1].getAttribute('aria-controls'), exactId: old[2].getAttribute('id'),
  other: fresh[1].getAttribute('aria-controls')}));
""", tmp_path)
    assert said["old"] == "el " and said["fresh"] == "de hace 2 h"
    assert said["controls"] and said["controls"] == said["exactId"], "aria-controls no apunta a la fecha exacta (M-8)"
    assert said["other"] and said["other"] != said["controls"]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's dates")
def test_a_polled_swap_keeps_an_opened_date_open_and_its_focus(tmp_path: Path) -> None:
    """I-4: the job banner is replaced every 2 s; the opened exact date and the focus come back."""
    said = run_dates_js("""
var iso = new Date(Date.now() - 3 * 86400e3).toISOString();
var before = when(iso);
var banner = new El('div', {'data-job': 'j1'}, before);
var root = new El('div', {}, [banner]);
doc = {activeElement: null, querySelectorAll: function (s) { return root.querySelectorAll(s); }};
formatWhen(root);
setWhenOpen(before[1], true);
before[1].focus();
keepWhen(doc);
// htmx replaces the fragment: new elements, same job and date; the focus falls to the page.
root.children = []; doc.activeElement = null;
var after = when(iso);
root.append(new El('div', {'data-job': 'j1'}, after));
formatWhen(root);
restoreWhen(doc);
console.log(JSON.stringify({open: after[1].getAttribute('aria-expanded'), shown: !after[2].hidden,
  focused: doc.activeElement === after[1]}));
""", tmp_path)
    assert said == {"open": "true", "shown": True, "focused": True}


# htmx 2.0.11's order inside one swap (read in dist/htmx.min.js): `htmx:beforeSwap`, then for each
# out-of-band element `htmx:oobBeforeSwap`, its swap, `htmx:oobAfterSwap`; then the main swap, and
# `htmx:afterSwap` once all of it is in place. The fake document records app.js's own listeners
# (`watchWhen`) and fires them in that order.
POLLED_JOBS = r"""
var listeners = {};
var root = new El('div', {});
doc = {activeElement: null, body: null,
  querySelectorAll: function (s) { return root.querySelectorAll(s); },
  addEventListener: function (name, fn) { (listeners[name] = listeners[name] || []).push(fn); }};
function fire(name) { (listeners[name] || []).forEach(function (fn) { fn({detail: {}}); }); }
// «Mis trabajos» as _my_jobs.html draws it: the list (one job, its «actualizado» date) and the count.
function jobs(iso) {
  var date = when(iso, 'el ', '');
  return new El('ul', {id: 'my-jobs-list'}, [new El('li', {}, [
    new El('div', {'data-job': 'j1'}, [new El('p', {}, date)])])]);
}
function count() { return new El('span', {id: 'my-jobs-count'}); }
watchWhen(doc);
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's dates")
def test_my_jobs_poll_keeps_an_opened_date_across_its_out_of_band_count(tmp_path: Path) -> None:
    """Review B, N-1: the «Mis trabajos» poll swaps its out-of-band count before the list. The kept
    state must survive that and come back only once the list is in place; and the running job's date
    moved meanwhile (`updated_at`), so the toggle is matched by its job and place, not its datetime."""
    said = run_dates_js(POLLED_JOBS + """
var first = jobs(new Date(Date.now() - 3 * 86400e3).toISOString());
root.append(first); root.append(count());
formatWhen(root);
var toggle = first.querySelector('[data-when-toggle]');
setWhenOpen(toggle, true); toggle.focus();
fire('htmx:beforeSwap');
fire('htmx:oobBeforeSwap');
root.children[1] = count(); root.children[1].parentElement = root;     // the count, out of band
fire('htmx:oobAfterSwap');
var next = jobs(new Date(Date.now() - 2 * 86400e3).toISOString());      // the job moved
root.children[0] = next; next.parentElement = root; doc.activeElement = null;
fire('htmx:afterSwap');
var again = next.querySelector('[data-when-toggle]');
console.log(JSON.stringify({open: again.getAttribute('aria-expanded'),
  shown: !again.nextElementSibling.hidden, focused: doc.activeElement === again}));
""", tmp_path)
    assert said == {"open": "true", "shown": True, "focused": True}


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's dates")
def test_a_poll_never_opens_a_date_that_was_closed_nor_takes_a_focus_the_person_moved(tmp_path: Path) -> None:
    """The other side of N-1: a closed date stays closed, and a focus already elsewhere stays there."""
    said = run_dates_js(POLLED_JOBS + """
var first = jobs(new Date(Date.now() - 3 * 86400e3).toISOString());
root.append(first); root.append(count());
formatWhen(root);
var elsewhere = new El('a', {});
elsewhere.focus();
fire('htmx:beforeSwap');
var next = jobs(new Date(Date.now() - 2 * 86400e3).toISOString());
root.children[0] = next; next.parentElement = root;
fire('htmx:afterSwap');
var again = next.querySelector('[data-when-toggle]');
console.log(JSON.stringify({open: again.getAttribute('aria-expanded'), focused: doc.activeElement === elsewhere}));
""", tmp_path)
    assert said == {"open": "false", "focused": True}
