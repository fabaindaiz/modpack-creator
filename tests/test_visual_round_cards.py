"""The visual round's card macro and dialog frame (plan 2026-12-02-ronda-visual, task 5; d-7985ee-00aefe,
d-7985ee-00fa04).

The 49 boxes written by hand (`rounded-xl border border-line bg-raised`) go to two macros of `_macros.html`:
the dialogs and the jobs dropdown to `ui.dialog_frame`, the rest to `ui.panel`. `HAND_CARD_BASELINE` counts the
ones still written by hand, per file, and only shrinks (tasks 8 to 11 empty it). Tailwind sees only classes
written whole (`@source "../templates"`): a width, a kind and a state edge come from dicts of literal classes,
never from a class put together with `~`. A state edge never goes without its words (P2): `ui.panel` writes
the badge itself, and a tone without `tone_label` fails at render."""
import re
from collections import Counter

import jinja2
import pytest

from tests.test_redesign_visual import MACROS, jinja_dict, macro_body, templates, without_comments
from tests.web_rules import TEMPLATES, ratchet

# The card's frame: a class attribute with all of these is a box (the order the classes are written in does
# not matter).
CARD_CLASSES = frozenset({"rounded-xl", "border", "border-line", "bg-raised"})
CLASS_ATTRIBUTE = re.compile(r'(?<![\w:-])class="([^"]*)"')
# Boxes written by hand, per template outside `_macros.html` (2026-12-03: 46; 42 after task 6 took home.html's
# four). Each batch (tasks 8 to 11) moves its files' boxes to `ui.panel` or `ui.dialog_frame` and takes their
# keys out; none grows.
HAND_CARD_BASELINE: dict[str, int] = {
    "_my_jobs.html": 1,
    "_onboarding.html": 1,
    "activity/_job_row.html": 1,
    "knowledge/_edit_dialog.html": 1,
    "knowledge/_exists.html": 1,
    "knowledge/_mark_dialog.html": 1,
    "modpacks/_bridge_dialog.html": 1,
    "modpacks/_bridges.html": 1,
    "modpacks/_changes.html": 1,
    "modpacks/_channels.html": 1,
    "modpacks/_decide_dialog.html": 1,
    "modpacks/_import_forms.html": 3,
    "modpacks/_mods.html": 1,
    "modpacks/_pending.html": 1,
    "modpacks/_pin_confirm.html": 1,
    "modpacks/_replacements.html": 1,
    "modpacks/_suggestions.html": 1,
    "modpacks/_via_confirm.html": 1,
    "modpacks/_via_tab.html": 1,
    "modpacks/build.html": 1,
    "modpacks/compare.html": 1,
    "modpacks/detail.html": 2,
    "modpacks/import.html": 1,
    "modpacks/list.html": 1,
    "modpacks/updates.html": 3,
    "mods/_card.html": 2,
    "mods/_suggestion.html": 1,
    "notes/_dialog.html": 1,
    "notes/_note.html": 1,
    "servers/_link_confirm.html": 1,
    "servers/_update.html": 1,
    "servers/detail.html": 4,
    "settings.html": 1,
}
# The macros that draw a frame and the dicts their classes may come from. `chip` and `empty` (tasks 6 and 7b)
# fall under the same rule once they exist.
FRAME_MACROS = ("panel", "dialog_frame", "chip", "empty")
FRAME_DICTS = ("PANEL_TONES", "DIALOG_WIDTHS", "DIALOG_KINDS", "CHIP_TONES")
STATE_TONES = ("success", "warning", "danger", "info")


def render(call: str) -> str:
    from src.web import templates as web_templates

    return web_templates.env.from_string('{% import "_macros.html" as ui %}' + call).render()


def card_spans(text: str) -> list[int]:
    """The offset of each class attribute that draws the card's frame."""
    return [m.start() for m in CLASS_ATTRIBUTE.finditer(without_comments(text))
            if CARD_CLASSES <= set(m.group(1).split())]


def hand_cards() -> Counter[str]:
    found: Counter[str] = Counter()
    for path in templates():
        key = path.relative_to(TEMPLATES).as_posix()
        if key != "_macros.html" and (n := len(card_spans(path.read_text()))):
            found[key] = n
    return found


# --- The ratchet --------------------------------------------------------------------------------------------

def test_no_new_box_is_written_by_hand() -> None:
    problems = ratchet(hand_cards(), HAND_CARD_BASELINE, "HAND_CARD_BASELINE")
    assert not problems, "Una caja va en ui.panel o ui.dialog_frame (d-7985ee-00fa04):\n" + "\n".join(problems)


def test_the_ratchet_counts_the_49_boxes_of_the_round() -> None:
    """The 49 of the plan: 46 outside the macros, and the three frames `_macros.html` had (table,
    confirm_dialog, card_list), which now live in `panel` and `dialog_frame`."""
    assert sum(HAND_CARD_BASELINE.values()) + 3 <= 49
    assert sum(HAND_CARD_BASELINE.values()) == sum(hand_cards().values())


def test_the_ratchet_sees_a_planted_box() -> None:
    planted = '<div class="space-y-3 bg-raised rounded-xl border-line border p-4">x</div>'
    assert len(card_spans(planted)) == 1
    assert card_spans('{# <div class="rounded-xl border border-line bg-raised"> #}') == []
    found = hand_cards()
    found["settings.html"] += len(card_spans(planted))
    assert ratchet(found, HAND_CARD_BASELINE, "HAND_CARD_BASELINE")


def test_the_macros_draw_the_card_only_in_panel_and_dialog_frame() -> None:
    text = MACROS.read_text()
    allowed = []
    for name in ("panel", "dialog_frame"):
        body = macro_body(text, name)
        start = text.index(body)
        allowed.append((start, start + len(body)))
    outside = [text.count("\n", 0, offset) + 1 for offset in card_spans(text)
               if not any(start <= offset < end for start, end in allowed)]
    assert outside == [], f"_macros.html escribe la caja a mano en las líneas {outside}"


# --- ui.panel -----------------------------------------------------------------------------------------------

PANEL_CALL = ('{% call(part) ui.panel(title="Servidores", icon="server", count=3, id="srv", '
              'attrs={"data-x": "1", "hx-get": "/a"}) %}'
              '{% if part == "actions" %}<a href="/s">ACT</a>'
              '{% elif part == "body" %}<p>BODY</p>'
              '{% elif part == "footer" %}<a href="/t">FOOT</a>{% endif %}{% endcall %}')


def frame_classes(html: str, tag: str) -> set[str]:
    found = re.search(rf'<{tag}\b[^>]*class="([^"]*)"', html)
    assert found, html
    return set(found.group(1).split())


def test_a_panel_renders_its_parts_its_id_and_its_attributes() -> None:
    html = render(PANEL_CALL)
    opening = re.search(r"<section\b[^>]*>", html)
    assert opening, html
    assert 'id="srv"' in opening.group(0) and 'data-x="1"' in opening.group(0) and 'hx-get="/a"' in opening.group(0)
    assert CARD_CLASSES <= frame_classes(html, "section")
    assert html.index("Servidores") < html.index("ACT") < html.index("BODY") < html.index("FOOT")
    assert re.search(r"<h2\b[^>]*>\s*Servidores\s*</h2>", html), html
    assert ">3<" in html.replace(" ", "")
    # The icon sits in its chip: accent-soft behind accent-ink (d-7985ee-a2b193).
    chip = re.search(r'<span class="([^"]*)">\s*<svg[^>]*>\s*<use href="[^"]*#server"', html)
    assert chip and {"bg-accent-soft", "text-accent-ink"} <= set(chip.group(1).split()), html


def test_a_panel_without_title_actions_or_footer_draws_only_its_body() -> None:
    html = render('{% call(part) ui.panel() %}{% if part == "body" %}<p>BODY</p>{% endif %}{% endcall %}')
    assert "<h2" not in html and "BODY" in html
    assert html.count("<div") == 1, html  # the body's padding, nothing else


def test_a_flush_panel_puts_its_rows_straight_in_the_frame() -> None:
    html = render('{% call(part) ui.panel(tag="ul", flush=True) %}{% if part == "body" %}<li>A</li><li>B</li>'
                  '{% endif %}{% endcall %}')
    assert re.fullmatch(r'\s*<ul class="[^"]*">\s*<li>A</li><li>B</li>\s*</ul>\s*', html), html
    assert {"divide-y", "divide-line-soft"} <= frame_classes(html, "ul")
    padded = render('{% call(part) ui.panel() %}{% if part == "body" %}<p>x</p>{% endif %}{% endcall %}')
    assert re.search(r'<div class="p-4">\s*<p>x</p>', padded), padded


@pytest.mark.parametrize("tag", ["form", "fieldset", "article", "li", "div", "section"])
def test_a_panel_takes_the_element_it_is(tag: str) -> None:
    html = render(f'{{% call(part) ui.panel(tag="{tag}", attrs={{"name": "n"}}) %}}{{% endcall %}}')
    assert re.match(rf'\s*<{tag}\b[^>]*name="n"', html), html
    assert html.rstrip().endswith(f"</{tag}>"), html


@pytest.mark.parametrize("tone", STATE_TONES)
def test_a_state_edge_comes_with_its_badge(tone: str) -> None:
    """P2: a state's colour never says it alone; the panel writes the badge of the same tone."""
    html = render(f'{{% call(part) ui.panel(title="Servidor", tone="{tone}", tone_label="Estado X") %}}'
                  '{% endcall %}')
    classes = frame_classes(html, "section")
    edges = {c for c in classes if c.startswith("border-l-")}
    assert edges and any(tone in c for c in edges), classes
    assert "Estado X" in html
    badge = re.search(r'<span class="([^"]*)"[^>]*>\s*<svg[^>]*>.*?</svg>\s*Estado X', html, re.S)
    assert badge and "rounded-full" in badge.group(1), html


def test_a_tone_without_its_label_fails_at_render() -> None:
    with pytest.raises(jinja2.UndefinedError):
        render('{% call(part) ui.panel(title="T", tone="danger") %}{% endcall %}')


def test_a_tone_without_a_title_still_writes_its_badge() -> None:
    html = render('{% call(part) ui.panel(tone="warning", tone_label="Desviado") %}{% endcall %}')
    assert "Desviado" in html and "triangle-alert" in html


@pytest.mark.parametrize("call", [
    '{% call(part) ui.panel(tone="purple", tone_label="X") %}{% endcall %}',
    '{% call ui.dialog_frame("d", width="huge") %}{% endcall %}',
    '{% call ui.dialog_frame("d", kind="sheet") %}{% endcall %}',
    '{% call ui.dialog_frame("d", kind="popover") %}{% endcall %}',  # a dropdown is not a dialog's width
    '{% call ui.dialog_frame("d", width="menu") %}{% endcall %}',
])
def test_a_value_outside_its_dict_fails_at_render(call: str) -> None:
    with pytest.raises(jinja2.UndefinedError):
        render(call)


# --- ui.dialog_frame ----------------------------------------------------------------------------------------

def test_a_dialog_frame_is_a_dialog_of_the_chosen_width() -> None:
    widths = jinja_dict(MACROS.read_text(), "DIALOG_WIDTHS")
    for width in ("narrow", "medium", "wide"):
        html = render(f'{{% call ui.dialog_frame("d", width="{width}", attrs={{"aria-labelledby": "d-title"}}) %}}'
                      '<form>F</form>{% endcall %}')
        assert re.match(r'\s*<dialog id="d"[^>]*aria-labelledby="d-title"', html), html
        classes = frame_classes(html, "dialog")
        assert CARD_CLASSES <= classes and set(widths[width].split()) <= classes, classes
        assert {"m-auto", "p-0", "shadow-xl", "backdrop:bg-scrim/50"} <= classes
        assert "overflow-y-auto" not in classes and "<form>F</form>" in html
    scrolled = frame_classes(render('{% call ui.dialog_frame(None, width="medium", scroll=True, '
                                    'attrs={"data-autoopen": ""}) %}{% endcall %}'), "dialog")
    assert {"max-h-[calc(100dvh-2rem)]", "overflow-y-auto"} <= scrolled
    assert "id=" not in render('{% call ui.dialog_frame(None) %}{% endcall %}')


def test_the_dropdown_is_a_popover_frame_not_a_dialog() -> None:
    html = render('{% call ui.dialog_frame("my-jobs-list", width="menu", kind="popover", '
                  'attrs={"hx-get": "/trabajos/mios?lista=1"}) %}<ul>x</ul>{% endcall %}')
    assert "<dialog" not in html and re.match(r'\s*<div id="my-jobs-list"[^>]*hx-get=', html), html
    classes = frame_classes(html, "div")
    assert CARD_CLASSES <= classes and {"absolute", "z-20", "shadow-lg", "sm:w-80"} <= classes, classes


# --- Whole classes ------------------------------------------------------------------------------------------

def concatenated_classes(body: str) -> list[str]:
    """The pieces of a frame macro that build a class out of parts: a `~` inside a `class="…"`, a string
    ending in a dash joined with `~` anywhere, or a printed value in a `class="…"` that is not a lookup in
    one of FRAME_DICTS."""
    found = []
    for attribute in CLASS_ATTRIBUTE.finditer(body):
        value = attribute.group(1)
        if "~" in value:
            found.append(value)
        for expression in re.findall(r"\{\{(.*?)\}\}", value):
            if not re.fullmatch(r"\s*(?:" + "|".join(FRAME_DICTS) + r")\[\s*\w+\s*\]\s*", expression):
                found.append(expression.strip())
    found += re.findall(r"""["'][^"'\s]*-["']\s*~""", body)
    return found


def test_no_frame_macro_builds_a_class_out_of_pieces() -> None:
    text = MACROS.read_text()
    present = [name for name in FRAME_MACROS if re.search(r"\{%-?\s*macro\s+" + name + r"\(", text)]
    assert {"panel", "dialog_frame"} <= set(present)
    problems = {name: found for name in present if (found := concatenated_classes(macro_body(text, name)))}
    assert not problems, f"clases armadas por partes (Tailwind no las ve): {problems}"


@pytest.mark.parametrize("planted", [
    '<section class="rounded-xl {{ "border-l-" ~ tone }}">',
    '{% set edge = "border-l-" ~ tone %}<section class="rounded-xl">',
    '<section class="rounded-xl {{ edge }}">',
    '<dialog class="m-auto w-[min({{ size }}rem,calc(100vw-2rem))]">',
])
def test_the_whole_class_rule_sees_a_planted_piece(planted: str) -> None:
    assert concatenated_classes(planted), planted
    assert concatenated_classes('<section class="rounded-xl {{ PANEL_TONES[tone] }}">') == []


def test_every_frame_dict_holds_whole_literal_classes() -> None:
    """Each value is a list of whole classes written in `_macros.html` itself, where `@source` sees it."""
    text = MACROS.read_text()
    tones = jinja_dict(text, "PANEL_TONES")
    assert set(tones) == set(STATE_TONES)
    assert {"narrow", "medium", "wide", "menu"} == set(jinja_dict(text, "DIALOG_WIDTHS"))
    assert {"dialog", "popover"} == set(jinja_dict(text, "DIALOG_KINDS"))
    for name in FRAME_DICTS:
        for value in jinja_dict(text, name).values():
            assert f'"{value}"' in text
            assert all(re.fullmatch(r"[a-z0-9:/.\-\[\]()%,]+", c) for c in value.split()), value
    for tone, value in tones.items():
        assert re.search(rf"(?<![\w:-])border-l-{tone}\b", value), (tone, value)


def test_no_state_edge_outside_the_macros() -> None:
    """P2: a template never draws a state's left edge by hand; `ui.panel(tone=…)` draws it with its badge."""
    edge = re.compile(r"(?<![\w-])(?:[\w-]+:)*border-l-(?:" + "|".join(STATE_TONES) + r")(?:-[\w-]+)?(?![\w-])")
    found = [f"{path.relative_to(TEMPLATES)}: {m.group(0)}" for path in templates() if path != MACROS
             for m in edge.finditer(without_comments(path.read_text()))]
    assert found == []


# --- The three frames of _macros.html keep today's look --------------------------------------------------------

def test_the_table_frame_keeps_its_look() -> None:
    html = render('{% call ui.table(["A"]) %}<tr><td data-label="A">x</td></tr>{% endcall %}')
    assert CARD_CLASSES <= frame_classes(html, "div")
    scroller = re.search(r'<div class="([^"]*)">\s*<table', html)
    assert scroller and "overflow-x-auto" in scroller.group(1).split(), html


def test_the_confirm_dialog_keeps_its_look() -> None:
    html = render('{% call ui.confirm_dialog("del", "Borrar", "Borrar la regla") %}<p>x</p>{% endcall %}')
    assert re.match(r'\s*<dialog id="del" aria-labelledby="del-title"', html), html
    assert frame_classes(html, "dialog") == {"m-auto", "w-[min(32rem,calc(100vw-2rem))]", "rounded-xl", "border",
                                             "border-line", "bg-raised", "p-0", "text-ink", "shadow-xl",
                                             "backdrop:bg-scrim/50"}
    assert re.search(r'<h2 id="del-title"[^>]*>Borrar</h2>', html) and "Borrar la regla" in html


def test_the_card_list_keeps_its_look() -> None:
    html = render('{% call ui.card_list("Nada.", "Trabajos") %}<li>x</li>{% endcall %}')
    # Inside the container its columns follow (ui.CARD_LAYOUTS, owner 2026-12-03).
    assert re.match(r'\s*<div class="@container">\s*<ul\b[^>]*aria-label="Trabajos"', html), html
    assert frame_classes(html, "ul") == {"divide-y", "divide-line-soft", "rounded-xl", "border", "border-line",
                                         "bg-raised"}
    empty = render('{% call ui.card_list("Nada.") %}{% endcall %}')
    assert "aria-label" not in empty and "Nada." in empty
