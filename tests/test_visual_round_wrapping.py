"""Short text never splits over lines, and no word is cut in two (the owner, 2026-12-03, on the home page's columns:
«hay un fallo claro de columnas con mal ancho»; «un texto no debería nunca partirse en muchas líneas, sobre todo si
es corto»). The sweep counts both on every page: `wrapped_short` and `split_words`."""

import inspect
import re
from pathlib import Path
from typing import Any

import scripts.visual_sweep as sweep

RETURN = ("return {small_targets, crowded, primaries, low_contrast, truncated, wrapped_labels, wrapped_short, "
          "split_words, section_scroll};")


def _segment(start: str, end: str) -> str:
    js: str = sweep.MEASURE_JS
    return js[js.index(start):js.index(end, js.index(start))]


def test_the_measure_returns_both_counts() -> None:
    assert RETURN in sweep.MEASURE_JS


def test_wrapped_short_counts_any_short_text_on_more_than_one_line() -> None:
    """Any element, not only labels: a table cell, a column of a card's line, a heading. Its whole text is at most
    24 characters, it is not a piece of a sentence (its block holds at most 40), and its text spans more than 1.6 ×
    its line-height. What `wrapped_labels` already counts is not counted twice."""
    short = _segment("const wrapped_short = [];", "const split_words = [];")
    assert "if (el.closest(LABELS)) continue;" in short
    assert "text.length === 0 || text.length > 24" in short
    assert "getComputedStyle(block).display.startsWith('inline')" in short
    assert "squash(block.textContent).length > 40" in short
    assert "range.getClientRects()" in short
    assert "bottom - top > 1.6 * line" in short


def test_split_words_counts_a_word_whose_letters_land_on_two_lines() -> None:
    """«Operato/r», «program/ado»: a column squeezed to nothing with `overflow-wrap: break-word` cuts a word anywhere.
    Every word of 2 to 20 characters is a range; more than one line top among its rects is a cut. A longer token (an id,
    a path) must break, or it widens the page."""
    split = _segment("const split_words = [];", "let section_scroll = 0;")
    assert "/\\S{2,}/g" in split
    assert "range.setStart(node, match.index);" in split
    assert "range.setEnd(node, match.index + match[0].length);" in split
    assert "tops.size > 1" in split
    assert "if (match[0].length > 20) continue;" in split


def test_the_redesign_counts_and_details_carry_both() -> None:
    """With text at 200 % a short text may take the lines it needs (HIG), as `wrapped_labels`; a word is never cut."""
    redesign = inspect.getsource(sweep.check_redesign)
    assert '"wrapped_short": 0 if context == TEXT_ZOOM else len(found["wrapped_short"])' in redesign
    assert '"split_words": len(found["split_words"])' in redesign
    assert '"wrapped_short": found["wrapped_short"][:DETAIL_LIMIT]' in redesign
    assert '"split_words": found["split_words"][:DETAIL_LIMIT]' in redesign


# --- What the sweep of 2026-12-03 found outside the jobs list, each fixed here; the dashboard's and the audit's
# lists are in tests/test_web_tables.py. Widths are Inter's, measured with the panel's own font (measure.mjs,
# 2026-12-03): `text-sm` is 15 px, `text-xs` 13 px; `font-medium` adds about 3%.

TEMPLATES = Path(__file__).resolve().parent.parent / "src" / "web" / "templates"
SHORT = 24  # characters: a text up to this long never wraps
WRAPPING = {"break-words", "break-all", "wrap-anywhere", "hyphens-auto"}


def _render(source: str, **context: Any) -> str:
    from src.web import templates

    return templates.env.from_string('{% import "_macros.html" as ui %}' + source).render(**context)


def _classes(html: str, text: str) -> set[str]:
    """The classes of the innermost element whose own text is `text`."""
    found = re.search(r'class="([^"]*)"[^>]*>\s*' + re.escape(text) + r"\s*<", html)
    assert found, f"no element holds «{text}»"
    return set(found.group(1).split())


def test_a_short_button_label_never_wraps_and_a_long_one_may() -> None:
    """«Comparar con el anterior» wrapped at 1280 px in the builds' column; «Descargar .mrpack» at text 200 %. A
    label of up to 24 characters is on one line (24 characters at 15 px are about 13 rem: it fits at 360 px)."""
    for source in ('{{ ui.link_button("Comparar con el anterior", "/x", small=True) }}',
                   '{{ ui.link_button("Descargar .mrpack", "/x") }}',
                   '{{ ui.button("Aprobar y recomendar", small=True) }}',
                   '{{ ui.next_step("Crear uno", "/x") }}'):
        html = _render(source)
        assert "whitespace-nowrap" in re.search(r'class="([^"]*)"', html).group(1).split(), source  # type: ignore[union-attr]
    long = _render('{{ ui.link_button("Simular instalación del build 3 en Un servidor", "/x") }}')
    assert "whitespace-nowrap" not in long


def test_a_linked_servers_name_keeps_its_words() -> None:
    """«Un nombre de servidor exageradamente largo…» cut «exageradamente», «comporta» and «caracteres» at 1280 px:
    the name was `flex-1` from nothing with `break-words`, beside its badge and button. It now starts from 12 rem
    (a word of 20 characters, about 10 rem), so the badge and the button go to the next line before it shrinks,
    and only a word longer than the line breaks."""
    detail = (TEMPLATES / "modpacks" / "detail.html").read_text()
    link = re.search(r'<a href="/servers/\{\{ server\.id \}\}" class="([^"]*)"', detail)
    assert link
    tokens = set(link.group(1).split())
    assert not WRAPPING & tokens, tokens
    assert {"flex-1", "basis-48", "wrap-break-word"} <= tokens, tokens


# The onboarding steps' labels of up to 24 characters, `font-medium` at 15 px, in rem.
STEP_LABEL_REM = {"Escaneado": 4.88, "Modpack vinculado": 8.68, "Nada por decidir": 7.39, "Build creado": 5.56,
                  "Con mods": 4.52, "Servidor vinculado": 8.30, "Simulado": 4.09}


def test_an_onboarding_steps_label_keeps_its_line() -> None:
    """At 360 px «Build creado», «Servidor vinculado», «Modpack vinculado» and «Nada por decidir» wrapped: the note
    beside them («después de «Servidor vinculado»») does not shrink, so the label's column did, to almost nothing.
    The step's text starts from 12 rem, wider than any short label; what does not fit beside it goes under it."""
    source = (Path(__file__).resolve().parent.parent / "src" / "library" / "onboarding.py").read_text()
    labels = set(re.findall(r'\("\w+", "([^"]+)", ', source)) | set(re.findall(r'return "\w+", "([^"]+)", ', source))
    assert "Modpack vinculado" in labels and "Nada por decidir" in labels
    for label in (l for l in labels if len(l) <= SHORT):
        assert label in STEP_LABEL_REM, f"measure «{label}» (STEP_LABEL_REM)"
        assert STEP_LABEL_REM[label] * 1.03 <= 12, label
    from src.library.onboarding import Step
    from src.web import templates

    steps = [Step("pack", "Modpack vinculado", True, "Pack Uno", "", None, None),
             Step("server", "Servidor vinculado", False, "", "por qué", None, "Modpack vinculado"),
             Step("build", "Build creado", False, "", "por qué", ("Crear build", "/x"), None)]
    html = templates.env.get_template("_onboarding.html").render(steps=steps)
    items = re.findall(r'<li class="([^"]*)">\s*.*?<div class="([^"]*)">.*?</div>\s*(?:<div class="([^"]*)">)?', html, re.S)
    assert len(items) == 3, items
    for li, text, after in items:
        assert {"flex", "flex-wrap"} <= set(li.split()), li
        assert {"min-w-0", "flex-1", "basis-48"} <= set(text.split()), text
    # The note and the action: under the text when they do not fit beside it, aligned with it.
    assert all({"ml-7", "min-w-0"} <= set(after.split()) for _, _, after in items[1:]), items


def test_requires_operator_never_wraps_on_a_new_servers_pack() -> None:
    """«(requiere operador)» wrapped at 360 px beside «Importar lo que tiene el servidor» (7.54 rem at 13 px)."""
    form = (TEMPLATES / "servers" / "_new_modpack.html").read_text()
    note = re.search(r'<span class="([^"]*)">\(requiere operador\)</span>', form)
    assert note and "whitespace-nowrap" in note.group(1).split()


def test_the_new_packs_two_fields_stack_before_their_labels_wrap() -> None:
    """«Versión de Minecraft» (9.28 rem at 15 px, +3% `font-medium`) wrapped at 360 and 1024 px in a fixed
    `grid-cols-2`: the two fields now stand side by side only where each has room for its label."""
    page = (TEMPLATES / "modpacks" / "list.html").read_text()
    grid = re.search(r'<div class="([^"]*)">\s*<div>\s*<label for="new-version"', page)
    assert grid, "no grid around «Versión de Minecraft»"
    columns = re.search(r"grid-cols-\[repeat\(auto-fit,minmax\(([0-9.]+)rem,1fr\)\)\]", grid.group(1))
    assert columns and float(columns.group(1)) >= 9.28 * 1.03, grid.group(1)


class _Entry:
    def __init__(self, project_id: str, version_id: str, path: str = "", status: str = "") -> None:
        self.project_id, self.version_id, self.path, self.status = project_id, version_id, path, status


def test_a_short_token_never_breaks_in_the_server_comparison() -> None:
    """Text at 200 % cut «/mods/mod-11.jar» (`break-all`), «gone-mod» and «sod-2» (at their hyphen) on the server's
    page. A token of up to 20 characters stays whole (`whitespace-nowrap`); a longer one (a path, an id) may
    break, or it widens the page."""
    from types import SimpleNamespace

    from src.web import templates

    long_path = "/mods/a-very-long-file-name-for-the-sweep.jar"
    comparison = SimpleNamespace(
        in_sync=False, client_only=set(),
        different_version=[(_Entry("sodium", "sod-1", "/mods/mod-10.jar"), _Entry("sodium", "sod-2"))],
        missing=[], extra=[_Entry("gone-mod", "gone-1", "/mods/mod-11.jar"), _Entry("other", "o-1", long_path)],
        unknown=[], matching=[], untouched=[])
    html = templates.env.get_template("servers/_compare.html").render(
        comparison=comparison, titles={"gone-mod": "gone-mod"}, versions={}, build_number=2)
    for text in ("/mods/mod-10.jar", "/mods/mod-11.jar", "gone-mod", "sod-2"):
        tokens = _classes(html, text)
        assert "whitespace-nowrap" in tokens and not WRAPPING & tokens, (text, tokens)
    assert "break-all" in _classes(html, long_path)


def test_a_short_mod_name_never_wraps() -> None:
    assert "whitespace-nowrap" in _classes(_render('{{ ui.mod_link("gone-mod", "gone-mod") }}'), "gone-mod")
    long = _render('{{ ui.mod_link("x", "A mod with a name much longer than a label") }}')
    assert "whitespace-nowrap" not in long


def test_a_tiles_label_moves_whole_under_its_number_and_never_splits() -> None:
    """At 360 px a tile is about 160 px: the icon, the number and «servidores al día» do not fit on one line (sweep of
    2026-12-03). The label goes whole to the next line inside its tile; it never splits."""
    from pathlib import Path
    home = (Path(__file__).resolve().parent.parent / "src/web/templates/home.html").read_text()
    tile = home[home.index('aria-label="Resumen"'):]
    tile = tile[:tile.index("</ul>")]
    assert "flex flex-wrap items-center gap-x-2" in tile
    assert '<span class="text-sm whitespace-nowrap">{{ one if n == 1 else many }}</span>' in tile
