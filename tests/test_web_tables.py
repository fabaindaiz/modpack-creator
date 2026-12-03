"""Las tablas del panel en el móvil (B4, d-7985ee-937ca8): cada celda de cada `ui.table` lleva
`data-label` igual al encabezado de su columna, y bajo `sm:` la fila se apila como tarjeta.

Aquí se leen las plantillas, todas las ramas de cada fila; las páginas renderizadas se revisan en
sus propios tests con `tests/_tables.py`."""
import ast
import re
from pathlib import Path
from typing import Any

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

    grid = re.search(r'<summary\b.*?<div class="[^"]*(?:sm|@2xl):grid[^"]*">(.*)</div>\s*</summary>', html, re.S)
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
    # Its own line under the two lines of the stacked job, across the four columns where they show; an
    # error can hold an id or a URL, so a word longer than the line breaks (`wrap-break-word`), never a
    # short one (the line is the whole card wide).
    for needed in ("@2xl:col-span-full", "text-xs", "text-danger", "wrap-break-word"):
        assert needed in classes.split(), f"the error line lacks {needed}"


# How wide a short text is, in rem, at the panel's small size (13 px, D7) in Inter: 0.6 em a
# character for mixed case (Inter's lowercase runs near 0.55 em; ASSUMPTION, no font tool in the
# gate). A column heading is measured: HEADING_REM.
SMALL_PX = 13

# What each heading of a card list measures, in rem, at 13 px in Inter's semibold, in sentence case (D12: no
# `uppercase`, no `tracking-wide` since the visual round's task 7): the regular advance widths of the panel's
# own InterVariable.woff2 (measure.mjs, 2026-12-03) plus 5% for the weight (ASSUMPTION: the script reads only
# the regular instance; medium is taken as +3% above). A list's new heading is measured
# before it ships (test_every_card_list_heading_fits_its_column_on_one_line).
HEADING_REM = {
    "Tipo": 1.80, "Sobre": 2.40, "Estado": 2.75, "Quién y cuándo": 6.33,
    "Servidor": 3.40, "Modpack": 3.76, "Último escaneo": 6.26,
    "Último": 2.58, "Recomendado": 5.83,
    "Cuándo": 3.14, "Quién": 2.36, "Acción": 2.78, "Objetivo": 3.36,
}


def badge_rem(text: str, tone: str) -> float:
    """A badge: its text, `px-2` on each side, and a state's icon (14 px + a 4 px gap), which every state
    carries in every theme (d-7985ee-d57c08): the macro's own table of state icons says which tones."""
    icons = getattr(templates.env.get_template("_macros.html").module, "BADGE_ICONS")
    return (len(text) * 0.6 * SMALL_PX + 16 + (18 if tone in icons else 0)) / 16


def heading_rem(heading: str) -> float:
    """A heading on one line: a short text never splits (owner, 2026-12-03)."""
    assert heading in HEADING_REM, f"measure the heading «{heading}» (HEADING_REM)"
    return HEADING_REM[heading]


def column_minimums(cols: str) -> list[float]:
    """The minimum width, in rem, of each column of a `sm:grid-cols-[…]` class, or of a container
    query's (`@2xl:`, `@lg:`…) one (0 when it has none)."""
    found = re.search(r"(?:sm|@\w+):grid-cols-\[([^\]]+)\]", cols)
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
    cols = re.search(r"@2xl:grid-cols-\[([^\]]+)\]", parts)
    assert cols is not None
    first = cols.group(1).split("_")[0]
    minimum = re.match(r"minmax\(([0-9.]+)rem,", first)
    assert minimum and float(minimum.group(1)) >= 6.5, first


def test_the_job_step_column_holds_its_longest_word_and_never_breaks_inside_one() -> None:
    """«Resolviendo» broke as «Resolviend / o» in «Paso» at 1280 px (dashboard, owner, 2026-12-01): the
    column had a 0 minimum under `break-words`. The step now sits under the badge, in «Estado» (owner,
    2026-12-03): that column holds the longest word of the steps, and the step breaks only between
    words (`wrap-normal`)."""
    macros = templates.env.get_template("_macros.html").module
    longest = max(len(word) for step in getattr(macros, "JOB_STEP").values() for word in step.split())
    need = longest * 0.6 * SMALL_PX / 16
    estado = column_minimums(jinja_set("activity/_job_parts.html", "COLS"))[2]
    assert estado >= need, f"«Estado» {estado} rem < {need:.2f} rem for a word of {longest} characters"
    parts = (TEMPLATES / "activity" / "_job_parts.html").read_text()
    step = re.search(r'<span class="([^"]*)">\{\{ ui\.JOB_STEP', parts)
    assert step and "wrap-normal" in step.group(1).split(), "the step cell may break inside a word"


# --- The jobs' list in four columns, or in two lines where four do not fit (owner, 2026-12-03: «hay un
# fallo claro de columnas con mal ancho»; «un texto no debería nunca partirse en muchas líneas, sobre
# todo si es corto»). Six columns in a list about 700 px wide split «Olga Operator», «Catálogo de
# Modrinth», «PEDIDO POR» over two lines and cut «Operato/r» at 768 px.

# What the short texts of a job's line measure, in rem: Inter's advance widths read from the panel's
# own InterVariable.woff2 (default instance, regular weight, no kerning; a scratch script over its
# `cmap` and `hmtx`, 2026-12-03). The kind is `font-medium` at 15 px: +3% for the weight. Every
# kind and step of up to 24 characters must be here: a new one is measured before it ships.
KIND_REM = {
    "Escaneo": 3.78, "Importación del servidor": 10.79, "Instalación": 4.77, "Instalación (simulación)": 10.44,
    "Deshacer una instalación": 11.14, "Catálogo de Modrinth": 9.60, "Build": 2.20, "Build sin aprobar": 7.47,
    "Importación de modpack": 11.03, "Aviso": 2.46,
}
STEP_REM = {
    "Revisando": 4.00, "Resolviendo": 4.70, "Congelando el build": 7.65, "Importando": 4.41,
    "Preparando archivos": 7.98, "Guardando el mundo": 8.05, "Apagando": 3.93, "Respaldando": 4.99,
    "Cambiando mods": 6.73, "Encendiendo": 5.02, "Verificando": 4.42, "Terminando": 4.61, "Registrando": 4.61,
    "Restaurando archivos": 8.36, "Restaurando respaldo": 8.43, "Escaneando": 4.71, "Comparando": 4.97,
    "Buscando actualizaciones": 10.01, "Enviando": 3.54,
}
# The date without JavaScript, «2026-11-30 17:42 UTC», 8.65 rem in proportional figures; `tabular-nums`
# widens its four «1» to a «0»: about 9.25 rem. The heading «Quién y cuándo», HEADING_REM.
DATE_REM, WHO_HEADING_REM = 9.25, HEADING_REM["Quién y cuándo"]
SHORT = 24  # characters: a text up to this long never wraps
# Where the four columns show: Tailwind's `@2xl` container size, 42 rem (`--container-2xl`). The
# dashboard's list is about 700 px (43.75 rem) wide at 768 and 1280 px (owner's probe, 2026-12-03).
FOUR_COLUMNS_REM, DASHBOARD_LIST_REM = 42.0, 43.75
# A card's line around its columns: `px-3` on each side (1.5 rem), the «▸» (about 0.5 rem) and its
# `gap-2` (0.5 rem); `gap-x-3` (0.75 rem) between columns.
LINE_CHROME_REM, COLUMN_GAP_REM = 2.5, 0.75


def job_parts() -> object:
    return templates.env.get_template("activity/_job_parts.html").module


def job_tracks() -> list[str]:
    found = re.search(r"@2xl:grid-cols-\[([^\]]+)\]", getattr(job_parts(), "COLS"))
    assert found, "the jobs' columns are not set on their list's width (`@2xl:`)"
    return found.group(1).split("_")


def test_the_job_list_has_four_columns_and_no_short_one_shrinks_to_nothing() -> None:
    """Tipo, Sobre, Estado (the step under the badge) and «Quién y cuándo» (the date under who asked).
    A short column with a 0 minimum is what cut «Operato/r»: only «Sobre», free text, may have one."""
    assert getattr(job_parts(), "HEADERS") == ["Tipo", "Sobre", "Estado", "Quién y cuándo"]
    tracks = job_tracks()
    assert len(tracks) == 4, tracks
    for index in (0, 2, 3):
        assert not tracks[index].startswith("minmax(0,"), f"short column {index} may shrink to 0: {tracks[index]}"


def test_every_short_text_of_a_job_fits_its_column_on_one_line() -> None:
    macros = templates.env.get_template("_macros.html").module
    tipo, _, estado, who = column_minimums(getattr(job_parts(), "COLS"))
    kinds = list(getattr(macros, "JOB_KIND").values()) + ["Build sin aprobar", "Instalación (simulación)"]
    for kind in (k for k in kinds if len(k) <= SHORT):
        assert kind in KIND_REM, f"measure «{kind}» (KIND_REM)"
        assert KIND_REM[kind] * 1.03 <= tipo, f"«Tipo» {tipo} rem splits «{kind}» ({KIND_REM[kind] * 1.03:.2f} rem)"
    for step in (s for s in getattr(macros, "JOB_STEP").values() if len(s) <= SHORT):
        assert step in STEP_REM, f"measure «{step}» (STEP_REM)"
        assert STEP_REM[step] <= estado, f"«Estado» {estado} rem splits the step «{step}» ({STEP_REM[step]} rem)"
    assert DATE_REM <= who and WHO_HEADING_REM <= who, f"«Quién y cuándo» {who} rem splits its date or heading"


def test_the_four_columns_show_only_where_they_fit_and_the_dashboard_has_room_for_them() -> None:
    minimums = column_minimums(getattr(job_parts(), "COLS"))
    need = sum(minimums) + 3 * COLUMN_GAP_REM + LINE_CHROME_REM
    assert need <= FOUR_COLUMNS_REM, f"the four columns need {need:.2f} rem, shown from {FOUR_COLUMNS_REM}"
    assert FOUR_COLUMNS_REM <= DASHBOARD_LIST_REM, "the dashboard's list would stack its jobs"


def render_jobs(job: object) -> str:
    from tests.test_web_base import FakeJobs, client, default_fakes
    from tests._actors import OPERATOR

    pterodactyl, modpack, _ = default_fakes()
    return client(OPERATOR, (pterodactyl, modpack, FakeJobs([job]))).get("/").text  # type: ignore[list-item]


def a_job(**fields: Any) -> object:
    from datetime import datetime, timezone

    from beanie import PydanticObjectId

    from src.model.jobs import Job
    from src.model.users.actor import ActorRef

    values: dict[str, Any] = dict(
        id=PydanticObjectId(), kind="catalog_refresh", key=None, payload={}, status="running", error=None,
        step="check", created_at=datetime(2026, 12, 3, 10, 22, tzinfo=timezone.utc), attempts=1, max_attempts=3,
        requested_by=ActorRef(iss="i", sub="s", name="Olga Operator"), active=True)
    values.update(fields)
    return Job.model_construct(**values)


def job_line(page: str, job: object) -> str:
    card = re.search(r'<details[^>]*id="job-card-' + str(getattr(job, "id")) + r'".*?</summary>', page, re.S)
    assert card
    return card.group(0)


def test_a_job_line_never_cuts_a_word() -> None:
    """`break-words` on the line, with a column narrower than a word, cut «Operato/r» and «program/ado».
    Only text that can outgrow the line breaks a long word: the server or pack (`wrap-break-word`)."""
    job = a_job(kind="server_scan", payload={"server_id": "abc"})
    line = job_line(render_jobs(job), job)
    classes = [c.split() for c in re.findall(r'class="([^"]*)"', line)]
    assert not [c for c in classes if "break-words" in c or "break-all" in c or "wrap-anywhere" in c], classes
    breaking = [c for c in classes if "wrap-break-word" in c]
    assert len(breaking) == 1, breaking
    sobre = line[line.index(" ".join(breaking[0])):]
    assert sobre.index("/servers/") < sobre.index("</span>"), "only «Sobre» may break a long word"


def test_a_jobs_short_cells_never_wrap() -> None:
    """The badge and the date hold on one line whatever their column; the rest have a column as wide as
    them (test_every_short_text_of_a_job_fits_its_column_on_one_line)."""
    job = a_job()
    line = job_line(render_jobs(job), job)
    badge = re.search(r'<span class="(inline-flex [^"]*)"[^>]*>(?:(?!<span\b).)*?En curso</span>', line, re.S)
    assert badge and "whitespace-nowrap" in badge.group(1).split()
    time = re.search(r'<time [^>]*class="([^"]*)"', line)
    assert time and "whitespace-nowrap" in time.group(1).split()


def test_the_job_list_stacks_on_its_own_width_in_two_lines() -> None:
    """Below its `@2xl` width (a container query: the list's width, not the viewport's) a job is two
    lines: the kind and what it is about; then the badge, the step, who and when, in line. The heading
    row shows only with the columns."""
    job = a_job()
    page = render_jobs(job)
    jobs_list = page[page.index('aria-label="Trabajos"') - 400:page.index('aria-label="Trabajos"')]
    assert re.search(r'<div class="@container">\s*<ul\b[^>]*$', jobs_list), "the list is not a container"
    heading = re.search(r'<li aria-hidden="true" class="([^"]*)"', page[page.index('aria-label="Trabajos"'):])
    assert heading and {"hidden", "@2xl:flex"} <= set(heading.group(1).split()), heading
    line = job_line(page, job)
    grid = re.search(r'<summary\b.*?<div class="([^"]*)"', line, re.S)
    assert grid and {"flex", "flex-col", "@2xl:grid"} <= set(grid.group(1).split()), grid
    assert "sm:grid" not in grid.group(1)
    rows = re.findall(r'<span class="([^"]*@2xl:contents[^"]*)">', line)
    assert len(rows) == 2 and all({"flex", "flex-wrap"} <= set(r.split()) for r in rows), rows
    first, second = line.split(rows[1], 1)
    assert "Catálogo de Modrinth" in first[first.index(rows[0]):] and "Ninguno" in first[first.index(rows[0]):]
    for part in ("En curso", "Buscando actualizaciones", "Olga Operator", "<time"):
        assert part in second, part


def cell_with(line: str, text: str) -> tuple[str, str]:
    """The cell (a `@2xl:flex-col` span) holding `text`: its class and its markup up to the next cell."""
    cells = list(re.finditer(r'<span class="([^"]*@2xl:flex-col[^"]*)">', line))
    for here, after in zip(cells, cells[1:] + [None]):
        body = line[here.end():after.start() if after else len(line)]
        if text in body:
            return here.group(1), body
    raise AssertionError(f"no column cell holds {text}")


def test_the_step_goes_under_the_badge() -> None:
    job = a_job()
    classes, body = cell_with(job_line(render_jobs(job), job), "En curso")
    assert {"contents", "@2xl:flex"} <= set(classes.split()), classes
    assert body.index("En curso") < body.index("Buscando actualizaciones")
    step = re.search(r'<span class="([^"]*)">Buscando actualizaciones</span>', body)
    assert step and {"text-xs", "text-muted"} <= set(step.group(1).split())


def test_the_date_goes_under_who_asked() -> None:
    job = a_job()
    classes, body = cell_with(job_line(render_jobs(job), job), "Olga Operator")
    assert {"contents", "@2xl:flex"} <= set(classes.split()), classes
    assert body.index("Olga Operator") < body.index("<time")
    scheduled = a_job(requested_by=None)
    _, body = cell_with(job_line(render_jobs(scheduled), scheduled), "programado")
    assert body.index("programado") < body.index("<time")


def test_a_tab_count_has_room_for_its_text() -> None:
    """The count pill in each tab of a pack had no vertical room, like the badges before (2026-12-01)."""
    text = Path("src/web/templates/modpacks/_mods.html").read_text()
    pill = re.search(r'<span class="rounded-full[^"]*tabular-nums[^"]*"', text)
    assert pill and "py-0.5" in pill.group(0) and "leading-5" in pill.group(0) and "px-2" in pill.group(0)


# --- The dashboard's servers and builds and the audit log, the jobs' way (owner, 2026-12-03). In `sm:` columns
# of `minmax(0,1fr)` under `break-words`, text at 200 % cut «Survival», «Creativo», «Sin modpack», «node-1», the
# headings «Servidor» and «Modpack» and every word of a long pack name letter by letter; the 8 rem date column
# could not hold «2026-11-30 17:42 UTC». Each list is a container: its columns show from its own width on, with
# a measured minimum each, and under it the line is two lines of its own.

# A word of 20 characters, the longest a word may be and never be cut: «abcdefghijklmnopqrst», 9.67 rem at 15 px
# in Inter (measure.mjs over the panel's own InterVariable.woff2, 2026-12-03); a name in `font-medium`, +3%.
WORD_REM = 10.0
# The widest audit action of up to 24 characters, «Confirmó una importación», 11.52 rem at 15 px.
AUDIT_ACTION_REM = 11.52
# Tailwind's container sizes (`--container-*`).
CONTAINER_REM = {"@lg": 32.0, "@2xl": 42.0, "@3xl": 48.0}
# (file, columns, the columns of free text, the date's column)
CARD_LISTS = [
    ("home.html", "SERVER_COLS", (0, 1), 3),
    ("home.html", "BUILD_COLS", (0,), 1),
    ("activity/audit.html", "AUDIT_COLS", (1, 2, 3), 0),
]


def macros_module() -> object:
    return templates.env.get_template("_macros.html").module


def test_no_card_line_breaks_a_word_and_every_list_is_a_container() -> None:
    """`break-words` on the line let a column squeezed under a word cut it. A part that can outgrow the line
    says so itself (`wrap-break-word`). The viewport's `sm:` layout is gone: a list's columns follow its own
    width, as the jobs'."""
    layouts = getattr(macros_module(), "CARD_LAYOUTS")
    assert "sm" not in layouts
    for name, shape in layouts.items():
        tokens = set(shape["line"].split())
        assert not {"break-words", "break-all", "wrap-anywhere", "wrap-break-word", "hyphens-auto"} & tokens, name
        assert shape["frame"] == "@container", name


def test_no_grid_line_breaks_words_over_a_column_that_shrinks_to_nothing() -> None:
    """The ratchet: no template sets a list's columns with a 0 minimum, and no element puts `break-words` on a
    grid with a `minmax(0,` column."""
    for path in sorted(TEMPLATES.rglob("*.html")):
        text = path.read_text()
        for name, cols in re.findall(r'\{%\s*set (\w*COLS)\s*=\s*"([^"]+)"', text):
            assert "minmax(0," not in cols, f"{path.name} {name}: a column may shrink to nothing"
        for classes in re.findall(r'class="([^"]*)"', text):
            if "grid-cols-[" in classes and "minmax(0," in classes:
                assert not {"break-words", "break-all", "wrap-anywhere"} & set(classes.split()), f"{path.name}: {classes}"


def test_every_card_list_column_holds_its_text_and_shows_only_where_they_all_fit() -> None:
    layouts = getattr(macros_module(), "CARD_LAYOUTS")
    for path, name, free, date in CARD_LISTS:
        cols = jinja_set(path, name)
        prefix = re.match(r"(@\w+):grid-cols-\[", cols)
        assert prefix, f"{path} {name}: not set on its list's width"
        minimums = column_minimums(cols)
        for index in free:
            assert minimums[index] >= WORD_REM, f"{path} {name}[{index}] {minimums[index]} rem cuts a word"
        assert minimums[date] >= DATE_REM, f"{path} {name}[{date}] {minimums[date]} rem splits the date"
        need = sum(minimums) + (len(minimums) - 1) * COLUMN_GAP_REM + LINE_CHROME_REM
        size = CONTAINER_REM[prefix.group(1)]
        assert need <= size, f"{path} {name} needs {need:.2f} rem, shown from {size}"
        # The calls that draw it name the layout of that same width.
        text = (TEMPLATES / path).read_text()
        calls = re.findall(r"ui\.(?:card_list|card|card_summary)\((?:(?!%\}).)*\b" + name + r"\b(?:(?!%\}).)*%\}", text, re.S)
        assert len(calls) == 2, f"{path} {name}: {calls}"
        for call in calls:
            layout = re.search(r'layout="([\w-]+)"', call)
            shape = layouts[layout.group(1) if layout else "container"]
            assert shape["head"] == f"hidden {prefix.group(1)}:flex", f"{path} {name}: {call}"
    audit = column_minimums(jinja_set("activity/audit.html", "AUDIT_COLS"))
    assert audit[2] >= AUDIT_ACTION_REM, f"«Acción» {audit[2]} rem splits «Confirmó una importación»"


def test_the_dashboards_lines_stack_in_two_and_break_no_short_word() -> None:
    from tests._actors import OPERATOR
    from tests.test_web_base import client, default_fakes

    page = client(OPERATOR, default_fakes()).get("/").text
    for card, breakpoint in (("server-card-", "@2xl"), ("build-card-", "@lg")):
        line = re.search(r'<details[^>]*id="' + card + r'[^"]*".*?</summary>', page, re.S)
        assert line, card
        grid = re.search(r'<summary\b.*?<div class="([^"]*)"', line.group(0), re.S)
        assert grid and {"flex-col", f"{breakpoint}:grid"} <= set(grid.group(1).split()), grid
        assert "sm:grid" not in grid.group(1)
        rows = re.findall(r'<span class="([^"]*' + breakpoint + r':contents[^"]*)">', line.group(0))
        assert len(rows) == 2 and all({"flex", "flex-wrap"} <= set(r.split()) for r in rows), rows
        classes = [c.split() for c in re.findall(r'class="([^"]*)"', line.group(0))]
        assert not [c for c in classes if {"break-words", "break-all", "wrap-anywhere", "hyphens-auto"} & set(c)], classes
    # The server's node, a short token («node-1»), never breaks at its hyphen.
    node = re.search(r'<span class="([^"]*)">n1</span>', page)
    assert node and "whitespace-nowrap" in node.group(1).split(), node


# --- Headings in sentence case and stripes only in the wide lists (the visual round's task 7: D12,
# d-7985ee-3032c1).

def heading_classes(html: str) -> list[set[str]]:
    """The classes of a list's heading line and of a table's <th>."""
    found = [set(c.split()) for c in re.findall(r'<li aria-hidden="true"[^>]*>.*?<div class="([^"]*)"', html, re.S)]
    return found + [set(c.split()) for c in re.findall(r'<th\b[^>]*class="([^"]*)"', html)]


def test_a_heading_reads_in_sentence_case_in_ink_soft() -> None:
    """D12: a heading keeps its initial capital, never `uppercase`, and with it goes the tracking that only
    capitals want; `ink-soft` semibold, as the research's 4A."""
    html = templates.env.from_string(
        '{% import "_macros.html" as ui %}'
        '{% call ui.card_list("Nada.", headers=["Último escaneo", "Estado"], cols="@2xl:grid-cols-[1fr_1fr]") %}'
        '<li>x</li>{% endcall %}'
        '{% call ui.table(["Servidor", "Nodo"]) %}<tr><td data-label="Servidor">a</td><td data-label="Nodo">b</td></tr>'
        '{% endcall %}').render()
    found = heading_classes(html)
    assert len(found) == 3, found
    for classes in found:
        assert not {"uppercase", "tracking-wide", "tracking-wider", "tracking-widest"} & classes, classes
        assert {"text-xs", "font-semibold", "text-ink-soft"} <= classes, classes
        assert "text-muted" not in classes, classes


def card_list_headings() -> list[tuple[str, str, list[str]]]:
    """(file, columns, headings) of every card list that draws a heading line."""
    found = [("activity/_job_parts.html", "COLS", list(getattr(job_parts(), "HEADERS")))]
    for path in ("home.html", "activity/audit.html"):
        text = (TEMPLATES / path).read_text()
        for headers, name in re.findall(r"ui\.card_list\([^%]*?headers=(\[[^\]]*\])[^%]*?cols=(\w+)", text):
            found.append((path, name, ast.literal_eval(headers)))
    return found


def test_every_card_list_heading_fits_its_column_on_one_line() -> None:
    """A heading is a short text: it never splits (owner, 2026-12-03). Measured in sentence case (HEADING_REM)."""
    lists = card_list_headings()
    assert {(path, name) for path, name, _ in lists} == {
        ("activity/_job_parts.html", "COLS"), ("home.html", "SERVER_COLS"), ("home.html", "BUILD_COLS"),
        ("activity/audit.html", "AUDIT_COLS")}, lists
    for path, name, headings in lists:
        minimums = column_minimums(jinja_set(path, name))
        assert len(minimums) == len(headings), f"{path} {name}: {headings}"
        for heading, minimum in zip(headings, minimums):
            assert heading_rem(heading) <= minimum, f"{path} {name}: «{heading}» {heading_rem(heading)} rem > {minimum} rem"


def stripe_tokens(classes: str) -> list[str]:
    return [c for c in classes.split() if c.endswith(":bg-stripe")]


def list_frame(page: str, caption: str) -> str:
    """The classes of the frame around the card list named `caption`."""
    frame = re.search(r'<div class="([^"]*)">\s*<ul aria-label="' + caption + '"', page)
    assert frame, f"no card list «{caption}»"
    return frame.group(1)


def test_a_striped_card_list_shades_every_other_row_but_its_heading() -> None:
    """d-7985ee-3032c1: `striped` shades the second row, the fourth…, with one literal class, counted among the
    rows only (`of :not([aria-hidden])`), so the heading line does not shift the stripes; the last row keeps the
    frame's rounded corners. Without `striped`, no stripe."""
    source = ('{% import "_macros.html" as ui %}{% call ui.card_list("Nada.", "Lista", headers=["Estado"], '
              'cols="@2xl:grid-cols-[8rem]"STRIPED) %}<li>a</li><li>b</li>{% endcall %}')
    striped = list_frame(templates.env.from_string(source.replace("STRIPED", ", striped=True")).render(), "Lista")
    plain = list_frame(templates.env.from_string(source.replace("STRIPED", "")).render(), "Lista")
    assert stripe_tokens(striped) == ["[&>ul>li:nth-child(even_of_:not([aria-hidden]))]:bg-stripe"], striped
    assert "[&>ul>li:last-child]:rounded-b-[inherit]" in striped.split(), striped
    assert not stripe_tokens(plain) and "rounded-b-[inherit]" not in plain, plain


def test_the_jobs_page_stripes_its_list() -> None:
    from tests.test_web_activity import setup
    from tests.test_web_servers import job as make_job

    client, jobs, *_ = setup()
    jobs.jobs = [make_job(), make_job()]
    assert stripe_tokens(list_frame(client.get("/jobs").text, "Trabajos"))


def test_the_audit_page_stripes_its_list() -> None:
    from tests.test_web_activity import event, setup

    client, _, audit, _ = setup()
    audit.events = [event(), event()]
    assert stripe_tokens(list_frame(client.get("/audit").text, "Eventos de auditoría"))


def test_the_dashboard_stripes_none_of_its_lists() -> None:
    """The dashboard's lists are short and narrow: a separator, no stripe, its jobs' list included."""
    from tests._actors import OPERATOR
    from tests.test_web_base import FakeJobs, client, default_fakes

    pterodactyl, modpack, _ = default_fakes()
    page = client(OPERATOR, (pterodactyl, modpack, FakeJobs([a_job(), a_job()]))).get("/").text  # type: ignore[list-item]
    assert 'aria-label="Trabajos"' in page
    assert ":bg-stripe" not in page
