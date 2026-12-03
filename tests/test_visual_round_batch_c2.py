"""The visual round's batch C2 (plan 2026-12-02-ronda-visual, task 11; d-7985ee-00aefe, d-7985ee-00fa04,
d-7985ee-4a33c9): the server's page and «Marcar como sospechoso». Its seven boxes go to `ui.panel` and
`ui.dialog_frame` and its two empty states to `ui.empty` with their next step, and only the frame changes:
F4 redesigns these screens, so the order, the content, the titles (still `ui.section`'s) and every hook stay
(«Con F4»). The ids, the htmx targets and swaps, `aria-labelledby` and every `data-` attribute are frozen
here, per template, as they rendered before the batch."""
import re
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Callable

import pytest

from tests.test_visual_round_batch_a import PANEL_FRAME, classes, hooks, main_of, opening, render
from tests.test_visual_round_cards import frame_classes, hand_cards
from tests.test_visual_round_cards import render as render_macro
from tests.test_visual_round_empty import counted

BATCH_C2 = ("servers/detail.html", "servers/_update.html", "servers/_link_confirm.html",
            "knowledge/_mark_dialog.html")
AT = datetime(2026, 10, 27, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def reset_overrides() -> Any:
    yield
    import main
    from tests.test_web_servers import PROVIDERS

    for name in PROVIDERS:
        getattr(main.container, name).reset_override()


# --- What each template renders, in the cases that draw its box -------------------------------------------------

def page(actor_is_operator: bool = False, **changes: Any) -> str:
    """The server's page, `<main>` only, with the fakes of tests/test_web_servers.py changed as named
    (`ptero_scan`, `ptero_comparison`, `ptero_server`, `jobs_state`, `jobs_installed`)."""
    from tests._actors import EDITOR, OPERATOR
    from tests.test_web_servers import SERVER_ID, setup

    client, fakes = setup(OPERATOR if actor_is_operator else EDITOR)
    for name, value in changes.items():
        holder, attribute = name.split("_", 1)
        setattr(getattr(fakes, holder), attribute, value)
    return main_of(client.get(f"/servers/{SERVER_ID}").text)


def nothing_to_import() -> Any:
    from src.library.scan import Comparison
    from tests.test_web_servers import scan_file

    return Comparison(matching=[scan_file("/mods/sodium.jar", "P1")], different_version=[], missing=[],
                      extra=[scan_file("/mods/sodium-2.jar", "P1")], unknown=[])


def failed_rollback_state() -> Any:
    from src.model.jobs import RollbackState
    from tests.test_web_servers import reverted_with_a

    failed, done_a = reverted_with_a()
    return RollbackState(update=failed, allowed=["B"], reverted_with_a=done_a)


def detail() -> list[str]:
    from tests.test_web_servers import server

    return [page(), page(True), page(True, ptero_scan=None, ptero_comparison=None),
            page(True, ptero_comparison=nothing_to_import()), page(True, jobs_state=failed_rollback_state()),
            page(ptero_server=server(bundle_id=None), ptero_comparison=None)]


def actor(operator: bool) -> SimpleNamespace:
    return SimpleNamespace(iss="i", sub="s", name="Ana", is_operator=operator)


def update(operator: bool, rollback: Any = None, linked: bool = True) -> str:
    builds = [SimpleNamespace(number=3, test=True, name="prueba"), SimpleNamespace(number=2, test=False, name=None)]
    return render("servers/_update.html", server_id="S1", server=SimpleNamespace(name="Survival"),
                  bundle=SimpleNamespace(id="B1", recommended_build=2, latest_build=3) if linked else None,
                  builds=builds if linked else [], rollback=rollback, actor=actor(operator))


def job_end(**changes: Any) -> SimpleNamespace:
    fields: dict[str, Any] = dict(id="U1", error="server stopped", finished_at=AT, created_at=AT, payload={})
    fields.update(changes)
    return SimpleNamespace(**fields)


def update_box() -> list[str]:
    after_a = SimpleNamespace(update=job_end(), reverted_with_a=job_end(), failed_b=job_end(error="x"),
                              allowed=["B"], last_failed=None)
    both = SimpleNamespace(update=job_end(), reverted_with_a=None, failed_b=None, allowed=["A", "B"],
                           last_failed=job_end(payload={"mode": "A"}))
    return [update(True), update(True, after_a), update(False, after_a), update(True, both), update(False, both),
            update(False, linked=False)]


def link_confirm() -> list[str]:
    leaving = SimpleNamespace(server="Survival", pack="Pack Uno", origins=4)
    bare = SimpleNamespace(server="Survival", pack=None, origins=0)
    return [render("servers/_link_confirm.html", server_id="S1", bundle_id="", change=leaving),
            render("servers/_link_confirm.html", server_id="S1", bundle_id="B2", change=bare)]


def mark_dialog() -> list[str]:
    others = [SimpleNamespace(project_id="P2", title="Sodium", version_number="0.6.0")]
    notes = [SimpleNamespace(id="n1", build_number=2, verdict="fails", text="se cae")]
    common: dict[str, Any] = dict(draft="d1", bundle_id="B1", title="Iris", key="k1", de=1, a=2, mod="P1",
                                  others=others, game_version="1.21.1", loader="fabric")
    return [render("knowledge/_mark_dialog.html", arrived="1.0", notes=notes, **common),
            render("knowledge/_mark_dialog.html", arrived=None, notes=[], **common)]


RENDERS: dict[str, Callable[[], list[str]]] = {
    "servers/detail.html": detail, "servers/_update.html": update_box, "servers/_link_confirm.html": link_confirm,
    "knowledge/_mark_dialog.html": mark_dialog,
}


# --- The hooks, frozen ---------------------------------------------------------------------------------------

# As they rendered before the batch (2026-12-03, at 37a50a4).
WHEN = {"data-day=el ", "data-relative=", "data-when-article=", "data-when-exact=", "data-when-toggle=",
        "data-when="}
UPDATE_HOOKS = {"aria-labelledby=update-dialog-direct-title", "data-dialog-close=",
                "data-dialog-open=update-dialog-direct", "data-first-load=", "hx-disabled-elt=this",
                "hx-include=#simulate-build", "hx-include=this", "hx-indicator=#update-preview", "hx-swap=innerHTML",
                "hx-target=#install-job", "hx-target=#update-preview", "hx-target=this", "hx-trigger=change",
                "hx-trigger=intersect once", "id=simulate-build", "id=update-dialog-direct",
                "id=update-dialog-direct-build", "id=update-dialog-direct-confirm", "id=update-dialog-direct-title",
                "id=update-preview"}
FROZEN: dict[str, set[str]] = {
    "knowledge/_mark_dialog.html": {"aria-labelledby=mark-dialog-title", "data-autoopen=", "data-dialog-close=",
                                    "data-draft=d1", "data-prominent=", "hx-post=/modpacks/B1/conocimiento",
                                    "hx-swap=innerHTML", "hx-target=#note-dialog", "id=mark-dialog-title"},
    "servers/_link_confirm.html": {"aria-labelledby=link-confirm-title", "data-autoopen=", "data-dialog-close=",
                                   "hx-put=/servers/S1/bundle", "id=link-confirm-title"},
    "servers/_update.html": WHEN | UPDATE_HOOKS | {
        "aria-labelledby=rollback-dialog-U1-title", "data-dialog-open=rollback-dialog-U1",
        "hx-confirm=¿Restaurar el respaldo?", "hx-confirm=¿Volver al build anterior?",
        "hx-get=/servers/S1/update/preview", "hx-get=/servers/S1/update/preview?build=2",
        "hx-post=/servers/S1/rollback", "hx-post=/servers/S1/update", "hx-post=/servers/S1/update/preview",
        "id=rollback-dialog-U1", "id=rollback-dialog-U1-confirm", "id=rollback-dialog-U1-title"},
    "servers/detail.html": WHEN | UPDATE_HOOKS | {
        "aria-labelledby=rollback-dialog-ID-title", "data-category=different_version", "data-category=extra",
        "data-category=matching", "data-category=missing", "data-category=unknown",
        "data-dialog-open=rollback-dialog-ID", "data-help=", "data-label=Archivo", "data-label=Detalle",
        "data-label=Estado", "data-label=Mod", "data-mod-link=", "data-onboarding=", "data-prominent=",
        "data-reveal=", "hx-disinherit=*", "hx-get=/mods/P1/panel", "hx-get=/mods/P2/panel",
        "hx-get=/mods/P3/panel", "hx-get=/mods/P4/panel", "hx-get=/servers/ID", "hx-get=/servers/ID/update/preview",
        "hx-get=/servers/ID/update/preview?build=2", "hx-post=/servers/ID/import",
        "hx-post=/servers/ID/modpack/borrador", "hx-post=/servers/ID/refresh", "hx-post=/servers/ID/rollback",
        "hx-post=/servers/ID/scan", "hx-post=/servers/ID/update", "hx-post=/servers/ID/update/preview",
        "hx-preserve=", "hx-put=/servers/ID/bundle", "hx-select=#server-main", "hx-swap=outerHTML",
        "hx-target=#import-job", "hx-target=#mod-drawer-body", "hx-target=#new-modpack", "hx-target=#scan-job",
        "hx-trigger=job-finished from:body", "id=comparacion", "id=compare", "id=escaneo", "id=import-job",
        "id=import-result", "id=importar", "id=instalar", "id=install-job", "id=link-bundle",
        "id=link-bundle-form", "id=link-dialog", "id=main", "id=modpack", "id=modpack-link", "id=new-modpack",
        "id=new-modpack-loader", "id=new-modpack-name", "id=new-modpack-version", "id=rollback-dialog-ID",
        "id=rollback-dialog-ID-confirm", "id=rollback-dialog-ID-title", "id=scan-job", "id=server-main",
        "id=server-summary"},
}


@pytest.mark.parametrize("name", sorted(RENDERS))
def test_the_batch_keeps_every_id_and_htmx_hook(name: str) -> None:
    found = set().union(*(hooks(html) for html in RENDERS[name]()))
    assert found == FROZEN[name], (sorted(found - FROZEN[name]), sorted(FROZEN[name] - found))


def test_the_freeze_sees_a_lost_id() -> None:
    html = detail()[0]
    assert hooks(html.replace('id="server-summary"', 'data-x="server-summary"', 1)) != hooks(html)


# --- The boxes, in their macros ------------------------------------------------------------------------------

SECTIONS = ("modpack", "escaneo", "comparacion", "instalar", "importar")
BOXED = ("modpack", "escaneo", "instalar", "importar")


def test_no_box_of_the_batch_is_written_by_hand() -> None:
    from tests.test_visual_round_cards import HAND_CARD_BASELINE

    assert not set(BATCH_C2) & set(hand_cards())
    assert not set(BATCH_C2) & set(HAND_CARD_BASELINE), "las claves de la tanda C2 salen de HAND_CARD_BASELINE"


def test_no_empty_state_of_the_batch_lacks_its_macro_or_its_step() -> None:
    from tests.test_visual_round_empty import EMPTY_BASELINE

    assert not set(BATCH_C2) & set(counted())
    assert not set(BATCH_C2) & set(EMPTY_BASELINE), "las claves de la tanda C2 salen de EMPTY_BASELINE"


def section(html: str, name: str) -> str:
    """One section of the server's page, from its id to the next section's (the last, to the end)."""
    start = html.index(f'id="{name}"')
    following = [html.index(f'id="{other}"') for other in SECTIONS if html.index(f'id="{other}"') > start]
    return html[start:min(following, default=len(html))]


def first_box(html: str) -> str:
    for tag in re.findall(r"<[a-z]+\b[^<>]*>", html):
        if {"rounded-xl", "border", "bg-raised"} <= classes(tag):
            return str(tag)
    raise AssertionError(html[:800])


@pytest.mark.parametrize("case", range(6))
def test_the_summary_line_is_a_panel_that_keeps_its_id_its_line_and_no_state_edge(case: int) -> None:
    """Only the frame (F4 redesigns the page): the line keeps its own padding and its state badge at its end, so
    no state edge, which would put the badge in a header above the line."""
    html = detail()[case]
    frame = opening(html, r'<div id="server-summary"[^>]*>')
    assert classes(frame) == PANEL_FRAME, classes(frame)
    line = html[html.index(frame) + len(frame):]
    assert re.match(r'\s*<div class="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm">', line), line[:300]
    assert "border-l-[3px]" not in html


@pytest.mark.parametrize("case", range(6))
def test_each_section_box_is_a_panel_under_its_section_title(case: int) -> None:
    """The titles stay `ui.section`'s, above the panel (no title moves into the panel's header, «Con F4»)."""
    html = detail()[case]
    for name in BOXED:
        part = section(html, name)
        box = first_box(part)
        assert classes(box) == PANEL_FRAME, (name, classes(box))
        assert part.index("<h2") < part.index(box), name
        assert "<h2" not in part[part.index(box):part.index(box) + 400], name


def test_the_install_box_is_a_panel_on_its_own() -> None:
    for html in update_box():
        frame = opening(html, r"<div\b[^>]*>")
        assert classes(frame) == PANEL_FRAME, classes(frame)
        assert re.match(r'\s*<div class="p-4">\s*<div class="space-y-3 text-sm">',
                        html[html.index(frame) + len(frame):]), html[:600]


def test_no_scan_is_an_empty_state_whose_step_is_the_scan() -> None:
    from tests.test_visual_round_batch_a import chip_then
    from tests.test_web_servers import SERVER_ID

    part = section(detail()[2], "escaneo")
    chip_then(part, "search", "Sin escaneo: usa «Escanear ahora».")
    button = re.search(rf'<button\b[^>]*hx-post="/servers/{SERVER_ID}/scan"[^>]*>Escanear ahora</button>', part)
    assert button and 'hx-target="#scan-job"' in button.group(0), part
    assert part.index("Sin escaneo") < button.start() < part.index('id="scan-job"')
    assert "data-prominent" not in button.group(0), "un vacío no suma un destacado (REQ-14)"


def test_nothing_to_import_is_an_empty_state_with_the_import_disabled_for_its_reason() -> None:
    from tests.test_visual_round_batch_a import chip_then

    part = section(detail()[3], "importar")
    chip_then(part, "package", "No hay nada que importar: el modpack ya explica todos los archivos del último escaneo.")
    button = re.search(r'<button\b[^>]*>Importar los mods</button>', part)
    assert button and 'disabled title="no hay nada que importar"' in button.group(0), part
    assert part.index("No hay nada que importar") < button.start() < part.index('id="import-result"')
    assert part.count("Importar los mods</button>") == 1


@pytest.mark.parametrize(("name", "width", "scroll"), [("servers/_link_confirm.html", "narrow", False),
                                                        ("knowledge/_mark_dialog.html", "medium", True)])
def test_each_dialog_of_the_batch_is_its_dialog_frame(name: str, width: str, scroll: bool) -> None:
    expected = frame_classes(render_macro(f'{{% call ui.dialog_frame(None, width="{width}", scroll={scroll}) %}}'
                                          '{% endcall %}'), "dialog")
    for html in RENDERS[name]():
        frame = opening(html, r"<dialog\b[^>]*>")
        assert "data-autoopen" in frame and "aria-labelledby=" in frame
        assert classes(frame) == expected, classes(frame) ^ expected
