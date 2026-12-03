"""The visual round's buttons (plan 2026-12-02-ronda-visual, task 4; d-7985ee-17848a, d-7985ee-f52fe3; REQ-14).

A fifth style, **tinted** (`accent-soft` with `accent-ink`), for a frequent action that is not the main one; a pressed
state (`active:`) in every style, the step past its hover; and a `data-prominent` mark on the primary and the tinted
buttons, because a tinted button counts as prominent in REQ-14 and the sweep counts that mark, not a class (the
tinted button shares `bg-accent-soft` with nothing it should be confused with only by luck). No page uses the tinted
style yet: each page batch applies it as REQ-14's table in the plan says."""
import re

import pytest

import scripts.visual_sweep as sweep
from tests.test_redesign_visual import MACROS, jinja_dict, more_contrast_tokens
from tests.web_rules import APP_CSS, accent_block, contrast, parse_colour, tokens

KINDS = jinja_dict(MACROS.read_text(), "BUTTON_KINDS")
PROMINENT = {"primary", "tinted"}
# Every palette a button is painted in: each scheme, with more contrast, and with the green accent.
PALETTES = {
    "claro": lambda: tokens(dark=False),
    "oscuro": lambda: tokens(dark=True),
    "claro, más contraste": lambda: more_contrast_tokens(False),
    "oscuro, más contraste": lambda: more_contrast_tokens(True),
    "verde claro": lambda: {**tokens(dark=False), **accent_block(False, "green")},
    "verde oscuro": lambda: {**tokens(dark=True), **accent_block(True, "green")},
    "verde claro, más contraste": lambda: {**more_contrast_tokens(False), **accent_block(False, "green")},
    "verde oscuro, más contraste": lambda: {**more_contrast_tokens(True), **accent_block(True, "green")},
}
MARK = re.compile(r"<(button|a)\b[^>]*>")


def render(call: str) -> str:
    from src.web import templates as web_templates

    return web_templates.env.from_string('{% import "_macros.html" as ui %}' + call).render()


def opening_tag(html: str) -> str:
    found = MARK.search(html)
    assert found, html
    return found.group()


def colour_of(classes: list[str], prefix: str) -> str | None:
    """The token of the first class `<prefix><token>` (for example `active:bg-` → `primary-active`)."""
    return next((c[len(prefix):] for c in classes if c.startswith(prefix)), None)


def test_the_tinted_kind_is_accent_soft_with_accent_ink() -> None:
    classes = KINDS.get("tinted", "").split()
    assert {"bg-accent-soft", "text-accent-ink", "hover:bg-accent-soft-hover", "focus-visible:outline-focus"} <= set(
        classes), classes


@pytest.mark.parametrize("kind", ["primary", "secondary", "danger", "ghost", "tinted"])
def test_every_kind_has_a_pressed_background_past_its_hover(kind: str) -> None:
    """A pressed state in every style: an `active:bg-` of its own token, not the hover's, defined in both schemes."""
    classes = KINDS.get(kind, "").split()
    pressed, hover = colour_of(classes, "active:bg-"), colour_of(classes, "hover:bg-")
    assert pressed, f"{kind} no tiene estado presionado: {classes}"
    assert pressed != hover, f"{kind} presionado es igual a su hover ({hover})"
    for dark in (False, True):
        assert pressed in tokens(dark), f"{pressed} no está definido en el tema {'oscuro' if dark else 'claro'}"
    assert f"--color-{pressed}: var(--{pressed});" in APP_CSS.read_text(), f"{pressed} no tiene clase"


@pytest.mark.parametrize("kind", ["primary", "secondary", "danger", "ghost", "tinted"])
def test_a_pressed_scale_moves_only_with_motion_allowed(kind: str) -> None:
    """The scale of a press is `motion-safe:active:scale-[.98]`, never a bare `active:scale-`."""
    classes = KINDS[kind].split()
    scales = [c for c in classes if "scale-" in c]
    assert scales == ["motion-safe:active:scale-[.98]"], scales


@pytest.mark.parametrize("palette", sorted(PALETTES))
@pytest.mark.parametrize("kind", ["primary", "secondary", "danger", "ghost", "tinted"])
def test_each_kind_reads_at_rest_hovered_and_pressed(kind: str, palette: str) -> None:
    """4.5:1 for the kind's text on its resting, hover and pressed backgrounds, in every palette; a translucent
    background (a `-soft` in dark) is composited over `surface` and over `raised`, where a button sits."""
    colours = PALETTES[palette]()
    classes = KINDS[kind].split()
    text = colour_of(classes, "text-")
    assert text, classes
    backgrounds = [b for b in (colour_of(classes, "bg-"), colour_of(classes, "hover:bg-"),
                               colour_of(classes, "active:bg-")) if b]
    problems = []
    for background in backgrounds:
        for base in ("surface", "raised"):
            behind = parse_colour(colours[background], under=parse_colour(colours[base]))
            ratio = contrast(parse_colour(colours[text], under=behind), behind)
            if ratio < 4.5:
                problems.append(f"{text} sobre {background} (sobre {base}): {ratio:.2f}")
    assert not problems, f"{kind}, {palette}: " + "; ".join(problems)


@pytest.mark.parametrize("kind", ["primary", "secondary", "danger", "ghost", "tinted"])
@pytest.mark.parametrize("call", ['{{{{ ui.button("Guardar", "{kind}") }}}}',
                                  '{{{{ ui.button("Guardar", kind="{kind}", small=True, attrs={{"hx-post": "/x"}}) }}}}',
                                  '{{{{ ui.link_button("Abrir", "/x", "{kind}") }}}}',
                                  '{{{{ ui.next_step("Ver el build", "/x", "{kind}") }}}}'])
def test_only_primary_and_tinted_write_the_prominent_mark(kind: str, call: str) -> None:
    tag = opening_tag(render(call.format(kind=kind)))
    assert ("data-prominent" in tag) == (kind in PROMINENT), tag
    assert set(KINDS[kind].split()) <= set(re.search(r'class="([^"]*)"', tag).group(1).split()), tag  # type: ignore[union-attr]


def test_the_sweep_counts_the_prominent_mark_not_a_class() -> None:
    """REQ-14 counts the tinted buttons too (d-7985ee-f52fe3): the sweep counts `[data-prominent]`, what the macros
    write, and no longer reads a class out of `BUTTON_KINDS`."""
    js = sweep.MEASURE_JS
    primaries = js[js.index("const primaries"):js.index("const inactive")]
    assert "document.querySelectorAll('button[data-prominent], a[data-prominent]')" in primaries
    assert "classList.contains" not in primaries
    assert js.startswith("({min}) => {"), js[:40]
    assert not hasattr(sweep, "primary_class")
