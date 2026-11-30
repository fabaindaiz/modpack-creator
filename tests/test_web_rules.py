"""The shared helpers of the redesign's rules (tests/web_rules.py): the ratchet of exceptions, the
visible text of templates and Python, and the colour parsing that measures contrast on oklch and
translucent tokens."""
from collections import Counter
from pathlib import Path

import pytest

from tests.web_rules import contrast, parse_colour, ratchet, tokens, visible_strings, web_sources


def test_ratchet_flags_a_new_violation_and_a_shrunk_one() -> None:
    problems = ratchet(Counter({"a.html": 3, "b.html": 1}), {"a.html": 2, "c.html": 1}, "X")
    assert len(problems) == 3, problems
    assert any("a.html" in p and "nuevo" in p for p in problems), problems
    assert any("b.html" in p and "nuevo" in p for p in problems), problems
    assert any("X" in p and "c.html" in p and "de 1 a 0" in p for p in problems), problems


def test_ratchet_is_quiet_when_nothing_changed() -> None:
    assert ratchet(Counter({"a.html": 2}), {"a.html": 2}, "X") == []


def test_ratchet_flags_a_renamed_file_by_the_constant_s_name() -> None:
    problems = ratchet(Counter({"new.html": 1}), {"old.html": 1}, "TEXT_KEPT")
    assert any("TEXT_KEPT" in p and "old.html" in p for p in problems), problems


def write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text)
    return path


def test_visible_strings_reads_jinja_literals_and_dict_labels(tmp_path: Path) -> None:
    path = write(tmp_path, "t.html", '{% set SIDE = {"exclude": ("Desactivado", "neutral")} %}'
                                     '{{ ui.button("Instalar build…") }}<p title="Ayuda">Hola</p>')
    texts = [text for _, text in visible_strings(path)]
    for wanted in ("Desactivado", "Instalar build…", "Ayuda", "Hola"):
        assert wanted in texts, (wanted, texts)
    assert "neutral" not in texts and "exclude" not in texts, texts


def test_visible_strings_skips_comments_classes_and_ids(tmp_path: Path) -> None:
    path = write(tmp_path, "t.html",
                 '{# pack #}<div class="pack text-sm" id="pack" data-vista="puente" hx-post="/pack">x</div>')
    assert visible_strings(path) == [(1, "x")]


def test_visible_strings_skips_scripts_and_tailwind_literals(tmp_path: Path) -> None:
    path = write(tmp_path, "t.html", '<script>var pack = "Oculto";</script>{% include "knowledge/_warning.html" %}\n'
                                     '{{ ui.badge("Listo", "bg-raised text-ink sm:hidden") }}\n'
                                     '<a href="{{ "/v1/pack" }}" aria-label="Abrir">\n  Ver\n</a>')
    assert visible_strings(path) == [(2, "Listo"), (3, "Abrir"), (4, "Ver")]


def test_visible_strings_reads_python_constants_but_not_docstrings(tmp_path: Path) -> None:
    path = write(tmp_path, "m.py", '"""Module docstring."""\n'
                                   'LABEL = "Instalar"\n'
                                   'KEY = "some_key"\n'
                                   'ROUTE = "/v1/modpacks"\n'
                                   'def f() -> str:\n'
                                   '    """Function docstring."""\n'
                                   '    return "Sin servidores"\n'
                                   'class C:\n'
                                   '    """Class docstring."""\n')
    assert visible_strings(path) == [(2, "Instalar"), (7, "Sin servidores")]


def test_web_sources_lists_templates_and_the_panel_s_python() -> None:
    names = {path.name for path in web_sources()}
    assert {"base.html", "_macros.html", "help.py"} <= names
    assert any(path.parent.name == "web" and path.parent.parent.name == "routers" for path in web_sources())


def near(a: str, b: str, tolerance: int) -> bool:
    return all(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) <= tolerance for i in (1, 3, 5))


def test_parse_colour_matches_tailwind_red() -> None:
    # red-600 and red-500 of node_modules/tailwindcss/theme.css; the first falls outside sRGB.
    assert near(parse_colour("oklch(57.7% 0.245 27.325)"), "#e7000b", 2), parse_colour("oklch(57.7% 0.245 27.325)")
    assert near(parse_colour("oklch(63.7% 0.237 25.331)"), "#fb2c36", 2), parse_colour("oklch(63.7% 0.237 25.331)")


def test_parse_colour_reads_hex() -> None:
    assert parse_colour("#16181C") == "#16181c"


def test_parse_colour_composites_alpha() -> None:
    assert near(parse_colour("#00000080", under="#ffffff"), "#808080", 1)
    assert near(parse_colour("oklch(0% 0 0 / 0.5)", under="#ffffff"), "#808080", 1)
    with pytest.raises(ValueError):
        parse_colour("#00000080")
    with pytest.raises(ValueError):
        parse_colour("oklch(50% 0.1 20 / 0.6)")


def test_contrast_and_tokens_still_measure_the_palette() -> None:
    assert round(contrast("#000000", "#ffffff"), 1) == 21.0
    light, dark = tokens(False), tokens(True)
    assert light["ink"] == "#16181c" and dark["ink"] == "#e6e8eb"
