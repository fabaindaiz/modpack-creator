"""Las tablas del panel en el móvil (B4, d-7985ee-937ca8): cada celda de cada `ui.table` lleva
`data-label` igual al encabezado de su columna, y bajo `sm:` la fila se apila como tarjeta.

Aquí se leen las plantillas, todas las ramas de cada fila; las páginas renderizadas se revisan en
sus propios tests con `tests/_tables.py`."""
import ast
import re
from pathlib import Path

from src.web import templates
from tests._tables import STACKS, assert_cells_labelled

TEMPLATES = Path(__file__).resolve().parent.parent / "src" / "web" / "templates"
CALL = re.compile(r"\{%-?\s*call\b[^%]*?ui\.table\(\s*(\[[^\]]*\])", re.S)
TAG = re.compile(r"\{%-?\s*(call|endcall)\b")
ROW = re.compile(r"<tr\b.*?</tr>", re.S)
CELL = re.compile(r"<td\b([^>]*)>")


def table_blocks() -> list[tuple[str, list[str], str]]:
    """Every `ui.table` call of the templates: its file, headers and call block."""
    found = []
    for path in sorted(TEMPLATES.rglob("*.html")):
        text = path.read_text()
        for match in CALL.finditer(text):
            depth, end = 0, match.start()
            for tag in TAG.finditer(text, match.start()):
                depth += 1 if tag.group(1) == "call" else -1
                if depth == 0:
                    end = tag.start()
                    break
            block = text[match.end():end]
            # Rows drawn by a macro of the same template (the builds, O8 B3): its body is the block.
            for name in re.findall(r"\{\{\s*(\w+)\(", block):
                body = re.search(r"\{%-?\s*macro " + name + r"\(.*?%\}(.*?)\{%-?\s*endmacro", text, re.S)
                if body:
                    block += body.group(1)
            found.append((str(path.relative_to(TEMPLATES)), ast.literal_eval(match.group(1)), block))
    return found


def test_every_table_template_is_found() -> None:
    names = {name for name, _, _ in table_blocks()}
    assert names == {"modpacks/_local_files.html", "modpacks/list.html", "servers/list.html", "modpacks/_builds.html",
                     "modpacks/_replacements.html", "mods/_versions.html", "servers/_compare.html"}


def test_every_cell_of_every_table_template_has_its_header_as_label() -> None:
    for name, headers, block in table_blocks():
        rows = ROW.findall(block)
        assert rows, f"{name}: no rows"
        for row in rows:
            cells = CELL.findall(row)
            assert len(cells) == len(headers), f"{name}: {len(cells)} cells for {headers}"
            for header, attrs in zip(headers, cells):
                assert f'data-label="{header}"' in attrs, f"{name}: a cell of {header!r} without its label"


def test_the_table_stacks_below_sm_and_is_a_table_from_sm() -> None:
    html = templates.env.from_string(
        '{% import "_macros.html" as ui %}{% call ui.table(["Nombre", ""]) %}'
        '<tr><td data-label="Nombre">x</td><td data-label="">y</td></tr>{% endcall %}').render()
    assert assert_cells_labelled(html) == 2
    assert STACKS in html
    assert re.search(r'<table class="[^"]*max-sm:block', html)
    assert re.search(r'<thead class="[^"]*max-sm:sr-only', html)
    # Only below sm: nothing of the stacking applies from sm on.
    body = re.search(r'<tbody class="([^"]*)"', html)
    assert body and "max-sm:[&>tr]:block" in body.group(1)
    assert all(c.startswith(("max-sm:", "dark:max-sm:", "divide-", "dark:divide-", "[&>tr>td]:"))
               for c in body.group(1).split())


def test_the_table_styles_only_its_own_rows_and_cells() -> None:
    """Review of batch B, minor 7: `[&_td]` reached the cells of a table nested in a cell too; the
    body's variants name its own rows and their cells (`>`), never every descendant."""
    macros = (Path(__file__).resolve().parent.parent / "src/web/templates/_macros.html").read_text()
    body = re.search(r'<tbody class="([^"]*)"', macros)
    assert body
    assert "[&_td" not in body.group(1) and "[&_tr" not in body.group(1)
    assert "[&>tr>td]:px-3" in body.group(1)


def test_an_empty_table_has_no_labelled_cell_but_still_stacks() -> None:
    html = templates.env.from_string(
        '{% import "_macros.html" as ui %}{% call ui.table(["Nombre"], empty="Nada.") %}{% endcall %}').render()
    assert assert_cells_labelled(html) == 0 and "Nada." in html


# --- Room for the text (owner, 2026-12-01: «el estado tiene muy poco espacio para el tamaño del texto,
# dale más espacio y verifica que no ocurra en más sitios»; docs/research/2026-12-01-hig-barra-y-tablas.md).

def test_no_heading_truncates() -> None:
    """HIG typography: avoid truncating; a column heading takes the lines it needs («ÚLTIMO ESCA…»)."""
    html = templates.env.from_string(
        '{% import "_macros.html" as ui %}{% call ui.card_list("Nada.", headers=["Último escaneo", "Estado"], '
        'cols="sm:grid-cols-[1fr_1fr]") %}<li>x</li>{% endcall %}').render()
    heading = re.search(r'<li aria-hidden="true"[^>]*>.*?</li>', html, re.S)
    assert heading
    spans = re.findall(r'<span class="([^"]*)">(?:Último escaneo|Estado)</span>', heading.group(0))
    assert len(spans) == 2
    # Spanish hyphenation, not a break anywhere («PEDI/DO» between 640 and ~720 px): `<html lang="es">`.
    for classes in spans:
        tokens = classes.split()
        assert "truncate" not in tokens
        assert {"hyphens-auto", "wrap-normal"} <= set(tokens), tokens
        assert not {"break-words", "break-all", "wrap-anywhere", "wrap-break-word"} & set(tokens), tokens
    assert "items-start" in heading.group(0)
    for path in sorted(TEMPLATES.rglob("*.html")):
        for tag in re.findall(r"<th\b[^>]*>", path.read_text()):
            assert "truncate" not in tag, f"{path.name}: a heading that truncates"


def summary_children(html: str) -> list[tuple[str, str]]:
    """The top-level elements of a card's line (inside its grid): their class and their text."""
    from html.parser import HTMLParser

    grid = re.search(r'<summary\b.*?<div class="[^"]*sm:grid[^"]*">(.*)</div>\s*</summary>', html, re.S)
    assert grid, "no card line"
    found: list[tuple[str, str]] = []

    class Parser(HTMLParser):
        depth = 0

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            if tag in ("br", "img", "use"):
                return
            if self.depth == 0:
                found.append((dict(attrs).get("class") or "", ""))
            self.depth += 1

        def handle_endtag(self, tag: str) -> None:
            if tag not in ("br", "img", "use"):
                self.depth -= 1

        def handle_data(self, data: str) -> None:
            if self.depth and found:
                found[-1] = (found[-1][0], found[-1][1] + data)

    Parser().feed(grid.group(1))
    return found


def test_a_failed_jobs_error_goes_under_its_row_across_every_column() -> None:
    """The dashboard (dark, 1280): «UpstreamError: 503: …» broke mid-word over 7 lines inside «Estado»."""
    from datetime import datetime, timezone

    from beanie import PydanticObjectId

    from src.model.jobs import Job
    from tests._actors import OPERATOR
    from tests.test_web_base import FakeJobs, client, default_fakes

    pterodactyl, modpack, jobs = default_fakes()
    # What the job stored; the dashboard says it through the catalog (F2, d-7985ee-9352c3), never raw.
    error = "UpstreamError: 503: Request has failed with status error 503: Service Unavailable"
    said = "Un servicio externo respondió con un error (503)."
    failed = Job.model_construct(id=PydanticObjectId(), kind="server_scan", key=None, payload={}, status="failed",
                                 error=error, step="scan", created_at=datetime.now(timezone.utc), attempts=3,
                                 max_attempts=3, requested_by=None)
    page = client(OPERATOR, (pterodactyl, modpack, FakeJobs([failed]))).get("/").text
    card = re.search(r'<details[^>]*id="job-card-' + str(failed.id) + r'".*?</details>', page, re.S)
    assert card
    children = summary_children(card.group(0))
    status = [i for i, (_, text) in enumerate(children) if "Falló" in text]
    assert len(status) == 1 and error not in children[status[0]][1]
    classes, text = children[-1]
    assert said in text and "UpstreamError" not in text and "Service Unavailable" not in text
    assert status[0] < len(children) - 1
    for needed in ("sm:col-span-full", "basis-full", "text-xs", "text-danger", "break-words"):
        assert needed in classes.split(), f"the error line lacks {needed}"


# How wide a short text is, in rem, at the panel's small size (13 px, D7) in Inter: 0.6 em a
# character for mixed case (Inter's lowercase runs near 0.55 em; ASSUMPTION, no font tool in the
# gate), 0.75 em for an uppercase heading with `tracking-wide`.
SMALL_PX = 13


def badge_rem(text: str, tone: str) -> float:
    """A badge: its text, `px-2` on each side, and a state's icon (14 px + a 4 px gap), which every state
    carries in every theme (d-7985ee-d57c08): the macro's own table of state icons says which tones."""
    icons = getattr(templates.env.get_template("_macros.html").module, "BADGE_ICONS")
    return (len(text) * 0.6 * SMALL_PX + 16 + (18 if tone in icons else 0)) / 16


def heading_rem(heading: str) -> float:
    """A heading wraps between words, never inside one: its longest word."""
    return max(len(word) for word in heading.split()) * 0.75 * SMALL_PX / 16


def column_minimums(cols: str) -> list[float]:
    """The minimum width, in rem, of each column of a `sm:grid-cols-[…]` class (0 when it has none)."""
    found = re.search(r"sm:grid-cols-\[([^\]]+)\]", cols)
    assert found
    minimums = []
    for column in found.group(1).split("_"):
        width = re.fullmatch(r"([0-9.]+)rem", column) or re.fullmatch(r"minmax\(([0-9.]+)rem,[^)]+\)", column)
        minimums.append(float(width.group(1)) if width else 0.0)
    return minimums


def jinja_set(path: str, name: str) -> str:
    found = re.search(r"\{%\s*set " + name + r'\s*=\s*"([^"]+)"', (TEMPLATES / path).read_text())
    assert found, f"{path}: no {name}"
    return found.group(1)


def test_every_column_that_holds_a_badge_fits_its_longest_badge_and_heading() -> None:
    macros = templates.env.get_template("_macros.html").module
    home = (TEMPLATES / "home.html").read_text()
    drift_source = re.search(r"\{% set DRIFT = (\{.*?\}) %\}", home, re.S)
    assert drift_source
    drift = ast.literal_eval(drift_source.group(1))
    job_status = getattr(macros, "JOB_STATUS")
    # (file, columns, column, its heading, the badges it can show)
    columns = [
        ("activity/_job_parts.html", "COLS", 2, "Estado", list(job_status.values())),
        ("home.html", "SERVER_COLS", 2, "Estado", list(drift.values())),
        ("home.html", "BUILD_COLS", 2, "Recomendado", [("#999", "accent")]),
    ]
    for path, name, index, heading, badges in columns:
        need = max([heading_rem(heading)] + [badge_rem(text, tone) for text, tone in badges])
        have = column_minimums(jinja_set(path, name))[index]
        assert have >= need, f"{path} {name}[{index}] ({heading}): {have} rem < {need:.2f} rem"


def test_every_card_list_column_set_is_reviewed_for_badges() -> None:
    """A new card list's columns get reviewed above: those that hold a badge get room for it."""
    found = set()
    for path in sorted(TEMPLATES.rglob("*.html")):
        for name in re.findall(r"\{%\s*set (\w*COLS)\s*=", path.read_text()):
            found.add((str(path.relative_to(TEMPLATES)), name))
    assert found == {("activity/_job_parts.html", "COLS"), ("home.html", "SERVER_COLS"),
                     ("home.html", "BUILD_COLS"), ("activity/audit.html", "AUDIT_COLS")}


def test_a_badge_has_room_around_its_text_and_never_splits() -> None:
    html = templates.env.from_string('{% import "_macros.html" as ui %}{{ ui.badge("Sin comparar") }}').render()
    classes = re.search(r'<span class="([^"]*)"', html)
    assert classes
    for needed in ("px-2", "py-0.5", "leading-5", "whitespace-nowrap"):
        assert needed in classes.group(1).split(), f"the badge lacks {needed}"


def test_a_badge_may_wrap_when_asked_and_the_long_pack_version_badge_does() -> None:
    html = templates.env.from_string('{% import "_macros.html" as ui %}{{ ui.badge("Una insignia larga", "warning", wrap=True) }}').render()
    classes = re.search(r'<span class="([^"]*)"', html)
    assert classes
    tokens = set(classes.group(1).split())
    assert {"whitespace-normal", "rounded-lg"} <= tokens and not {"whitespace-nowrap", "rounded-full"} & tokens, tokens
    # The ~52 characters at 360 px overflowed (owner's text, kept; a shorter one is on the F2 list).
    mods = (TEMPLATES / "modpacks" / "_mods.html").read_text()
    call = re.search(r'ui\.badge\("Versión del modpack, fuera de las etiquetas de Modrinth"[^}]*\}\}', mods)
    assert call and "wrap=True" in call.group(), "la insignia larga no se parte"
    others = re.findall(r"ui\.badge\([^}]*wrap=True", mods)
    assert len(others) == 1, "otra insignia usa wrap"


def test_the_job_kind_column_fits_its_longest_word() -> None:
    """«Importación» broke mid-word in a 0-minimum «Tipo» column (F1 sweep of text space, 2026-12-01): about
    11 characters at 15 px need 6.5 rem."""
    parts = Path("src/web/templates/activity/_job_parts.html").read_text()
    cols = re.search(r"sm:grid-cols-\[([^\]]+)\]", parts)
    assert cols is not None
    first = cols.group(1).split("_")[0]
    minimum = re.match(r"minmax\(([0-9.]+)rem,", first)
    assert minimum and float(minimum.group(1)) >= 6.5, first


def test_the_job_step_column_holds_its_longest_word_and_never_breaks_inside_one() -> None:
    """«Resolviendo» broke as «Resolviend / o» in «Paso» at 1280 px (dashboard, owner, 2026-12-01): the
    column had a 0 minimum under `break-words`. It holds the longest word of the steps, and its cell
    breaks only between words (`wrap-normal`)."""
    macros = templates.env.get_template("_macros.html").module
    longest = max(len(word) for step in getattr(macros, "JOB_STEP").values() for word in step.split())
    need = longest * 0.6 * SMALL_PX / 16
    paso = column_minimums(jinja_set("activity/_job_parts.html", "COLS"))[3]
    assert paso >= need, f"«Paso» {paso} rem < {need:.2f} rem for a word of {longest} characters"
    parts = (TEMPLATES / "activity" / "_job_parts.html").read_text()
    step = re.search(r'<span class="([^"]*)">\{\{ ui\.JOB_STEP', parts)
    assert step and "wrap-normal" in step.group(1).split(), "the step cell may break inside a word"


def test_a_tab_count_has_room_for_its_text() -> None:
    """The count pill in each tab of a pack had no vertical room, like the badges before (2026-12-01)."""
    text = Path("src/web/templates/modpacks/_mods.html").read_text()
    pill = re.search(r'<span class="rounded-full[^"]*tabular-nums[^"]*"', text)
    assert pill and "py-0.5" in pill.group(0) and "leading-5" in pill.group(0) and "px-2" in pill.group(0)
