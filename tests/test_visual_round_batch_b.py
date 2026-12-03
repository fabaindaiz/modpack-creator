"""The visual round's batch B (plan 2026-12-02-ronda-visual, task 9; d-7985ee-00aefe, d-7985ee-00fa04,
d-7985ee-4a33c9, d-7985ee-f52fe3): the modpacks pages outside F4 (the list, importing, comparing, a build, the
updates, the global replacements and three dialogs of the pack's mods) and the mods (the card, the suggested
pin, the history and a version's changelog). Its seventeen boxes go to `ui.panel` and `ui.dialog_frame`, its
empty states to `ui.empty` or to the `empty` of `ui.table` with their next step, and nothing htmx or app.js
reads changes on the way: the ids, the htmx targets and swaps, `aria-labelledby` and every `data-` attribute
are frozen here, per template, as they rendered before the batch."""
import html as html_lib
import re
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Callable

import pytest

from tests.test_visual_round_cards import CARD_CLASSES, frame_classes, hand_cards
from tests.test_visual_round_empty import counted

BATCH_B = ("modpacks/list.html", "modpacks/import.html", "modpacks/_import_forms.html", "modpacks/compare.html",
           "modpacks/build.html", "modpacks/updates.html", "modpacks/_replacements.html",
           "modpacks/_pin_confirm.html", "modpacks/_via_confirm.html", "modpacks/_bridge_dialog.html",
           "mods/_card.html", "mods/_suggestion.html")
# The empty states of the batch: its own files', and the two of the mods' history no table of the plan named.
BATCH_B_EMPTY = ("modpacks/list.html", "modpacks/updates.html", "modpacks/_replacements.html",
                 "mods/_history.html", "mods/_changelog.html")
AT = datetime(2026, 10, 27, 12, 0, tzinfo=timezone.utc)
OVERRIDDEN = ("jobService", "auditService", "pterodactylService", "modpackService", "modrinthService",
              "updateCheckService", "noteService", "knowledgeService", "modpackImportService")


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

def modpacks_list() -> list[str]:
    from tests.test_web_modpacks import setup

    client, modpack, _ = setup()
    full = main_of(client.get("/modpacks").text)

    async def none(*, actor: Any = None) -> list[Any]:
        return []

    modpack.bundle_find = none  # type: ignore[method-assign]
    return [full, main_of(client.get("/modpacks").text)]


def import_page() -> list[str]:
    from tests.test_web_import import setup
    from tests.test_web_modpacks import BUNDLE_ID

    client, fake = setup()
    plain = main_of(client.get("/modpacks/importar").text)
    fake.curseforge_enabled = True
    return [plain, main_of(client.get("/modpacks/importar", params={"en": str(BUNDLE_ID)}).text)]


def import_forms() -> list[str]:
    none = {"import-file": "", "import-ref": "", "import-code": ""}
    refused = {"import-file": "Muy grande.", "import-ref": "No existe.", "import-code": "Venció."}
    return [render("modpacks/_import_forms.html", curseforge=True),
            render("modpacks/_import_forms.html", curseforge=True, errors=refused,
                   values={**none, "import-ref": "aventura", "import-code": "ABCD"}),
            render("modpacks/_import_forms.html", curseforge=False, only="import-ref-form", errors=none, values=none)]


def compare() -> list[str]:
    from tests.test_web_modpacks import BUNDLE_ID, setup
    from tests.test_web_modpacks import preview as make_preview

    client, modpack, _ = setup()

    async def compared(bundle_id: str, de: int, a: int) -> Any:
        found = make_preview()
        found.request = [SimpleNamespace(label="Versión de Minecraft", project_id=None, before="1.21", after="1.21.1"),
                         SimpleNamespace(label="Fijado", project_id="P1", before="—", after="0.5")]
        return found

    modpack.compare_builds = compared  # type: ignore[attr-defined]
    return [main_of(client.get(f"/modpacks/{BUNDLE_ID}/builds/compare", params={"de": 1, "a": 2}).text)]


def build_page() -> list[str]:
    from tests import test_web_modpacks as modpacks_page

    client = modpacks_page.setup_all()[0]
    return [main_of(client.get(f"/modpacks/{modpacks_page.BUNDLE_ID}/builds/2").text)]


def updates() -> list[str]:
    from tests.test_web_modpacks import BUNDLE_ID
    from tests.test_web_updates import check, setup, update

    client, modpack, checks = setup()
    url = f"/modpacks/{BUNDLE_ID}/actualizaciones"
    pages = [main_of(client.get(url).text)]
    for latest in (check([update("A", "Sodium"), update("C", "Lithium", pinned=True)]), check([]),
                   check([], error="RuntimeError: Modrinth down")):
        checks.latest_check = latest
        pages.append(main_of(client.get(url).text))
    modpack.bundle.latest_build = modpack.bundle.recommended_build = None
    pages.append(main_of(client.get(url).text))
    return pages


def replacements() -> list[str]:
    rules = [SimpleNamespace(project_id="OLDMOD", replacement="NEWMOD"), SimpleNamespace(project_id="GONE", replacement=None)]
    return [render("modpacks/_replacements.html", rules=rules, titles={"OLDMOD": "Viejo", "NEWMOD": "Nuevo"}),
            render("modpacks/_replacements.html", rules=[], titles={})]


def downgrade() -> SimpleNamespace:
    return SimpleNamespace(project_id="P1", title="Sodium", floor_number="0.6", pin_number="0.5",
                           used_by=["el build 3", "Survival"])


def pin_confirm() -> list[str]:
    return [render("modpacks/_pin_confirm.html", bundle_id="B1", downgrade=downgrade(), version_id="v5",
                   contexto="dialogo", test=True),
            render("modpacks/_pin_confirm.html", bundle_id="B1", downgrade=downgrade(), version_id="v5",
                   contexto="", origin="server", origin_server="S1", fila=True, previous="v6")]


def via_confirm() -> list[str]:
    refused = SimpleNamespace(change="Sodium pasa de Fabric a NeoForge.", project_id="P1")
    return [render("modpacks/_via_confirm.html", bundle_id="B1", refused=refused, native=native,
                   via_risk="Puede no arrancar.") for native in ("1", "0")]


def bridge_dialog() -> list[str]:
    bridge = SimpleNamespace(label="Sinytra Connector", guest="fabric", experimental=True)
    return [render("modpacks/_bridge_dialog.html", bundle_id="B1", main="P1", title="Sodium", bridge=bridge,
                   missing=[("C1", "Connector"), ("F1", "Forgified API")], instead={"F1": "Fabric API"},
                   contexto="dialogo", test=True),
            render("modpacks/_bridge_dialog.html", bundle_id="B1", main="P1", title="Sodium", bridge=bridge,
                   missing=[("C1", "Connector")], instead={}, contexto="")]


def mod_card() -> list[str]:
    from tests.test_web_mods import HTMX, mod_page, setup

    client, fake = setup()
    full = main_of(client.get("/mods/AANobbMI").text)
    panel = client.get("/mods/AANobbMI/panel?desde=PREV", headers=HTMX).text
    fake.page = mod_page(uses=[], servers=[], versions=[], dependencies=[])
    return [full, panel, main_of(client.get("/mods/AANobbMI").text)]


def suggestion() -> list[str]:
    found = SimpleNamespace(version_number="0.5.8", why="Funcionó en el build 3.", version_id="v58")
    return [render("mods/_suggestion.html", suggestion=found, title="Sodium", bundle_id="B1", project_id="P1"),
            render("mods/_suggestion.html", suggestion=None, title="Sodium", bundle_id="B1", project_id="P1")]


def history_entry(kind: str = "build", version_id: str | None = "v1") -> SimpleNamespace:
    return SimpleNamespace(kind=kind, text="Entró en el build 3", at=AT, version="0.5", version_id=version_id,
                           note=None, key="k1")


def history() -> list[str]:
    found = SimpleNamespace(source="stable", version_number="0.5")
    return [render("mods/_history.html", bundle_id="B1", project_id="P1", entries=[history_entry(),
                   history_entry("pin", None)], more=True, suggestion=found),
            render("mods/_history.html", bundle_id="B1", project_id="P1", entries=[], more=False, suggestion=None),
            render("mods/_history.html", bundle_id="B1", project_id="P1", entries=[history_entry()], more=True,
                   page_more=True)]


def changelog() -> list[str]:
    return [render("mods/_changelog.html", state=state, text=text, bundle_id="B1", project_id="P1", version_id="v1")
            for state, text in (("ok", "Arregla cosas"), ("ok", ""), ("timed_out", None), ("failed", None))]


RENDERS: dict[str, Callable[[], list[str]]] = {
    "modpacks/list.html": modpacks_list, "modpacks/import.html": import_page,
    "modpacks/_import_forms.html": import_forms, "modpacks/compare.html": compare, "modpacks/build.html": build_page,
    "modpacks/updates.html": updates, "modpacks/_replacements.html": replacements,
    "modpacks/_pin_confirm.html": pin_confirm, "modpacks/_via_confirm.html": via_confirm,
    "modpacks/_bridge_dialog.html": bridge_dialog, "mods/_card.html": mod_card, "mods/_suggestion.html": suggestion,
    "mods/_history.html": history, "mods/_changelog.html": changelog,
}


# --- The hooks, frozen ---------------------------------------------------------------------------------------

HOOK = re.compile(r"""\s((?:id|hx-[\w-]+|aria-labelledby|aria-controls|data-[\w-]+))(?:=("[^"]*"|'[^']*'))?(?=[\s>/])""")
OBJECT_ID = re.compile(r"\b[0-9a-f]{24}\b")


def hooks(html: str) -> set[str]:
    """Each `name=value` of the attributes htmx and app.js read, in every tag, with the value as the browser
    reads it (`'{"a": "1"}'` and `"{&#34;a&#34;: &#34;1&#34;}"` are one value); an object id reads `ID` (the
    fixtures make new ones)."""
    found = set()
    for tag in re.findall(r"<[a-zA-Z][^<>]*>", html):
        for name, value in HOOK.findall(tag):
            value = html_lib.unescape((value or '""')[1:-1])
            found.add(OBJECT_ID.sub("ID", f"{name}={value}"))
    return found


# As they rendered before the batch (2026-12-03, at 37a50a4).
WHEN = {"data-when=", "data-when-exact=", "data-when-toggle="}
DIALOG = {"data-autoopen=", "data-dialog-close="}
IMPORT = {"data-progress=Subiendo…", "data-prominent=", "hx-encoding=multipart/form-data",
          "hx-include=#import-target", "hx-post=/modpacks/importar", "hx-swap=innerHTML", "hx-target=#import-result",
          "id=import-code", "id=import-code-form", "id=import-file", "id=import-file-form", "id=import-forms",
          "id=import-ref", "id=import-ref-form"}
FROZEN: dict[str, set[str]] = {
    "modpacks/_bridge_dialog.html": DIALOG | {
        "aria-labelledby=bridge-confirm-title", "data-prominent=", "hx-post=/modpacks/B1/projects", "hx-swap=innerHTML",
        "hx-swap=outerHTML", "hx-target=#build-dialog", "hx-target=#mods", 'hx-vals={"prueba": "1"}',
        "id=bridge-add-P1", "id=bridge-confirm-title"},
    "modpacks/_import_forms.html": IMPORT | {"id=import-code-error", "id=import-file-error", "id=import-ref-error"},
    "modpacks/_pin_confirm.html": DIALOG | {
        "aria-labelledby=pin-confirm-title", "hx-post=/modpacks/B1/pins", "hx-post=/modpacks/B1/pins/P1/origen",
        "hx-swap=innerHTML", "hx-swap=outerHTML", "hx-target=#build-dialog", "hx-target=#mods",
        'hx-vals={"prueba": "1"}', "id=pin-confirm-title"},
    "modpacks/_replacements.html": {
        "data-label=", "data-label=Proyecto", "data-label=Se reemplaza por", "data-mod-link=", "data-more=",
        "data-prominent=", "data-rule=GONE", "data-rule=OLDMOD", "hx-confirm=¿Borrar la regla de GONE?",
        "hx-confirm=¿Borrar la regla de Viejo?", "hx-delete=/replacements/GONE", "hx-delete=/replacements/OLDMOD",
        "hx-disabled-elt=this", "hx-get=/mods/GONE/panel", "hx-get=/mods/NEWMOD/panel", "hx-get=/mods/OLDMOD/panel",
        "hx-post=/replacements", "hx-swap=innerHTML", "hx-swap=outerHTML", "hx-target=#mod-drawer-body",
        "hx-target=#replacements", "id=regla-1-proyecto", "id=regla-1-reemplazo", "id=regla-2-proyecto",
        "id=replacements", "id=rule-project", "id=rule-replacement"},
    "modpacks/_via_confirm.html": DIALOG | {
        "aria-labelledby=via-confirm-title", "hx-post=/modpacks/B1/via", "hx-swap=outerHTML", "hx-target=#mods",
        "id=via-confirm-title"},
    "modpacks/build.html": WHEN | {
        "aria-labelledby=build-mods", "aria-labelledby=worked", "data-help=", "hx-get=/modpacks/ID/notas/nueva?build=2",
        "hx-swap=innerHTML", "hx-target=#note-dialog", "id=build-mods", "id=main", "id=notes-build-2",
        "id=notes-build-2-empty", "id=worked"},
    "modpacks/compare.html": {
        "aria-labelledby=request-changes", "data-change-notes=", "data-change=P1", "data-change=P2", "data-change=P3",
        "data-mod-link=", "hx-get=/modpacks/ID/conocimiento/marcar?de=1&a=2&mod=P1",
        "hx-get=/modpacks/ID/conocimiento/marcar?de=1&a=2&mod=P3", "hx-get=/mods/P1/panel?pack=ID",
        "hx-get=/mods/P2/panel?pack=ID", "hx-get=/mods/P3/panel?pack=ID", "hx-swap=innerHTML",
        "hx-target=#mod-drawer-body", "hx-target=#note-dialog", "id=changes", "id=main", "id=request-changes"},
    "modpacks/import.html": IMPORT | {"id=import-result", "id=import-target", "id=main"},
    "modpacks/list.html": {
        "data-help=", "data-label=Loader", "data-label=Modpack", "data-label=Recomendado", "data-label=Versión",
        "data-label=Último build", "data-prominent=", "id=main", "id=modpacks", "id=new-description", "id=new-loader",
        "id=new-loader-version", "id=new-name", "id=new-version", "id=nuevo"},
    "modpacks/updates.html": WHEN | {
        "data-change-notes=", "data-change=A", "data-help=", "data-mod-link=", "data-prominent=",
        "hx-confirm=¿Crear un build nuevo con lo más reciente?", "hx-disabled-elt=this", "hx-disinherit=*",
        "hx-get=/modpacks/ID/actualizaciones", "hx-get=/mods/A/panel?pack=ID", "hx-get=/mods/C/panel?pack=ID",
        "hx-post=/modpacks/ID/actualizaciones/build", "hx-post=/modpacks/ID/actualizaciones/buscar",
        "hx-select=#updates-main", "hx-swap=innerHTML", "hx-swap=outerHTML", "hx-target=#check-job",
        "hx-target=#mod-drawer-body", "hx-trigger=job-finished from:body", "id=actualizaciones", "id=changes",
        "id=check-job", "id=fijadas", "id=main", "id=revision", "id=updates-main"},
    "mods/_card.html": WHEN | {
        "aria-labelledby=uses-AANobbMI", "aria-labelledby=uses-panel-AANobbMI", "data-day=el ", "data-label=Canal",
        "data-label=Loaders", "data-label=Minecraft", "data-label=Publicada", "data-label=Versión",
        "data-mod-card=AANobbMI", "data-mod-link=", "data-relative=", "data-when-article=",
        "hx-get=/mods/AANobbMI/versiones", "hx-get=/mods/P7dR8mSH/panel", "hx-get=/mods/P7dR8mSH/panel?desde=AANobbMI",
        "hx-get=/mods/PREV/panel", "hx-get=/mods/YL57xq9U/panel", "hx-get=/mods/YL57xq9U/panel?desde=AANobbMI",
        "hx-swap=innerHTML", "hx-swap=outerHTML", "hx-target=#mod-drawer-body", "hx-target=#mod-versions", "id=main",
        "id=mod-versions", "id=uses-AANobbMI", "id=uses-panel-AANobbMI"},
    "mods/_changelog.html": {"hx-get=/modpacks/B1/projects/P1/changelog?version=v1", "hx-swap=innerHTML",
                             "hx-target=closest div"},
    "mods/_history.html": WHEN | {
        "data-history=build", "data-history=pin", "data-mod-history=",
        "hx-get=/modpacks/B1/notas/nueva?mod=P1&version=v1&numero=0.5",
        "hx-get=/modpacks/B1/projects/P1/changelog?version=v1",
        "hx-get=/modpacks/B1/projects/P1/historia?antes=2026-10-27T12%3A00%3A00%2B00%3A00&tras=k1",
        "hx-get=/modpacks/B1/projects/P1/sugerencia", "hx-swap=innerHTML", "hx-swap=outerHTML",
        "hx-target=#note-dialog", "hx-target=closest li", "hx-target=find div", "hx-trigger=toggle once",
        "id=notes-mod-P1"},
    "mods/_suggestion.html": DIALOG | {
        "aria-labelledby=suggestion-title", "data-notice-autoclose=", "data-notice-close=", "data-notice-tone=info",
        "data-notice=", "data-prominent=", "hx-post=/modpacks/B1/pins", "hx-swap-oob=beforeend", "hx-swap=none",
        "id=notices", "id=suggestion-title"},
}


def test_the_hook_reader_reads_a_value_as_the_browser_does() -> None:
    assert hooks("<dialog data-autoopen hx-vals='{\"prueba\": \"1\"}'>") == {"data-autoopen=", 'hx-vals={"prueba": "1"}'}
    assert hooks('<dialog data-autoopen="" hx-vals="{&#34;prueba&#34;: &#34;1&#34;}">') == \
        {"data-autoopen=", 'hx-vals={"prueba": "1"}'}


@pytest.mark.parametrize("name", sorted(RENDERS))
def test_the_batch_keeps_every_id_and_htmx_hook(name: str) -> None:
    found = set().union(*(hooks(html) for html in RENDERS[name]()))
    assert found == FROZEN[name], (sorted(found - FROZEN[name]), sorted(FROZEN[name] - found))


def test_the_freeze_sees_a_lost_id() -> None:
    html = import_page()[0]
    assert hooks(html.replace('id="import-target"', 'data-x="import-target"', 1)) != hooks(html)


# --- The boxes, in their macros ------------------------------------------------------------------------------

PANEL_FRAME = {"divide-y", "divide-line-soft", "rounded-xl", "border", "border-line", "bg-raised"}
DIALOGS = ("modpacks/_pin_confirm.html", "modpacks/_via_confirm.html", "modpacks/_bridge_dialog.html",
           "mods/_suggestion.html")


def test_no_box_of_the_batch_is_written_by_hand() -> None:
    from tests.test_visual_round_cards import HAND_CARD_BASELINE

    assert not set(BATCH_B) & set(hand_cards())
    assert not set(BATCH_B) & set(HAND_CARD_BASELINE), "las claves de la tanda B salen de HAND_CARD_BASELINE"


def test_no_empty_state_of_the_batch_lacks_its_macro_or_its_step() -> None:
    from tests.test_visual_round_empty import EMPTY_BASELINE

    assert not set(BATCH_B_EMPTY) & set(counted())
    assert not set(BATCH_B_EMPTY) & set(EMPTY_BASELINE), "las claves de la tanda B salen de EMPTY_BASELINE"


def opening(html: str, pattern: str) -> str:
    found = re.search(pattern, html)
    assert found, html[:800]
    return found.group(0)


def classes(tag: str) -> set[str]:
    found = re.search(r'class="([^"]*)"', tag)
    return set(found.group(1).split()) if found else set()


@pytest.mark.parametrize("name", DIALOGS)
def test_each_dialog_of_the_batch_is_a_narrow_dialog_frame(name: str) -> None:
    from tests.test_visual_round_cards import render as render_macro

    expected = frame_classes(render_macro('{% call ui.dialog_frame(None) %}{% endcall %}'), "dialog")
    drawn = [html for html in RENDERS[name]() if "<dialog" in html]
    assert drawn
    for html in drawn:
        frame = opening(html, r"<dialog\b[^>]*>")
        assert "data-autoopen" in frame and "aria-labelledby=" in frame
        assert classes(frame) == expected, classes(frame) ^ expected


@pytest.mark.parametrize("name", ["modpacks/_pin_confirm.html", "modpacks/_bridge_dialog.html"])
def test_a_dialog_from_a_test_build_keeps_its_mark_on_the_frame(name: str) -> None:
    marked, plain = RENDERS[name]()
    assert '{"prueba": "1"}' in html_lib.unescape(opening(marked, r"<dialog\b[^>]*>"))
    assert "hx-vals" not in opening(plain, r"<dialog\b[^>]*>")


def test_the_new_modpack_form_is_a_panel_that_posts_it() -> None:
    form = opening(modpacks_list()[0], r'<form\b[^>]*action="/modpacks"[^>]*>')
    assert 'method="post"' in form and classes(form) == PANEL_FRAME, classes(form)


def test_where_to_import_is_a_panel_around_its_fieldset() -> None:
    """The panel is a <div>: a <fieldset>'s <legend> must be its first child, and a fieldset is min-content wide
    unless told otherwise (tests/test_web_import.py)."""
    html = import_page()[0]
    frame = opening(html, r'<div\b[^>]*>\s*<div class="p-4">\s*<fieldset id="import-target"')
    assert PANEL_FRAME <= classes(frame), frame
    fieldset = opening(html, r'<fieldset id="import-target"[^>]*>')
    assert "min-w-0" in classes(fieldset)
    assert re.search(r'<fieldset id="import-target"[^>]*>\s*<legend class="sr-only">', html)


@pytest.mark.parametrize("form", ["import-file-form", "import-ref-form", "import-code-form"])
def test_each_import_form_is_a_panel_that_posts_the_import(form: str) -> None:
    for html in import_forms()[:2]:
        tag = opening(html, rf'<form id="{form}"[^>]*>')
        assert 'hx-post="/modpacks/importar"' in tag and 'hx-include="#import-target"' in tag
        assert classes(tag) == PANEL_FRAME, classes(tag)


def test_the_replacement_rule_form_is_a_panel_that_swaps_the_fragment() -> None:
    tag = opening(replacements()[0], r'<form\b[^>]*hx-post="/replacements"[^>]*>')
    assert 'hx-target="#replacements"' in tag and classes(tag) == PANEL_FRAME, classes(tag)


@pytest.mark.parametrize("name, after", [
    ("modpacks/compare.html", 'id="request-changes"'), ("modpacks/build.html", 'id="build-mods"'),
    ("modpacks/updates.html", 'id="fijadas"'), ("mods/_card.html", 'id="uses-AANobbMI"')])
def test_each_list_of_the_batch_is_a_flush_panel(name: str, after: str) -> None:
    html = next(page for page in RENDERS[name]() if after in page)
    rest = html[html.index(after):]
    assert classes(opening(rest, r"<ul\b[^>]*>")) == PANEL_FRAME


def test_the_mod_card_s_two_lists_are_flush_panels() -> None:
    html = mod_card()[0]
    rest = html[html.index('id="uses-AANobbMI"'):]
    lists = re.findall(r'<ul\b[^>]*class="([^"]*)"', rest)
    assert len(lists) >= 2 and all(set(found.split()) == PANEL_FRAME for found in lists[:2]), lists


# --- The updates page: the tinted search, the state of the last one, REQ-14 ------------------------------------

def search_button(html: str) -> str:
    return opening(html, r'<button\b[^>]*hx-post="/modpacks/[0-9a-f]{24}/actualizaciones/buscar"[^>]*>')


def test_the_search_for_updates_is_the_tinted_button() -> None:
    """d-7985ee-f52fe3: «Buscar actualizaciones» is the page's frequent action, tinted; it counts as prominent."""
    for html in updates()[:4]:
        button = search_button(html)
        assert {"bg-accent-soft", "text-accent-ink"} <= classes(button) and "data-prominent" in button, button


@pytest.mark.parametrize("case", range(5))
def test_the_updates_page_has_at_most_two_prominent_actions(case: int) -> None:
    assert updates()[case].count("data-prominent") <= 2


def test_a_search_never_run_is_an_empty_state_that_offers_it() -> None:
    html = updates()[0]
    sentence = "Todavía no se buscaron actualizaciones."
    chip_then(html, "search", sentence)
    assert html.index(sentence) < html.index(search_button(html))


def search_panel(html: str) -> str:
    start = html.index('id="revision"')
    return html[start:html.index("</section>", html.index("<section", start))]


def test_the_last_search_s_state_is_on_its_panel_with_its_words() -> None:
    with_updates, current, failed = updates()[1:4]
    assert "border-l-success-edge" in search_panel(current) and re.search(r"</svg>\s*Al día</span>", current)
    assert "border-l-danger-edge" in search_panel(failed) and re.search(r"</svg>\s*Falló</span>", failed)
    assert "border-l-" not in search_panel(with_updates)


def test_a_modpack_without_a_build_still_says_why_there_is_no_search() -> None:
    html = updates()[4]
    assert "Este modpack todavía no tiene build" in html and "actualizaciones/buscar" not in html
    assert PANEL_FRAME <= classes(opening(search_panel(html), r"<section\b[^>]*>"))


# --- The empty states ----------------------------------------------------------------------------------------

def chip_then(html: str, icon: str, sentence: str) -> None:
    """The empty state of `ui.empty` or a table's empty row: the icon in its chip, then the sentence."""
    assert re.search(r'<span class="[^"]*bg-accent-soft[^"]*">\s*<svg[^>]*>\s*<use href="[^"]*#' + icon, html), html
    assert html.index("#" + icon) < html.index(sentence)


def test_no_modpack_yet_leads_to_the_new_modpack_form() -> None:
    html = modpacks_list()[1]
    chip_then(html, "package", "Sin modpacks.")
    assert re.search(r'<a href="#nuevo"[^>]*>Crear un modpack <span aria-hidden="true">→</span></a>', html), html
    assert html.count("data-prominent") <= 2


def test_no_replacement_rule_yet_leads_to_the_form_above() -> None:
    html = replacements()[1]
    chip_then(html, "refresh-cw", "Sin reglas.")
    assert re.search(r'<a href="#rule-project"[^>]*>Escribir una regla <span aria-hidden="true">→</span></a>', html)


def test_a_mod_with_no_history_leads_to_the_pack_s_builds() -> None:
    html = history()[1]
    chip_then(html, "history", "Todavía no hay nada que contar de este mod en el modpack.")
    assert re.search(r'<a href="/modpacks/B1#builds-section"[^>]*>Ver los builds <span aria-hidden="true">→</span></a>',
                     html), html
    assert "data-mod-history" in html and 'id="notes-mod-P1"' in html


def test_a_version_without_notes_says_so_as_a_datum_of_its_version() -> None:
    """«Sin notas de la versión» is what one version holds, inside its unfolded «Notas de la versión», as «Sin
    detalles.» of an audit event: not an empty state of a page or a list, so no chip nor step."""
    html = changelog()[1]
    assert re.search(r'<span class="[^"]*text-muted[^"]*">Sin notas de la versión</span>', html), html
    assert '<p class="text-muted">Sin notas de la versión</p>' not in html
