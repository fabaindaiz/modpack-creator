"""The redesign's action rules (plan 2026-11-30-rediseno-f0-validaciones, task 4; spec P13 to P17,
D4, D5, D13): no native confirm, dialogs that confirm with a verb, a disabled control's reason in
sight, notices in the stack only when global, and the install button never the most prominent.

Each countable rule is a pure `count_<rule>` function, tested on planted violations, and the panel's
count today is its exception: F3 empties them. P18 (confirm and undo) waits for F3, which brings the
undo mechanism it depends on."""
import ast
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

import pytest

from tests.web_rules import ROOT, TEMPLATES, ratchet, web_sources

# --- Shared parsing -----------------------------------------------------------------------------

JINJA_COMMENT = re.compile(r"\{#.*?#\}", re.S)
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)


def relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def without_comments(source: str) -> str:
    """A template without its Jinja and HTML comments: what is said about a rule is not the rule."""
    return HTML_COMMENT.sub("", JINJA_COMMENT.sub("", source))


def python_strings(source: str) -> list[str]:
    """The string constants of a module that are not docstrings."""
    tree = ast.parse(source)
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docstrings.add(id(first.value))
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings]


def call_arguments(source: str, open_paren: int) -> list[str]:
    """The top-level arguments of the call whose "(" is at `open_paren`, stripped, quotes kept."""
    closing = {"(": ")", "[": "]", "{": "}"}
    stack: list[str] = []
    arguments, current, quote = [], [], ""
    for char in source[open_paren + 1:]:
        if quote:
            current.append(char)
            if char == quote:
                quote = ""
            continue
        if char in "\"'":
            quote = char
        elif char in closing:
            stack.append(closing[char])
        elif stack and char == stack[-1]:
            stack.pop()
        elif char == ")":
            break
        elif char == "," and not stack:
            arguments.append("".join(current).strip())
            current = []
            continue
        current.append(char)
    if "".join(current).strip():
        arguments.append("".join(current).strip())
    return arguments


def argument(arguments: list[str], position: int, keyword: str) -> str | None:
    """A call's argument by keyword or, failing that, by position (None when it is absent)."""
    for found in arguments:
        if re.match(rf"{keyword}\s*=", found):
            return found.split("=", 1)[1].strip()
    positional = [found for found in arguments if not re.match(r"[A-Za-z_]\w*\s*=(?!=)", found)]
    return positional[position] if position < len(positional) else None


def literal(value: str | None) -> str | None:
    """The text of a plain string literal, or None for anything else (an expression, a variable)."""
    if value is None:
        return None
    found = re.fullmatch(r"\"([^\"]*)\"|'([^']*)'", value)
    return None if found is None else (found.group(1) if found.group(1) is not None else found.group(2))


# --- P13: no native confirm ---------------------------------------------------------------------

# hx-confirm today (the inventory counts 7, «Las interacciones»): F3 turns them into undo or a dialog.
HX_CONFIRM_BASELINE = {
    "src/web/templates/modpacks/_mods.html": 2,
    "src/web/templates/modpacks/_problem.html": 2,
    "src/web/templates/modpacks/_replacements.html": 1,
    "src/web/templates/modpacks/updates.html": 1,
    "src/web/templates/servers/_update.html": 1,
}


def count_hx_confirm(path: Path, source: str) -> int:
    """How many `hx-confirm` (the browser's native confirm, with buttons in its own language) a
    template or a module sends, as an attribute or a key of `attrs`; comments and docstrings aside."""
    if path.suffix == ".py":
        return sum(text.count("hx-confirm") for text in python_strings(source))
    return without_comments(source).count("hx-confirm")


def test_count_hx_confirm_finds_attributes_and_attrs_keys() -> None:
    template = Path("t.html")
    assert count_hx_confirm(template, '<form hx-post="/x" hx-confirm="¿Seguir?">') == 1
    assert count_hx_confirm(template, '{{ ui.button("Quitar", attrs={"hx-confirm": "¿Quitar?"}) }}') == 1
    assert count_hx_confirm(template, "{# no hx-confirm here #}<!-- nor hx-confirm -->") == 0
    module = Path("m.py")
    assert count_hx_confirm(module, '"""Mentions hx-confirm."""\nATTRS = {"hx-confirm": "¿Seguir?"}\n') == 1


def test_no_native_confirm() -> None:
    found = Counter({relative(path): n for path in web_sources() if (n := count_hx_confirm(path, path.read_text()))})
    problems = ratchet(found, HX_CONFIRM_BASELINE, "HX_CONFIRM_BASELINE")
    assert not problems, "Un hx-confirm es el confirm nativo (P13): usa deshacer o ui.confirm_dialog. " \
                         + "; ".join(problems)


# --- P13: a dialog confirms with a specific verb ------------------------------------------------

VAGUE_LABELS = {"Aceptar", "OK", "Ok", "Sí", "Si", "Confirmar"}
# Dialogs whose confirm button says nothing specific, today: none (every call names its action).
DIALOG_VERB_BASELINE: dict[str, int] = {}
DIALOG_CALL = re.compile(r"(?<!macro )\bconfirm_dialog\(")


def count_vague_dialogs(source: str) -> int:
    """`ui.confirm_dialog(` calls whose `confirm_label` is missing (the default «Confirmar») or a
    generic word; a label built from an expression is taken as specific."""
    vague = 0
    for call in DIALOG_CALL.finditer(without_comments(source)):
        label = argument(call_arguments(without_comments(source), call.end() - 1), 2, "confirm_label")
        if label is None or literal(label) in VAGUE_LABELS:
            vague += 1
    return vague


def test_count_vague_dialogs_flags_the_default_and_generic_words() -> None:
    assert count_vague_dialogs('{% call ui.confirm_dialog("d", "Borrar la regla") %}x{% endcall %}') == 1
    assert count_vague_dialogs('{% call ui.confirm_dialog("d", "Borrar", "Aceptar", "danger") %}{% endcall %}') == 1
    assert count_vague_dialogs('{% call ui.confirm_dialog("d", "T", kind="danger", confirm_label="OK") %}'
                               '{% endcall %}') == 1
    assert count_vague_dialogs('{% call ui.confirm_dialog("d", "Borrar " ~ name, "Borrar la regla", "danger",\n'
                               '    {"hx-post": "/x", "hx-target": f(a, b)}) %}{% endcall %}') == 0
    assert count_vague_dialogs('{% macro confirm_dialog(id, title, confirm_label="Confirmar") %}{% endmacro %}') == 0


def test_dialogs_confirm_with_a_verb() -> None:
    found = Counter({relative(path): n for path in sorted(TEMPLATES.rglob("*.html"))
                     if (n := count_vague_dialogs(path.read_text()))})
    problems = ratchet(found, DIALOG_VERB_BASELINE, "DIALOG_VERB_BASELINE")
    assert not problems, "Un diálogo confirma con un verbo específico, no «Confirmar» ni «Aceptar» (P13). " \
                         + "; ".join(problems)


# --- P15: a disabled control shows its reason ---------------------------------------------------


class _SightedText(HTMLParser):
    """The text nodes a sighted person sees: those outside an element with `sr-only` or `hidden`."""

    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hidden: list[bool] = []
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.VOID:
            return
        values = dict(attrs)
        classes = (values.get("class") or "").split()
        self.hidden.append(bool(self.hidden and self.hidden[-1]) or "sr-only" in classes or "hidden" in values)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.VOID and self.hidden:
            self.hidden.pop()

    def handle_data(self, data: str) -> None:
        if data.strip() and not (self.hidden and self.hidden[-1]):
            self.text.append(" ".join(data.split()))


def sighted_text(html: str) -> str:
    parser = _SightedText()
    parser.feed(html)
    parser.close()
    return " ".join(parser.text)


def test_sighted_text_leaves_out_screen_reader_text_and_titles() -> None:
    html = '<button title="Oculto" disabled>Instalar</button><span class="sr-only"> (Lector)</span><p>Se ve</p>'
    assert sighted_text(html) == "Instalar Se ve"


def render_macro(call: str) -> str:
    from src.web import templates  # the panel's environment: its globals (asset_url) and filters
    return templates.env.from_string('{% import "_macros.html" as ui %}' + call).render()


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="F3, P15")
def test_a_disabled_reason_is_visible() -> None:
    html = render_macro('{{ ui.button("Instalar", disabled_reason="Falta un build") }}')
    assert "Falta un build" in sighted_text(html), \
        f"El motivo de un control deshabilitado se ve, no solo en title ni sr-only (P15): {html}"


# Raw `disabled` attributes written in a template (outside ui.button, whose disabled_reason the test above
# covers) with no visible reason tied to them, today. F3 gives each its reason in sight, tied with
# aria-describedby, or the button macro's disabled_reason.
DISABLED_RAW_BASELINE = {
    "src/web/templates/knowledge/_exists.html": 1,
    "src/web/templates/modpacks/import.html": 2,
    "src/web/templates/servers/_link_bundle.html": 1,
    "src/web/templates/servers/_new_modpack.html": 1,
}
QUOTED = re.compile(r"\"[^\"]*\"|'[^']*'")
DISABLED_ATTRIBUTE = re.compile(r"(?<![\w.:-])disabled(?![\w:-])")
TAG_NAME = re.compile(r"<([a-zA-Z][\w-]*)")


def count_raw_disabled(source: str) -> int:
    """Tags with a `disabled` attribute of their own (written or behind a Jinja `if`) and no visible reason
    tied to them (`aria-describedby`). Not counted: an <option> (its text is what is seen: a placeholder), the
    button macro (its `disabled_reason`), and what is not the attribute (`disabled:` classes, `hx-disabled-elt`,
    `aria-disabled`, a value like `report.disabled`)."""
    count = 0
    for tag in TAG.finditer(without_comments(source)):
        text = tag.group()
        name = TAG_NAME.match(text)
        if (name and name.group(1).lower() == "option") or "disabled_reason" in text or "aria-describedby" in text:
            continue
        if DISABLED_ATTRIBUTE.search(QUOTED.sub("", text)):
            count += 1
    return count


def test_count_raw_disabled_on_planted_templates() -> None:
    assert count_raw_disabled('<input type="radio" name="d"{% if not bundles %} disabled{% endif %}> Reemplazar') == 1
    assert count_raw_disabled('<select name="into"\n  {% if not bundles %} disabled{% endif %}\n  class="x">') == 1
    assert count_raw_disabled('<button disabled>Instalar</button>') == 1
    assert count_raw_disabled('<input class="disabled:opacity-50" hx-disabled-elt="this" aria-disabled="true">') == 0
    assert count_raw_disabled('{% if report.disabled %}<p>Desactivados: {{ report.disabled }}</p>{% endif %}') == 0
    assert count_raw_disabled('<option value="" disabled selected>Por decidir</option>') == 0
    assert count_raw_disabled('<input disabled aria-describedby="why"><p id="why">Falta un pack</p>') == 0
    assert count_raw_disabled('<button{%- if disabled_reason %} disabled title="{{ disabled_reason }}"{% endif %}>') == 0
    assert count_raw_disabled('{# <input disabled> #}<!-- <input disabled> -->') == 0


def test_a_raw_disabled_shows_its_reason() -> None:
    found = Counter({relative(path): n for path in sorted(TEMPLATES.rglob("*.html"))
                     if (n := count_raw_disabled(path.read_text()))})
    problems = ratchet(found, DISABLED_RAW_BASELINE, "DISABLED_RAW_BASELINE")
    assert not problems, "Un control deshabilitado dice por qué, a la vista y unido con aria-describedby, o usa " \
                         "ui.button con disabled_reason (P15). " + "; ".join(problems)


# --- D5: the stack of notices only for what is global ------------------------------------------

STACK_ID = "notices"  # base.html: <div id="notices" aria-live="polite" …>, the fixed stack top right
NOTICE_PARTIAL = "_notice_oob.html"  # the shared answer that puts a notice in the stack, out of band
# Sources of a notice sent out of band to the stack, today (the inventory counts 12 sources): the 12
# blocks in templates, plus the 3 renders of _notice_oob.html in Python. F3 moves the local ones next
# to what they describe (D5).
STACK_NOTICE_BASELINE = {
    "src/routers/web/modpacks.py": 2,
    "src/web/__init__.py": 1,
    "src/web/templates/_notice_oob.html": 1,
    "src/web/templates/knowledge/_marked.html": 1,
    "src/web/templates/mods/_suggestion.html": 1,
    "src/web/templates/modpacks/_builds.html": 1,
    "src/web/templates/modpacks/_mods.html": 4,
    "src/web/templates/modpacks/_undo_notice.html": 1,
    "src/web/templates/notes/_archived.html": 1,
    "src/web/templates/notes/_saved.html": 1,
    "src/web/templates/servers/_new_modpack_done.html": 1,
}
TAG = re.compile(r"<[a-zA-Z][\w-]*\b[^>]*>", re.S)
STACK_ID_ATTRIBUTE = re.compile(rf"""\sid\s*=\s*["']{STACK_ID}["']""")


def count_stack_notices(path: Path, source: str) -> int:
    """How many answers a file sends out of band to the stack: in a template, each element with the
    stack's id and `hx-swap-oob`; in Python, each render of the shared partial that does it."""
    if path.suffix == ".py":
        return sum(1 for text in python_strings(source) if text == NOTICE_PARTIAL)
    return sum(1 for tag in TAG.finditer(without_comments(source))
               if STACK_ID_ATTRIBUTE.search(tag.group()) and "hx-swap-oob" in tag.group())


def test_count_stack_notices_finds_out_of_band_blocks_and_renders() -> None:
    template = Path("t.html")
    assert count_stack_notices(template, '<div id="notices" hx-swap-oob="beforeend">{{ ui.success(m) }}</div>') == 1
    assert count_stack_notices(template, '<div hx-swap-oob="true" id="notices">x</div>') == 1
    assert count_stack_notices(template, '<div id="notices" aria-live="polite"></div>') == 0
    assert count_stack_notices(template, '<div id="notices-x" hx-swap-oob="true"></div>') == 0
    assert count_stack_notices(template, '{# <div id="notices" hx-swap-oob="beforeend"> #}') == 0
    module = Path("m.py")
    assert count_stack_notices(module, 'def f():\n    """Renders _notice_oob.html."""\n'
                                       '    return render(r, "_notice_oob.html", message="Hecho")\n') == 1


def test_the_stack_id_is_base_html_s() -> None:
    assert re.search(rf"""<div id="{STACK_ID}"[^>]*aria-live""", (TEMPLATES / "base.html").read_text()), \
        "El contenedor de avisos de base.html cambió de id: actualiza STACK_ID"
    assert (TEMPLATES / NOTICE_PARTIAL).exists(), f"{NOTICE_PARTIAL} ya no existe: actualiza NOTICE_PARTIAL"


def test_notices_go_to_the_stack_only_when_global() -> None:
    found = Counter({relative(path): n for path in web_sources()
                     if (n := count_stack_notices(path, path.read_text()))})
    problems = ratchet(found, STACK_NOTICE_BASELINE, "STACK_NOTICE_BASELINE")
    assert not problems, "Un resultado va junto a lo que describe; la pila de avisos solo para lo global (D5). " \
                         + "; ".join(problems)


# --- D13: installing is never the most prominent -----------------------------------------------

BUTTON_CALL = re.compile(r"\bui\.button\(")
BLOCK = re.compile(r"\{%-?\s*(call\b[^%]*?|endcall)\s*-?%\}", re.S)


def install_problems(source: str) -> list[str]:
    """In the update section: «Simular instalación» not primary, and filled `danger` buttons outside
    a `ui.confirm_dialog` block (only the dialog's final button is red and filled)."""
    text = without_comments(source)
    dialogs: list[tuple[int, int]] = []
    opened: list[tuple[int, bool]] = []
    for block in BLOCK.finditer(text):
        if block.group(1).startswith("call"):
            opened.append((block.start(), "confirm_dialog(" in block.group(1)))
        elif opened:
            start, is_dialog = opened.pop()
            if is_dialog:
                dialogs.append((start, block.end()))
    problems = []
    for call in BUTTON_CALL.finditer(text):
        arguments = call_arguments(text, call.end() - 1)
        label, kind = argument(arguments, 0, "label"), literal(argument(arguments, 1, "kind")) or "primary"
        line = text.count("\n", 0, call.start()) + 1
        if literal(label) == "Simular instalación" and kind != "primary":
            problems.append(f"línea {line}: «Simular instalación» es {kind}, no primary")
        if kind == "danger" and not any(start <= call.start() < end for start, end in dialogs):
            problems.append(f"línea {line}: {label} es danger fuera de un diálogo")
    return problems


def test_install_problems_on_planted_templates() -> None:
    good = ('{{ ui.button("Simular instalación", attrs={"hx-post": "/p"}) }}'
            '{{ ui.button("Instalar build…", kind="secondary") }}'
            '{% call ui.confirm_dialog("d", "Instalar", "Instalar el build", "danger") %}'
            '{{ ui.button("Otro", kind="danger") }}{% endcall %}')
    assert install_problems(good) == []
    bad = ('{{ ui.button("Simular instalación", kind="secondary") }}'
           '{{ ui.button("Instalar build…", "danger", attrs={"data-dialog-open": "d"}) }}'
           '{% call ui.table(["a"]) %}{{ ui.button("Rollback", kind="danger") }}{% endcall %}')
    problems = install_problems(bad)
    assert len(problems) == 3, problems


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="F3, D13")
def test_install_is_not_the_primary() -> None:
    problems = install_problems((TEMPLATES / "servers/_update.html").read_text())
    assert not problems, "«Simular instalación» es el principal y el rojo relleno solo va en el botón final " \
                         "del diálogo (D13): " + "; ".join(problems)
