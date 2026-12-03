"""The visual round's batch A (plan 2026-12-02-ronda-visual, task 8; d-7985ee-00aefe, d-7985ee-00fa04,
d-7985ee-4a33c9): Ajustes, the root's partials (the guided set-up, the bar's jobs), activity, notes and
knowledge. Its eight boxes go to `ui.panel` and `ui.dialog_frame`, its empty states to `ui.empty` or to the
`empty` of `ui.card_list` with their next step, and nothing htmx or app.js reads changes on the way: the ids,
the htmx targets and swaps, `aria-labelledby` and every `data-` attribute are frozen here, per template, as
they rendered before the batch."""
import re
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Callable

import pytest

from tests.test_visual_round_cards import CARD_CLASSES, frame_classes, hand_cards
from tests.test_visual_round_empty import EMPTY_WITHOUT_ACTION, counted

BATCH_A = ("settings.html", "_onboarding.html", "_my_jobs.html", "activity/_job_row.html", "notes/_note.html",
           "notes/_dialog.html", "knowledge/_exists.html", "knowledge/_edit_dialog.html")
BATCH_A_EMPTY = ("activity/_jobs_table.html", "activity/audit.html", "knowledge/entry.html")
AT = datetime(2026, 10, 27, 12, 0, tzinfo=timezone.utc)
OVERRIDDEN = ("jobService", "auditService", "pterodactylService", "modpackService", "modrinthService",
              "updateCheckService", "noteService", "knowledgeService")


@pytest.fixture(autouse=True)
def reset_overrides() -> Any:
    yield
    import main

    for name in OVERRIDDEN:
        getattr(main.container, name).reset_override()


def render(name: str, **context: Any) -> str:
    from src.web import templates as web_templates

    return web_templates.env.get_template(name).render(**context)


def main_of(page: str) -> str:
    found = re.search(r"<main\b.*?</main>", page, re.S)
    assert found, page[:500]
    return found.group(0)


# --- What each template renders, in the cases that draw its box -------------------------------------------------

def step(done: bool, label: str, action: Any = None, waits_for: Any = None) -> SimpleNamespace:
    return SimpleNamespace(done=done, label=label, detail="1 de 2" if done else None, why="Porque sí.",
                           action=action, note=None, waits_for=waits_for)


def onboarding() -> list[str]:
    started = [step(True, "Servidor vinculado"), step(False, "Build creado", action=("Crear build", "/b")),
               step(False, "Simulado", waits_for="Build creado")]
    return [render("_onboarding.html", steps=started), render("_onboarding.html", steps=[step(True, "Uno")])]


def my_jobs() -> list[str]:
    from tests.test_web_jobs import HTMX, job, setup

    client, _, jobs = setup()
    jobs.mine = [job(), job(kind="server_update", payload={"server_id": "SRV1"})]
    return [client.get("/trabajos/mios", headers=HTMX).text, client.get("/trabajos/mios?lista=1", headers=HTMX).text]


def job_row() -> list[str]:
    from tests.test_web_activity import setup
    from tests.test_web_servers import job as make_job

    client, jobs, *_ = setup()
    jobs.jobs = [make_job(status="running", active=True)]
    running = client.get(f"/jobs/{jobs.jobs[0].id}/row").text
    jobs.jobs = [make_job(status="done", active=False)]
    return [running, client.get(f"/jobs/{jobs.jobs[0].id}/row").text]


def actor(operator: bool = False) -> SimpleNamespace:
    return SimpleNamespace(iss="i", sub="s", name="Ana", is_operator=operator)


def note(**changes: Any) -> SimpleNamespace:
    fields: dict[str, Any] = dict(id="6ae40b7c8901bede28d46699", verdict="fails", version_number="1.7.0",
                                  server_name="Survival", author=actor(), at=AT, edited_at=None, archived=False,
                                  text="se cae", error="Traza", previous=[SimpleNamespace(text="antes")], rev=2)
    fields.update(changes)
    return SimpleNamespace(**fields)


def notes_note() -> list[str]:
    return [render("notes/_note.html", found=note(), oob=True, actor=actor()),
            render("notes/_note.html", found=note(archived=True), actor=actor(operator=True))]


def notes_dialog() -> list[str]:
    limits = SimpleNamespace(limit=65536, head=32768, tail=32768, mask=["x"])
    new = SimpleNamespace(build_number=None, project_id="P1", version_id="v1", version_number="1.0")
    servers = [SimpleNamespace(id="S1", name="Survival")]
    return [render("notes/_dialog.html", found=None, target=new, key="k", draft="d1", bundle_id="B1", about="Iris",
                   servers=servers, error_limits=limits),
            render("notes/_dialog.html", found=note(), target=None, key=None, draft="d2", bundle_id="B1",
                   about="Iris", servers=[], error_limits=limits)]


def knowledge_exists() -> list[str]:
    issue = SimpleNamespace(id="I1", summary="pantalla negra", status="suspected")
    widen = SimpleNamespace(game_version="1.21.4", likely=False, text="Quizás.")
    return [render("knowledge/_exists.html", issue=issue, bundle_id="B1", note_ids=["n1", "n2"], widen=widen,
                   can_widen=False)]


def knowledge_edit() -> list[str]:
    from tests.test_web_knowledge import HTMX, base_setup, issue

    client, _ = base_setup([issue()])
    return [client.get("/conocimiento/6ae40b7c8901bede28d46601/editar", headers=HTMX).text]


def settings() -> list[str]:
    from tests._actors import EDITOR
    from tests.test_web_base import client

    return [main_of(client(EDITOR).get("/ajustes").text)]


def jobs_table() -> list[str]:
    return [render("activity/_jobs_table.html", jobs=[], server_names={})]


def audit() -> list[str]:
    from tests._actors import OPERATOR
    from tests.test_web_activity import event, setup

    client, _, log, _ = setup(OPERATOR)
    empty = main_of(client.get("/audit", params={"actor": "x"}).text)
    log.events = [event(details={})]
    return [empty, main_of(client.get("/audit").text)]


def knowledge_entry() -> list[str]:
    from tests.test_web_knowledge import backing, base_setup, issue

    client, _ = base_setup([issue(note_ids=["6ae40b7c8901bede28d46699"])], [backing(archived=True)])
    return [main_of(client.get("/conocimiento/6ae40b7c8901bede28d46601").text)]


RENDERS: dict[str, Callable[[], list[str]]] = {
    "settings.html": settings, "_onboarding.html": onboarding, "_my_jobs.html": my_jobs,
    "activity/_job_row.html": job_row, "notes/_note.html": notes_note, "notes/_dialog.html": notes_dialog,
    "knowledge/_exists.html": knowledge_exists, "knowledge/_edit_dialog.html": knowledge_edit,
    "activity/_jobs_table.html": jobs_table, "activity/audit.html": audit, "knowledge/entry.html": knowledge_entry,
}


# --- The hooks, frozen ---------------------------------------------------------------------------------------

HOOK = re.compile(r"""\s((?:id|hx-[\w-]+|aria-labelledby|aria-controls|data-[\w-]+))(?:=("[^"]*"|'[^']*'))?(?=[\s>/])""")
OBJECT_ID = re.compile(r"\b[0-9a-f]{24}\b")


def hooks(html: str) -> set[str]:
    """Each `name=value` of the attributes htmx and app.js read, in every tag; an object id reads `ID` (the
    fixtures make new ones)."""
    found = set()
    for tag in re.findall(r"<[a-zA-Z][^<>]*>", html):
        for name, value in HOOK.findall(tag):
            found.add(OBJECT_ID.sub("ID", f"{name}={(value or '""').strip(chr(34) + chr(39))}"))
    return found


# As they rendered before the batch (2026-12-03, at 520bab3).
WHEN = {"data-when=", "data-when-exact=", "data-when-toggle="}
FROZEN: dict[str, set[str]] = {
    "_my_jobs.html": WHEN | {"data-day=el ", "data-job=ID", "data-relative=", "data-when-article=",
                             "hx-get=/trabajos/mios?lista=1", "hx-swap-oob=true", "hx-swap=outerHTML",
                             "hx-trigger=every 3s", "id=my-jobs-count", "id=my-jobs-list"},
    "_onboarding.html": {"data-onboarding="},
    "activity/_job_row.html": {"data-absolute=", "data-job=ID", "data-when=", "hx-get=/jobs/ID/row",
                               "hx-swap=outerHTML", "hx-trigger=every 2s", "id=job-ID"},
    "activity/_jobs_table.html": set(),
    "activity/audit.html": {"data-absolute=", "data-audit=ID", "data-more=", "data-prominent=", "data-when=",
                            "hx-get=/audit", "hx-push-url=true", "hx-select=#audit-list", "hx-swap=outerHTML",
                            "hx-target=#audit-list", "hx-trigger=change", "id=audit-list", "id=audit-targets",
                            "id=diag-days", "id=event-ID", "id=event-ids-ID", "id=f-action", "id=f-actor",
                            "id=f-desde", "id=f-hasta", "id=f-target", "id=main"},
    "knowledge/_edit_dialog.html": {"aria-labelledby=edit-issue-title", "data-autoopen=", "data-dialog-close=",
                                    "data-prominent=", "hx-post=/conocimiento/ID/editar", "id=edit-issue-title"},
    "knowledge/_exists.html": {"aria-labelledby=exists-dialog-title", "data-autoopen=", "data-dialog-close=",
                               "data-prominent=", "hx-post=/conocimiento/I1/sumarse", "hx-swap=innerHTML",
                               "hx-target=#note-dialog", "id=exists-dialog-title"},
    "knowledge/entry.html": {"aria-labelledby=entry-notes", "aria-labelledby=entry-sides", "hx-disabled-elt=this",
                             "hx-get=/conocimiento/ID/editar", "hx-post=/conocimiento/ID/retirar",
                             "hx-swap=innerHTML", "hx-target=#note-dialog", "id=entry-notes", "id=entry-sides",
                             "id=main"},
    "notes/_dialog.html": {"aria-labelledby=note-dialog-title", "data-autoopen=", "data-dialog-close=",
                           "data-draft=d1", "data-draft=d2", "data-error-cut=", "data-error-head=32768",
                           "data-error-limit=65536", 'data-error-mask=["x"]', "data-error-over=",
                           "data-error-tail=32768", "data-prominent=", "hx-post=/modpacks/B1/notas",
                           "hx-post=/notas/ID", "hx-swap=innerHTML", "hx-target=#note-dialog",
                           "id=note-dialog-title"},
    "notes/_note.html": WHEN | {"data-note=", "hx-disabled-elt=this", "hx-get=/notas/ID/editar",
                                "hx-post=/notas/ID/archivar", "hx-swap-oob=outerHTML", "hx-swap=innerHTML",
                                "hx-swap=none", "hx-target=#note-dialog", "id=note-ID"},
    "settings.html": {"data-prominent=", "id=accent-legend", "id=dates-hint", "id=dates-legend", "id=main",
                      "id=settings-hint", "id=tech-hint", "id=tech-legend"},
}


def test_the_hook_reader_sees_a_bare_and_a_valued_attribute() -> None:
    assert hooks('<dialog data-autoopen aria-labelledby="t" class="x">') == {"data-autoopen=", "aria-labelledby=t"}
    assert hooks('<dialog data-autoopen="" aria-labelledby="t">') == {"data-autoopen=", "aria-labelledby=t"}
    assert hooks(f'<li id="job-{"a" * 24}" hx-swap-oob=\'true\'>') == {"id=job-ID", "hx-swap-oob=true"}


@pytest.mark.parametrize("name", sorted(RENDERS))
def test_the_batch_keeps_every_id_and_htmx_hook(name: str) -> None:
    found = set().union(*(hooks(html) for html in RENDERS[name]()))
    assert found == FROZEN[name], (sorted(found - FROZEN[name]), sorted(FROZEN[name] - found))


def test_the_freeze_sees_a_lost_id() -> None:
    html = notes_note()[0]
    assert hooks(html.replace('id="note-', 'data-x="note-', 1)) != hooks(html)


# --- The boxes, in their macros ------------------------------------------------------------------------------

PANEL_FRAME = {"divide-y", "divide-line-soft", "rounded-xl", "border", "border-line", "bg-raised"}


def test_no_box_of_the_batch_is_written_by_hand() -> None:
    from tests.test_visual_round_cards import HAND_CARD_BASELINE

    assert not set(BATCH_A) & set(hand_cards())
    assert not set(BATCH_A) & set(HAND_CARD_BASELINE), "las claves de la tanda A salen de HAND_CARD_BASELINE"


def test_no_empty_state_of_the_batch_lacks_its_macro_or_its_step() -> None:
    from tests.test_visual_round_empty import EMPTY_BASELINE

    assert not set(BATCH_A_EMPTY) & set(counted())
    assert not set(BATCH_A_EMPTY) & set(EMPTY_BASELINE), "las claves de la tanda A salen de EMPTY_BASELINE"


def opening(html: str, pattern: str) -> str:
    found = re.search(pattern, html)
    assert found, html[:800]
    return found.group(0)


def classes(tag: str) -> set[str]:
    found = re.search(r'class="([^"]*)"', tag)
    return set(found.group(1).split()) if found else set()


def test_the_settings_form_is_a_panel_that_posts_the_settings() -> None:
    form = opening(settings()[0], r"<form\b[^>]*>")
    assert 'method="post"' in form and 'action="/ajustes"' in form
    assert classes(form) == PANEL_FRAME, classes(form)


@pytest.mark.parametrize("case", [0, 1])
def test_the_guided_set_up_is_a_panel_that_keeps_its_title_and_steps(case: int) -> None:
    html = onboarding()[case]
    assert classes(opening(html, r"<section\b[^>]*data-onboarding[^>]*>")) == PANEL_FRAME
    if case == 0:
        # The title of the set-up in the panel's header, the steps under it.
        assert re.search(r"<h2\b[^>]*>Para terminar el alta \(1 de 3\)</h2>", html), html
        assert html.index("Para terminar el alta") < html.index("Build creado")
    else:
        assert "<h2" not in html and "Alta completa" in html and "<details" in html


def test_the_jobs_dropdown_is_the_popover_frame_with_its_list_inside() -> None:
    for html in my_jobs():
        frame = opening(html, r'<div id="my-jobs-list"[^>]*>')
        assert 'hx-get="/trabajos/mios?lista=1"' in frame and 'hx-swap="outerHTML"' in frame
        assert CARD_CLASSES | {"absolute", "z-20", "shadow-lg", "sm:w-80"} <= classes(frame), classes(frame)
        assert re.search(r'<div id="my-jobs-list"[^>]*>\s*<ul\b[^>]*class="[^"]*space-y-3', html), html
        assert '<ul id="my-jobs-list"' not in html


@pytest.mark.parametrize("case", [0, 1])
def test_a_job_row_is_a_panel_that_still_replaces_itself(case: int) -> None:
    html = job_row()[case]
    frame = opening(html, r'<div id="job-[0-9a-f]{24}"[^>]*>')
    assert "data-job=" in frame and classes(frame) == PANEL_FRAME, frame
    assert ('hx-swap="outerHTML"' in frame) == (case == 0)


def test_a_note_is_a_panel_article_that_swaps_out_of_band() -> None:
    oob, plain = notes_note()
    frame = opening(oob, r'<article id="note-[0-9a-f]{24}"[^>]*>')
    assert "data-note" in frame and 'hx-swap-oob="outerHTML"' in frame and classes(frame) == PANEL_FRAME
    assert "hx-swap-oob" not in opening(plain, r"<article\b[^>]*>")


@pytest.mark.parametrize("name", ["notes/_dialog.html", "knowledge/_exists.html", "knowledge/_edit_dialog.html"])
def test_each_dialog_of_the_batch_is_a_medium_scrolling_dialog_frame(name: str) -> None:
    from tests.test_visual_round_cards import render as render_macro

    expected = frame_classes(render_macro('{% call ui.dialog_frame(None, width="medium", scroll=True) %}'
                                          '{% endcall %}'), "dialog")
    for html in RENDERS[name]():
        frame = opening(html, r"<dialog\b[^>]*>")
        assert "data-autoopen" in frame and "aria-labelledby=" in frame
        assert classes(frame) == expected, classes(frame) ^ expected


# --- The empty states ----------------------------------------------------------------------------------------

def chip_then(html: str, icon: str, sentence: str) -> None:
    """The empty state of `ui.empty`: the icon in its chip, then the sentence."""
    assert re.search(r'<span class="[^"]*bg-accent-soft[^"]*">\s*<svg[^>]*>\s*<use href="[^"]*#' + icon, html), html
    assert html.index("#" + icon) < html.index(sentence)


def test_no_job_yet_says_where_jobs_start() -> None:
    html = jobs_table()[0]
    chip_then(html, "list-checks", "Todavía no hay trabajos.")
    assert re.search(r'<a href="/servers"[^>]*>Ver los servidores <span aria-hidden="true">→</span></a>', html), html
    assert "data-prominent" not in html, "un vacío no suma un destacado (REQ-14)"


def test_an_entry_without_notes_leads_to_the_modpack_it_was_seen_in() -> None:
    from tests.test_web_modpacks import BUNDLE_ID

    html = knowledge_entry()[0]
    notes = html[html.index('id="entry-notes"'):]
    chip_then(notes, "book-open", "Sin notas vigentes.")
    assert re.search(rf'<a href="/modpacks/{BUNDLE_ID}"[^>]*>Ir al modpack</a>', notes), notes


def test_an_entry_seen_only_in_deleted_packs_has_no_step_to_offer() -> None:
    from tests.test_web_knowledge import backing, base_setup, issue

    client, _ = base_setup([issue(note_ids=["6ae40b7c8901bede28d46699"], seen_in=["6ae40b7c8901bede28d46600"])],
                           [backing(archived=True)])
    notes = main_of(client.get("/conocimiento/6ae40b7c8901bede28d46601").text).split('id="entry-notes"')[1]
    assert "Sin notas vigentes." in notes and "Ir al modpack" not in notes


def test_the_audit_filter_with_no_event_is_excused_with_its_reason() -> None:
    """The filters right above it say what to change, each option with its count, and «Limpiar» is beside
    «Filtrar»: a step in the empty state would repeat them."""
    assert any(key == "activity/audit.html" and "No hay eventos con ese filtro." in piece
               for key, piece in EMPTY_WITHOUT_ACTION)
    html = audit()[0]
    chip_then(html, "scroll-text", "No hay eventos con ese filtro.")


def test_an_event_without_details_says_so_as_a_datum_of_its_card() -> None:
    """«Sin detalles.» is what one event holds, inside its open card, as «Sin modpack» in a cell: not an empty
    state of a page or a list, so no chip nor step."""
    html = audit()[1]
    assert re.search(r'<span class="[^"]*text-muted[^"]*">Sin detalles\.</span>', html), html
    assert '<p class="text-muted">Sin detalles.</p>' not in html
