"""The visual round's badges (plan 2026-12-02-ronda-visual, task 3; d-7985ee-d57c08, d-7985ee-377535; REQ-2).

A badge has a shape by category: a **state** is a pill that always carries its own icon (✓ ok, ⚠ warning, ✕
failure, ● in progress, ○ inactive), in every theme; a **datum** (loader, version, channel, role) is a neutral
rectangle with no state icon; the panel's **mark** (recommended, stable, in use) is an accent outline with no
fill. The category comes from the tone, except the neutral states, classified by hand in `NEUTRAL_USES`.
Tailwind sees only classes written whole (`@source "../templates"`): every class comes from a dict of literals."""
import re

import pytest

from tests.test_redesign_visual import (MACROS, balanced, jinja_dict, literal_tone, literals, macro_body,
                                        split_arguments, templates, without_comments)
from tests.web_rules import ROOT, TEMPLATES

ICONS = set((ROOT / "src/web/assets/icons.txt").read_text().split())
# Each state tone and its icon (d-7985ee-d57c08; ○ for «inactivo», d-7985ee-377535).
STATE_ICONS = {"success": "circle-check", "warning": "triangle-alert", "danger": "circle-x", "info": "circle-dot",
               "inactive": "circle"}
SPAN = re.compile(r'<span class="([^"]*)"')
SVG = re.compile(r'<svg class="([^"]*)"[^>]*>\s*<use href="[^"]*#([\w-]+)"')


def render(call: str) -> str:
    from src.web import templates as web_templates

    return web_templates.env.from_string('{% import "_macros.html" as ui %}' + call).render()


def badge_classes(html: str) -> list[str]:
    found = SPAN.search(html)
    assert found, html
    return found.group(1).split()


@pytest.mark.parametrize("tone, icon", sorted(STATE_ICONS.items()))
def test_each_state_is_a_pill_with_its_own_icon_in_every_theme(tone: str, icon: str) -> None:
    html = render(f'{{{{ ui.badge("Estado", "{tone}") }}}}')
    classes = badge_classes(html)
    assert "rounded-full" in classes, classes
    drawn = SVG.findall(html)
    assert [name for _, name in drawn] == [icon], drawn
    assert "hidden" not in drawn[0][0].split(), "the state icon is hidden in some theme"
    assert icon in ICONS, f"{icon} is not in icons.txt"


@pytest.mark.parametrize("call", ['{{ ui.badge("Fabric") }}', '{{ ui.badge("Editor", "neutral") }}',
                                  '{{ ui.badge("1.21.1", "neutral", wrap=True) }}'])
def test_a_datum_is_a_neutral_rectangle_without_a_state_icon(call: str) -> None:
    html = render(call)
    classes = badge_classes(html)
    assert "rounded" in classes and "rounded-full" not in classes and "rounded-lg" not in classes, classes
    assert "bg-subtle" in classes and not any(c.startswith("ring") for c in classes), classes
    assert "<svg" not in html, html


def test_the_operator_role_keeps_its_own_icon_and_no_state_icon() -> None:
    html = render('{{ ui.badge("Operador", "neutral", icon_name="shield") }}')
    assert [name for _, name in SVG.findall(html)] == ["shield"]
    assert "rounded-full" not in badge_classes(html)


def test_the_accent_mark_is_an_accent_outline_without_fill() -> None:
    html = render('{{ ui.badge("Recomendado", "accent") }}')
    classes = badge_classes(html)
    assert {"ring-1", "ring-inset", "ring-accent", "text-accent-ink"} <= set(classes), classes
    assert not [c for c in classes if c.startswith("bg-")], classes
    assert "rounded-full" not in classes and "<svg" not in html


def test_a_long_state_may_wrap_with_its_icon() -> None:
    html = render('{{ ui.badge("Una insignia larga", "warning", wrap=True) }}')
    assert {"rounded-lg", "whitespace-normal"} <= set(badge_classes(html))
    assert [name for _, name in SVG.findall(html)] == ["triangle-alert"]


def test_every_badge_class_comes_whole_from_a_dict() -> None:
    """No class is put together from pieces: the macro's class attribute holds literal classes and lookups
    in the badge dicts, and each dict covers every tone."""
    macros = MACROS.read_text()
    body = macro_body(macros, "badge")
    attribute = re.search(r'class="([^"]*)"', body)
    assert attribute, body
    assert "~" not in attribute.group(1), attribute.group(1)
    for expression in re.findall(r"\{\{(.*?)\}\}", attribute.group(1)):
        assert re.fullmatch(r"\s*BADGE_[A-Z]+\[[^\]]+\]\s*", expression), expression
    tones = jinja_dict(macros, "BADGE_TONES")
    assert jinja_dict(macros, "BADGE_ICONS") == STATE_ICONS
    assert set(STATE_ICONS) | {"neutral", "accent"} == set(tones)
    shapes = jinja_dict(macros, "BADGE_SHAPES")
    assert {"state", "state-wrap", "datum", "datum-wrap", "mark", "mark-wrap"} == set(shapes)
    for classes in [*tones.values(), *shapes.values()]:
        assert all(re.fullmatch(r"[a-z0-9:/.\-\[\]]+", c) for c in classes.split()), classes


@pytest.mark.parametrize("kind, icon, word", [("works", "circle-check", "funcionó"), ("fails", "circle-x", "falló"),
                                               ("issues", "triangle-alert", "con problemas"),
                                               ("untested", "circle", "sin probar")])
def test_a_verdict_uses_the_state_icons(kind: str, icon: str, word: str) -> None:
    alone = render(f'{{{{ ui.verdict("{kind}") }}}}')
    assert [name for _, name in SVG.findall(alone)] == [icon]
    assert re.sub(r"<[^>]+>", "", alone).strip() == word, alone
    counted = render(f'{{{{ ui.verdict("{kind}", 2) }}}}')
    assert [name for _, name in SVG.findall(counted)] == [icon]
    # The count alone does not say what it counts: the icon gets its name for a screen reader.
    assert f'<span class="sr-only">{word}</span>' in counted, counted
    assert not re.search(r"[✔✘⚠·]", re.sub(r"<[^>]+>", "", counted)), counted


# Every badge that takes the neutral tone (or none) or the inactive one, classified by hand (task 3): "estado"
# is a state that is not ok, a warning, a failure nor in progress («Sin escaneo», «sin probar»), and takes
# `inactive` (○); "dato" is a fact about the thing (a loader, a type, an origin, a role) and stays a neutral
# rectangle. Keyed "<template>:<text>" as ACCENT_USES in tests/test_redesign_visual.py: a call by its first
# argument as written, a tone table's entry by its last text.
NEUTRAL_USES: dict[str, str] = {
    "_macros.html:sin probar": "estado",  # VERDICTS["untested"] (d-7985ee-377535)
    "base.html:\"Operador\"": "dato",  # a role
    "base.html:\"Editor\"": "dato",
    "servers/_compare.html:\"Del mundo\" if in_world else \"Sin tocar\"": "estado",  # Comparison.untouched (0.4.2)
    "home.html:Sin comparar": "estado",  # DRIFT["unknown"] (d-7985ee-377535)
    "home.html:Sin escaneo": "estado",  # DRIFT["none"]
    "modpacks/list.html:LOADERS.get(bundle.loader.value, bundle.loader.value | capitalize)": "dato",
    "modpacks/_mods.html:\"Agregado\"": "dato",  # who added the mod
    "modpacks/_mods.html:\"Del modpack\"": "dato",
    "modpacks/_mods.html:category": "dato",
    "modpacks/_mods.html:Solo en el cliente": "estado",  # SIDE["exclude"], beside ✓ «En el servidor»
    "modpacks/_changes.html:\"Cambio de rama\"": "dato",  # the kind of change
    "modpacks/updates.html:\"Fijado\"": "dato",
    # «Vía X», «Fijado <versión>» and Modrinth's side left the info tone (d-7985ee-f07e3e).
    "modpacks/_mods.html:\"Vía \" ~ bridge_label[0] ~ \" (\" ~ bridge_label[1] ~ \")\"": "dato",
    "modpacks/_via_tab.html:\"Vía \" ~ label[0] ~ \" (\" ~ label[1] ~ \")\"": "dato",
    "modpacks/_row_selects.html:\"Fijado \" ~ (pin_number or (in_use.version_number if in_use else none) or \"\")"
    " ~ (\" · \" ~ short if short else \"\")": "dato",
    "mods/_card.html:side": "dato",
    "modpacks/_search.html:PROJECT_TYPE.get(hit.project_type, hit.project_type | capitalize)": "dato",
    "modpacks/_search.html:hit.side | capitalize": "dato",
    "modpacks/detail.html:\"Sin estado especial\"": "estado",  # the server's state, beside «Suspendido»
    "mods/_card.html:TYPES.get(project.project_type.value, project.project_type.value)": "dato",
    "mods/_card.html:category": "dato",
    "mods/_card.html:\"Agregado\"": "dato",
    "mods/_card.html:\"Del modpack\"": "dato",
    "notes/_note.html:\"Archivada\"": "estado",  # the note's state
    "servers/_compare.html:\"Desconocido\"": "estado",  # the file's state, beside ✓ ⚠ ✕
}
BADGE_CALL = re.compile(r"(?<![\w.])(?<!macro )(?:ui\.)?badge\(")
TONE_ENTRY = re.compile(r"""["'][\w-]+["']\s*:\s*\(([^()]*)\)""")
QUIET = {"neutral", "inactive"}


def quiet_badges(text: str, name: str) -> dict[str, str]:
    """`"<name>:<text>"` -> tone, for each badge of a template whose tone is neutral (written or left out) or
    inactive: `ui.badge` calls and the entries of a tone table."""
    text = without_comments(text)
    found = {}
    for call in BADGE_CALL.finditer(text):
        arguments = split_arguments(balanced(text, call.end() - 1)[0])
        positional = [a for a in arguments if not re.match(r"\w+\s*=(?!=)", a)]
        written = any(re.match(r"tone\s*=", a) for a in arguments) or len(positional) > 1
        tone = literal_tone(arguments) if written else "neutral"
        if tone in QUIET:
            found[f"{name}:{arguments[0]}"] = tone
    for entry in TONE_ENTRY.finditer(text):
        values = literals(entry.group(1))
        tone = next((v for v in values if v in QUIET), None)
        if tone:
            found[f"{name}:{[v for v in values if v != tone][-1]}"] = tone
    return found


def test_every_neutral_badge_is_classified_and_a_neutral_state_is_inactive() -> None:
    found: dict[str, str] = {}
    for path in templates():
        found |= quiet_badges(path.read_text(), path.relative_to(TEMPLATES).as_posix())
    unclassified = sorted(set(found) - set(NEUTRAL_USES))
    stale = sorted(set(NEUTRAL_USES) - set(found))
    wrong = sorted(f"{key} ({NEUTRAL_USES[key]}) usa el tono {tone}" for key, tone in found.items()
                   if key in NEUTRAL_USES and tone != ("inactive" if NEUTRAL_USES[key] == "estado" else "neutral"))
    assert not unclassified, f"insignias neutras sin clasificar en NEUTRAL_USES: {unclassified}"
    assert not stale, f"NEUTRAL_USES nombra insignias que ya no están: {stale}"
    assert not wrong, "; ".join(wrong)


def test_the_neutral_rule_sees_a_planted_state() -> None:
    planted = quiet_badges('{% set T = {"a": ("Sin escaneo", "neutral")} %}{{ ui.badge("Fabric") }}'
                           '{{ ui.badge("Listo", "success") }}{{ ui.badge(x, tone) }}', "t")
    assert planted == {"t:Sin escaneo": "neutral", "t:\"Fabric\"": "neutral"}
