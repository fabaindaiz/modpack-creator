"""Shared helpers for the redesign's rules (plan 2026-11-30-rediseno-f0-validaciones, task 1).

- `ratchet`: the exceptions' ratchet, as `LAYERING_BASELINE` in scripts/audit.py: a new violation
  fails, and an exception that no longer happens fails too, so whoever fixes it shrinks the list in
  the same commit.
- `visible_strings`: the text a person reads, from a template (text between tags, printed Jinja
  literals, and the attributes of VISIBLE_ATTRIBUTES) or from Python (string constants that are not
  docstrings).
- `parse_colour`, `contrast`, `tokens`: the palette's tokens as #rrggbb, oklch and alpha included,
  for WCAG contrast."""
import ast
import math
import re
from collections import Counter
from collections.abc import Mapping
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "src/web/templates"
APP_CSS = ROOT / "src/web/assets/app.css"


def ratchet(found: Counter[str], baseline: Mapping[str, int], name: str) -> list[str]:
    """One problem per key whose count exceeds its exception, and one per exception whose count fell."""
    problems = []
    for key in sorted(found):
        allowed = baseline.get(key, 0)
        if found[key] > allowed:
            problems.append(f"{name}: nuevo: {key} tiene {found[key]}, la excepción permite {allowed}")
    for key in sorted(baseline):
        if found.get(key, 0) < baseline[key]:
            problems.append(f"{name}: {key} bajó de {baseline[key]} a {found.get(key, 0)}; "
                            "achica la excepción en el mismo commit")
    return problems


# --- Visible text -------------------------------------------------------------------------------

# Read by a person too: `hx-confirm`/`hx-prompt` through the browser's dialog, `data-label` through
# CSS `content: attr(data-label)` on narrow tables, and the `data-loading`/`data-progress*` texts that
# app.js writes into the button.
VISIBLE_ATTRIBUTES = {"title", "aria-label", "placeholder", "alt", "hx-confirm", "hx-prompt", "data-label",
                      "data-loading", "data-progress", "data-progress-from"}
SKIPPED_ATTRIBUTE = re.compile(
    r"""\s((?!(?:hx-confirm|hx-prompt|data-label|data-loading|data-progress|data-progress-from)\s*=)"""
    r"""(?:class|id|href|name|hx-[\w:-]+|data-[\w-]+)\s*=\s*(?:"[^"]*"|'[^']*'))""")
JINJA_COMMENT = re.compile(r"\{#.*?#\}", re.S)
SCRIPT = re.compile(r"<(script|style)\b.*?</\1\s*>", re.S | re.I)
JINJA_TAG = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.S)
STRING_LITERAL = re.compile(r'"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\'', re.S)
IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_.-]*$")
# A template or asset path, as in {% include "knowledge/_warning.html" %}: not text either.
FILE_PATH = re.compile(r"^[\w./-]+\.(?:html|py|css|js|svg|txt|json|woff2)$")
CLASS_TOKEN = re.compile(r"^!?[a-z0-9:\[\]&>=()./%_#*@-]+$")
# Tailwind utilities that are a single word, without a dash: a literal of only these is a class list.
SINGLE_UTILITIES = {
    "flex", "grid", "hidden", "block", "inline", "contents", "table", "truncate", "relative", "absolute", "fixed",
    "sticky", "static", "underline", "italic", "uppercase", "lowercase", "capitalize", "border", "rounded", "shadow",
    "grow", "shrink", "container", "invisible", "visible", "group", "peer", "outline", "ring", "transition", "prose",
    "isolate", "collapse", "antialiased", "ordinal", "resize", "filter", "blur", "grayscale", "invert", "sepia",
}


def blank(text: str) -> str:
    """The text with every character but newlines turned into a space: offsets and lines stay."""
    return re.sub(r"[^\n]", " ", text)


def is_markup(literal: str) -> bool:
    """A literal that is not text: empty, a route, an identifier, or a list of Tailwind classes."""
    stripped = literal.strip()
    if not stripped or stripped.startswith("/") or IDENTIFIER.match(stripped) or FILE_PATH.match(stripped):
        return True
    return is_class_list(stripped)


def is_class_list(literal: str) -> bool:
    parts = literal.split()
    return bool(parts) and all(CLASS_TOKEN.match(part) and (re.search(r"[-:\[]", part) or part in SINGLE_UTILITIES)
                               for part in parts)


# The macro arguments a person reads, by position and by keyword (src/web/templates/_macros.html).
# Any other call (`.get("key")`, `selectattr("done")`, `ui.icon("trash")`) takes names, not text.
VISIBLE_ARGUMENTS = {"badge": {0}, "table": {0}, "button": {0}, "link_button": {0}, "next_step": {0}, "empty": {1},
                     "notice": {0}, "success": {0}, "confirm_dialog": {1}, "page_header": {0, 1}, "section": {0}}
VISIBLE_KEYWORDS = {"text", "label", "title", "subtitle", "message", "empty", "caption", "headers",
                    "confirm_label", "detail", "disabled_reason", "loading"}
JINJA_WORDS = {"if", "else", "elif", "and", "or", "not", "in", "is", "set", "for"}
COMPARED_BEFORE = re.compile(r"(?:==|!=|<|>|\bin|\bis|\bnot)\s*$")
COMPARED_AFTER = re.compile(r"\s*(?:==|!=|<|>|\bin\b|\bnot\s+in\b|\bis\b)")
ATTRIBUTE_KEY = re.compile(r"^(?:class|id|href|name|role|type|value|target|for|(?:hx|data|aria)-[\w:-]+)$")


def _opener(masked: str, position: int) -> int:
    """The index of the innermost bracket left open before `position`, or -1."""
    depth = 0
    for index in range(position - 1, -1, -1):
        if masked[index] in ")]}":
            depth += 1
        elif masked[index] in "([{":
            if depth == 0:
                return index
            depth -= 1
    return -1


def _commas(masked: str, start: int, end: int) -> list[int]:
    """The offsets of the commas between `start` and `end` that sit at the depth of `start`."""
    depth, found = 0, []
    for index in range(start, end):
        char = masked[index]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            found.append(index)
    return found


def _closer(masked: str, opener: int) -> int:
    depth = 0
    for index in range(opener, len(masked)):
        if masked[index] in "([{":
            depth += 1
        elif masked[index] in ")]}":
            depth -= 1
            if depth == 0:
                return index
    return len(masked)


def hidden_attribute_value(expression: str, masked: str, position: int) -> bool:
    """Whether `position` is in a dict value whose key is a hidden attribute: `{"hx-swap": "outerHTML"}`
    passed as `attrs` or spread on a tag is markup, `{"hx-confirm": "¿Quitar…?"}` is text."""
    opener = _opener(masked, position)
    if opener < 0 or masked[opener] != "{":
        return False
    commas = _commas(masked, opener + 1, position)
    key = re.match(r"""\s*["']([^"']*)["']\s*:""", expression[(commas[-1] + 1) if commas else opener + 1:position])
    return key is not None and bool(ATTRIBUTE_KEY.match(key.group(1))) and key.group(1) not in VISIBLE_ATTRIBUTES


def is_printed(expression: str, masked: str, start: int, end: int) -> bool:
    """Whether the one-word literal at `start:end` of a Jinja `expression` is printed: a branch of a
    conditional, a dict value, a visible macro argument, or what a `set` keeps. A dict key, a
    comparison operand, a member of a collection, a subscript, an argument of any other call and the
    value of an attribute's key (`{"hx-target": "this"}`) are names. `masked` is the expression
    with the contents of its literals blanked."""
    if re.match(r"\s*:", masked[end:]) or COMPARED_BEFORE.search(masked[:start]) or COMPARED_AFTER.match(masked, end):
        return False
    position, in_collection = start, False
    while True:
        opener = _opener(masked, position)
        commas = _commas(masked, opener + 1, position)
        head_start = (commas[-1] + 1) if commas else opener + 1
        head = masked[head_start:position]
        if keyword := re.match(r"\s*(\w+)\s*=(?!=)", head):
            return keyword.group(1) in VISIBLE_KEYWORDS
        if hidden_attribute_value(expression, masked, position):
            return False
        if opener < 0:
            # `{% set nav_active = "audit" %}` keeps a name; `{% set x = "a" if y else "b" %}` text.
            alone = re.match(r"\s*set\s+\w+\s*=\s*$", head) and not masked[end:].strip()
            return not in_collection and not alone
        preceding = masked[:opener].rstrip()
        name = re.split(r"[^\w.]", preceding)[-1]
        called = name not in JINJA_WORDS and (bool(name) or preceding.endswith((")", "]")))
        if masked[opener] == "(" and called:
            return len(commas) in VISIBLE_ARGUMENTS.get(name.rsplit(".", 1)[-1], set())
        if masked[opener] == "[" and called or re.search(r"\bin$", preceding):
            return False
        if masked[opener] == "[" or (masked[opener] == "(" and _commas(masked, opener + 1, _closer(masked, opener))):
            in_collection = True
        position = opener


OPEN_ATTRIBUTE = re.compile(r"""([\w:.@-]+)\s*=\s*"[^"]*$""")


def hidden_at(markup: str, offset: int) -> bool:
    """Whether `offset` sits inside a tag but not in a visible attribute (title, aria-label…).
    `markup` is the template with its Jinja tags blanked, so a `>` inside an expression is not seen."""
    opened, closed = markup.rfind("<", 0, offset), markup.rfind(">", 0, offset)
    if opened <= closed:
        return False
    attribute = OPEN_ATTRIBUTE.search(markup, opened, offset)
    return attribute is None or attribute.group(1).lower() not in VISIBLE_ATTRIBUTES


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.found: list[tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        line = self.getpos()[0]
        for attribute, value in attrs:
            # Whatever a visible attribute holds is read, a single word too (`data-label="sha512"`).
            if attribute in VISIBLE_ATTRIBUTES and value and value.strip():
                self.found.append((line, " ".join(value.split())))

    def handle_data(self, data: str) -> None:
        if not data.strip():
            return
        line = self.getpos()[0] + data[:len(data) - len(data.lstrip())].count("\n")
        self.found.append((line, " ".join(data.split())))


def _template_strings(source: str) -> list[tuple[int, str]]:
    text = JINJA_COMMENT.sub(lambda m: blank(m.group()), source)
    text = SCRIPT.sub(lambda m: blank(m.group()), text)
    literals: list[tuple[int, str]] = []  # (offset, literal)
    markup = JINJA_TAG.sub(lambda m: blank(m.group()), text)
    for tag in JINJA_TAG.finditer(text):
        if hidden_at(markup, tag.start()):  # `role="{{ 'alert' if … }}"`, `aria-pressed="{{ 'true' … }}"`
            continue
        masked = STRING_LITERAL.sub(lambda m: m.group()[0] + " " * (len(m.group()) - 2) + m.group()[0], tag.group())
        masked = re.sub(r"^\{[{%]-?|-?[}%]\}$", lambda m: " " * len(m.group()), masked)
        for literal in STRING_LITERAL.finditer(tag.group()):
            value = literal.group(1) if literal.group(1) is not None else literal.group(2)
            one_word = IDENTIFIER.match(value.strip()) and not FILE_PATH.match(value.strip()) \
                and not is_class_list(value)
            if is_markup(value) and not (one_word and is_printed(tag.group(), masked, literal.start(), literal.end())) \
                    or hidden_attribute_value(tag.group(), masked, literal.start()):
                continue
            literals.append((tag.start() + literal.start(), value))
    text = markup
    skipped = [match.span(1) for match in SKIPPED_ATTRIBUTE.finditer(text)]
    text = SKIPPED_ATTRIBUTE.sub(lambda m: m.group()[:m.start(1) - m.start()] + blank(m.group(1)), text)
    found = [(line_of(text, offset), " ".join(value.split())) for offset, value in literals
             if not any(start <= offset < end for start, end in skipped)]
    parser = _VisibleText()
    parser.feed(text)
    parser.close()
    found.extend(parser.found)
    return sorted(found, key=lambda item: item[0])


def _docstrings(tree: ast.Module) -> set[int]:
    """The ids of the docstring nodes of a module, its classes and its functions."""
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) \
                    and isinstance(first.value.value, str):
                ids.add(id(first.value))
    return ids


def regex_patterns(tree: ast.AST) -> set[int]:
    """The ids of every node of a `re.compile(…)` pattern, an f-string one included: a pattern is
    matched, never shown (F2 task 2: the English side of src/web/messages.py)."""
    return {id(part) for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "compile"
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "re" and node.args
            for part in ast.walk(node.args[0])}


def _python_strings(source: str) -> list[tuple[int, str]]:
    tree = ast.parse(source)
    skipped = _docstrings(tree) | regex_patterns(tree)
    found = [(node.lineno, " ".join(node.value.split())) for node in ast.walk(tree)
             if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skipped
             and not is_markup(node.value)]
    return sorted(found, key=lambda item: item[0])


def visible_strings(path: Path) -> list[tuple[int, str]]:
    """(line, text) for each piece of text a person can read in a template or a Python module."""
    source = path.read_text()
    return _python_strings(source) if path.suffix == ".py" else _template_strings(source)


def web_sources() -> list[Path]:
    """The panel's templates, plus the Python of src/web and src/routers/web."""
    return sorted([*TEMPLATES.rglob("*.html"), *(ROOT / "src/web").glob("*.py"),
                   *(ROOT / "src/routers/web").glob("*.py")])


# --- Colours ------------------------------------------------------------------------------------

HEX = re.compile(r"^#([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")
OKLCH = re.compile(r"^oklch\(\s*([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)(?:deg)?\s*(?:/\s*([\d.]+)(%?))?\s*\)$")


def _rgb(hex_colour: str) -> tuple[float, float, float]:
    return (int(hex_colour[1:3], 16) / 255, int(hex_colour[3:5], 16) / 255, int(hex_colour[5:7], 16) / 255)


def _hex(red: float, green: float, blue: float) -> str:
    return "#" + "".join(f"{round(min(max(c, 0.0), 1.0) * 255):02x}" for c in (red, green, blue))


def _oklch_to_srgb(lightness: float, chroma: float, hue: float) -> tuple[float, float, float]:
    """OKLCH to gamma-encoded sRGB with Ottosson's matrices, clipped per channel as browsers do."""
    a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
    l_ = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    linear = (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
              -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
              -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)

    def gamma(channel: float) -> float:
        channel = min(max(channel, 0.0), 1.0)
        return 12.92 * channel if channel <= 0.0031308 else 1.055 * channel ** (1 / 2.4) - 0.055

    red, green, blue = (gamma(c) for c in linear)
    return red, green, blue


def parse_colour(value: str, under: str | None = None) -> str:
    """#rrggbb from #rrggbb, #rrggbbaa, oklch(L% C H) or oklch(L% C H / a); with alpha, composited
    over `under` (an opaque colour), and without `under` alpha raises ValueError."""
    value = value.strip()
    alpha = 1.0
    if found := HEX.match(value):
        colour = _rgb("#" + found.group(1).lower())
        if found.group(2):
            alpha = int(found.group(2), 16) / 255
    elif found := OKLCH.match(value):
        lightness = float(found.group(1)) / (100 if found.group(2) else 1)
        colour = _oklch_to_srgb(lightness, float(found.group(3)), float(found.group(4)))
        if found.group(5) is not None:
            alpha = float(found.group(5)) / (100 if found.group(6) else 1)
    else:
        raise ValueError(f"colour not understood: {value}")
    if alpha < 1:
        if under is None:
            raise ValueError(f"{value} has alpha {alpha}: pass the colour it sits on as under=")
        below = _rgb(parse_colour(under))
        colour = (colour[0] * alpha + below[0] * (1 - alpha), colour[1] * alpha + below[1] * (1 - alpha),
                  colour[2] * alpha + below[2] * (1 - alpha))
    return _hex(*colour)


def contrast(a: str, b: str) -> float:
    """WCAG 2.x contrast ratio of two #rrggbb colours."""
    def luminance(hex_colour: str) -> float:
        channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, bl = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def tokens(dark: bool) -> dict[str, str]:
    """The semantic tokens of app.css's light :root block, or of its dark one, name to value."""
    text = APP_CSS.read_text()
    start = text.index("@media (prefers-color-scheme: dark)") if dark else text.index(":root {")
    body = text[text.index("{", text.index(":root", start)) + 1:]
    body = body[:body.index("}")]
    return dict(re.findall(r"--([\w-]+):\s*([^;]+);", body))


ACCENT_BLOCK = r""":root\[data-accent="{name}"\]\s*\{{([^}}]*)\}}"""
DARK_OPENING = re.compile(r"@media\s*\(\s*prefers-color-scheme:\s*dark\s*\)\s*\{\s*$")


def accent_block(dark: bool, accent: str, css: str | None = None) -> dict[str, str]:
    """What an accent theme redefines in a scheme: app.css's `:root[data-accent="<accent>"]` block,
    or the one nested in `prefers-color-scheme: dark`, name to value."""
    css = APP_CSS.read_text() if css is None else css
    found = {}
    for block in re.finditer(ACCENT_BLOCK.format(name=re.escape(accent)), css):
        found[bool(DARK_OPENING.search(css[:block.start()]))] = block.group(1)
    if dark not in found:
        raise AssertionError(f"app.css no define el acento {accent} en el tema {'oscuro' if dark else 'claro'}")
    return dict(re.findall(r"--([\w-]+):\s*([^;]+);", found[dark]))


def accent_tokens(dark: bool, accent: str, css: str | None = None) -> dict[str, str]:
    """The scheme's tokens with an accent theme's redefinitions on top (`accent_block`)."""
    return {**tokens(dark), **accent_block(dark, accent, css)}
