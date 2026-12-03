"""The redesign's visual rules (plan 2026-11-30-rediseno-f0-validaciones, task 2; spec
2026-11-30-rediseno-panel-design, P1 to P8, D1, D6, D7, D13).

Each rule passes with today's panel and fails with any new problem. A countable rule keeps today's
exceptions in a constant, checked with `ratchet`: a new violation fails, and an exception that no
longer happens fails too, so whoever fixes it shrinks the constant in the same commit. A yes-or-no
rule that fails today is `xfail(strict=True)`: the day it passes, the test fails until the mark goes.
Each countable rule is a pure function (`count_*`), so `test_each_visual_rule_sees_a_planted_violation`
can prove it bites."""
import html
import math
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

import pytest

from src.web import ACCENTS, DEFAULT_ACCENT
from tests.web_rules import (APP_CSS, JINJA_COMMENT, ROOT, STRING_LITERAL, TEMPLATES, accent_block, accent_tokens,
                             contrast, parse_colour, ratchet, tokens, web_sources)

APP_JS = ROOT / "src/web/static/app.js"
MACROS = TEMPLATES / "_macros.html"
BASE = TEMPLATES / "base.html"
ROW_SELECTS = TEMPLATES / "modpacks/_row_selects.html"

# --- Today's exceptions (F0): each phase empties its part, none grows them. ----------------------

# "<theme>:<text>/<background>" pairs under their threshold (P3); a `-soft` background is
# translucent in dark, so it is measured composited over each base, "@surface" and "@raised". The
# focus ring's colour is measured as what it is (3:1 against what lies behind it), `placeholder` as
# text (4.5:1). F0 left ten pairs here; F1 (task 1) emptied it, and it stays empty.
CONTRAST_BASELINE: frozenset[str] = frozenset()
# Motion outside `motion-safe:` per file (P6): F0 left the chevrons' transitions and app.js's smooth
# scroll; F1 (task 2) emptied it, and it stays empty.
MOTION_BASELINE: dict[str, int] = {}
# Control macros without `focus-visible:outline` (P8). F0 left the notice's close button here; F1
# (task 3) emptied it, and it stays empty.
FOCUS_BASELINE: frozenset[str] = frozenset()
# Icon-only buttons and links outside the control macros, compact selects, and checkboxes outside a
# <label>, without the `touch-target` class, per file (D6). F0 left nine here (the copied «×» closes,
# the build's star, the row's two selects, the pin's select); F1 (task 3) emptied it.
TOUCH_TARGET_BASELINE: dict[str, int] = {}
# Icon-only buttons and links outside the control macros without a `focus-visible:` class (P8). F0
# left the copied «×» closes and the build's star; F1 (task 3) emptied it.
FOCUS_OUTSIDE_MACROS_BASELINE: dict[str, int] = {}
# Filled danger outside a dialog per file (F3, D13): `ui.button`/`ui.link_button` with the `danger`
# kind, and a raw `bg-danger-solid`.
DANGER_FILL_BASELINE: dict[str, int] = {
    "src/web/templates/servers/_dry_run.html": 3, "src/web/templates/servers/_update.html": 5,
}
# An aria-label that leaves out its element's visible text, or one on a span/div without a role (P8).
ARIA_BASELINE: dict[str, int] = {
    "src/web/templates/modpacks/build.html": 1, "src/web/templates/servers/_import.html": 1,
}


def source_key(path: Path) -> str:
    """A file as the exceptions name it: relative to the repository's root, as the copy and action
    rules name it."""
    return path.relative_to(ROOT).as_posix()


def templates() -> list[Path]:
    return sorted(TEMPLATES.rglob("*.html"))


def blank(text: str) -> str:
    return re.sub(r"[^\n]", " ", text)


def without_comments(text: str) -> str:
    """The template with its Jinja and HTML comments blanked (offsets and lines kept)."""
    text = JINJA_COMMENT.sub(lambda m: blank(m.group()), text)
    return re.sub(r"<!--.*?-->", lambda m: blank(m.group()), text, flags=re.S)


def balanced(text: str, start: int) -> tuple[str, int]:
    """The text between the parenthesis or brace at `start` and its match, and the match's offset."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    depth, quote, index = 0, "", start
    while index < len(text):
        char = text[index]
        if quote:
            if char == "\\":
                index += 1
            elif char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char in pairs:
            depth += 1
        elif char in pairs.values():
            depth -= 1
            if depth == 0:
                return text[start + 1:index], index
        index += 1
    return text[start + 1:], len(text)


def split_arguments(arguments: str) -> list[str]:
    """A call's arguments split on the commas at depth zero."""
    parts, depth, quote, current = [], 0, "", ""
    for char in arguments:
        if quote:
            quote = "" if char == quote else quote
        elif char in "\"'":
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(current.strip())
            current = ""
            continue
        current += char
    if current.strip():
        parts.append(current.strip())
    return parts


def literals(expression: str) -> list[str]:
    return [m.group(1) if m.group(1) is not None else m.group(2) for m in STRING_LITERAL.finditer(expression)]


BUTTON_CALL = re.compile(r"(?<![\w.])(?:ui\.)?button\(")


def button_calls(text: str) -> list[tuple[int, list[str]]]:
    """(offset, arguments) of each `ui.button(...)` call of a template."""
    calls = []
    for found in BUTTON_CALL.finditer(text):
        arguments, _ = balanced(text, found.end() - 1)
        calls.append((found.start(), split_arguments(arguments)))
    return calls


def macro_body(text: str, name: str) -> str:
    start = re.search(r"\{%-?\s*macro\s+" + re.escape(name) + r"\(", text)
    assert start, f"no está el macro {name}"
    end = text.index("endmacro", start.end())
    return text[start.start():end]


# --- Theme sizes ---------------------------------------------------------------------------------

DEFAULT_TEXT_PX = {"xs": 12.0, "sm": 14.0, "base": 16.0, "lg": 18.0, "xl": 20.0, "2xl": 24.0, "3xl": 30.0}


def px(number: str, unit: str) -> float:
    return float(number) * (16 if unit == "rem" else 1)


def text_size(name: str, css: str | None = None) -> float:
    """The px of `text-<name>`: the `--text-<name>` of app.css's @theme, or Tailwind's default."""
    found = re.search(rf"--text-{re.escape(name)}:\s*([\d.]+)(rem|px)\s*;", APP_CSS.read_text() if css is None else css)
    return px(found.group(1), found.group(2)) if found else DEFAULT_TEXT_PX[name]


ARBITRARY_TEXT = re.compile(r"(?<![\w-])text-\[([\d.]+)(px|rem)\]")
TEXT_XS = re.compile(r"(?<![\w-])text-xs(?![\w-])")


def small_text_sizes(text: str) -> list[float]:
    """The px of every text size class of a source: `text-xs` and each `text-[N(px|rem)]`."""
    xs = text_size("xs")
    return [xs] * len(TEXT_XS.findall(text)) + [px(n, u) for n, u in ARBITRARY_TEXT.findall(text)]


def count_small_text(text: str) -> int:
    """Text sizes under 13 px (D7)."""
    return sum(1 for size in small_text_sizes(text) if size < 13)


# --- Rules -----------------------------------------------------------------------------------------

def jinja_dict(text: str, name: str) -> dict[str, str]:
    """The string entries of a `{% set NAME = {"key": "value", ...} %}` of a template."""
    found = re.search(r"\{%-?\s*set\s+" + re.escape(name) + r"\s*=\s*\{(.*?)\}\s*-?%\}", text, re.S)
    assert found, f"no está el diccionario {name}"
    return {key: value for key, value in re.findall(r"""["']([\w-]+)["']\s*:\s*["']([^"']*)["']""", found.group(1))}


FOCUS_COLOUR = re.compile(r"(?<![\w-])focus-visible:outline-([a-z][\w-]*)(?![\w-])")


def focus_colours(markup: str) -> set[str]:
    """The colour tokens of the `focus-visible:outline-<token>` classes of some markup (not the
    width, `outline-2`, nor the offset)."""
    return {name for name in FOCUS_COLOUR.findall(markup) if not name.startswith(("offset", "none", "dashed",
                                                                                   "dotted", "double", "solid"))}


def control_focus_colours() -> set[str]:
    """The focus colours of every BUTTON_KINDS entry and of the other control macros."""
    kinds = jinja_dict(MACROS.read_text(), "BUTTON_KINDS")
    return focus_colours(" ".join([*kinds.values(), *control_snippets().values()]))


def contrast_pairs(focus: set[str] | frozenset[str] = frozenset()) -> list[tuple[str, str, float]]:
    """(text, background, threshold) of the matrix, in each theme; `focus`, the focus rings' colours,
    each at 3:1 against `surface` and `raised`, what lies behind the offset ring."""
    pairs = [(t, b, 4.5) for t in ("ink", "ink-soft", "muted", "link", "placeholder") for b in ("surface", "raised")]
    pairs += [("on-primary", b, 4.5) for b in ("primary", "primary-hover")]
    pairs += [("on-danger", b, 4.5) for b in ("danger-solid", "danger-solid-hover")]
    pairs += [(t, f"{tone}-soft", 4.5) for tone in ("success", "warning", "danger", "info")
              for t in (tone, f"{tone}-ink")]
    pairs += [("accent-ink", "accent-soft", 4.5)]  # the accent badge (F1, D1); the chip of the visual round
    # The tinted button hovered and pressed, and the pressed solid buttons (the visual round, d-7985ee-17848a).
    pairs += [("accent-ink", b, 4.5) for b in ("accent-soft-hover", "accent-soft-active")]
    pairs += [("on-primary", "primary-active", 4.5), ("on-danger", "danger-solid-active", 4.5)]
    # The accent mark is an outline with no fill since d-7985ee-d57c08: its text sits on the page.
    pairs += [("accent-ink", b, 4.5) for b in ("surface", "raised")]
    pairs += [("control", b, 3.0) for b in ("raised", "surface")]
    # A card's state edge (the visual round, d-7985ee-a2b193): not text, so 3:1 on what the card sits on and is.
    pairs += [(f"{tone}-edge", b, 3.0) for tone in ("success", "warning", "danger", "info")
              for b in ("surface", "raised")]
    # A count tile at zero and the neutral datum badge: ink-soft on subtle.
    pairs += [("ink-soft", "subtle", 4.5)]
    # The stripe of a wide list's every other row (d-7985ee-3032c1): its text, and a failed job's error.
    pairs += [(t, "stripe", 4.5) for t in ("ink", "ink-soft", "muted", "link", "danger")]
    # The swatches of «Ajustes» (owner, 2026-12-01) are marks too: each accent's colour beside its name.
    pairs += [(mark, b, 3.0) for mark in sorted({"accent", *(f"swatch-{name}" for name in ACCENTS), *focus})
              for b in ("surface", "raised")]
    return pairs


def failing_pairs(palette: Mapping[str, str], theme: str,
                  focus: set[str] | frozenset[str] = frozenset()) -> set[str]:
    """The pairs under their threshold. A `-soft` background (translucent in dark) is composited over
    `surface` and over `raised`, and named with "@surface" or "@raised"; a translucent text over its
    background."""
    failing = set()
    for text, background, threshold in contrast_pairs(focus):
        bases = ("surface", "raised") if re.search(r"-soft(?:-|$)", background) else (None,)
        for base in bases:
            under = parse_colour(palette[base or "raised"])
            behind = parse_colour(palette[background], under=under)
            if contrast(parse_colour(palette[text], under=behind), behind) < threshold:
                failing.add(f"{theme}:{text}/{background}" + (f"@{base}" if base else ""))
    return failing


# A `rotate-*` is not here: turning without a transition is a change of state, not motion (F1, task
# 2). A chevron's turn moves only through its transition, which this counts outside `motion-safe:`.
MOTION_CLASS = re.compile(
    r"(?<![\w\[\]:-])((?:[\w\[\]&>=()*.@/-]+:)*)(-?(?:transition(?:-[\w\[\]-]+)?|animate-[\w\[\]-]+"
    r"|duration-[\w\[\]]+))(?![\w\[\]-])")
SMOOTH_SCROLL = re.compile(r"""behavior\s*:\s*["']smooth["']""")


def count_motion(text: str) -> int:
    """Motion classes without `motion-safe:` (or `motion-reduce:`), plus `behavior: "smooth"` (P6).
    A `rotate-*` counts only through a transition outside `motion-safe:`, as that transition."""
    text = without_comments(text)
    classes = sum(1 for variants, _ in MOTION_CLASS.findall(text)
                  if "motion-safe:" not in variants and "motion-reduce:" not in variants)
    return classes + len(SMOOTH_SCROLL.findall(text))


def dialog_spans(text: str) -> list[tuple[int, int]]:
    """The spans of each `<dialog>` element and each `{% call ui.confirm_dialog %}` or `{% call ui.dialog_frame %}`
    block; the jobs dropdown (`kind="popover"`) is a frame of a dialog's shape, not a dialog."""
    spans = [(m.start(), m.end()) for m in re.finditer(r"<dialog\b.*?</dialog\s*>", text, re.S)]
    stack: list[tuple[int, bool]] = []
    for tag in re.finditer(r"\{%-?\s*(call\b[^%]*|endcall)\s*-?%\}", text):
        if tag.group(1).startswith("call"):
            call = tag.group(1)
            stack.append((tag.start(), "confirm_dialog" in call or ("dialog_frame" in call and "popover" not in call)))
        elif stack:
            start, is_dialog = stack.pop()
            if is_dialog:
                spans.append((start, tag.end()))
    return spans


LINK_BUTTON_CALL = re.compile(r"(?<![\w.])(?:ui\.)?link_button\(")
DANGER_SOLID = re.compile(r"(?<![\w:-])bg-danger-solid(?![\w-])")
BUTTON_KINDS_SET = re.compile(r"\{%-?\s*set\s+BUTTON_KINDS\s*=.*?%\}", re.S)


def kind_argument(arguments: list[str], position: int) -> str | None:
    """The `kind` of a call: its keyword, else its positional argument at `position`."""
    for argument in arguments:
        if found := re.fullmatch(r"kind\s*=\s*(.+)", argument, re.S):
            return found.group(1).strip()
    positional = [a for a in arguments if not re.match(r"\w+\s*=(?!=)", a)]
    return positional[position] if len(positional) > position else None


def count_danger_fill(text: str) -> int:
    """Filled danger outside a dialog (D13): `ui.button` (kind second) and `ui.link_button` (kind
    third) with the `danger` kind, and a raw `bg-danger-solid` class (BUTTON_KINDS, the definition
    the macros share, aside)."""
    text = without_comments(text)
    text = BUTTON_KINDS_SET.sub(lambda m: blank(m.group()), text)
    spans = dialog_spans(text)

    def outside(offset: int) -> bool:
        return not any(start <= offset < end for start, end in spans)

    def is_danger(kind: str | None) -> bool:
        return kind is not None and re.fullmatch(r"""["']danger["']""", kind) is not None

    calls = [(offset, kind_argument(arguments, 1)) for offset, arguments in button_calls(text)]
    for found in LINK_BUTTON_CALL.finditer(text):
        arguments, _ = balanced(text, found.end() - 1)
        calls.append((found.start(), kind_argument(split_arguments(arguments), 2)))
    filled = sum(1 for offset, kind in calls if is_danger(kind) and outside(offset))
    return filled + sum(1 for found in DANGER_SOLID.finditer(text) if outside(found.start()))


TAG = re.compile(r"""<([a-zA-Z][\w-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>""")
ATTRIBUTE = re.compile(r"""\s([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
INTERACTIVE = {"a", "button", "summary", "label"}
WIDGET_ROLES = {"button", "link", "tab", "menuitem", "checkbox", "radio", "switch", "option"}
JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.S)
HOLE = "\x00"


def normal(text: str) -> str:
    return " ".join(text.split()).casefold()


def wording(text: str) -> list[str]:
    """The pieces of a text a person reads as words: split on Jinja holes and tags, with a letter."""
    text = html.unescape(re.sub(r"<[^>]*>", HOLE, text))
    return [normal(piece) for piece in text.split(HOLE) if re.search(r"[^\W\d_]", piece)]


def label_misses(label_pieces: list[str], visible: list[str]) -> bool:
    """A label with literal text that does not contain some visible piece (a label all made of
    expressions cannot be judged here, and passes)."""
    pieces = [normal(p) for p in label_pieces if p.strip()]
    return bool(pieces) and any(not any(v in p for p in pieces) for v in visible)


def count_aria_problems(text: str) -> int:
    """aria-labels that leave out their control's visible text, and aria-labels on a span or a div
    without a role (P8)."""
    text = without_comments(text)
    problems = 0
    for _, arguments in button_calls(text):
        label = literals(arguments[0]) if arguments and re.fullmatch(r"""["'][^"']*["']""", arguments[0]) else []
        aria = re.search(r"""["']aria-label["']\s*:\s*""", ", ".join(arguments))
        if label and aria:
            expression = split_arguments(", ".join(arguments)[aria.end():])[0].rstrip("}").strip()
            problems += label_misses(literals(expression), wording(label[0]))
    holed = JINJA.sub(lambda m: HOLE * len(m.group()), text)
    for tag in TAG.finditer(holed):
        name = tag.group(1).lower()
        attributes = {m.group(1): m.group(2) if m.group(2) is not None else m.group(3)
                      for m in ATTRIBUTE.finditer(tag.group(2))}
        if "aria-label" not in attributes:
            continue
        role = attributes.get("role")
        if name in {"span", "div"} and not role:
            problems += 1
            continue
        if name not in INTERACTIVE and role not in WIDGET_ROLES:
            continue
        close = re.compile(rf"<(/?){name}\b[^>]*>", re.I)
        depth, end = 1, len(holed)
        for found in close.finditer(holed, tag.end()):
            depth += -1 if found.group(1) else 1
            if depth == 0:
                end = found.start()
                break
        visible = wording(holed[tag.end():end])
        problems += label_misses(attributes["aria-label"].split(HOLE), visible)
    return problems


CONTROL_MACROS = ("button", "link_button", "next_step", "help_toggle", "notice", "close_button")
STRING_SET = re.compile(r"""\{%-?\s*set\s+(\w+)\s*=\s*(?:"([^"]*)"|'([^']*)')\s*-?%\}""")
SCREEN_READER_ONLY = re.compile(r"""<(\w+)\b[^>]*class="[^"]*\bsr-only\b[^"]*"[^>]*>.*?</\1\s*>""", re.S)
COMPACT = re.compile(r"(?<![\w:-])(?:text-xs|py-0|py-0\.5|py-px)(?![\w.-])")


def outside_control_macros(text: str) -> str:
    """The template with the bodies of the control macros blanked: their own tests cover them."""
    for name in CONTROL_MACROS:
        start = re.search(r"\{%-?\s*macro\s+" + re.escape(name) + r"\(", text)
        if start:
            end = text.index("endmacro", start.end())
            text = text[:start.start()] + blank(text[start.start():end]) + text[end:]
    return text


def reads_as_icon(content: str) -> bool:
    """Content a sighted person sees no word in: a symbol, an entity, an SVG or `ui.icon` (a Jinja
    expression with no literal could be words, so it is not judged an icon)."""
    content = SCREEN_READER_ONLY.sub(" ", content)
    has_icon = bool(re.search(r"<svg\b|\bicon\(", content))

    def expression(found: re.Match[str]) -> str:
        if found.group().startswith("{%") or re.search(r"\bicon\(", found.group()):
            return " "
        pieces = literals(found.group())
        return " ".join(pieces) if pieces else "x"

    content = html.unescape(re.sub(r"<[^>]*>", " ", JINJA.sub(expression, content)))
    return not re.search(r"[^\W_]", content) and (bool(content.strip()) or has_icon)


def small_controls(text: str) -> list[tuple[str, str]]:
    """(kind, classes) of each small control of a template outside the control macros: an icon-only
    `<button>` or `<a>` ("icon"), a compact `<select>` (text-xs or a py-0 step), and a checkbox or
    radio outside a `<label>`. `classes` is the tag with its `{% set NAME = "..." %}` classes added."""
    text = outside_control_macros(without_comments(text))
    sets = {m.group(1): m.group(2) if m.group(2) is not None else m.group(3) for m in STRING_SET.finditer(text)}
    holed = JINJA.sub(lambda m: HOLE * len(m.group()), text)
    found = []
    for tag in TAG.finditer(holed):
        name = tag.group(1).lower()
        original = text[tag.start():tag.end()]
        classes = original + " " + " ".join(value for key, value in sets.items() if re.search(rf"\b{key}\b", original))
        if name in {"button", "a"}:
            close = re.compile(rf"<(/?){name}\b[^>]*>", re.I)
            depth, end = 1, len(holed)
            for match in close.finditer(holed, tag.end()):
                depth += -1 if match.group(1) else 1
                if depth == 0:
                    end = match.start()
                    break
            if reads_as_icon(text[tag.end():end]):
                found.append(("icon", classes))
        elif name == "select" and COMPACT.search(classes):
            found.append(("select", classes))
        elif name == "input" and re.search(r"""\stype\s*=\s*["'](?:checkbox|radio)["']""", original):
            opened = len(re.findall(r"<label\b", holed[:tag.start()], re.I))
            closed = len(re.findall(r"</label\s*>", holed[:tag.start()], re.I))
            if opened <= closed:
                found.append(("check", classes))
    return found


TOUCH_TARGET = re.compile(r"(?<![\w:-])touch-target(?![\w-])")
HEIGHT_CLASS = re.compile(r"(?<![\w-])((?:[\w-]+:)*)(?:min-h|h|size)-(?:(\d+(?:\.\d+)?)|\[(\d+(?:\.\d+)?)px\])(?![\w.\[-])")


def heights(classes: str, variant: str = "") -> list[float]:
    """The px of each height class (`min-h-`, `h-`, `size-`, a step or `[Npx]`) of some markup under
    exactly the variants `variant` ("" for none, "pointer-coarse:" for touch screens)."""
    return [float(step) * 4 if step else float(pixels) for variants, step, pixels in HEIGHT_CLASS.findall(classes)
            if variants == variant]


def meets_touch_target(kind: str, classes: str) -> bool:
    """D6 for a small control: the `touch-target` class, and for a `<select>` or an `<input>`, which draw
    no `::after`, a visible height of at least 28 px and of 44 px with `pointer-coarse:` (a utility
    `min-h-7` outweighs the `.touch-target` component's 44 px, so the touch height is written too)."""
    if not TOUCH_TARGET.search(classes):
        return False
    return kind == "icon" or tall_enough(classes)


def count_without_touch_target(text: str) -> int:
    """Small controls outside the control macros without the touch target (D6): the `touch-target`
    class, and for a select or an input a 28 px height of its own (`meets_touch_target`)."""
    return sum(1 for kind, classes in small_controls(text) if not meets_touch_target(kind, classes))


BUTTON_LIKE = (re.compile(r"(?<![\w:-])rounded(?:-[\w]+)?(?![\w-])"), re.compile(r"(?<![\w:-])px-[\d.]+(?![\w.-])"),
               re.compile(r"(?<![\w:-])(?:bg-(?!transparent)[\w/-]+|ring-1)(?![\w-])"))


def text_controls(text: str) -> list[tuple[int, str, str]]:
    """(line, tag name, classes) of each `<button>`, `<summary>`, `role="tab"`, `<a>` drawn as a
    button (rounded, padded and filled or ringed) and `<a>` inside a `<header>` (the panel's name and
    «Salir»: the sweep found them under D6's minimum) outside the control macros; `classes` is the tag
    with its `{% set NAME = "..." %}` classes added."""
    text = outside_control_macros(without_comments(text))
    sets = {m.group(1): m.group(2) if m.group(2) is not None else m.group(3) for m in STRING_SET.finditer(text)}
    holed = JINJA.sub(lambda m: HOLE * len(m.group()), text)
    headers = [found.span() for found in re.finditer(r"<header\b.*?</header\s*>", holed, re.S | re.I)]
    found = []
    for tag in TAG.finditer(holed):
        name = tag.group(1).lower()
        original = text[tag.start():tag.end()]
        classes = original + " " + " ".join(value for key, value in sets.items() if re.search(rf"\b{key}\b", original))
        tab = re.search(r"""\srole\s*=\s*["']tab["']""", original)
        in_header = any(start <= tag.start() < end for start, end in headers)
        button_like = name == "a" and (in_header or all(pattern.search(classes) for pattern in BUTTON_LIKE))
        if name in {"button", "summary"} or tab or button_like:
            found.append((text.count("\n", 0, tag.start()) + 1, name, classes))
    return found


def tall_enough(classes: str) -> bool:
    """A visible height of 28 px, and of 44 px with `pointer-coarse:`, written on the control."""
    return max(heights(classes), default=0) >= 28 and max(heights(classes, "pointer-coarse:"), default=0) >= 44


def count_text_controls_without_touch_target(text: str) -> int:
    """D6 on touch screens for every control outside the macros: buttons, summaries, tabs and links
    drawn as buttons without the `touch-target` class. A row's `<summary>` that holds links takes its
    heights instead (`tall_enough`): the `::after` would lie over those links and catch their taps."""
    return sum(1 for _, _, classes in text_controls(text) if not (TOUCH_TARGET.search(classes) or tall_enough(classes)))


def count_icon_without_focus(text: str) -> int:
    """Icon-only buttons and links outside the control macros without a `focus-visible:` class (P8)."""
    return sum(1 for kind, classes in small_controls(text) if kind == "icon" and "focus-visible:" not in classes)


def count_hand_closes(text: str) -> int:
    """`<button>`s that hold a «×» (or `&times;`) outside the `close_button` macro: a close copied by hand
    (F1, D6 and P8; the copies drifted from the macro's touch target and focus)."""
    start = re.search(r"\{%-?\s*macro\s+close_button\(", text)
    if start:
        end = text.index("endmacro", start.end())
        text = text[:start.start()] + blank(text[start.start():end]) + text[end:]
    text = without_comments(text)
    return sum(1 for content in re.findall(r"<button\b[^>]*>(.*?)</button\s*>", text, re.S | re.I)
               if "&times;" in content or "×" in content)


OPACITY_CLASS = re.compile(r"(?<![\w-])((?:[\w-]+:)*)opacity-[\w\[\].%/-]+")


def control_macro_opacity(macros: str) -> list[str]:
    """The `opacity-*` classes in the control macros' bodies, but `disabled:opacity-*` (P3: a faded glyph
    or text is measured as painted; the «×»'s `opacity-70` read 4.11:1 on its notice in light)."""
    macros = without_comments(macros)
    found = []
    for name in CONTROL_MACROS:
        if re.search(r"\{%-?\s*macro\s+" + re.escape(name) + r"\(", macros):
            found += [cls.group() for cls in OPACITY_CLASS.finditer(macro_body(macros, name))
                      if cls.group(1) != "disabled:"]
    return found


OUTLINE_REMOVED = re.compile(r"(?<![\w-])(?:[\w-]+:)*outline-(?:none|0|hidden)(?![\w-])")


def count_outline_removed(text: str) -> int:
    """Tags (with their `{% set NAME = "..." %}` classes) that take the outline away, `outline-none`,
    `outline-0` or `outline-hidden` under any variant, without `focus-visible:outline-focus` to give the
    panel's focus back (P8). A `tabindex="-1"` element is not a control: only a script focuses it (a
    dialog's title, so a reader starts there), and no Tab reaches it."""
    text = without_comments(text)
    sets = {m.group(1): m.group(2) if m.group(2) is not None else m.group(3) for m in STRING_SET.finditer(text)}
    holed = JINJA.sub(lambda m: HOLE * len(m.group()), text)
    count = 0
    for tag in TAG.finditer(holed):
        original = text[tag.start():tag.end()]
        classes = original + " " + " ".join(value for key, value in sets.items() if re.search(rf"\b{key}\b", original))
        scripted = re.search(r"""\stabindex\s*=\s*["']-1["']""", original)
        if OUTLINE_REMOVED.search(classes) and "focus-visible:outline-focus" not in classes and not scripted:
            count += 1
    return count


STATUS_CLASS = re.compile(r"(?<![\w-])(?:[\w-]+:)*[\w]+-(?:success|warning|danger|info)(?:-[\w]+)?(?:/\d+)?(?![\w-])")


def accent_status_classes(macros: str) -> list[str]:
    """The status-colour classes (success, warning, danger, info) of the accent badge tone (D1: the
    accent is never a status colour). F0 also read the tone of the `works` verdict here, assuming it
    kept the accent; F1 (task 1) made that verdict a state, in the success tone, and
    `test_status_badges_take_the_success_tone` holds it there."""
    tones = jinja_dict(macros, "BADGE_TONES")
    return [cls for cls in tones.get("accent", "").split() if STATUS_CLASS.fullmatch(cls)]


def border_weight_problems(palette: Mapping[str, str]) -> list[str]:
    """P4: two weights of border in a theme (line ≠ line-soft), and the well apart from the line."""
    problems = []
    if parse_colour(palette["line"], under=palette["raised"]) == parse_colour(palette["line-soft"], under=palette["raised"]):
        problems.append("line y line-soft son el mismo color")
    if parse_colour(palette["subtle"], under=palette["raised"]) == parse_colour(palette["line"], under=palette["raised"]):
        problems.append("subtle y line son el mismo color")
    return problems


def control_snippets() -> dict[str, str]:
    """The markup of each control macro (and of the notice's close button, `close_button` since F1, and
    the row selects)."""
    macros = MACROS.read_text()
    snippets = {name: macro_body(macros, name)
                for name in ("button", "link_button", "next_step", "help_toggle", "close_button")}
    notice = macro_body(macros, "notice")
    close = re.search(r"<button\b[^>]*data-notice-close[^>]*>", notice)
    assert close or "close_button(" in notice, "el aviso ya no tiene su botón de cerrar"
    snippets["notice"] = close.group() if close else snippets["close_button"]
    select = re.search(r"\{%\s*set\s+SELECT\s*=\s*(\"[^\"]*\"|'[^']*')", ROW_SELECTS.read_text())
    assert select, "no está el SELECT de _row_selects.html"
    snippets["SELECT"] = select.group(1)
    return snippets


def without_focus(snippets: Mapping[str, str]) -> set[str]:
    return {name for name, markup in snippets.items() if "focus-visible:outline" not in markup}


def oklch_hue(value: str) -> float:
    """The OKLCH hue of a token: read from an oklch() value, computed from a hex one."""
    found = re.match(r"oklch\(\s*[\d.]+%?\s+[\d.]+\s+([\d.]+)", value.strip())
    if found:
        return float(found.group(1))
    hex_colour = parse_colour(value.split("/")[0].strip() if value.startswith("oklch") else value[:7])
    red, green, blue = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (red, green, blue))
    l_ = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m_ = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b_ = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return math.degrees(math.atan2(b_, a)) % 360


def count_accent_clashes(palette: Mapping[str, str]) -> int:
    """Pairs of (accent or primary, a status tone) whose OKLCH hues are under 30° apart (D1)."""
    clashes = 0
    for mark in ("accent", "primary"):
        for status in ("success", "warning", "danger", "info"):
            gap = abs(oklch_hue(palette[mark]) - oklch_hue(palette[status])) % 360
            clashes += min(gap, 360 - gap) < 30
    return clashes


# A shadow (and a `ring-`, which Tailwind draws as a box-shadow) is not a cue: `forced-colors: active`
# drops it, as it drops the background (F1 review). A transparent border marks nothing either.
CUE_FAMILIES = {
    "fondo": re.compile(r"^bg-"),
    "peso": re.compile(r"^font-(?:semibold|bold|extrabold|black)$"),
    "subrayado": re.compile(r"^(?:underline|decoration-)"),
    "borde o marca": re.compile(r"^(?:border(?!-transparent$)|before:|after:|outline-)"),
}


def forced_colour_cues(base: str) -> set[str]:
    """The current section's cues that survive `forced-colors: active`: all but the background."""
    return current_section_cues(base) - {"fondo"}


def current_section_cues(base: str) -> set[str]:
    """The families (background, weight, underline, border or mark) of the classes the menu's
    current link has and the others do not: the true branch of its `key == nav_active` switch, and
    any `aria-[current=page]:` / `aria-current:` class. Shadows and rings are not counted."""
    link = re.search(r"<a\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*aria-current=\"page\"(?:[^>\"']|\"[^\"]*\"|'[^']*')*>", base)
    assert link, "el menú de base.html ya no marca la sección actual con aria-current"
    tag = link.group()
    switch = re.search(r"'([^']*)'\s+if\s+key\s*==\s*nav_active\s+else\s+'([^']*)'", tag)
    active = set(switch.group(1).split()) - set(switch.group(2).split()) if switch else set()
    for cls in re.findall(r"aria-(?:\[current=page\]|current):([^\s\"']+)", tag):
        active.add(cls)
    return {family for family, pattern in CUE_FAMILIES.items()
            if any(pattern.search(cls) for cls in active if ":" not in cls or cls.startswith(("before:", "after:")))}


# --- Tests -----------------------------------------------------------------------------------------

def test_the_contrast_matrix() -> None:
    """P3: text 4.5:1 and what is not text (a control's ring, the focus) 3:1, in both themes."""
    focus = control_focus_colours()
    assert focus, "no se encontró ningún color de foco en BUTTON_KINDS ni en los macros de control"
    found = failing_pairs(tokens(dark=False), "light", focus) | failing_pairs(tokens(dark=True), "dark", focus)
    problems = ratchet(Counter(found), dict.fromkeys(CONTRAST_BASELINE, 1), "CONTRAST_BASELINE")
    assert not problems, "\n".join(problems)


# What every accent theme of «Ajustes» redefines (owner, 2026-12-01: green; d-7985ee-2e2be0: violet and
# fuchsia): every mark of the accent, so nothing indigo is left beside its own. Without the pressed primary
# and the tinted button's hover and press, those would still show indigo (the visual round, task 4).
ACCENT_TOKENS = ("accent", "primary", "primary-hover", "primary-active", "on-primary", "link", "focus",
                 "accent-soft", "accent-soft-hover", "accent-soft-active", "accent-ink")
# The themes other than the default, each measured on its own.
ACCENT_THEMES = [name for name in ACCENTS if name != DEFAULT_ACCENT]
# The four schemes an accent is seen in: light and dark, each with and without `prefers-contrast: more`.
SCHEMES = [pytest.param(False, False, id="claro"), pytest.param(True, False, id="oscuro"),
           pytest.param(False, True, id="claro-mas-contraste"), pytest.param(True, True, id="oscuro-mas-contraste")]


def accent_palette(accent: str, dark: bool, more: bool) -> dict[str, str]:
    """The palette a person sees with `accent` chosen: the scheme's tokens (under `prefers-contrast: more`
    when `more`), with the accent's block on top. `:root[data-accent]` weighs more than the more-contrast
    `:root`, so the accent's tokens win there too."""
    return {**(more_contrast_tokens(dark) if more else tokens(dark)), **accent_block(dark, accent)}


@pytest.mark.parametrize("accent", ACCENT_THEMES)
@pytest.mark.parametrize(("dark", "more"), SCHEMES)
def test_each_accent_theme_meets_the_contrast_matrix(accent: str, dark: bool, more: bool) -> None:
    """P3 for every accent theme, in each scheme and with more contrast, with no exceptions: each starts clean
    (d-7985ee-2e2be0: 4.5:1 for text in light, dark and more contrast). Its block redefines every mark of the
    accent and leaves none indigo (on-primary may stay white or near-black)."""
    palette = accent_palette(accent, dark, more)
    missing = [name for name in ACCENT_TOKENS if name not in accent_block(dark, accent)]
    assert not missing, f"el acento {accent} no redefine: {missing}"
    indigo = [name for name in ACCENT_TOKENS if name != "on-primary" and palette[name] == tokens(dark)[name]]
    assert not indigo, f"el acento {accent} deja en índigo: {indigo}"
    found = failing_pairs(palette, ("oscuro" if dark else "claro") + ("+más" if more else ""), control_focus_colours())
    assert not found, f"el acento {accent} no llega al contraste: {sorted(found)}"


# Green is the accent and «ok» at once (owner, 2026-12-01): every «ok» carries its check instead. Every other
# accent keeps 30° from every state (d-7985ee-2e2be0, which turned teal down for being 35° from two).
ACCENT_CLASH_EXCEPTIONS = {"green"}


@pytest.mark.parametrize("accent", [name for name in ACCENT_THEMES if name not in ACCENT_CLASH_EXCEPTIONS])
@pytest.mark.parametrize("dark", [pytest.param(False, id="claro"), pytest.param(True, id="oscuro")])
def test_each_new_accent_is_far_from_every_state(accent: str, dark: bool) -> None:
    clashes = count_accent_clashes(accent_palette(accent, dark, more=False))
    assert not clashes, f"el acento {accent} queda a menos de 30° de {clashes} colores de estado"


def test_the_accent_themes_are_the_owner_s() -> None:
    """d-7985ee-2e2be0: violet at 305° and fuchsia at 330°, in both schemes, every mark of the accent at its
    hue (the OKLCH hue as written: a value moves only its lightness and chroma)."""
    assert ACCENTS == ("indigo", "green", "violet", "fuchsia")
    for accent, hue in (("violet", 305), ("fuchsia", 330)):
        for dark in (False, True):
            block = accent_block(dark, accent)
            off = {name: value for name, value in block.items()
                   if name != "on-primary" and abs(oklch_hue(value) - hue) > 0.5}
            assert not off, f"el acento {accent} se sale de {hue}° en {'oscuro' if dark else 'claro'}: {off}"


@pytest.mark.parametrize("dark", [
    pytest.param(False, id="claro"),
    pytest.param(True, id="oscuro"),
])
def test_borders_have_two_weights(dark: bool) -> None:
    """P4, in each theme: line ≠ line-soft, and subtle ≠ line."""
    problems = border_weight_problems(tokens(dark=dark))
    assert not problems, f"en {'oscuro' if dark else 'claro'}: " + "; ".join(problems)


@pytest.mark.parametrize("dark", [
    pytest.param(False, id="claro"),
    pytest.param(True, id="oscuro"),
])
def test_the_stripe_shows_on_the_card_and_differs_from_a_hovered_row(dark: bool) -> None:
    """d-7985ee-3032c1: a wide list's every other row takes `stripe`, between the card (`raised`) and a
    hovered row (`tint` over it), so the stripe shows and the pointer's row still stands out on it. Each
    step at least 1.02:1, near the smallest a person tells apart on a large area."""
    palette = tokens(dark=dark)
    raised = parse_colour(palette["raised"])
    stripe = parse_colour(palette["stripe"], under=raised)
    hovered = parse_colour(palette["tint"], under=raised)
    on_stripe = parse_colour(palette["tint"], under=stripe)
    assert contrast(stripe, raised) >= 1.02, f"la franja no se ve sobre la tarjeta: {stripe} / {raised}"
    assert contrast(stripe, hovered) >= 1.02, f"la franja se confunde con la fila bajo el puntero: {stripe} / {hovered}"
    assert contrast(on_stripe, stripe) >= 1.02, f"una fila con franja no cambia bajo el puntero: {on_stripe} / {stripe}"
    black = "#000000"
    light = [contrast(parse_colour(c), black) for c in (raised, stripe, hovered)]
    assert light == sorted(light, reverse=not dark), f"la franja no queda entre la tarjeta y la fila bajo el puntero: {light}"


def test_a_raised_surface_is_lighter_in_dark() -> None:
    dark = tokens(dark=True)
    black = "#000000"
    assert contrast(parse_colour(dark["raised"]), black) > contrast(parse_colour(dark["surface"]), black), \
        "en oscuro, raised debe ser más clara que surface (P4)"


def test_the_panel_honours_reduced_motion_and_more_contrast() -> None:
    css = APP_CSS.read_text()
    assert re.search(r"@media\s*\(\s*prefers-reduced-motion:\s*reduce\s*\)", css), "falta prefers-reduced-motion"
    assert re.search(r"@media\s*\(\s*prefers-contrast:\s*more\s*\)", css), "falta prefers-contrast: more"


MORE_CONTRAST = re.compile(r"@media\s*\(\s*prefers-contrast:\s*more\s*\)\s*\{")
DARK_SCHEME = re.compile(r"@media\s*\(\s*prefers-color-scheme:\s*dark\s*\)\s*\{")


def more_contrast_tokens(dark: bool, css: str | None = None) -> dict[str, str]:
    """The scheme's palette under `prefers-contrast: more`: its tokens with the redefinitions of the
    block's light `:root`, or of the dark one nested in it, each `var(--name)` resolved."""
    css = APP_CSS.read_text() if css is None else css
    found = MORE_CONTRAST.search(css)
    assert found, "falta @media (prefers-contrast: more)"
    block = css[found.end():]
    nested = DARK_SCHEME.search(block)
    assert nested, "el bloque de más contraste no anida el tema oscuro"
    part = block[nested.end():] if dark else block[:nested.start()]
    root = re.search(r":root\s*\{([^}]*)\}", part)
    assert root, f"el bloque de más contraste no redefine el tema {'oscuro' if dark else 'claro'}"
    palette = {**tokens(dark=dark), **dict(re.findall(r"--([\w-]+):\s*([^;]+);", root.group(1)))}

    def resolve(value: str) -> str:
        while reference := re.fullmatch(r"var\(--([\w-]+)\)", value.strip()):
            value = palette[reference.group(1)]
        return value.strip()
    return {name: resolve(value) for name, value in palette.items()}


@pytest.mark.parametrize("dark", [
    pytest.param(False, id="claro"),
    pytest.param(True, id="oscuro"),
])
def test_more_contrast_redefines_muted_control_and_line_in_both_schemes(dark: bool) -> None:
    """P6, Review Focus 2: under `prefers-contrast: more`, in each scheme, muted is ink-soft (7:1 on
    raised), control reaches 4.5:1 on surface and raised, and line is control."""
    palette = more_contrast_tokens(dark)
    colour = {name: parse_colour(palette[name]) for name in ("muted", "ink-soft", "control", "line", "surface",
                                                             "raised")}
    problems = []
    if colour["muted"] != colour["ink-soft"]:
        problems.append(f"muted ({palette['muted']}) no es ink-soft ({palette['ink-soft']})")
    if (ratio := contrast(colour["muted"], colour["raised"])) < 7:
        problems.append(f"muted da {ratio:.2f} sobre raised; se pide 7")
    for base in ("surface", "raised"):
        if (ratio := contrast(colour["control"], colour[base])) < 4.5:
            problems.append(f"control da {ratio:.2f} sobre {base}; se pide 4,5")
    if colour["line"] != colour["control"]:
        problems.append(f"line ({palette['line']}) no es control ({palette['control']})")
    assert not problems, f"en {'oscuro' if dark else 'claro'}, con más contraste: " + "; ".join(problems)


def test_motion_only_inside_motion_safe() -> None:
    found = Counter({source_key(path): n for path in [*web_sources(), APP_JS]
                     if (n := count_motion(path.read_text()))})
    problems = ratchet(found, MOTION_BASELINE, "MOTION_BASELINE")
    assert not problems, "\n".join(problems)


def test_no_text_under_13px() -> None:
    sizes = [size for path in [*web_sources(), APP_JS] for size in small_text_sizes(path.read_text())]
    smallest = min(sizes, default=13.0)
    assert smallest >= 13, f"hay texto de {smallest} px, más chico que 13 px (D7)"


def body_text_px() -> float:
    """The body's size: the text size class on base.html's <body>, else `text-sm`, the one the
    pages' content uses."""
    body = re.search(r"<body\b[^>]*class=\"([^\"]*)\"", BASE.read_text())
    sizes = [cls[5:] for cls in (body.group(1).split() if body else []) if cls[5:] in DEFAULT_TEXT_PX
             and cls.startswith("text-")]
    return text_size(sizes[0] if sizes else "sm")


SIZE_CLASS = re.compile(r"(?<![\w:-])text-(" + "|".join(re.escape(name) for name in DEFAULT_TEXT_PX) + r")(?![\w-])")
H2_TAG = re.compile(r"""<h2\b(?:[^>"']|"[^"]*"|'[^']*')*>""")


def h2_sizes(text: str) -> list[tuple[int, list[float]]]:
    """(line, px) of each `<h2>` of a template: its unprefixed text size classes, with those of the
    `{% set NAME = "..." %}` it names (help.html's `H2`)."""
    text = without_comments(text)
    sets = {m.group(1): m.group(2) if m.group(2) is not None else m.group(3) for m in STRING_SET.finditer(text)}
    found = []
    for tag in H2_TAG.finditer(text):
        classes = tag.group() + " " + " ".join(value for key, value in sets.items()
                                              if re.search(rf"\b{key}\b", tag.group()))
        found.append((text.count("\n", 0, tag.start()) + 1, [text_size(name) for name in SIZE_CLASS.findall(classes)]))
    return found


def count_h2_off_size(text: str) -> int:
    """`<h2>`s that do not measure exactly 18 px (D7): no size class, or another one."""
    return sum(1 for _, sizes in h2_sizes(text) if not sizes or any(size != 18 for size in sizes))


def test_body_and_h2_sizes() -> None:
    """D7: the body 15 px, every <h2> 18 px (pages, sections and dialog titles)."""
    body = body_text_px()
    assert body == 15, f"el cuerpo mide {body} px; D7 pide 15"
    off = [f"{source_key(path)}:{line} ({sizes or 'sin tamaño'})" for path in templates()
           for line, sizes in h2_sizes(path.read_text()) if not sizes or any(size != 18 for size in sizes)]
    assert not off, f"H2 que no miden 18 px (D7): {off}"


# `text-faint` (2.6:1) is for nothing a person must see (P3): not text (test_redesign_copy.py), and not
# a glyph that carries a state or an affordance (a star, a «not done» circle, a chevron). The purely
# decorative uses allowed, each with its reason; F1's review left none.
FAINT_ALLOWED: dict[str, int] = {}
FAINT = re.compile(r"(?<![\w-])text-faint(?![\w-])")


def count_faint(text: str) -> int:
    return len(FAINT.findall(without_comments(text)))


def test_faint_marks_nothing_a_person_must_see() -> None:
    found = Counter({source_key(path): n for path in templates() if (n := count_faint(path.read_text()))})
    problems = ratchet(found, FAINT_ALLOWED, "FAINT_ALLOWED")
    assert not problems, "\n".join(problems)


def test_one_focus_colour() -> None:
    """P8: one focus ring, the `--focus` token: no `focus-visible:outline-<colour>` other than
    `outline-focus` (width and offset utilities aside)."""
    found = {f"{source_key(path)}: {colour}" for path in templates()
             for colour in focus_colours(without_comments(path.read_text())) if colour != "focus"}
    assert not found, f"colores de foco que no son --focus: {sorted(found)}"


# Buttons, summaries, tabs and links drawn as buttons outside the control macros without the touch
# target (D6), per file. F1's review found them; it stays empty.
TEXT_CONTROL_BASELINE: dict[str, int] = {}


def test_text_controls_carry_the_touch_target() -> None:
    found = Counter({source_key(path): n for path in templates()
                     if (n := count_text_controls_without_touch_target(path.read_text()))})
    problems = ratchet(found, TEXT_CONTROL_BASELINE, "TEXT_CONTROL_BASELINE")
    assert not problems, "\n".join(problems)


def test_control_macros_carry_the_touch_target() -> None:
    assert re.search(r"\.touch-target\b", APP_CSS.read_text()), "app.css no define .touch-target"
    snippets = control_snippets()
    missing = [name for name in ("button", "link_button", "next_step", "help_toggle", "notice", "close_button")
               if not re.search(r"(?<![\w-])touch-target(?![\w-])", snippets[name])]
    assert not missing, f"sin touch-target: {missing}"


def test_the_touch_target_grows_to_28_and_to_44_on_touch() -> None:
    """D6: with a fine pointer the `::after` takes 28 × 28 and what is seen stays; with `pointer: coarse`
    the control itself measures 44 × 44. P8: one focus ring for every control, the `--focus` token."""
    css = re.sub(r"/\*.*?\*/", "", APP_CSS.read_text(), flags=re.S)
    after = re.search(r"\.touch-target::after\s*\{([^}]*)\}", css)
    assert after, "app.css no define .touch-target::after"
    assert after.group(1).count("max(100%, 28px)") == 2, "el ::after de .touch-target no mide max(100%, 28px) de alto y ancho"
    coarse = re.search(r"@media\s*\(pointer:\s*coarse\)\s*\{\s*\.touch-target\s*\{([^}]*)\}", css)
    assert coarse and "min-height: 44px" in coarse.group(1) and "min-width: 44px" in coarse.group(1), \
        "con pointer: coarse, .touch-target no mide 44 × 44"
    focus = re.search(r":where\(a, button, select, input, textarea, summary\):focus-visible\s*\{([^}]*)\}", css)
    assert focus and "outline: 2px solid var(--focus)" in focus.group(1) and "outline-offset: 2px" in focus.group(1), \
        "no está el foco global de --focus"


def test_close_buttons_come_from_the_macro() -> None:
    """A «×» inside a <button> outside `close_button` is a close copied by hand: it drifts from the macro's
    touch target and focus (D6, P8)."""
    found = {source_key(path): n for path in templates() if (n := count_hand_closes(path.read_text()))}
    assert not found, f"«×» a mano, fuera de ui.close_button: {found}"


def test_control_macros_fade_nothing() -> None:
    """P3: a control macro's text keeps its tone's colour (4.5:1 on the notices, in the matrix); an
    `opacity-*` paints it lighter than the matrix measures. Only a disabled control fades."""
    found = control_macro_opacity(MACROS.read_text())
    assert not found, f"opacity en un macro de control: {found}"


def test_no_outline_removed_without_the_panel_focus() -> None:
    """P8: an `outline-none`/`outline-0` leaves a control with no visible focus unless the panel's
    `focus-visible:outline-focus` takes its place."""
    found = {source_key(path): n for path in templates() if (n := count_outline_removed(path.read_text()))}
    assert not found, f"contorno quitado sin el foco del panel: {found}"


def test_date_inputs_take_the_panel_focus() -> None:
    """P8: a date input's focus lands on one of its own fields (day, month) inside the browser's shadow
    tree. The sweep of 2026-12-01 measured `outline: none` on the focused input with a `:focus` rule in place:
    neither `:focus` nor `:focus-visible` matched the host. `:focus-within` does (focus inside its shadow)."""
    css = re.sub(r"/\*.*?\*/", "", APP_CSS.read_text(), flags=re.S)
    rule = re.search(r":where\(([^)]*)\):focus-within\s*\{([^}]*)\}", css)
    assert rule, "app.css no da el foco a los inputs de fecha con :focus-within"
    selectors, body = rule.groups()
    missing = [kind for kind in ("date", "datetime-local", "month", "time", "week")
               if f'input[type="{kind}"]' not in selectors]
    assert not missing, f"inputs sin el foco en :focus: {missing}"
    assert "outline: 2px solid var(--focus)" in body and "outline-offset: 2px" in body, \
        "el foco de los inputs de fecha no es el del panel (--focus, 2 px, a 2 px)"


def test_every_control_macro_has_a_visible_focus() -> None:
    found = without_focus(control_snippets())
    problems = ratchet(Counter(found), dict.fromkeys(FOCUS_BASELINE, 1), "FOCUS_BASELINE")
    assert not problems, "\n".join(problems)


def test_small_controls_carry_the_touch_target() -> None:
    """D6 beyond the control macros: icon-only buttons and links, compact selects, and checkboxes
    outside a label."""
    found = Counter({source_key(path): n for path in templates() if (n := count_without_touch_target(path.read_text()))})
    problems = ratchet(found, TOUCH_TARGET_BASELINE, "TOUCH_TARGET_BASELINE")
    assert not problems, "\n".join(problems)


def test_icon_controls_outside_the_macros_have_a_visible_focus() -> None:
    found = Counter({source_key(path): n for path in templates() if (n := count_icon_without_focus(path.read_text()))})
    problems = ratchet(found, FOCUS_OUTSIDE_MACROS_BASELINE, "FOCUS_OUTSIDE_MACROS_BASELINE")
    assert not problems, "\n".join(problems)


def test_the_accent_is_not_a_status_colour() -> None:
    clashes = count_accent_clashes(tokens(dark=False)) + count_accent_clashes(tokens(dark=True))
    borrowed = accent_status_classes(MACROS.read_text())
    problems = [f"{clashes} pares de acento o primary a menos de 30° de un color de estado"] if clashes else []
    problems += [f"el tono accent usa colores de estado: {borrowed}"] if borrowed else []
    assert not problems, "; ".join(problems)


CHECK_ICON = re.compile(r"""<svg\b[^>]*class="([^"]*)"[^>]*>\s*<use href="[^"]*#circle-check"\s*>""")


def render_badge(call: str) -> str:
    from src.web import templates

    return templates.env.from_string('{% import "_macros.html" as ui %}' + call).render()


# What reads «ok» by its colour: a success class on an element, a hand-written success notice, and a
# success tone kept in a `{% set %}` table. What carries the check: the icon (`ok_check`, shown in every
# theme since d-7985ee-d57c08), or a «✓»/«✔» in the text.
SUCCESS_TONE = re.compile(r"""(?<![\w-])(?:text|bg|border|ring)-success(?:-\w+)?(?![\w-])"""
                          r"""|NOTICE_TONES\[\s*["']success["']\s*\]|data-notice-tone="success\"""")
OK_CHECK = re.compile(r"ok_check\(|#circle-check|✓|✔")
CHECK_BEFORE = re.compile(r"ok_check\([^)]*\)\s*-?}}\s*(?:{%-?\s*endif\s*-?%}\s*)?$")
OPEN_TAG = re.compile(r"""<([a-zA-Z][\w-]*)\b(?:[^>"']|"[^"]*"|'[^']*')*>""")
SET_TABLE = re.compile(r"{%-?\s*set\s+\w+\s*=(.*?)-?%}", re.S)
# Success-toned elements without the check, per file. notes/_archived.html is another batch's file
# (its hand-written «Nota archivada» notice).
SUCCESS_CHECK_BASELINE: dict[str, int] = {}


def element_content(text: str, tag: re.Match[str]) -> str:
    """What an element holds, from its opening tag to the close at the same depth."""
    name, depth, index = tag.group(1), 1, tag.end()
    for found in re.finditer(rf"<(/?){re.escape(name)}\b[^>]*>", text[index:]):
        depth += -1 if found.group(1) else 1
        if depth == 0:
            return text[index:index + found.start()]
    return text[index:]


def count_success_without_check(text: str) -> int:
    """Elements and tone tables that read «ok» by colour alone, with no check inside the element or
    just before it; a tone table passes when its template shows a check somewhere."""
    text = without_comments(text)
    count = 0
    for tag in OPEN_TAG.finditer(text):
        if SUCCESS_TONE.search(tag.group(0)) and not OK_CHECK.search(element_content(text, tag)) \
                and not CHECK_BEFORE.search(text[:tag.start()]):
            count += 1
    count += sum(1 for table in SET_TABLE.finditer(text)
                 if SUCCESS_TONE.search(table.group(1)) and not OK_CHECK.search(text))
    return count


def test_in_every_theme_every_ok_state_carries_a_check() -> None:
    """P2, never the colour alone (owner, 2026-12-01, d-7985ee-21c25a; in every theme since
    d-7985ee-d57c08): every state that reads «ok» shows a check: a success badge, a success notice
    (`ui.success`, `ui.notice(..., "success")`), and every element toned success in a template (the «ya
    puedes crear el build» boxes, an import's result, the newer version, the select «En el servidor»).
    The icon shows in every accent, not only in the green one: no `hidden`, no `accent-green:inline`."""
    assert "circle-check" in (ROOT / "src/web/assets/icons.txt").read_text().split()
    for call in ('{{ ui.badge("Listo", "success") }}', '{{ ui.success("Guardado.") }}',
                 '{{ ui.notice("El servidor coincide.", "success") }}', '{{ ui.ok_check() }}'):
        success = CHECK_ICON.search(render_badge(call))
        assert success, f"{call} no lleva el ícono de check"
        classes = success.group(1).split()
        assert "hidden" not in classes and not [c for c in classes if c.startswith("accent-green:")], (call, classes)
    for call in ('{{ ui.badge("Recomendado", "accent") }}', '{{ ui.badge("Editor", "neutral") }}',
                 '{{ ui.badge("Falló", "danger") }}', '{{ ui.notice("Falló.") }}',
                 '{{ ui.notice("Ojo.", "warning") }}', '{{ ui.notice("Dato.", "info") }}'):
        assert "#circle-check" not in render_badge(call), call
    # A verdict «funcionó» carries the same check as a success badge, once, and no «✔» besides.
    works = render_badge('{{ ui.verdict("works") }}')
    assert "✔" not in works and works.count("#circle-check") == 1
    found = Counter({source_key(path): n for path in templates() if (n := count_success_without_check(path.read_text()))})
    problems = ratchet(found, SUCCESS_CHECK_BASELINE, "SUCCESS_CHECK_BASELINE")
    assert not problems, "\n".join(problems)


# Every badge of the panel that takes the accent or the success tone, classified by hand (D1, review
# focus 1 of the F1 plan): "estado" is a result or a state a person reads as «ok» (it takes
# `success`), "marca" is the panel's own mark, a choice or a highlight (it takes the indigo
# `accent`). Keyed "<template>:<text>": a `ui.badge` call by its first argument as written, a tone
# table's entry (`"done": ("Listo", "accent")`) by its last text.
ACCENT_USES: dict[str, str] = {
    "_macros.html:Listo": "estado",  # JOB_STATUS["done"]
    "_macros.html:funcionó": "estado",  # VERDICTS["works"]
    "home.html:Coincide": "estado",  # DRIFT["sync"]: the server matches its build
    "home.html:\"#\" ~ bundle.recommended_build": "marca",
    "modpacks/list.html:\"#\" ~ bundle.recommended_build": "marca",
    "modpacks/build.html:\"Recomendado\"": "marca",
    "modpacks/build.html:\"Estable\"": "marca",  # D12, F2: capital at the start
    "modpacks/_builds.html:\"Recomendado\"": "marca",
    "modpacks/_builds.html:\"Estable\"": "marca",
    "modpacks/_mods.html:En el servidor": "estado",  # SIDE["include"], beside «Por decidir» (warning)
    "modpacks/_mods.html:\"En uso\"": "marca",  # which origin of a pin the pack takes: a choice
    "modpacks/_mods.html:\"Ya está\"": "estado",  # the search hit is already in the pack: a result
    "modpacks/_search.html:\"Ya está\"": "estado",
    "servers/detail.html:\"Coincide\"": "estado",
    "servers/_compare.html:\"Coincide\"": "estado",
}
BADGE_CALL = re.compile(r"(?<![\w.])(?:ui\.)?badge\(")
TONE_ENTRY = re.compile(r"""["'][\w-]+["']\s*:\s*\(([^()]*)\)""")
GREEN_OR_ACCENT = {"accent", "success"}


def literal_tone(arguments: list[str]) -> str | None:
    """The tone of a `badge` call when written as a literal: `tone=` or the second positional."""
    for argument in arguments:
        if found := re.fullmatch(r"tone\s*=\s*(.+)", argument, re.S):
            tone: str | None = found.group(1).strip()
            break
    else:
        positional = [a for a in arguments if not re.match(r"\w+\s*=(?!=)", a)]
        tone = positional[1] if len(positional) > 1 else None
    return literals(tone)[0] if tone and re.fullmatch(r"""["'][\w-]+["']""", tone) else None


def accent_or_success_badges(text: str, name: str) -> dict[str, str]:
    """`"<name>:<text>"` -> tone, for each badge of a template whose tone is the literal "accent" or
    "success": `ui.badge` calls (tone second or `tone=`) and the entries of a tone table."""
    text = without_comments(text)
    found = {}
    for call in BADGE_CALL.finditer(text):
        arguments = split_arguments(balanced(text, call.end() - 1)[0])
        tone_name = literal_tone(arguments)
        if tone_name in GREEN_OR_ACCENT:
            found[f"{name}:{arguments[0]}"] = tone_name
    for entry in TONE_ENTRY.finditer(text):
        values = literals(entry.group(1))
        tone_name = next((v for v in values if v in GREEN_OR_ACCENT), None)
        if tone_name:
            found[f"{name}:{[v for v in values if v != tone_name][-1]}"] = tone_name
    return found


def test_status_badges_take_the_success_tone() -> None:
    """D1 and P1: a state («Listo», «funcionó», «Coincide») reads green, the success tone; the indigo
    accent is only the panel's mark («Recomendado», «estable»). Each such badge is in ACCENT_USES, so
    a new one is classified by hand."""
    macros = MACROS.read_text()
    assert jinja_dict(macros, "BADGE_TONES").get("success", "").split()[:2] == ["bg-success-soft", "text-success"]
    found: dict[str, str] = {}
    for path in templates():
        found |= accent_or_success_badges(path.read_text(), path.relative_to(TEMPLATES).as_posix())
    unclassified = sorted(set(found) - set(ACCENT_USES))
    stale = sorted(set(ACCENT_USES) - set(found))
    wrong = sorted(f"{key} ({ACCENT_USES[key]}) usa el tono {tone}" for key, tone in found.items()
                   if key in ACCENT_USES and tone != ("success" if ACCENT_USES[key] == "estado" else "accent"))
    assert not unclassified, f"insignias sin clasificar en ACCENT_USES: {unclassified}"
    assert not stale, f"ACCENT_USES nombra insignias que ya no están: {stale}"
    assert not wrong, "; ".join(wrong)


def test_the_operator_badge_is_neutral_with_an_icon() -> None:
    """D1: «Operador» is no longer green; a neutral badge with an icon from icons.txt."""
    base = BASE.read_text()
    # Visible wherever it shows: from `sm:` in the bar, under it in «Menú» (tests/test_web_header.py).
    call = re.search(r"""ui\.badge(\()\s*"Operador\"""", base)
    assert call, "base.html ya no tiene la insignia «Operador»"
    arguments = split_arguments(balanced(base, call.start(1))[0])
    assert literal_tone(arguments) == "neutral", f"«Operador» usa el tono {literal_tone(arguments)}"
    icon = next((literals(a.split("=", 1)[1]) for a in arguments if re.match(r"icon_name\s*=", a)), [])
    assert icon, "«Operador» no lleva ícono (icon_name=)"
    assert icon[0] in (ROOT / "src/web/assets/icons.txt").read_text().split(), f"{icon[0]} no está en icons.txt"
    assert "icon_name" in macro_body(MACROS.read_text(), "badge").split(")", 1)[0], "el macro badge no acepta icon_name"


def test_no_filled_danger_outside_a_dialog() -> None:
    found = Counter({source_key(path): n for path in templates() if (n := count_danger_fill(path.read_text()))})
    problems = ratchet(found, DANGER_FILL_BASELINE, "DANGER_FILL_BASELINE")
    assert not problems, "\n".join(problems)


def test_aria_labels_contain_the_visible_text() -> None:
    found = Counter({source_key(path): n for path in templates() if (n := count_aria_problems(path.read_text()))})
    problems = ratchet(found, ARIA_BASELINE, "ARIA_BASELINE")
    assert not problems, "\n".join(problems)


def test_the_current_section_has_two_cues() -> None:
    """P5: two cues that survive forced colours (a border, an underline, the weight), besides the
    background, which forced colours replace."""
    cues = forced_colour_cues(BASE.read_text())
    assert len(cues) >= 2, f"la sección actual del menú se marca, sin el fondo, solo con {sorted(cues)}"


# --- The rules bite --------------------------------------------------------------------------------

LIGHT = tokens(dark=False)


@pytest.mark.parametrize("rule,count", [
    ("motion", lambda: count_motion('<button class="transition">x</button>')),
    ("motion, behavior smooth", lambda: count_motion("el.scrollIntoView({ behavior: 'smooth' });")),
    ("motion, dentro de motion-safe no cuenta",
     lambda: 1 + count_motion('<span class="motion-safe:transition md:motion-safe:rotate-90"></span>')),
    ("motion, un giro con transición", lambda: count_motion('<span class="transition-transform rotate-90">▸</span>')),
    ("motion, un giro con la transición en motion-safe no cuenta", lambda: 1 + count_motion(
        '<span class="motion-safe:transition-transform group-open:rotate-90">▸</span>')),
    ("texto chico", lambda: count_small_text('<p class="text-[11px]">x</p>')),
    ("texto chico en rem", lambda: count_small_text('<p class="text-[0.75rem]">x</p>')),
    ("danger relleno", lambda: count_danger_fill('{{ ui.button("X", kind="danger") }}')),
    ("danger relleno, dentro de un diálogo no cuenta", lambda: 1 + count_danger_fill(
        '{% call ui.confirm_dialog("d", "T") %}{{ ui.button("X", kind="danger") }}{% endcall %}'
        '<dialog>{{ ui.button("Y", kind="danger") }}</dialog>')),
    ("danger relleno, en ui.dialog_frame no cuenta y en el desplegable sí", lambda: count_danger_fill(
        '{% call ui.dialog_frame(None, attrs={"data-autoopen": ""}) %}{{ ui.button("X", kind="danger") }}{% endcall %}'
        '{% call ui.dialog_frame("m", width="menu", kind="popover") %}{{ ui.button("Y", kind="danger") }}{% endcall %}')),
    ("aria-label sin el texto visible", lambda: count_aria_problems('<button aria-label="Cerrar aviso">Quitar</button>')),
    ("aria-label en un ui.button", lambda: count_aria_problems(
        '{{ ui.button("Es este", attrs={"aria-label": "Es " ~ title}) }}')),
    ("aria-label en un span", lambda: count_aria_problems('<span aria-label="Destacado">★</span>')),
    ("contraste del acento verde", lambda: int("light:link/surface" in failing_pairs(
        accent_tokens(False, "green", css=':root[data-accent="green"] { --link: #f6f7f8; }'), "light"))),
    ("contraste de un acento sobre la franja", lambda: int("light:link/stripe" in failing_pairs(
        accent_tokens(False, "violet", css=':root[data-accent="violet"] { --link: #c49bf3; }'), "light"))),
    ("contraste", lambda: int("light:on-danger/danger-solid" in failing_pairs(
        {**LIGHT, "on-danger": LIGHT["danger-solid"]}, "light"))),
    ("foco", lambda: len(without_focus({"button": '<button class="focus-visible:outline-2">', "otro": "<a>"}))),
    ("acento", lambda: count_accent_clashes({**LIGHT, "accent": LIGHT["info"], "primary": "#4f46e5"})),
    ("danger relleno, posicional", lambda: count_danger_fill('{{ ui.button("X", "danger") }}')),
    ("danger relleno, link_button", lambda: count_danger_fill('{{ ui.link_button("X", "/x", "danger") }}')),
    ("danger relleno, link_button con kind=", lambda: count_danger_fill(
        '{{ ui.link_button("X", "/x", kind="danger", small=True) }}{{ ui.link_button("Y", "/y") }}')),
    ("danger relleno, bg-danger-solid crudo", lambda: count_danger_fill(
        '<button class="bg-danger-solid hover:bg-danger-solid-hover">X</button>')),
    ("danger relleno, ni BUTTON_KINDS ni un diálogo cuentan", lambda: 1 + count_danger_fill(
        '{% set BUTTON_KINDS = {"danger": "bg-danger-solid"} %}<dialog><a class="bg-danger-solid">X</a></dialog>')),
    ("contraste del foco", lambda: int("light:faint/raised" in failing_pairs(
        {**LIGHT, "faint": LIGHT["raised"]}, "light", {"faint"}))),
    ("colores de foco", lambda: len(focus_colours(
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-faint"))),
    ("contraste del placeholder", lambda: int("light:placeholder/surface" in failing_pairs(
        {**LIGHT, "placeholder": LIGHT["surface"]}, "light"))),
    ("contraste de un -soft compuesto sobre surface", lambda: sum(key in failing_pairs(
        {**LIGHT, "surface": "#000000", "info-soft": "#ffffff00", "info": "#595959"}, "light")
        for key in ("light:info/info-soft@surface", "light:info/info-soft@raised"))),
    ("contraste del tintado presionado, compuesto", lambda: sum(key in failing_pairs(
        {**LIGHT, "surface": "#3729af", "accent-soft-active": "#ffffff00"}, "light")
        for key in ("light:accent-ink/accent-soft-active@surface", "light:accent-ink/accent-soft-active@raised"))),
    ("contraste del primario presionado", lambda: int("light:on-primary/primary-active" in failing_pairs(
        {**LIGHT, "primary-active": LIGHT["on-primary"]}, "light"))),
    ("área de toque, × suelto", lambda: count_without_touch_target(
        '<button type="button" aria-label="Cerrar aviso">&times;</button>')),
    ("área de toque, con la clase o con texto no cuenta", lambda: 1 + count_without_touch_target(
        '<button class="touch-target">&times;</button><button>Guardar</button><a href="/">{{ label }}</a>')),
    ("área de toque, estrella de Jinja", lambda: count_without_touch_target(
        '<button>{{ "★" if starred else "☆" }}</button>')),
    ("área de toque, ícono SVG", lambda: count_without_touch_target(
        '<a href="/x">{{ ui.icon("x") }}<span class="sr-only">Cerrar</span></a>')),
    ("área de toque, select compacto por variable", lambda: count_without_touch_target(
        '{% set S = "rounded-md py-0.5 text-xs " %}<select class="{{ S ~ tone }}"></select>'
        '<select class="py-1.5 text-sm"></select>')),
    ("área de toque, checkbox fuera de un label", lambda: count_without_touch_target(
        '<input type="checkbox" name="a"><label><input type="checkbox" name="b"> B</label>')),
    ("área de toque, dentro de un macro de control no cuenta", lambda: 1 + count_without_touch_target(
        '{% macro notice(m) %}<button>&times;</button>{% endmacro %}')),
    ("foco fuera de los macros", lambda: count_icon_without_focus(
        '<button class="rounded">&times;</button><button class="focus-visible:outline-2">&times;</button>'
        '<button>Guardar</button>')),
    ("«×» a mano, y ni el macro ni un comentario cuentan", lambda: count_hand_closes(
        '<button type="button" aria-label="Cerrar">&times;</button>'
        '{% macro close_button(label) %}<button>&times;</button>{% endmacro %}'
        '{# <button>×</button> #}{{ ui.close_button("Cerrar aviso") }}<button>Guardar</button>')),
    ("acento con color de estado", lambda: len(accent_status_classes(
        '{% set BADGE_TONES = {"accent": "bg-accent-soft text-success"} %}'))),
    ("acento con un color de estado en el anillo, y success no cuenta", lambda: len(accent_status_classes(
        '{% set BADGE_TONES = {"success": "text-success", "accent": "text-accent-ink ring-info/20"} %}'))),
    ("veredicto works fuera de success", lambda: sum(
        tone != "success" for tone in accent_or_success_badges(
            '{% set VERDICTS = {"works": ("✔", "accent", "funcionó"), "fails": ("✘", "danger", "falló")} %}',
            "t").values())),
    ("insignia con el tono accent", lambda: len(accent_or_success_badges(
        '{{ ui.badge("Listo", tone="accent") }}{{ ui.badge("Editor", "neutral") }}{{ badge(v[0], v[1]) }}', "t"))),
    ("estado ok sin check, y un «✓» en el texto cuenta como check", lambda: count_success_without_check(
        '<p class="font-medium text-success-ink">Listo</p><span class="text-success">1.20 ✓</span>'
        '<span class="text-muted">x</span>')),
    ("aviso success a mano sin check, y un ok_check justo antes cuenta", lambda: count_success_without_check(
        '<div data-notice data-notice-tone="success"><p>Hecho</p></div>'
        '{% if n %}{{ ui.ok_check("size-3") }}{% endif %}<span class="{{ \'text-success\' if n }}">2</span>')),
    ("tabla de tonos success sin check en la plantilla", lambda: count_success_without_check(
        '{% set T = {"include": "text-success-ink ring-success-line"} %}<select class="{{ T }}"></select>')),
    ("insignia verde en una tabla de tonos", lambda: len(accent_or_success_badges(
        '{% set S = {"done": ("Listo", "success"), "failed": ("Falló", "danger")} %}', "t"))),
    ("bordes de un solo peso",lambda: len(border_weight_problems({**LIGHT, "line-soft": LIGHT["line"]}))),
    ("área de toque, select con la clase y sin su alto", lambda: count_without_touch_target(
        '<select class="touch-target py-0.5 text-xs"></select>'
        '<select class="touch-target min-h-7 pointer-coarse:min-h-11 py-0.5 text-xs"></select>')),
    ("área de toque, select con 28 px y sin los 44 del toque", lambda: count_without_touch_target(
        '<select class="touch-target min-h-7 py-0.5 text-xs"></select>')),
    ("sección actual, la sombra no sobrevive a los colores forzados", lambda: len(forced_colour_cues(
        '<a aria-current="page" class="{{ \'bg-subtle font-semibold shadow-[inset_0_-2px_0_red] ring-1\''
        ' if key == nav_active else \'font-medium\' }}">'))),
    ("sección actual, un borde transparente no marca", lambda: len(forced_colour_cues(
        '<a aria-current="page" class="{{ \'border-transparent underline\' if key == nav_active else \'\' }}">'))),
    ("H2 de otro tamaño, o sin tamaño, por variable también", lambda: count_h2_off_size(
        '{% set H2 = "font-semibold text-lg" %}<h2 class="{{ H2 }}">A</h2><h2 class="text-lg sm:text-xl">B</h2>'
        '<h2 class="text-base font-semibold">C</h2>')),
    ("H2 sin tamaño", lambda: count_h2_off_size('<h2 class="px-4 font-semibold">A</h2>')),
    ("text-faint en un glifo", lambda: count_faint('{# text-faint #}<span aria-hidden="true" class="text-faint">▸</span>')),
    ("área de toque de un botón de texto", lambda: count_text_controls_without_touch_target(
        '<button class="rounded px-1 underline">Deshacer</button><button class="touch-target">Sí</button>'
        '<summary class="min-h-7 pointer-coarse:min-h-11">Fila</summary><a href="/" class="text-link">Ir</a>')),
    ("área de toque de una pestaña", lambda: count_text_controls_without_touch_target(
        '<div role="tab">A</div><div role="tab" class="touch-target">B</div>')),
    ("área de toque de un link con forma de botón", lambda: count_text_controls_without_touch_target(
        '<a href="/" class="rounded-md bg-subtle px-2 py-1">B</a><a href="/" class="rounded px-1 hover:bg-subtle">C</a>')),
    ("área de toque de un link de la cabecera", lambda: count_text_controls_without_touch_target(
        '<header><a href="/">Inicio</a><a href="/x" class="touch-target">X</a></header><a href="/y">Y</a>')),
    ("opacity en un macro de control, y disabled: ni otro macro cuentan", lambda: len(control_macro_opacity(
        '{% macro close_button(l) %}<button class="opacity-70 disabled:opacity-50">x</button>{% endmacro %}'
        '{% macro other() %}<p class="opacity-50"></p>{% endmacro %}'))),
    ("contorno quitado sin el foco del panel, por variable también", lambda: count_outline_removed(
        '{% set F = "focus:outline-none" %}<input class="{{ F }}">'
        '<input class="outline-0 focus-visible:outline-focus"><input class="outline-2">'
        '<h2 tabindex="-1" class="focus:outline-none">T</h2>')),
])
def test_each_visual_rule_sees_a_planted_violation(rule: str, count: object) -> None:
    assert callable(count)
    assert count() == 1, f"la regla «{rule}» no ve la violación sembrada (o ve de más)"
