"""The visual round's empty states (plan 2026-12-02-ronda-visual, task 7b; d-7985ee-4a33c9; spec REQ-10).

An empty state is an icon in its chip, one sentence and the next step, as a button or a link: `ui.empty(icon,
text, action)`, drawn on `ui.panel`, and the same `action` (with `empty_icon`) on `ui.table` and
`ui.card_list` next to their `empty`. `EMPTY_BASELINE` counts, per template, the empty states still written by
hand (a `text-muted` block whose text starts with «No hay», «Sin » or «Todavía no») and every empty state of
a macro without its next step; it only shrinks (task 6 and the batches 8 to 11 empty their files' keys).
`EMPTY_WITHOUT_ACTION` is the short list of empty states with no next step, each with its reason."""
import re
from collections import Counter
import pytest

from tests.test_redesign_visual import MACROS, balanced, macro_body, split_arguments, templates, without_comments
from tests.test_visual_round_cards import CARD_CLASSES, frame_classes, render
from tests.web_rules import ROOT, TEMPLATES, ratchet

ICONS = set((ROOT / "src/web/assets/icons.txt").read_text().split())

# A block written by hand that says «there is nothing»: a <p>, <li>, <td> or <div> with `text-muted` whose
# text starts with one of these. An inline <span> («Sin modpack» in a row's cell) is a datum, not a state.
EMPTY_STARTS = ("No hay", "Sin ", "Todavía no")
HAND_EMPTY = re.compile(r"""<(p|li|td|div)\b[^>]*\bclass="[^"]*(?<![\w:-])text-muted(?![\w-])[^"]*"[^>]*>\s*(?:"""
                        + "|".join(re.escape(start) for start in EMPTY_STARTS) + ")")
# `ui.empty_body` is the empty state inside a panel that already frames it, as a table's (task 11: the server's
# «No hay nada que importar», beside the import's place); it takes the same arguments as `ui.empty`.
EMPTY_CALL = re.compile(r"(?<![\w.])ui\.(table|card_list|empty_body|empty)\(")

# The empty states with no next step, by template and a piece of their sentence, each with its reason.
EMPTY_WITHOUT_ACTION: dict[tuple[str, str], str] = {
    ("modpacks/_builds.html", "Sin builds. Crea uno"):
        "«Crear build», el paso siguiente, está justo encima en el mismo fragmento; un segundo botón lo repetiría.",
    ("modpacks/_local_files.html", "Sin archivos locales."):
        "Nunca se ve: modpacks/detail.html incluye la tabla solo si el modpack tiene archivos locales.",
    ("mods/_versions.html", "no tiene versiones de este mod."):
        "En la lista parcial, «Cargar todas desde Modrinth» está justo encima; en la completa no hay nada que hacer.",
    ("servers/_compare.html", "Ninguna diferencia con el build"):
        "El servidor coincide con el build: el aviso de arriba lo dice y no hay nada que hacer.",
    ("settings/_api_keys.html", "Todavía no hay claves de API."):
        "«Crear una clave», el paso siguiente, está justo encima en el mismo fragmento; sin login reciente, o apagadas, ese panel dice por qué no.",
    ("servers/list.html", "Todos los servidores del panel ya están aquí."):
        "Es el estado bueno: no falta ningún servidor por agregar.",
    ("activity/audit.html", "No hay eventos con ese filtro."):
        "Los filtros, justo encima, dicen qué cambiar: cada opción con su cuenta, y «Limpiar» junto a «Filtrar».",
}

# Empty states without their macro or without their next step, per template outside `_macros.html`
# (2026-12-03: 22 in 15 files; 17 in 14 after task 6 took home.html's five; 13 in 11 after task 8, batch A,
# took activity's and knowledge's four). Task 6 and the batches 8 to 11 move their files' to `ui.empty` and
# take their keys out; none grows.
EMPTY_BASELINE: dict[str, int] = {
    "modpacks/_changes.html": 1,
    "modpacks/_mods.html": 2,
    "modpacks/_replacements.html": 1,
    "modpacks/_suggestions.html": 1,
    "modpacks/list.html": 1,
    "modpacks/updates.html": 1,
    "mods/_changelog.html": 1,
    "mods/_history.html": 1,
    "servers/_link_bundle.html": 1,
    "servers/_new_modpack.html": 1,
}
# The six files no batch owns (task 7b): they stay at 0.
OWNED_BY_7B = ("servers/list.html", "knowledge/list.html", "servers/_compare.html", "mods/_versions.html",
               "modpacks/_local_files.html", "modpacks/_builds.html")


def empty_calls(text: str) -> list[tuple[int, str, list[str]]]:
    """(offset, macro, arguments) of each `ui.table`, `ui.card_list` and `ui.empty` call."""
    calls = []
    for found in EMPTY_CALL.finditer(text):
        arguments, _ = balanced(text, found.end() - 1)
        calls.append((found.start(), found.group(1), split_arguments(arguments)))
    return calls


def keyword(arguments: list[str], name: str) -> str | None:
    for argument in arguments:
        if found := re.match(rf"{name}\s*=(?!=)\s*(.*)", argument, re.S):
            return found.group(1)
    return None


def sentence_and_action(macro: str, arguments: list[str]) -> tuple[str | None, str | None]:
    """The empty sentence a call gives (None: the macro's default, never shown by these calls) and its
    action (None: none)."""
    positional = [a for a in arguments if not re.match(r"\w+\s*=(?!=)", a)]
    if macro in ("empty", "empty_body"):
        text = positional[1] if len(positional) > 1 else keyword(arguments, "text")
        action = positional[2] if len(positional) > 2 else keyword(arguments, "action")
    elif macro == "card_list":
        text = positional[0] if positional else keyword(arguments, "empty")
        action = keyword(arguments, "action")
    else:
        text, action = keyword(arguments, "empty"), keyword(arguments, "action")
    return text, None if action is None or action.strip() == "None" else action


def excused(key: str, sentence: str) -> bool:
    return any(file == key and piece in sentence for file, piece in EMPTY_WITHOUT_ACTION)


def empty_states(key: str, text: str) -> int:
    """The empty states of one template still written by hand or without their next step."""
    text = without_comments(text)
    found = len(HAND_EMPTY.findall(text))
    for _, macro, arguments in empty_calls(text):
        sentence, action = sentence_and_action(macro, arguments)
        if sentence is not None and action is None and not excused(key, sentence):
            found += 1
    return found


def counted() -> Counter[str]:
    found: Counter[str] = Counter()
    for path in templates():
        key = path.relative_to(TEMPLATES).as_posix()
        if key != "_macros.html" and (n := empty_states(key, path.read_text())):
            found[key] = n
    return found


# --- The ratchet --------------------------------------------------------------------------------------------

def test_every_empty_state_goes_through_ui_empty_with_its_next_step() -> None:
    problems = ratchet(counted(), EMPTY_BASELINE, "EMPTY_BASELINE")
    assert not problems, ("Un estado vacío va en ui.empty, o en el `empty` de ui.table o ui.card_list, con su "
                          "paso siguiente en `action` (d-7985ee-4a33c9):\n" + "\n".join(problems))


def test_the_six_files_of_task_7b_have_no_empty_state_left() -> None:
    assert not set(OWNED_BY_7B) & set(EMPTY_BASELINE)
    assert all((TEMPLATES / key).is_file() for key in OWNED_BY_7B)


@pytest.mark.parametrize("planted", [
    '<p class="text-sm text-muted">No hay nada aquí.</p>',
    '<li class="px-3 text-muted">\n  Sin resultados.</li>',
    '<div class="text-muted">Todavía no se buscó.</div>',
    '{% call ui.table(["A"], empty="Sin filas.") %}{% endcall %}',
    '{% call ui.card_list("Sin tarjetas.", "Cosas") %}{% endcall %}',
    '{{ ui.empty("inbox", "Sin cosas.") }}',
    '{{ ui.empty("inbox", "Sin cosas.", action=None) }}',
    '{{ ui.empty_body("inbox", "Sin cosas.") }}',  # inside a panel that frames it (task 11)
])
def test_the_ratchet_sees_a_planted_empty_state(planted: str) -> None:
    assert empty_states("settings.html", planted) == 1
    found = counted()
    found["settings.html"] += empty_states("settings.html", planted)
    assert ratchet(found, EMPTY_BASELINE, "EMPTY_BASELINE")


@pytest.mark.parametrize("spared", [
    '<td><span class="text-muted">Sin modpack</span></td>',  # a datum in a cell
    '{# <p class="text-muted">No hay nada.</p> #}',
    '{% call ui.table(["A"], caption="A") %}{% endcall %}',  # no sentence: the block is never empty
    '{% call ui.table(["A"], empty="Sin filas.", action=ui.next_step("Crear una", "/a")) %}{% endcall %}',
    '{% call ui.card_list("Sin tarjetas.", "Cosas", action=ui.button("Buscar", attrs={"hx-get": "/b"})) %}'
    '{% endcall %}',
    '{{ ui.empty("inbox", "Sin cosas.", ui.next_step("Crear una", "/a")) }}',
    '{{ ui.empty("inbox", "Sin cosas.", action=ui.link_button("Ver todas", "/a")) }}',
    '{{ ui.empty_body("inbox", "Sin cosas.", action=ui.button("Buscar", attrs={"hx-get": "/b"})) }}',
])
def test_the_ratchet_spares_an_empty_state_with_its_step(spared: str) -> None:
    assert empty_states("settings.html", spared) == 0


def test_every_excused_empty_state_has_its_reason_and_exists() -> None:
    """The short list stays short and true: each entry names a call with no action that still exists."""
    # Seven since task 8 let the audit's filter in (the plan's own example); the list stays short.
    assert len(EMPTY_WITHOUT_ACTION) <= 7
    for (key, piece), reason in EMPTY_WITHOUT_ACTION.items():
        assert len(reason.split()) >= 5, (key, piece)
        text = without_comments((TEMPLATES / key).read_text())
        matching = [sentence for _, macro, arguments in empty_calls(text)
                    if (pair := sentence_and_action(macro, arguments))[0] and piece in (sentence := pair[0])
                    and pair[1] is None]
        assert len(matching) == 1, (key, piece, matching)


# --- ui.empty -----------------------------------------------------------------------------------------------

def test_an_empty_state_is_a_panel_with_its_icon_its_sentence_and_its_step() -> None:
    html = render('{{ ui.empty("server", "Todavía no hay servidores.", '
                  'action=ui.next_step("Ver los servidores del panel", "#altas", kind="secondary")) }}')
    assert CARD_CLASSES <= frame_classes(html, "div"), html
    chip = re.search(r'<span class="([^"]*)">\s*<svg[^>]*>\s*<use href="[^"]*#server"', html)
    assert chip and {"bg-accent-soft", "text-accent-ink"} <= set(chip.group(1).split()), html
    assert re.search(r"<p\b[^>]*>\s*Todavía no hay servidores\.\s*</p>", html), html
    assert html.index("#server") < html.index("Todavía no hay") < html.index('href="#altas"')
    assert "Ver los servidores del panel" in html


def test_an_empty_state_without_a_step_draws_no_empty_slot() -> None:
    html = render('{{ ui.empty("inbox", "Sin cosas.") }}')
    assert "Sin cosas." in html and "<a " not in html and "<button" not in html
    assert html.count("<div") == 3, html  # the frame, its padding and the state's column: no action row


def test_the_empty_macro_draws_no_frame_by_hand_and_no_class_out_of_pieces() -> None:
    """It sits on `ui.panel` (HAND_CARD_BASELINE's rule) and every class is written whole."""
    body = macro_body(MACROS.read_text(), "empty")
    assert "panel(" in body
    assert not CARD_CLASSES <= set(re.findall(r"[\w:\[\]/.-]+", body))
    assert "~" not in "".join(re.findall(r'class="([^"]*)"', body))


# --- table and card_list ------------------------------------------------------------------------------------

def test_a_table_shows_its_empty_state_with_its_icon_and_step() -> None:
    html = render('{% call ui.table(["A", "B"], empty="Sin filas.", empty_icon="server", '
                  'action=ui.next_step("Crear una fila", "/a")) %}{% endcall %}')
    row = re.search(r'<tr><td colspan="2"[^>]*>(.*?)</td></tr>', html, re.S)
    assert row, html
    assert "#server" in row.group(1) and "Sin filas." in row.group(1) and 'href="/a"' in row.group(1)
    full = render('{% call ui.table(["A"], empty="Sin filas.", action=ui.next_step("Crear una fila", "/a")) %}'
                  '<tr><td data-label="A">x</td></tr>{% endcall %}')
    assert "Sin filas." not in full and 'href="/a"' not in full


def test_a_card_list_shows_its_empty_state_with_its_icon_and_step() -> None:
    html = render('{% call ui.card_list("Sin tarjetas.", "Cosas", empty_icon="server", '
                  'action=ui.button("Buscar ahora", attrs={"hx-get": "/b"})) %}{% endcall %}')
    item = re.search(r"<li\b[^>]*>(.*?)</li>", html, re.S)
    assert item and "#server" in item.group(1) and "Sin tarjetas." in item.group(1), html
    assert 'hx-get="/b"' in item.group(1)
    full = render('{% call ui.card_list("Sin tarjetas.", action=ui.button("Buscar ahora")) %}<li>x</li>{% endcall %}')
    assert "Sin tarjetas." not in full and "Buscar ahora" not in full


def test_a_table_without_a_step_still_draws_its_icon() -> None:
    html = render('{% call ui.table(["A"], empty="Sin filas.") %}{% endcall %}')
    assert "#inbox" in html and "Sin filas." in html and "<a " not in html


# --- Icons --------------------------------------------------------------------------------------------------

def empty_icons(text: str) -> set[str]:
    found = set()
    for _, macro, arguments in empty_calls(without_comments(text)):
        if macro in ("empty", "empty_body") and arguments:
            found.add(arguments[0])
        if (icon := keyword(arguments, "empty_icon")) is not None:
            found.add(icon)
    return {name.strip("\"'") for name in found}


def test_every_empty_state_icon_is_in_the_sprite() -> None:
    used = set().union(*(empty_icons(path.read_text()) for path in templates()))
    defaults = set(re.findall(r'empty_icon="([\w-]+)"', MACROS.read_text()))
    assert defaults == {"inbox"}
    assert used and used | defaults <= ICONS, sorted((used | defaults) - ICONS)


# --- The six files, rendered ------------------------------------------------------------------------------

def render_template(name: str, **context: object) -> str:
    from src.web import templates as web_templates

    return web_templates.env.get_template(name).render(**context)


def test_the_compare_partial_says_there_is_no_difference() -> None:
    comparison = {"in_sync": True, "different_version": [], "missing": [], "extra": [], "unknown": [],
                  "matching": [], "client_only": set()}
    html = render_template("servers/_compare.html", comparison=comparison, build_number=4, titles={}, versions={})
    assert "Ninguna diferencia con el build 4." in html and "#git-compare" in html
    assert 'id="compare"' in html


def test_the_versions_partial_says_there_are_none_with_its_icon() -> None:
    html = render_template("mods/_versions.html", project_id="abc", versions=[], partial=False, failure=None)
    assert "Modrinth no tiene versiones de este mod." in html and "#history" in html
    assert 'id="mod-versions"' in html


def test_the_icons_this_task_adds_are_listed() -> None:
    assert {"inbox", "book-open", "git-compare", "history"} <= ICONS
