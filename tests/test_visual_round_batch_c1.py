"""The visual round's batch C1 (plan 2026-12-02-ronda-visual, task 10; d-7985ee-00aefe, d-7985ee-00fa04,
d-7985ee-4a33c9): the modpack's page and deciding a build. Its ten boxes go to `ui.panel` and `ui.dialog_frame`
and its empty states to `ui.empty` with their next step, and **only the frame** changes (the plan's «Con F4»):
the same order, the same content, the same ids, no title moved into a card's header. Nothing htmx or app.js
reads changes on the way: the ids, the htmx targets and swaps, `aria-labelledby` and every `data-` attribute
are frozen here, per template, as they rendered before the batch."""
import re
from datetime import datetime, timezone
from html import unescape
from types import SimpleNamespace
from typing import Any, Callable

import pytest

from tests.test_visual_round_batch_a import classes, hooks, main_of, opening
from tests.test_visual_round_cards import frame_classes, hand_cards
from tests.test_visual_round_cards import render as render_macro
from tests.test_visual_round_empty import counted

BATCH_C1 = ("modpacks/detail.html", "modpacks/_mods.html", "modpacks/_pending.html", "modpacks/_changes.html",
            "modpacks/_channels.html", "modpacks/_bridges.html", "modpacks/_suggestions.html",
            "modpacks/_via_tab.html", "modpacks/_decide_dialog.html")
OVERRIDDEN = ("modpackService", "modrinthService", "updateCheckService", "pterodactylService", "jobService",
              "noteService", "knowledgeService")
PANEL_FRAME = {"divide-y", "divide-line-soft", "rounded-xl", "border", "border-line", "bg-raised"}
NEXT_COLUMN = '<div class="min-w-0 space-y-6 xl:col-start-3'


@pytest.fixture(autouse=True)
def reset_overrides() -> Any:
    yield
    import main

    for name in OVERRIDDEN:
        getattr(main.container, name).reset_override()


def render(name: str, **context: Any) -> str:
    from src.web import templates as web_templates

    return web_templates.env.get_template(name).render(**context)


# --- What each template renders, in the cases that draw its box -------------------------------------------------

def page(actor: Any = None, vista: str = "todos", prepare: Callable[[Any, Any], None] = lambda modpack, ptero: None
         ) -> str:
    from tests._actors import EDITOR
    from tests.test_web_modpacks import BUNDLE_ID, setup_all

    client, modpack, _, _, ptero = setup_all(actor or EDITOR)
    prepare(modpack, ptero)
    response = client.get(f"/modpacks/{BUNDLE_ID}", params={"vista": vista})
    assert response.status_code == 200, response.text[:500]
    return main_of(response.text)


def mods_part(html: str) -> str:
    """The #mods fragment of the page, up to the side column that follows it."""
    return html[html.index('<div id="mods"'):html.index(NEXT_COLUMN)]


def bridged(modpack: Any, **update: Any) -> None:
    from src.model.utils import MinecraftLoaders

    modpack.bundle = modpack.bundle.model_copy(update={"loader": MinecraftLoaders.neoforge,
                                                       "secondary_loaders": ["connector"], **update})


def linked(modpack: Any, ptero: Any) -> None:
    from src.model.pterodactyl import PterodactylServer
    from tests.test_web_modpacks import BUNDLE_ID

    bridged(modpack)
    ptero.servers = [
        PterodactylServer.model_construct(id="srv1", name="Survival", bundle_id=str(BUNDLE_ID), is_suspended=False,
                                          status=None),
        PterodactylServer.model_construct(id="srv2", name="Creativo", bundle_id=str(BUNDLE_ID), is_suspended=True,
                                          status=None),
        PterodactylServer.model_construct(id="srv3", name="Libre", bundle_id=None, is_suspended=False, status=None)]


def bare(modpack: Any, ptero: Any) -> None:
    modpack.bundle = modpack.bundle.model_copy(update={"projects": [], "local_files": []})
    modpack.rows = []


def detail() -> list[str]:
    from tests._actors import OPERATOR

    return [page(OPERATOR, prepare=linked), page(prepare=bare)]


def mods() -> list[str]:
    from src.library.resolution import Problem
    from tests.test_web_modpacks import entry, lock, resolution

    def problems(modpack: Any, ptero: Any) -> None:
        modpack.saved = resolution(lock(entry("P1"), entry("P2"), problems=[
            Problem(kind="no_file", project_id="P2", detail="v-P2 no tiene archivo")]))

    def resolved(modpack: Any, ptero: Any) -> None:
        modpack.saved = resolution(lock(entry("P1"), entry("P2")))

    return [mods_part(page()), mods_part(page(prepare=bare)), mods_part(page(vista="problemas", prepare=problems)),
            mods_part(page(vista="problemas", prepare=resolved))]


def pending() -> list[str]:
    from tests.test_web_modpacks import entry, lock, resolution

    def undecided(modpack: Any, ptero: Any) -> None:
        modpack.saved = resolution(lock(entry("P1"), entry("P2", "admin")))

    return [mods_part(page(vista="decidir", prepare=undecided))]


def suggestions() -> list[str]:
    from src.library.resolution import Suggestion
    from tests.test_web_modpacks import entry, lock, resolution

    def suggested(modpack: Any, ptero: Any) -> None:
        modpack.titles["P7"] = "Iris"
        modpack.saved = resolution(lock(entry("P1"), suggestions=[Suggestion(project_id="P7", requested_by=["P1"])]))

    def none(modpack: Any, ptero: Any) -> None:
        modpack.saved = resolution(lock(entry("P1")))

    return [mods_part(page(vista="sugerencias", prepare=suggested)),
            mods_part(page(vista="sugerencias", prepare=none))]


def via_tab() -> list[str]:
    from tests.test_web_modpacks import row

    def through(modpack: Any, ptero: Any) -> None:
        bridged(modpack, native_only=["P2"])
        modpack.via_back = {"P2"}
        modpack.rows = [row("P1", "Sodium", via="connector", native="alcanza"),
                        row("P3", "Iris", via="connector", native=None)]

    def none(modpack: Any, ptero: Any) -> None:
        bridged(modpack)

    return [mods_part(page(vista="puente", prepare=through)), mods_part(page(vista="puente", prepare=none))]


def channels() -> list[str]:
    from tests.test_web_modpacks import BUNDLE_ID, bundle

    return [render("modpacks/_channels.html", bundle_id=str(BUNDLE_ID), bundle=bundle(),
                   channel_names=["release", "beta", "alpha"])]


def bridges() -> list[str]:
    from src.library.bridges import bridges_for
    from src.model.utils import MinecraftLoaders
    from tests.test_web_modpacks import BUNDLE_ID, bundle

    pack = bundle().model_copy(update={"loader": MinecraftLoaders.neoforge, "secondary_loaders": ["connector"]})
    offered = bridges_for("neoforge", "1.21.1")
    assert offered
    return [render("modpacks/_bridges.html", bundle_id=str(BUNDLE_ID), bundle=pack, bridges=offered,
                   bridges_idle=["Kilt"], bridges_oob=True),
            render("modpacks/_bridges.html", bundle_id=str(BUNDLE_ID), bundle=pack, bridges=[],
                   bridges_idle=["Kilt"])]


def dialog_part(text: str) -> str:
    return text[:text.index("</dialog>") + len("</dialog>")]


def decide_dialog() -> list[str]:
    from src.library.resolution import Problem
    from src.exceptions import BuildBlocked
    from tests.test_web_modpacks import BUNDLE_ID, HTMX, entry, lock, setup

    client, modpack, modrinth = setup()
    modrinth.titles["P3"] = "Iris"
    modpack.blocked = BuildBlocked("bloqueado", lock(entry("P1"), entry("P3", "admin"), problems=[
        Problem(kind="no_file", project_id="P2", detail="v-P2 no tiene archivo")]), False)
    both = client.post(f"/modpacks/{BUNDLE_ID}/builds", headers=HTMX, data={"prueba": "1"}).text
    client, modpack, _ = setup()
    modpack.lock = lock(entry("P1"))
    ready = client.delete(f"/modpacks/{BUNDLE_ID}/pins/P1?contexto=dialogo", headers=HTMX).text
    return [dialog_part(both), dialog_part(ready)]


def changes() -> list[str]:
    from src.library.changes import Change, ChangeSet
    from src.services.modpack import ChangePreview
    from tests.test_web_modpacks import BUNDLE_ID

    preview = ChangePreview(
        changes=ChangeSet(added=[Change("P3", None, "v-new")], removed=[Change("P2", "v-p2", None)],
                          changed=[Change("P1", "v-old", "v-p1")], unchanged=4),
        changelogs={"v-p1": "## Arreglos", "v-new": None}, failed=set(), directions={"P1": "down"},
        notes={"P1": [SimpleNamespace(verdict="works", text="bien", server_name="Survival",
                                      at=datetime(2026, 10, 27, 12, 0, tzinfo=timezone.utc))]})
    titles = {"P1": "Sodium", "P2": "Lithium", "P3": "Iris"}
    return [render("modpacks/_changes.html", preview=preview, titles=titles, bundle_id=str(BUNDLE_ID), de=1, a=2),
            render("modpacks/_changes.html", preview=preview.model_copy(update={"directions": {}}), titles=titles,
                   updates_only=True)]


RENDERS: dict[str, Callable[[], list[str]]] = {
    "modpacks/detail.html": detail, "modpacks/_mods.html": mods, "modpacks/_pending.html": pending,
    "modpacks/_suggestions.html": suggestions, "modpacks/_via_tab.html": via_tab,
    "modpacks/_channels.html": channels, "modpacks/_bridges.html": bridges,
    "modpacks/_decide_dialog.html": decide_dialog, "modpacks/_changes.html": changes,
}


# --- The hooks, frozen ---------------------------------------------------------------------------------------

# As they rendered before the batch (2026-12-03, at 37a50a4).
FROZEN: dict[str, set[str]] = {
    'modpacks/_bridges.html': {
        'hx-post=/modpacks/ID/bridges', 'hx-swap-oob=true', 'hx-swap=outerHTML', 'hx-target=#bridges',
        'hx-trigger=change', 'id=bridges',
    },
    'modpacks/_changes.html': {
        'data-change-notes=', 'data-change=P1', 'data-change=P2', 'data-change=P3', 'data-downgrades=',
        'data-mod-link=', 'data-when-exact=', 'data-when-toggle=', 'data-when=',
        'hx-get=/modpacks/ID/conocimiento/marcar?de=1&amp;a=2&amp;mod=P1',
        'hx-get=/modpacks/ID/conocimiento/marcar?de=1&amp;a=2&amp;mod=P3', 'hx-get=/mods/P1/panel',
        'hx-get=/mods/P1/panel?pack=ID', 'hx-get=/mods/P2/panel?pack=ID', 'hx-get=/mods/P3/panel?pack=ID',
        'hx-swap=innerHTML', 'hx-target=#mod-drawer-body', 'hx-target=#note-dialog', 'id=changes',
    },
    'modpacks/_channels.html': {
        'hx-post=/modpacks/ID/channels', 'hx-swap=outerHTML', 'hx-target=#channels', 'hx-trigger=change',
        'id=channels',
    },
    'modpacks/_decide_dialog.html': {
        'aria-labelledby=decide-dialog-pending', 'aria-labelledby=decide-dialog-problems',
        'aria-labelledby=decide-dialog-title', 'data-autoopen=', 'data-dialog-close=', 'data-mod-link=',
        'data-notice-autoclose=', 'data-notice-close=', 'data-notice-tone=success', 'data-notice=',
        'data-problem=P2', 'data-prominent=', 'data-return-focus=build-create',
        'hx-confirm=¿Quitar Lithium del modpack?', 'hx-delete=/modpacks/ID/projects/P2?contexto=dialogo',
        'hx-disabled-elt=this', 'hx-get=/mods/P2/panel?pack=ID', 'hx-get=/mods/P3/panel?pack=ID',
        'hx-post=/modpacks/ID/builds', 'hx-swap=innerHTML', 'hx-swap=outerHTML', 'hx-target=#build-dialog',
        'hx-target=#builds', 'hx-target=#mod-drawer-body', 'hx-vals={"prueba": "1"}', 'id=build-decide-P3',
        'id=decide-dialog', 'id=decide-dialog-pending', 'id=decide-dialog-problems', 'id=decide-dialog-title',
    },
    'modpacks/_mods.html': {
        'data-day=el ', 'data-mod-filters=', 'data-mod-link=', 'data-pending-summary=', 'data-problem=P2',
        'data-project=P1', 'data-project=P2', 'data-prominent=', 'data-relative=', 'data-saved=',
        'data-tab=decidir', 'data-tab=problemas', 'data-tab=sugerencias', 'data-tab=todos', 'data-version-block=',
        'data-vista=problemas', 'data-vista=todos', 'data-when-article=', 'data-when-exact=', 'data-when-toggle=',
        'data-when=', 'hx-confirm=¿Quitar Lithium del modpack?', 'hx-confirm=¿Quitar la versión fijada de Sodium?',
        'hx-delete=/modpacks/ID/pins/P1', 'hx-delete=/modpacks/ID/projects/P2',
        'hx-delete=/modpacks/ID/projects/P2?contexto=problemas', 'hx-disabled-elt=this', 'hx-disinherit=*',
        'hx-get=/modpacks/ID', 'hx-get=/modpacks/ID/projects/P1/historia',
        'hx-get=/modpacks/ID/projects/P1/versions', 'hx-get=/modpacks/ID/projects/P2/historia',
        'hx-get=/modpacks/ID/projects/P2/versions', 'hx-get=/modpacks/ID?vista=decidir',
        'hx-get=/modpacks/ID?vista=problemas', 'hx-get=/modpacks/ID?vista=sugerencias',
        'hx-get=/modpacks/ID?vista=todos', 'hx-get=/mods/P1/panel?pack=ID', 'hx-get=/mods/P2/panel?pack=ID',
        'hx-post=/modpacks/ID/catalogo', 'hx-post=/modpacks/ID/channel-exceptions',
        'hx-post=/modpacks/ID/decisions', 'hx-post=/modpacks/ID/pins', 'hx-push-url=true',
        'hx-select-oob=#f-lado,#f-canal,#f-fijacion,#f-origen,#f-version,#mod-filters-clear', 'hx-select=#mods',
        'hx-select=#mods-list', 'hx-swap=innerHTML', 'hx-swap=none', 'hx-swap=outerHTML', 'hx-sync=this:replace',
        'hx-target=#mod-drawer-body', 'hx-target=#mods', 'hx-target=#mods-list', 'hx-target=#versions-P1',
        'hx-target=#versions-P2', 'hx-target=find div', 'hx-trigger=change',
        'hx-trigger=change, input changed delay:300ms from:find input[name=nombre]', 'hx-trigger=toggle once',
        'id=f-canal', 'id=f-fijacion', 'id=f-lado', 'id=f-nombre', 'id=f-origen', 'id=f-version',
        'id=mod-filters-clear', 'id=mod-row-P1', 'id=mod-row-P2', 'id=mods', 'id=mods-list', 'id=versions-P1',
        'id=versions-P2',
    },
    'modpacks/_pending.html': {
        'data-day=el ', 'data-mod-link=', 'data-pending-summary=', 'data-pending=P2', 'data-prominent=',
        'data-relative=', 'data-set-all=no', 'data-set-all=si', 'data-tab=decidir', 'data-tab=problemas',
        'data-tab=sugerencias', 'data-tab=todos', 'data-vista=decidir', 'data-when-article=', 'data-when-exact=',
        'data-when-toggle=', 'data-when=', 'hx-disabled-elt=this', 'hx-get=/modpacks/ID?vista=decidir',
        'hx-get=/modpacks/ID?vista=problemas', 'hx-get=/modpacks/ID?vista=sugerencias',
        'hx-get=/modpacks/ID?vista=todos', 'hx-get=/mods/P2/panel?pack=ID', 'hx-post=/modpacks/ID/catalogo',
        'hx-post=/modpacks/ID/decisions/bulk?vista=decidir', 'hx-push-url=true', 'hx-select=#mods',
        'hx-swap=innerHTML', 'hx-swap=none', 'hx-swap=outerHTML', 'hx-target=#mod-drawer-body', 'hx-target=#mods',
        'id=bulk-P2', 'id=mods',
    },
    'modpacks/_suggestions.html': {
        'data-day=el ', 'data-mod-link=', 'data-pending-summary=', 'data-relative=', 'data-tab=decidir',
        'data-tab=problemas', 'data-tab=sugerencias', 'data-tab=todos', 'data-vista=sugerencias',
        'data-when-article=', 'data-when-exact=', 'data-when-toggle=', 'data-when=', 'hx-disabled-elt=this',
        'hx-get=/modpacks/ID?vista=decidir', 'hx-get=/modpacks/ID?vista=problemas',
        'hx-get=/modpacks/ID?vista=sugerencias', 'hx-get=/modpacks/ID?vista=todos', 'hx-get=/mods/P1/panel?pack=ID',
        'hx-get=/mods/P7/panel?pack=ID', 'hx-post=/modpacks/ID/catalogo', 'hx-post=/modpacks/ID/projects',
        'hx-push-url=true', 'hx-select=#mods', 'hx-swap=innerHTML', 'hx-swap=none', 'hx-swap=outerHTML',
        'hx-target=#mod-drawer-body', 'hx-target=#mods', 'id=mods',
    },
    'modpacks/_via_tab.html': {
        'data-mod-link=', 'data-project=P1', 'data-project=P2', 'data-project=P3', 'data-tab=decidir',
        'data-tab=problemas', 'data-tab=puente', 'data-tab=sugerencias', 'data-tab=todos', 'data-vista=puente',
        'hx-disabled-elt=this', 'hx-get=/modpacks/ID?vista=decidir', 'hx-get=/modpacks/ID?vista=problemas',
        'hx-get=/modpacks/ID?vista=puente', 'hx-get=/modpacks/ID?vista=sugerencias',
        'hx-get=/modpacks/ID?vista=todos', 'hx-get=/mods/P1/panel?pack=ID', 'hx-get=/mods/P2/panel?pack=ID',
        'hx-get=/mods/P3/panel?pack=ID', 'hx-post=/modpacks/ID/catalogo', 'hx-post=/modpacks/ID/via',
        'hx-push-url=true', 'hx-select=#mods', 'hx-swap=innerHTML', 'hx-swap=none', 'hx-swap=outerHTML',
        'hx-target=#mod-drawer-body', 'hx-target=#mods', 'id=mods',
    },
    'modpacks/detail.html': {
        'data-build=1', 'data-build=2', 'data-help=', 'data-label=', 'data-label=Archivo', 'data-label=Build',
        'data-label=Tamaño', 'data-loading=Comparando…', 'data-mod-filters=', 'data-mod-link=', 'data-more=',
        'data-onboarding=', 'data-project=P1', 'data-project=P2', 'data-prominent=', 'data-saved=',
        'data-tab=decidir', 'data-tab=problemas', 'data-tab=puente', 'data-tab=sugerencias', 'data-tab=todos',
        'data-version-block=', 'data-vista=todos', 'data-when-exact=', 'data-when-toggle=', 'data-when=',
        'hx-confirm=¿Quitar Lithium del modpack?', 'hx-confirm=¿Quitar la versión fijada de Sodium?',
        'hx-delete=/modpacks/ID/pins/P1', 'hx-delete=/modpacks/ID/projects/P2', 'hx-disabled-elt=this',
        'hx-disinherit=*', 'hx-get=/modpacks/ID', 'hx-get=/modpacks/ID/builds',
        'hx-get=/modpacks/ID/builds/dialogo', 'hx-get=/modpacks/ID/projects/P1/historia',
        'hx-get=/modpacks/ID/projects/P1/versions', 'hx-get=/modpacks/ID/projects/P2/historia',
        'hx-get=/modpacks/ID/projects/P2/versions', 'hx-get=/modpacks/ID/search', 'hx-get=/modpacks/ID/trabajo',
        'hx-get=/modpacks/ID?vista=decidir', 'hx-get=/modpacks/ID?vista=problemas',
        'hx-get=/modpacks/ID?vista=puente', 'hx-get=/modpacks/ID?vista=sugerencias',
        'hx-get=/modpacks/ID?vista=todos', 'hx-get=/mods/P1/panel?pack=ID', 'hx-get=/mods/P2/panel?pack=ID',
        'hx-indicator=#search-loading', 'hx-post=/modpacks/ID/actualizaciones/buscar?abrir=1',
        'hx-post=/modpacks/ID/bridges', 'hx-post=/modpacks/ID/builds', 'hx-post=/modpacks/ID/builds/1/destacar',
        'hx-post=/modpacks/ID/builds/1/estable', 'hx-post=/modpacks/ID/builds/1/nombre',
        'hx-post=/modpacks/ID/builds/2/destacar', 'hx-post=/modpacks/ID/builds/2/estable',
        'hx-post=/modpacks/ID/builds/2/nombre', 'hx-post=/modpacks/ID/builds/2/recommend',
        'hx-post=/modpacks/ID/catalogo', 'hx-post=/modpacks/ID/channel-exceptions', 'hx-post=/modpacks/ID/channels',
        'hx-post=/modpacks/ID/decisions', 'hx-post=/modpacks/ID/pins', 'hx-post=/modpacks/ID/projects',
        'hx-post=/modpacks/ID/servidores', 'hx-push-url=true',
        'hx-select-oob=#f-lado,#f-canal,#f-fijacion,#f-origen,#f-version,#f-loader,#mod-filters-clear',
        'hx-select=#mods', 'hx-select=#mods-list', 'hx-select=#pack-main', 'hx-swap=innerHTML', 'hx-swap=none',
        'hx-swap=outerHTML', 'hx-sync=this:replace', 'hx-target=#bridges', 'hx-target=#builds',
        'hx-target=#channels', 'hx-target=#mod-drawer-body', 'hx-target=#mods', 'hx-target=#mods-list',
        'hx-target=#search-results', 'hx-target=#versions-P1', 'hx-target=#versions-P2', 'hx-target=find div',
        'hx-trigger=build-blocked from:body', 'hx-trigger=change',
        'hx-trigger=change, input changed delay:300ms from:find input[name=nombre]',
        'hx-trigger=input changed delay:300ms', 'hx-trigger=job-finished from:body, job-started from:body',
        'hx-trigger=job-started from:body', 'hx-trigger=toggle once', 'hx-vals={"estado": "si"}',
        'hx-vals={&#34;estado&#34;: &#34;si&#34;}', 'hx-vals={&#34;prueba&#34;: &#34;1&#34;}', 'id=add-ref',
        'id=add-ref-form', 'id=bridge-dialog', 'id=bridges', 'id=bridges-section', 'id=build-create',
        'id=build-dialog', 'id=builds', 'id=builds-section', 'id=channels', 'id=channels-section', 'id=compare-a',
        'id=compare-de', 'id=f-canal', 'id=f-fijacion', 'id=f-lado', 'id=f-loader', 'id=f-nombre', 'id=f-origen',
        'id=f-version', 'id=import-section', 'id=job-banner', 'id=link-server', 'id=link-server-form',
        'id=local-file-1', 'id=local-files', 'id=local-files-section', 'id=main', 'id=mod-filters-clear',
        'id=mod-row-P1', 'id=mod-row-P2', 'id=mods', 'id=mods-list', 'id=mods-section', 'id=pack-main',
        'id=pin-dialog', 'id=search-loading', 'id=search-q', 'id=search-results', 'id=servers-section',
        'id=versions-P1', 'id=versions-P2',
    },
}


def decoded(found: set[str]) -> set[str]:
    """A hook as htmx reads it: the browser decodes the attribute's entities, so `hx-vals='{"prueba": "1"}'`
    and the `hx-vals="{&#34;prueba&#34;: &#34;1&#34;}"` that `xmlattr` writes are the same value."""
    return {unescape(hook) for hook in found}


@pytest.mark.parametrize("name", sorted(RENDERS))
def test_the_batch_keeps_every_id_and_htmx_hook(name: str) -> None:
    found = decoded(set().union(*(hooks(html) for html in RENDERS[name]())))
    frozen = decoded(FROZEN[name])
    assert found == frozen, (sorted(found - frozen), sorted(frozen - found))


def test_the_freeze_covers_every_template_of_the_batch() -> None:
    assert set(RENDERS) == set(BATCH_C1) == set(FROZEN)


def test_the_freeze_sees_a_lost_id() -> None:
    html = channels()[0]
    assert hooks(html.replace('id="channels"', 'data-x="channels"', 1)) != hooks(html)
    assert decoded({"hx-vals={&#34;a&#34;: 1}"}) == {'hx-vals={"a": 1}'}


# --- The boxes, in their macros (only the frame: «Con F4») ---------------------------------------------------

def test_no_box_of_the_batch_is_written_by_hand() -> None:
    from tests.test_visual_round_cards import HAND_CARD_BASELINE

    assert not set(BATCH_C1) & set(hand_cards())
    assert not set(BATCH_C1) & set(HAND_CARD_BASELINE), "las claves de la tanda C1 salen de HAND_CARD_BASELINE"


def test_no_empty_state_of_the_batch_lacks_its_macro_or_its_step() -> None:
    from tests.test_visual_round_empty import EMPTY_BASELINE

    assert not set(BATCH_C1) & set(counted())
    assert not set(BATCH_C1) & set(EMPTY_BASELINE), "las claves de la tanda C1 salen de EMPTY_BASELINE"


FRAME_OPENING = re.compile(r"<(?:ul|div|form|section|fieldset|article)\b[^>]*\brounded-xl\b[^>]*>")


def frame_before(html: str, marker: str) -> str:
    """The opening tag of the last box drawn before `marker`."""
    found = [m.group(0) for m in FRAME_OPENING.finditer(html, 0, html.index(marker))]
    assert found, html[:800]
    return found[-1]


def row_of(html: str, marker: str) -> str:
    """The opening tag of the list row that holds `marker`."""
    found = [m.group(0) for m in re.finditer(r"<li\b[^>]*>", html[:html.index(marker)])]
    assert found, html[:800]
    return found[-1]


def test_the_search_and_the_linked_servers_are_panels() -> None:
    html = detail()[0]
    assert classes(frame_before(html, 'id="search-q"')) == PANEL_FRAME
    # The search keeps its rhythm: label, field and hint, the results and the form by name, 12 px apart.
    assert re.search(r'<div class="p-4">\s*<div class="space-y-3">\s*<div>\s*<label for="search-q"', html), html
    servers = frame_before(html, 'href="/servers/srv1"')
    assert servers.startswith("<ul") and classes(servers) == PANEL_FRAME, servers
    assert "text-sm" in classes(row_of(html, 'href="/servers/srv1"'))
    # The order of the side column does not move (F4 reorders it, not this batch).
    order = [html.index(f'id="{section}"') for section in
             ("servers-section", "import-section", "channels-section", "bridges-section", "local-files-section")]
    assert order == sorted(order)


@pytest.mark.parametrize("render_of,marker", [
    (lambda: mods()[0], 'data-project="P1"'),
    (lambda: pending()[0], 'data-pending="P2"'),
    (lambda: suggestions()[0], 'href="/mods/P7'),
    (lambda: via_tab()[0], 'data-project="P1"'),
    (lambda: changes()[0], 'data-change="P2"'),
], ids=["mods", "pending", "suggestions", "via", "changes"])
def test_each_list_of_the_batch_is_a_flush_panel(render_of: Callable[[], str], marker: str) -> None:
    """The rows sit straight in the frame (`flush`), parted by its soft lines, as before."""
    html = render_of()
    frame = frame_before(html, marker)
    assert frame.startswith("<ul") and classes(frame) == PANEL_FRAME, frame


@pytest.mark.parametrize("render_of,marker", [
    (lambda: suggestions()[0], 'href="/mods/P7'),
    (lambda: via_tab()[0], 'href="/mods/P1'),
    (lambda: via_tab()[0], 'href="/mods/P2'),
    (lambda: changes()[0], 'href="/mods/P2'),
], ids=["suggestions", "via", "via-native", "changes"])
def test_a_list_that_was_small_text_keeps_it_on_its_rows(render_of: Callable[[], str], marker: str) -> None:
    """The frame takes no class of its own: the list's `text-sm` goes to each of its rows."""
    assert "text-sm" in classes(row_of(render_of(), marker))


@pytest.mark.parametrize("case", [0, 1])
def test_the_channels_and_the_bridges_are_panel_forms_that_save_on_change(case: int) -> None:
    html = (channels() + bridges())[case]
    form = opening(html, r'<form id="(?:channels|bridges)"[^>]*>')
    assert 'hx-trigger="change"' in form and 'hx-swap="outerHTML"' in form
    assert classes(form) == PANEL_FRAME, classes(form)
    assert re.search(r'<div class="p-4">\s*<div class="space-y-3">', html), html
    assert ('hx-swap-oob="true"' in form) == (case == 1)


def test_the_decide_dialog_is_a_wide_scrolling_dialog_frame() -> None:
    expected = frame_classes(render_macro('{% call ui.dialog_frame(None, width="wide", scroll=True) %}'
                                          '{% endcall %}'), "dialog")
    for html in decide_dialog():
        frame = opening(html, r"<dialog\b[^>]*>")
        assert 'id="decide-dialog"' in frame and 'aria-labelledby="decide-dialog-title"' in frame
        assert "data-autoopen" in frame and 'data-return-focus="build-create"' in frame
        assert classes(frame) == expected, classes(frame) ^ expected
    tested, plain = decide_dialog()
    assert "hx-vals" in opening(tested, r"<dialog\b[^>]*>") and "hx-vals" not in opening(plain, r"<dialog\b[^>]*>")


# --- The empty states ----------------------------------------------------------------------------------------

def chip_then(html: str, icon: str, sentence: str) -> str:
    """The empty state of `ui.empty`: the icon in its chip, then the sentence; its panel's HTML."""
    found = re.search(r'<span class="[^"]*bg-accent-soft[^"]*">\s*<svg[^>]*>\s*<use href="[^"]*#' + icon, html)
    assert found, html
    assert found.start() < html.index(sentence)
    start = html.rindex("<div", 0, found.start())
    end = html.index("</div>", html.index("</p>", html.index(sentence)) + len("</p>")) + len("</div>")
    return html[html.rindex('<div class="divide-y', 0, start):end]


def test_a_pack_without_mods_points_to_the_search_above() -> None:
    html = mods()[1]
    empty = chip_then(html, "package", "Sin mods. Búscalos arriba o agrégalos por nombre corto.")
    assert re.search(r'<a href="#search-q"[^>]*>Buscar en Modrinth</a>', empty), empty
    assert "data-prominent" not in empty, "un vacío no suma un destacado (REQ-14)"


def test_no_problem_leads_back_to_every_mod() -> None:
    from tests.test_web_modpacks import BUNDLE_ID

    html = mods()[3]
    empty = chip_then(html, "list-checks", "No hay problemas en la resolución vigente.")
    assert re.search(rf'<a href="/modpacks/{BUNDLE_ID}\?vista=todos"[^>]*>Ver todos los mods</a>', empty), empty
    assert "data-prominent" not in empty


def test_no_suggestion_leads_back_to_every_mod() -> None:
    from tests.test_web_modpacks import BUNDLE_ID

    html = suggestions()[1]
    empty = chip_then(html, "inbox", "No hay sugerencias en la resolución vigente.")
    assert re.search(rf'<a href="/modpacks/{BUNDLE_ID}\?vista=todos"[^>]*>Ver todos los mods</a>', empty), empty
    assert "data-prominent" not in empty


def test_a_version_without_notes_says_so_as_a_datum_of_its_change() -> None:
    """«Sin notas de la versión» is what one change holds, under its name, as «Sin detalles.» in an event's card
    (batch A): not an empty state of a page or a list, so no chip nor step."""
    html = changes()[0]
    assert re.search(r'<span class="[^"]*\bblock\b[^"]*text-muted[^"]*">Sin notas de la versión</span>', html), html
    assert '<p class="text-xs text-muted">Sin notas de la versión</p>' not in html
