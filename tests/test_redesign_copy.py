"""The redesign's copy rules (plan 2026-11-30-rediseno-f0-validaciones, task 3; spec P9 to P12, D2, D3,
D12, D15): the glossary, English, dashes and quotes, faint text, dates, plurals, raw enums, case and
the buttons' verbs.

Each rule is a pure `count_<rule>` function and a test that ratchets its count per file against
today's exceptions (tests/web_rules.py `ratchet`): a new problem fails, and an exception that no
longer happens fails too until it is shrunk. F2 empties these lists. The service messages of
`/v1` stay English (d-7985ee-9352c3): only `src/services/` and `src/routers/web/` are read."""
import ast
import html
import re
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path

from tests.web_rules import (
    JINJA_COMMENT, JINJA_TAG, ROOT, SCRIPT, STRING_LITERAL, blank, hidden_at, is_markup, ratchet, regex_patterns,
    visible_strings, web_sources,
)

# --- The glossary (D2, d-7985ee-2b9e31) -----------------------------------------------------------

# The losing term to its pattern; F2 empties GLOSSARY_BASELINE, and the sweep reads this too.
# Two fixes from today's tree: `pack=` is a query parameter, and «Desactivados en Prism» is Prism's
# own state, not the client-only side that D2 renames.
GLOSSARY: dict[str, re.Pattern[str]] = {
    "pack": re.compile(r"\bpacks?\b(?!=)", re.I),
    "backup": re.compile(r"\bbackups?\b", re.I),
    "rollback": re.compile(r"\brollbacks?\b|\brevert\w*|\bvolver atrás\b", re.I),
    "pin": re.compile(r"\bpin(?:es|s)?\b", re.I),
    "de prueba": re.compile(r"\bbuilds? de prueba\b", re.I),
    "traer": re.compile(r"\btraer (?:los mods|del panel|de modrinth)\b", re.I),
    # `#actualizar` is an href fragment (`_builds.html`, `detail.html`), counted on purpose: D2 named
    # the server's section «Instalar», so its anchor is renamed with it.
    "actualizar un servidor": re.compile(r"#actualizar\b|\bactualizar el servidor\b", re.I),
    "jar": re.compile(r"\bjars?\b", re.I),
    "desactivado": re.compile(r"\bdesactivad[oa]s?\b(?! en Prism)", re.I),
    "revisión": re.compile(r"\brevisi[oó]n(?:es)?\b", re.I),
    "loader secundario": re.compile(r"\bloaders? secundarios?\b", re.I),
}

# On 2026-11-30: 195 in 70 keys. F2 empties it.
GLOSSARY_BASELINE: dict[str, int] = {
    "src/routers/web/modpacks.py::desactivado": 1,
    "src/routers/web/modpacks.py::loader secundario": 1,
    "src/routers/web/modpacks.py::pack": 2,
    "src/routers/web/servers.py::de prueba": 1,
    "src/web/audit_labels.py::de prueba": 1,
    "src/web/audit_labels.py::pack": 36,
    "src/web/audit_labels.py::rollback": 1,
    "src/web/help.py::pack": 12,
    "src/web/help.py::rollback": 1,
    "src/web/templates/_macros.html::backup": 1,
    "src/web/templates/_macros.html::de prueba": 1,
    "src/web/templates/_macros.html::revisión": 1,
    "src/web/templates/_macros.html::rollback": 3,
    "src/web/templates/activity/audit.html::pack": 1,
    "src/web/templates/help.html::loader secundario": 1,
    "src/web/templates/help.html::pack": 17,
    "src/web/templates/help.html::rollback": 5,
    "src/web/templates/help.html::traer": 1,
    "src/web/templates/home.html::revisión": 1,
    "src/web/templates/home.html::traer": 1,
    "src/web/templates/knowledge/entry.html::pack": 2,
    "src/web/templates/knowledge/list.html::pack": 1,
    "src/web/templates/modpacks/_builds.html::actualizar un servidor": 1,
    "src/web/templates/modpacks/_builds.html::rollback": 1,
    "src/web/templates/modpacks/_changes.html::pack": 1,
    "src/web/templates/modpacks/_changes.html::pin": 1,
    "src/web/templates/modpacks/_decide_dialog.html::desactivado": 1,
    "src/web/templates/modpacks/_decide_dialog.html::pack": 1,
    "src/web/templates/modpacks/_import_result.html::desactivado": 1,
    "src/web/templates/modpacks/_import_result.html::pack": 2,
    "src/web/templates/modpacks/_mod_filters.html::desactivado": 1,
    "src/web/templates/modpacks/_mod_filters.html::pack": 3,
    "src/web/templates/modpacks/_mods.html::desactivado": 1,
    "src/web/templates/modpacks/_mods.html::pack": 7,
    "src/web/templates/modpacks/_mods.html::traer": 2,
    "src/web/templates/modpacks/_pending.html::desactivado": 1,
    "src/web/templates/modpacks/_pending.html::pack": 1,
    "src/web/templates/modpacks/_pending.html::traer": 1,
    "src/web/templates/modpacks/_problem.html::pack": 4,
    "src/web/templates/modpacks/_resolution.html::pack": 1,
    "src/web/templates/modpacks/_resolution.html::traer": 2,
    "src/web/templates/modpacks/_row_selects.html::desactivado": 1,
    "src/web/templates/modpacks/_row_selects.html::pack": 3,
    "src/web/templates/modpacks/_suggestions.html::pack": 3,
    "src/web/templates/modpacks/_suggestions.html::traer": 1,
    "src/web/templates/modpacks/detail.html::actualizar un servidor": 1,
    "src/web/templates/modpacks/detail.html::loader secundario": 1,
    "src/web/templates/modpacks/detail.html::pack": 4,
    "src/web/templates/modpacks/import.html::pack": 3,
    "src/web/templates/modpacks/updates.html::de prueba": 1,
    "src/web/templates/modpacks/updates.html::pin": 1,
    "src/web/templates/modpacks/updates.html::revisión": 3,
    "src/web/templates/mods/_card.html::pack": 2,
    "src/web/templates/mods/_history.html::pack": 1,
    "src/web/templates/mods/_suggestion.html::pack": 1,
    "src/web/templates/mods/_versions.html::pack": 1,
    "src/web/templates/mods/page.html::pack": 1,
    "src/web/templates/servers/_compare.html::desactivado": 1,
    "src/web/templates/servers/_dry_run.html::backup": 1,
    "src/web/templates/servers/_dry_run.html::jar": 2,
    "src/web/templates/servers/_import.html::pack": 1,
    "src/web/templates/servers/_new_modpack.html::jar": 3,
    "src/web/templates/servers/_new_modpack_done.html::traer": 1,
    "src/web/templates/servers/_preview_body.html::jar": 2,
    "src/web/templates/servers/_preview_body.html::pack": 2,
    "src/web/templates/servers/_update.html::backup": 10,
    "src/web/templates/servers/_update.html::jar": 4,
    "src/web/templates/servers/_update.html::rollback": 6,
    "src/web/templates/servers/detail.html::jar": 6,
    "src/web/templates/servers/detail.html::traer": 3,
}

ENGLISH = {"slug", "changelog", "lock", "worker", "hash", "sha512", "overrides", "issues", "rollback", "backup"}
ENGLISH_WORD = re.compile(r"\b(?:" + "|".join(sorted(ENGLISH)) + r")\b", re.I)
# On 2026-11-30: 49 in 23 files. F2 empties it.
ENGLISH_BASELINE: dict[str, int] = {
    "src/routers/web/modpacks.py": 1,
    "src/web/audit_labels.py": 1,
    "src/web/help.py": 2,
    "src/web/templates/_macros.html": 3,
    "src/web/templates/activity/jobs.html": 1,
    "src/web/templates/help.html": 4,
    "src/web/templates/modpacks/_add_ref_form.html": 1,
    "src/web/templates/modpacks/_builds.html": 1,
    "src/web/templates/modpacks/_changes.html": 3,
    "src/web/templates/modpacks/_channels.html": 1,
    "src/web/templates/modpacks/_import_forms.html": 1,
    "src/web/templates/modpacks/_import_result.html": 1,
    "src/web/templates/modpacks/_local_files.html": 2,
    "src/web/templates/modpacks/_mods.html": 2,
    "src/web/templates/modpacks/_replacements.html": 2,
    "src/web/templates/modpacks/_resolution.html": 1,
    "src/web/templates/modpacks/updates.html": 1,
    "src/web/templates/mods/_card.html": 1,
    "src/web/templates/mods/_changelog.html": 2,
    "src/web/templates/mods/_history.html": 1,
    "src/web/templates/servers/_dry_run.html": 1,
    "src/web/templates/servers/_import.html": 1,
    "src/web/templates/servers/_update.html": 15,
}

# Function words of an English sentence. "no" and "a" are Spanish too, so a message needs one of the
# others to count: «No se puede volver a …» is not English.
ENGLISH_FUNCTION_WORDS = {"the", "is", "has", "not", "requires", "must", "cannot", "no", "to", "of", "a", "an", "for",
                          "does", "did", "found", "was", "were", "be", "been"}
SHARED_WITH_SPANISH = {"no", "a"}
# On 2026-11-30: 41 in 10 files. F2 task 2 emptied it: a message stays English for /v1, and the rule
# counts an English message the panel's catalog (src/web/messages.py) has no Spanish text for.
ENGLISH_ERRORS_BASELINE: dict[str, int] = {}

# On 2026-11-30: 20 in 11 files. F2 empties it.
DASH_BASELINE: dict[str, int] = {
    "src/web/audit_labels.py": 1,
    "src/web/templates/activity/_job_parts.html": 2,
    "src/web/templates/home.html": 1,
    "src/web/templates/modpacks/_changes.html": 2,
    "src/web/templates/modpacks/_mods.html": 2,
    "src/web/templates/modpacks/_suggestions.html": 1,
    "src/web/templates/modpacks/list.html": 2,
    "src/web/templates/mods/_card.html": 2,
    "src/web/templates/servers/_compare.html": 4,
    "src/web/templates/servers/_dry_run.html": 2,
}
# On 2026-11-30: 38 in 8 files. F2 empties it.
QUOTE_BASELINE: dict[str, int] = {
    "src/routers/web/activity.py": 5,
    "src/services/audit.py": 1,
    "src/services/modpack.py": 15,
    "src/services/modpack_import.py": 1,
    "src/services/pterodactyl.py": 6,
    "src/services/update.py": 7,
    "src/services/update_check.py": 2,
    "src/services/users.py": 1,
}
# On 2026-11-30: 16 in 9 files. F1 task 6 moved 15 to `text-muted`, and task 2 the last (the
# `when` macro's dash): it stays empty.
FAINT_TEXT_BASELINE: dict[str, int] = {}
# On 2026-11-30: 7 in 5 files (6 of them `| ago`). F2 task 1 emptied it: it stays empty.
DATE_BASELINE: dict[str, int] = {}
# On 2026-11-30: 18 in 13 files, one per word picked by hand. F2 empties it. The inventory's «29
# plurales armados a mano» (docs/research/2026-11-30-inventario-rediseno-panel.md) lists no places;
# searching the panel for `== 1`, `!= 1`, `> 1 else`, `(s)`, `(es)`, `'s' if`, `"es" if` and plural
# helpers finds these 18 and no other form. The rest of that figure, as far as the tree shows, are
# the 5 `> 1` guards that hide a count instead of picking a word (`_job_progress.html:12-13`,
# `_job_row.html:20`, `_bridge_dialog.html:19`, `_builds.html:126`) and the Python `len(…) == 1`
# that picks a list's shape (`modpacks.py:108`, `:692`): 25, with nothing found for the last 4.
# None of those is a plural to route through the helper, so they stay out.
PLURAL_BASELINE: dict[str, int] = {
    "src/web/templates/activity/audit.html": 1,
    "src/web/templates/home.html": 1,
    "src/web/templates/modpacks/_builds.html": 1,
    "src/web/templates/modpacks/_changes.html": 1,
    "src/web/templates/modpacks/_pending.html": 1,
    "src/web/templates/modpacks/_pin_confirm.html": 1,
    "src/web/templates/modpacks/_problem.html": 2,
    "src/web/templates/modpacks/_resolution.html": 1,
    "src/web/templates/servers/_compare.html": 1,
    "src/web/templates/servers/_link_confirm.html": 1,
    "src/web/templates/servers/_preview_body.html": 2,
    "src/web/templates/servers/detail.html": 4,
}
# On 2026-12-01 (F2 task 1): 8 in 6 files, a number printed before a countable noun («0 archivos»)
# instead of `plural`/`ui.count`. F2 batch B empties it.
RAW_COUNT_BASELINE: dict[str, int] = {
    "src/web/templates/modpacks/_builds.html": 1,
    "src/web/templates/modpacks/_changes.html": 1,
    "src/web/templates/modpacks/_import_result.html": 3,
    "src/web/templates/modpacks/_resolution.html": 1,
    "src/web/templates/modpacks/build.html": 1,
    "src/web/templates/servers/detail.html": 1,
}
# On 2026-11-30: 18 in 14 files. F2 empties it.
RAW_ENUM_BASELINE: dict[str, int] = {
    "src/web/templates/activity/_job_parts.html": 1,
    "src/web/templates/activity/_job_row.html": 1,
    "src/web/templates/activity/audit.html": 1,
    "src/web/templates/home.html": 1,
    "src/web/templates/knowledge/entry.html": 1,
    "src/web/templates/knowledge/list.html": 1,
    "src/web/templates/modpacks/_mods.html": 2,
    "src/web/templates/modpacks/_problem.html": 2,
    "src/web/templates/modpacks/_search.html": 1,
    "src/web/templates/modpacks/detail.html": 2,
    "src/web/templates/modpacks/list.html": 1,
    "src/web/templates/mods/_card.html": 2,
    "src/web/templates/servers/_import.html": 1,
    "src/web/templates/servers/_link_bundle.html": 1,
}
# On 2026-11-30: 28 in 16 files. F2 empties it.
CASE_BASELINE: dict[str, int] = {
    "src/web/templates/_macros.html": 2,
    "src/web/templates/modpacks/_bridges.html": 1,
    "src/web/templates/modpacks/_builds.html": 1,
    "src/web/templates/modpacks/_changes.html": 2,
    "src/web/templates/modpacks/_local_files.html": 1,
    "src/web/templates/modpacks/_mods.html": 7,
    "src/web/templates/modpacks/_problem.html": 1,
    "src/web/templates/modpacks/_row_selects.html": 2,
    "src/web/templates/modpacks/_search.html": 1,
    "src/web/templates/modpacks/_via_tab.html": 1,
    "src/web/templates/modpacks/build.html": 1,
    "src/web/templates/modpacks/detail.html": 2,
    "src/web/templates/modpacks/updates.html": 1,
    "src/web/templates/mods/_card.html": 2,
    "src/web/templates/notes/_note.html": 1,
    "src/web/templates/servers/_dry_run.html": 2,
}
# On 2026-11-30: 12 in 10 files. F2 empties it.
VERB_BASELINE: dict[str, int] = {
    "src/web/templates/modpacks/_builds.html": 1,
    "src/web/templates/modpacks/_pending.html": 1,
    "src/web/templates/modpacks/build.html": 1,
    "src/web/templates/modpacks/detail.html": 1,
    "src/web/templates/modpacks/list.html": 1,
    "src/web/templates/modpacks/replacements.html": 1,
    "src/web/templates/mods/_panel.html": 1,
    "src/web/templates/servers/_import.html": 2,
    "src/web/templates/servers/_update.html": 2,
    "src/web/templates/servers/detail.html": 1,
}

IMPERATIVES = {"crea", "busca", "agrega", "quita", "elige", "pega", "importa", "instala", "revisa", "marca", "abre",
               "mira", "usa", "prueba", "guarda", "sube", "baja", "fija", "descarta", "borra", "vuelve", "cambia",
               "trae", "aprueba"}
# An infinitive, with an optional clitic; «Sumarse a la existente» is one too.
INFINITIVE = re.compile(r"(?:ar|er|ir|ír)(?:lo|la|los|las|le|les|se)?$")

ERROR_SOURCES = (ROOT / "src/services", ROOT / "src/routers/web")


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def texts_of(path: Path) -> list[str]:
    return [text for _, text in visible_strings(path)]


def templates() -> list[Path]:
    return [path for path in web_sources() if path.suffix == ".html"]


# --- Template structure ---------------------------------------------------------------------------

PRINT = re.compile(r"\{\{(.*?)\}\}", re.S)


def without_comments(source: str) -> str:
    """A template with its Jinja comments, scripts and styles blanked; offsets and lines stay."""
    text = JINJA_COMMENT.sub(lambda m: blank(m.group()), source)
    return SCRIPT.sub(lambda m: blank(m.group()), text)


def printed_expressions(source: str) -> list[str]:
    """The `{{ … }}` expressions whose value a person reads: in text or in a visible attribute."""
    text = without_comments(source)
    markup = JINJA_TAG.sub(lambda m: blank(m.group()), text)
    return [match.group(1) for match in PRINT.finditer(text) if not hidden_at(markup, match.start())]


# --- The rules, as pure counts --------------------------------------------------------------------

def count_glossary(texts: Iterable[str]) -> Counter[str]:
    """Losing term to how many times it appears in `texts`."""
    found: Counter[str] = Counter()
    for text in texts:
        for term, pattern in GLOSSARY.items():
            found[term] += len(pattern.findall(text))
    return +found


def count_english(texts: Iterable[str]) -> int:
    return sum(len(ENGLISH_WORD.findall(text)) for text in texts)


def message_text(node: ast.expr) -> str | None:
    """The text of a message argument: a literal, an f-string (holes as {}), a concatenation or a
    `"…".format(…)`; None when it is not built from literals."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(part.value if isinstance(part, ast.Constant) and isinstance(part.value, str) else "{}"
                       for part in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = message_text(node.left), message_text(node.right)
        if left is not None or right is not None:
            return (left or "{}") + (right or "{}")
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return message_text(node.func.value)
    return None


def callee(call: ast.Call) -> str:
    func = call.func
    return func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""


def error_messages(source: str) -> list[str]:
    """The messages of `HTTPException(detail=…)` and of every raised exception's constructor."""
    messages: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and callee(node) == "HTTPException":
            details = [kw.value for kw in node.keywords if kw.arg == "detail"] + node.args[1:2]
            messages += [text for text in map(message_text, details) if text is not None]
        elif isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and callee(node.exc) != "HTTPException":
            arguments = [*node.exc.args, *(kw.value for kw in node.exc.keywords)]
            messages += [text for text in map(message_text, arguments) if text is not None]
    return messages


def is_english(message: str) -> bool:
    words = [word for word in re.findall(r"[a-z]+", message.lower()) if word in ENGLISH_FUNCTION_WORDS]
    return len(words) >= 2 and any(word not in SHARED_WITH_SPANISH for word in words)


def count_english_errors(source: str) -> int:
    """The English messages the panel's catalog does not translate (d-7985ee-9352c3: /v1 keeps them)."""
    from src.web.messages import in_catalog

    return sum(is_english(message) and not in_catalog(message) for message in error_messages(source))


def count_dashes(texts: Iterable[str]) -> int:
    return sum(text.count("—") + text.count("–") for text in texts)


# A straight-quoted word or phrase in prose, where «» belong: opened after a space, a bracket or the
# start, closed before a space, punctuation or the end. An attribute (`filename="…"`, `href="…"`),
# a regex or a JSON literal (`{"estado": "…"}`) is markup, not a quotation.
QUOTED = re.compile(r"""(?:^|(?<=[\s(«]))(["'])(?=[^\s"'])[^"'<>=\n]*?(?<=[^\s"'])\1(?=$|[\s.,;:!?)»])""")
JSON_LIKE = re.compile(r"""^\s*\{\s*["']""")


def count_quotes(texts: Iterable[str]) -> int:
    return sum(len(QUOTED.findall(text)) for text in texts if not JSON_LIKE.search(text))


def python_texts(source: str) -> list[str]:
    """The string constants of a module that are not docstrings nor markup, with an f-string read
    whole (its holes as {}), so a quotation split by a hole is still one quotation."""
    tree = ast.parse(source)
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                  and node.body and isinstance(node.body[0], ast.Expr)
                  and isinstance(node.body[0].value, ast.Constant)}
    inside = {id(part) for node in ast.walk(tree) if isinstance(node, ast.JoinedStr) for part in node.values}
    patterns = regex_patterns(tree)
    texts = []
    for node in ast.walk(tree):
        if id(node) in patterns:
            continue
        if isinstance(node, ast.JoinedStr) or (isinstance(node, ast.Constant) and isinstance(node.value, str)
                                               and id(node) not in inside and id(node) not in docstrings):
            text = message_text(node)
            if text is not None and not is_markup(text):
                texts.append(text)
    return texts


START_TAG = re.compile(r"""<([a-zA-Z][\w-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>""")


def count_faint_text(source: str) -> int:
    """Elements with `text-faint` and text of their own (literal or printed) before the next tag.
    A glyph hidden from readers (the ▸ of a disclosure) or named by `aria-label` (the ☆ of a
    toggle) is an icon, held to 3:1 by the visual rules, not text."""
    text = without_comments(source)
    count = 0
    for tag in START_TAG.finditer(text):
        attributes = tag.group(2)
        if not re.search(r"\btext-faint\b", attributes) or re.search(r"\baria-(?:hidden|label)\s*=", attributes):
            continue
        content = text[tag.end():]
        content = content[:content.find("<")] if "<" in content else content
        content = re.sub(r"\{%.*?%\}", " ", content, flags=re.S)
        if content.strip():
            count += 1
    return count


WHEN_MACRO = re.compile(r"\{%-?\s*macro when\(.*?\{%-?\s*endmacro", re.S)
TEMPLATE_DATE = re.compile(r"\.strftime\(|\.isoformat\(\)|\|\s*ago\b")


def count_dates(source: str, python: bool = False) -> int:
    """Dates formatted outside `ui.when`, the relative `| ago` included: D3 sends every date through
    one place. In a template, a call in a hidden attribute (a cursor in `hx-get`) is not a date a
    person reads; in Python, `isoformat()` is serialisation, so only `strftime` counts."""
    if python:
        return sum(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                   and node.func.attr == "strftime" for node in ast.walk(ast.parse(source)))
    text = WHEN_MACRO.sub(lambda m: blank(m.group()), without_comments(source))
    markup = JINJA_TAG.sub(lambda m: blank(m.group()), text)
    return sum(not hidden_at(markup, match.start()) for match in TEMPLATE_DATE.finditer(text))


# In a template, each word picked by a test against one counts: `"jar" if n == 1 else "jars"`,
# `"usan" if n > 1 else "usa"`, `{% if n == 1 %}…{% else %}…`, and every `"vino" if one else …` after
# `{% set one = n == 1 %}`; `(s)` and `(es)` are plurals left to the reader. A bare `> 1` guard is
# not counted: `{% if total > 1 %}: 2 de 5` hides a count, it does not pick a word.
ONE_TEST = re.compile(r"(?:==|!=)\s*1\b(?![.\d])|>\s*1\s*$")
ONE_FLAG = re.compile(r"\{%-?\s*set\s+(\w+)\s*=([^%]*?)-?%\}")
WORD_CHOICE = re.compile(r"""(?:"[^"]*"|'[^']*')\s*\)?\s+if\s+(.+?)\s+else\b""", re.S)
IF_STATEMENT = re.compile(r"\{%-?\s*(?:el)?if\s+(.+?)\s*-?%\}", re.S)
HAND_PLURAL = re.compile(r"\((?:e?s)\)")


def picks_a_word(node: ast.IfExp) -> bool:
    """`"día" if n == 1 else "días"`: a test against 1 choosing between two strings."""
    test = node.test
    against_one = isinstance(test, ast.Compare) and len(test.ops) == 1 \
        and isinstance(test.ops[0], (ast.Eq, ast.NotEq)) and isinstance(test.comparators[0], ast.Constant) \
        and test.comparators[0].value == 1
    return against_one and message_text(node.body) is not None and message_text(node.orelse) is not None


def count_plurals(source: str, python: bool = False) -> int:
    """Plurals made by hand. In Python, only a conditional choosing between two strings counts:
    `labels.pop() if len(labels) == 1 else …` is not a plural, nor `http(s)` in a docstring."""
    if python:
        return sum(isinstance(node, ast.IfExp) and picks_a_word(node) for node in ast.walk(ast.parse(source))) \
            + sum(len(HAND_PLURAL.findall(text)) for text in python_texts(source))
    text = without_comments(source)
    count = len(HAND_PLURAL.findall(text))
    flags: set[str] = set()  # the names set to a test against one, as `one`

    def against_one(test: str) -> bool:
        return bool(ONE_TEST.search(test.strip())) or test.strip() in flags

    for tag in JINJA_TAG.finditer(text):
        flag = ONE_FLAG.fullmatch(tag.group())
        if flag and ONE_TEST.search(flag.group(2).strip()) and not WORD_CHOICE.search(flag.group(2)):
            flags.add(flag.group(1))
        count += sum(against_one(test) for test in WORD_CHOICE.findall(tag.group()))
        if (statement := IF_STATEMENT.fullmatch(tag.group())) and not re.search(r">\s*1\s*$", statement.group(1)):
            count += against_one(statement.group(1))
    return count


# A number printed right before a countable noun of the panel: `{{ x | length }} archivos` says «0
# archivos» where P12 wants «Sin archivos». Through `plural` or `ui.count` it is not counted.
RAW_COUNT = re.compile(r"\{\{-?((?:(?!\}\}).)*?)-?\}\}\s*(?:mods?|builds?|servidor(?:es)?|archivos?|problemas?|notas?)\b",
                       re.S)


def count_raw_counts(source: str) -> int:
    text = without_comments(source)
    markup = JINJA_TAG.sub(lambda m: blank(m.group()), text)
    return sum(not re.search(r"\bplural\b|\bcount\(", match.group(1)) and not hidden_at(markup, match.start())
               for match in RAW_COUNT.finditer(text))


ENUM_REFERENCE = re.compile(r"\b[a-z_]\w*(?:\.\w+)*\.(?:kind|status|state|side|loader|mode)(?:\.value)?\b")
STRING = re.compile(r""""(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'""")
NOT_PRINTED_AFTER = re.compile(r"\s*(?:==|!=|<|>|\bin\b|\bis\b|\bif\b|\band\b|\bor\b\s*$|\||\.|\[|\()")
NOT_PRINTED_BEFORE = re.compile(r"(?:\bif|\bnot|\band|\bin|==|!=)\s*$")


def enclosing(expression: str, offset: int) -> tuple[str, str]:
    """The innermost unclosed bracket before `offset` and the name called with it ("" if none)."""
    depth = 0
    for index in range(offset - 1, -1, -1):
        char = expression[index]
        if char in ")]":
            depth += 1
        elif char in "([":
            if depth == 0:
                name = re.search(r"([\w.]*)\s*$", expression[:index])
                called = name.group(1) if name else ""
                # `else (…)` groups, it does not call.
                return char, "" if called in {"if", "else", "and", "or", "not", "in", "is"} else called
            depth -= 1
    return "", ""


def count_raw_enums(source: str) -> int:
    """A kind, status, state, side, loader or mode printed as stored: not through a dictionary
    (`DICT[x]`, `DICT.get(x, …)`), a filter (`x | label`) or a comparison. As an argument it counts
    only in a badge, which prints it."""
    count = 0
    for expression in printed_expressions(source):
        expression = STRING.sub(lambda m: '"' + " " * (len(m.group()) - 2) + '"', expression)
        for match in ENUM_REFERENCE.finditer(expression):
            if NOT_PRINTED_AFTER.match(expression, match.end()) \
                    or NOT_PRINTED_BEFORE.search(expression[:match.start()]):
                continue
            bracket, name = enclosing(expression, match.start())
            if bracket == "[" or (bracket == "(" and name and not name.endswith("badge")):
                continue
            count += 1
    return count


BADGE_LABEL = re.compile(r"""\bui\.badge\(\s*(?:"([^"]*)"|'([^']*)')""")
UPPERCASE_CLASS = re.compile(r"\buppercase\b")


# A table's headers: `ui.table([...])` and `ui.card_list(headers=[...])`.
TABLE_HEADERS = re.compile(r"""\b(?:ui\.table\(\s*|headers\s*=\s*)\[([^\]]*)\]""")


def count_lowercase_labels(source: str) -> int:
    """Badges and table headers whose literal label starts in lower case, and text forced to
    capitals by `uppercase`."""
    text = without_comments(source)
    labels: list[str] = [m.group(1) if m.group(1) is not None else m.group(2) for m in BADGE_LABEL.finditer(text)]
    labels += [m.group(1) if m.group(1) is not None else m.group(2)
               for headers in TABLE_HEADERS.finditer(text) for m in STRING_LITERAL.finditer(headers.group(1))]
    lower = sum(1 for label in labels if label and label[0].islower())
    return lower + len(UPPERCASE_CLASS.findall(text))


BUTTON_LABEL = re.compile(r"""\bui\.(?:button|link_button|next_step)\(\s*(?:"([^"]*)"|'([^']*)')""")
CONFIRM_LABEL = re.compile(r"""\bconfirm_label\s*=\s*(?:"([^"]*)"|'([^']*)')""")
RAW_BUTTON = re.compile(r"""<button\b((?:[^>"']|"[^"]*"|'[^']*')*)>(.*?)</button\s*>""", re.S | re.I)


def is_infinitive(label: str) -> bool:
    words = re.findall(r"[^\W\d_]+", label.lower())
    return bool(words) and words[0] not in IMPERATIVES and bool(INFINITIVE.search(words[0]))


def raw_button_labels(source: str) -> list[str]:
    """The literal text of each `<button>` written by hand, its Jinja and inner tags left out. A
    button of only a glyph (`&times;`, named by `aria-label`) or only printed text has none, and a
    `role="tab"` names a view, not an action."""
    markup = JINJA_TAG.sub(lambda m: blank(m.group()), without_comments(source))
    labels = []
    for button in RAW_BUTTON.finditer(markup):
        if re.search(r"""\brole\s*=\s*["']tab["']""", button.group(1)):
            continue
        label = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", button.group(2))).split())
        if re.search(r"[^\W\d_]", label):
            labels.append(label)
    return labels


def count_non_infinitive_buttons(source: str) -> int:
    """Button labels that do not start with an infinitive: the macros' first argument, a confirm
    dialog's `confirm_label` and a hand-written `<button>`'s text."""
    text = without_comments(source)
    labels = [m.group(1) if m.group(1) is not None else m.group(2)
              for pattern in (BUTTON_LABEL, CONFIRM_LABEL) for m in pattern.finditer(text)]
    return sum(not is_infinitive(label) for label in labels + raw_button_labels(source))


# --- The tests ------------------------------------------------------------------------------------

def per_file(count: Callable[[Path], int], paths: Iterable[Path]) -> Counter[str]:
    found: Counter[str] = Counter()
    for path in paths:
        if n := count(path):
            found[relative(path)] = n
    return found


def error_sources() -> list[Path]:
    return sorted(path for folder in ERROR_SOURCES for path in folder.rglob("*.py"))


def test_the_glossary() -> None:
    found: Counter[str] = Counter()
    for path in web_sources():
        for term, n in count_glossary(texts_of(path)).items():
            found[f"{relative(path)}::{term}"] = n
    assert not (problems := ratchet(found, GLOSSARY_BASELINE, "GLOSSARY_BASELINE")), "\n".join(problems)


def test_no_english_in_visible_text() -> None:
    found = per_file(lambda path: count_english(texts_of(path)), web_sources())
    assert not (problems := ratchet(found, ENGLISH_BASELINE, "ENGLISH_BASELINE")), "\n".join(problems)


def test_service_errors_reaching_the_panel_are_spanish() -> None:
    found = per_file(lambda path: count_english_errors(path.read_text()), error_sources())
    assert not (problems := ratchet(found, ENGLISH_ERRORS_BASELINE, "ENGLISH_ERRORS_BASELINE")), \
        "\n".join(problems)


def test_no_dashes_or_straight_quotes() -> None:
    """In the panel's visible text and in the messages its services raise (spec, «Validaciones»)."""
    def texts(path: Path) -> list[str]:
        if path not in web:
            return error_messages(path.read_text())
        return python_texts(path.read_text()) if path.suffix == ".py" else texts_of(path)
    web = set(web_sources())
    paths = sorted(web | set(error_sources()))
    dashes = per_file(lambda path: count_dashes(texts(path)), paths)
    quotes = per_file(lambda path: count_quotes(texts(path)), paths)
    problems = ratchet(dashes, DASH_BASELINE, "DASH_BASELINE") + ratchet(quotes, QUOTE_BASELINE, "QUOTE_BASELINE")
    assert not problems, "\n".join(problems)


def test_faint_is_not_text() -> None:
    found = per_file(lambda path: count_faint_text(path.read_text()), templates())
    assert not (problems := ratchet(found, FAINT_TEXT_BASELINE, "FAINT_TEXT_BASELINE")), "\n".join(problems)


def test_dates_go_through_when() -> None:
    found = per_file(lambda path: count_dates(path.read_text(), python=path.suffix == ".py"), web_sources())
    assert not (problems := ratchet(found, DATE_BASELINE, "DATE_BASELINE")), "\n".join(problems)


def test_plurals_come_from_the_helper() -> None:
    found = per_file(lambda path: count_plurals(path.read_text(), python=path.suffix == ".py"), web_sources())
    assert not (problems := ratchet(found, PLURAL_BASELINE, "PLURAL_BASELINE")), "\n".join(problems)


def test_counts_go_through_plural() -> None:
    """P12: a count says its noun through `plural` (or `ui.count`), so zero has its word."""
    found = per_file(lambda path: count_raw_counts(path.read_text()), templates())
    assert not (problems := ratchet(found, RAW_COUNT_BASELINE, "RAW_COUNT_BASELINE")), "\n".join(problems)


def test_the_raw_count_rule_sees_a_planted_count_and_spares_the_helper() -> None:
    assert count_raw_counts("<p>{{ build.lock.entries | length }} archivos</p>") == 1
    assert count_raw_counts("<p>Importado: {{ n }} mods y {{ m }}\n  builds</p>") == 2
    assert count_raw_counts('<p>{{ n | plural("mod", "mods", "Sin mods") }} · '
                            '{{ ui.count(n, "nota", "notas", "Sin notas") }}</p>') == 0
    assert count_raw_counts('<p>{{ ui.when(at) }} · {{ n | length }} diferencias</p>'
                            '<a hx-get="/x?n={{ n }} mods">Ver</a>{# {{ n }} mods #}') == 0


def test_no_raw_enums() -> None:
    found = per_file(lambda path: count_raw_enums(path.read_text()), templates())
    assert not (problems := ratchet(found, RAW_ENUM_BASELINE, "RAW_ENUM_BASELINE")), "\n".join(problems)


def test_labels_start_with_a_capital() -> None:
    found = per_file(lambda path: count_lowercase_labels(path.read_text()), web_sources())
    assert not (problems := ratchet(found, CASE_BASELINE, "CASE_BASELINE")), "\n".join(problems)


def test_buttons_start_with_an_infinitive() -> None:
    found = per_file(lambda path: count_non_infinitive_buttons(path.read_text()), templates())
    assert not (problems := ratchet(found, VERB_BASELINE, "VERB_BASELINE")), "\n".join(problems)


PLANTED_GLOSSARY = {
    "pack": "Elige un pack",
    "backup": "Guardar el backup",
    "rollback": "Hacer rollback",
    "pin": "Quitar el pin",
    "de prueba": "Un build de prueba",
    "traer": "Traer los mods",
    "actualizar un servidor": "Actualizar el servidor",
    "jar": "Subir el jar",
    "desactivado": "Desactivado",
    "revisión": "Revisión diaria",
    "loader secundario": "Loader secundario",
}


def test_each_copy_rule_sees_a_planted_violation() -> None:
    assert set(PLANTED_GLOSSARY) == set(GLOSSARY), "cada término de GLOSSARY lleva su ejemplo sembrado"
    for term, planted in PLANTED_GLOSSARY.items():
        assert count_glossary([planted]) == Counter({term: 1}), (term, planted)
    planted_counts = {
        "inglés": count_english(["Copia el slug"]),
        "error en inglés": count_english_errors('raise HTTPException(403, detail="This action requires the operator")'),
        "excepción propia en inglés": count_english_errors('raise BundleError(f"Bundle {x} has no build")'),
        "raya": count_dashes(["Nada — todavía"]),
        "comilla recta": count_quotes(['Pega "x" aquí']),
        "texto tenue": count_faint_text('<p class="text-sm text-faint">Hace poco</p>'),
        "fecha": count_dates('<p>{{ build.at.strftime("%d/%m") }}</p>'),
        "fecha en Python": count_dates('label = at.strftime("%d/%m")', python=True),
        "plural": count_plurals('{{ "mod" if n == 1 else "mods" }}'),
        "enum crudo": count_raw_enums("<p>{{ job.status }}</p>"),
        "enum crudo en una insignia": count_raw_enums("{{ ui.badge(hit.side) }}"),
        "insignia en minúscula": count_lowercase_labels('{{ ui.badge("estable") }}'),
        "uppercase": count_lowercase_labels('<th class="uppercase">Mod</th>'),
        "imperativo": count_non_infinitive_buttons('{{ ui.button("Crea un build") }}'),
        "sustantivo": count_non_infinitive_buttons('{{ ui.link_button("Historial", "/h") }}'),
    }
    assert all(n == 1 for n in planted_counts.values()), planted_counts


def test_the_copy_rules_see_what_review_found_missing() -> None:
    """Misses found by review on today's tree: short English errors, `| ago` dates, raw buttons and
    confirm labels, table headers, and each word chosen by hand after a `set one = …`."""
    misses = {
        # The catalog has «Bundle '…' not found» and «it did not reach running»: these neighbours are not.
        "no encontrado": count_english_errors("raise BundleError(f\"Recipe '{x}' not found\")"),
        "no llegó": count_english_errors('raise RuntimeError("it did not reach stopping")'),
        "no guarda": count_english_errors('raise ValueError("staging does not hold what was uploaded")'),
        "ago": count_dates("<p>Lista del panel de {{ panel.fetched_at | ago }}</p>"),
        "ago en un aviso": count_dates('{{ ui.notice("Lista de " ~ (panel.fetched_at | ago), "warning") }}'),
        "botón crudo": count_non_infinitive_buttons('<button type="button" class="x">Guardado</button>'),
        "confirm_label": count_non_infinitive_buttons('{% call ui.confirm_dialog("d", "¿Borrar?", '
                                                      'confirm_label="Borra") %}{% endcall %}'),
        "encabezado": count_lowercase_labels('{% call ui.table(["Archivo", "sha512"]) %}{% endcall %}'),
        "encabezado de card_list": count_lowercase_labels('{% call ui.card_list(headers=["Servidor", "estado"]) %}'),
        "plural por bloque": count_plurals("{% if n == 1 %}mod{% else %}mods{% endif %}"),
        "plural con > 1": count_plurals('{{ "usan" if n > 1 else "usa" }}'),
    }
    assert all(n == 1 for n in misses.values()), misses
    assert count_plurals('{% set one = n == 1 %}{{ "vino" if one else "vinieron" }} '
                         '{{ "vuelve" if one else "vuelven" }}') == 2
    assert count_dates('<li hx-get="/h?t={{ at | ago }}">Ver más</li>') == 0
    assert count_non_infinitive_buttons('<button>&times;</button><button>Deshacer</button>'
                                        '<button role="tab" aria-selected="true">Nativos</button>'
                                        '<button>{{ label }}</button>') == 0
    assert count_lowercase_labels('{% call ui.table(["Build", ""]) %}{% endcall %}') == 0
    assert count_english_errors('raise ValueError("No se encontró el modpack")') == 0


def test_an_english_error_with_a_catalog_entry_is_not_counted() -> None:
    """F2 task 2: an English message stays for /v1 once the panel's catalog translates it; one
    the catalog lacks still counts, and so does one that only begins like an entry."""
    assert count_english_errors("raise HTTP_409_CONFLICT(f\"Bundle '{bundle.id}' has no build\")") == 0
    assert count_english_errors('raise HTTP_403_FORBIDDEN("This action requires the operator role")') == 0
    assert count_english_errors('raise JobFailed(f"no backup slot left ({n} of {limit})")') == 0
    assert count_english_errors("raise HTTP_409_CONFLICT(f\"Bundle '{x}' has no build yet, wait\")") == 1
    assert count_english_errors('raise HTTP_409_CONFLICT("The widget is not ready")') == 1
    # Review M-1: «No … for …» is English too, with or without its entry.
    assert is_english("No replacement rule for project '{}'")
    assert count_english_errors("raise HTTP_404_NOT_FOUND(f\"No replacement rule for project '{x}'\")") == 0
    assert count_english_errors("raise HTTP_404_NOT_FOUND(f\"No widget rule for project '{x}'\")") == 1


def test_a_pattern_is_not_visible_text(tmp_path: Path) -> None:
    """F2 task 2: the catalog's English patterns (`re.compile(…)`, an f-string one too) are matched,
    never shown; the Spanish next to them is still read by every rule."""
    module = tmp_path / "catalog.py"
    module.write_text('import re\nX = [(re.compile(r"Job \'(.+)\' has no backup"), "Haz un rollback del pack"),\n'
                      '     (re.compile(rf"{Y.pattern}: waiting for rollback"), f"Sin {Z} el jar")]\n')
    shown = texts_of(module)
    assert sorted(shown) == ["Haz un rollback del pack", "Sin", "el jar"], shown
    assert count_english(shown) == 1 and count_glossary(shown) == Counter({"rollback": 1, "pack": 1, "jar": 1})
    texts = python_texts(module.read_text())
    assert sorted(texts) == ["Haz un rollback del pack", "Sin {} el jar"] and count_quotes(texts) == 0


def test_the_copy_rules_spare_what_is_not_a_violation() -> None:
    """The false positives found on today's tree, fixed in the pattern and kept fixed."""
    assert count_glossary(["Hay sospechas por revisar", "modpack", "traer sus dependencias"]) == Counter()
    assert count_english_errors('raise ValueError("No se puede volver a la versión anterior")') == 0
    assert count_dates('<li hx-get="/h?antes={{ e.at.isoformat() | urlencode }}">Ver más</li>') == 0
    assert count_dates("more = (entry.updated_at.isoformat(), str(entry.id))", python=True) == 0
    assert count_raw_enums('<input value="{{ issue.loader or \'\' }}"><p>{{ STATUS[job.status] }}</p>'
                           '{{ "a" if job.kind == "x" else "b" }}{{ JOB_KIND.get(job.kind, job.kind) }}') == 0
    assert count_non_infinitive_buttons('{{ ui.button("Crearlo") }}{{ ui.next_step("Ver más", "/") }}'
                                        '{{ ui.button("Sumarse a la existente") }}') == 0
    assert count_glossary(['{% set q = "pack=" ~ id %}', "Desactivados en Prism: 3"]) == Counter()
    assert count_faint_text('<span aria-hidden="true" class="text-faint">▸</span>'
                            '<button aria-label="Destacar" class="text-faint">☆</button>') == 0
    assert count_quotes(['attachment; filename="{}"', '<a href="{}" rel="x">', '{"estado": "si"}']) == 0
    assert count_quotes(["Job '{}' is not the latest: a later one"]) == 1
    assert count_plurals('def linkify():\n    """Links http(s) URLs."""\n'
                         '    return idle[0] if len(idle) == 1 else ", ".join(idle)', python=True) == 0
    assert count_plurals("return 'día' if days == 1 else 'días'", python=True) == 1
    assert count_plurals("{% if job.progress.total > 1 %}: {{ done }} de {{ total }}{% endif %}") == 0
    assert count_raw_enums('{{ (m.loader ~ " ✓") if m.ok else ("no soporta " ~ m.loader) }}') == 2
