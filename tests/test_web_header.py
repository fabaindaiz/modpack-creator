"""The top bar at 360 px (owner, 2026-12-01, the F1 captures): «la barra superior corta texto y hay
multilínea innecesario». docs/research/2026-12-01-hig-barra-y-tablas.md: under `sm:` the bar's
secondary items are icons, each with its name for a screen reader (`sr-only`) and in `title`; nothing
truncates or wraps; and the seven sections go behind a «Menú» built on `<details>` (D9, brought forward
from F5 to F1). From `sm:` up the bar looks as before. These tests read the HTML, not how it looks: the
widths are the visual sweep's (scripts/visual-sweep.sh).
"""
import re

from src.web import TEMPLATES_DIR
from tests._actors import EDITOR, OPERATOR
from tests.test_web_base import client

ICONS = set((TEMPLATES_DIR.parent / "assets" / "icons.txt").read_text().split())
SECTIONS = ["/", "/modpacks", "/servers", "/conocimiento", "/jobs", "/audit", "/como-funciona"]


def header(text: str) -> str:
    found = re.search(r"<header\b.*?</header>", text, re.S)
    assert found, "la página no tiene <header>"
    return found.group()


def classes_of(tag: str) -> list[str]:
    found = re.search(r'\bclass="([^"]*)"', tag)
    return found.group(1).split() if found else []


def opening(html: str, pattern: str) -> str:
    """The opening tag that matches `pattern` (a regex on the tag)."""
    found = re.search(pattern, html, re.S)
    assert found, f"no se encontró {pattern}"
    return found.group()


def used_icons(html: str) -> set[str]:
    return set(re.findall(r'icons\.svg[^"#]*#([a-z0-9-]+)"', html))


def desktop_nav(html: str) -> str:
    found = re.search(r'<nav aria-label="Secciones"[^>]*>(?:(?!<details).)*?</nav>', html, re.S)
    assert found, "no hay una barra de secciones sin <details>"
    return found.group()


def narrow_menu(html: str) -> str:
    found = re.search(r'<nav\b[^>]*>\s*<details\b.*?</details>\s*</nav>', html, re.S)
    assert found, "no hay un menú angosto con <details>"
    return found.group()


# The four items of the bar's second half, as icons under `sm:`.

def test_the_person_s_name_is_an_icon_under_sm_with_the_name_for_a_screen_reader() -> None:
    bar = header(client(EDITOR).get("/ajustes").text)
    link = re.search(r'<a\b[^>]*href="/ajustes"[^>]*>.*?</a>', bar, re.S)
    assert link, "el nombre de la persona no es un enlace a /ajustes"
    tag = link.group()
    assert "touch-target" in classes_of(tag) and f'title="{EDITOR.name}"' in tag and 'aria-current="page"' in tag
    assert used_icons(tag) & {"user", "circle-user"}, "el enlace no tiene el ícono de la persona"
    name = re.search(r'<span class="([^"]*)">' + re.escape(EDITOR.name) + "</span>", tag)
    assert name and "max-sm:sr-only" in name.group(1).split(), "el nombre no pasa a sr-only bajo sm:"
    assert "truncate" not in name.group(1).split(), "el nombre se trunca también en angosto"


ROLE_TITLES = {OPERATOR: "Puede escribir en los servidores", EDITOR: "No escribe en los servidores: eso requiere operador"}
ROLE_LABELS = {OPERATOR: "Operador", EDITOR: "Editor"}


def top_row(bar: str) -> str:
    """The bar without its narrow «Menú» (the row the name, the jobs, the role and «Salir» share)."""
    return bar.replace(narrow_menu(bar), "")


def test_under_sm_the_role_leaves_the_top_row_and_stays_as_it_was_from_sm() -> None:
    # At 360 px an editor with a job did not fit one row (~362 px of 328): the role moves to «Menú» (P19).
    for actor in (OPERATOR, EDITOR):
        row = top_row(header(client(actor).get("/").text))
        found = re.search(r'<span class="([^"]*)">\s*<span\b[^>]*title="' + re.escape(ROLE_TITLES[actor]) + r'"[^>]*>(.*?)</span>\s*</span>', row, re.S)
        assert found, f"la insignia «{ROLE_LABELS[actor]}» no está en la fila de arriba dentro de un envoltorio"
        assert "max-sm:hidden" in found.group(1).split(), "la insignia del rol sigue en la fila de arriba bajo sm:"
        visible = " ".join(re.sub(r"<[^>]+>", " ", found.group(2)).split())
        assert visible == ROLE_LABELS[actor], visible
        if actor is OPERATOR:
            assert "shield" in used_icons(found.group(2))


def test_the_menu_panel_shows_the_name_and_the_role_first() -> None:
    for actor in (OPERATOR, EDITOR):
        menu = narrow_menu(header(client(actor).get("/").text))
        panel = menu.split("</summary>", 1)[1]
        first = re.search(r"<div\b[^>]*>(.*?)</div>\s*<ul\b", panel, re.S)
        assert first and panel.lstrip().startswith("<div"), "el panel del menú no empieza con la persona"
        assert actor.name in first.group(1)
        badge = re.search(r'<span\b[^>]*title="' + re.escape(ROLE_TITLES[actor]) + r'"[^>]*>(.*?)</span>\s*$', first.group(1).strip(), re.S)
        assert badge, f"el menú no muestra el rol «{ROLE_LABELS[actor]}»"
        # Visible, not only in `title` (P19): no sr-only on the label.
        assert "sr-only" not in badge.group(1)
        assert " ".join(re.sub(r"<[^>]+>", " ", badge.group(1)).split()) == ROLE_LABELS[actor]


def test_the_person_link_keeps_its_touch_target_under_sm() -> None:
    # At 360 px it measured 28 × 44: `min-w-0` let it shrink.
    bar = header(client(EDITOR).get("/").text)
    tag = opening(bar, r'<a\b[^>]*href="/ajustes"[^>]*>')
    classes = set(classes_of(tag))
    assert {"max-sm:shrink-0", "max-sm:pointer-coarse:min-w-11", "sm:min-w-0", "sm:max-w-[12rem]"} <= classes, classes
    assert "min-w-0" not in classes


def test_the_right_group_wraps_from_sm_instead_of_overflowing() -> None:
    # With text at 200 % on a desktop the page overflowed 88 px: HIG, wrap rather than overflow.
    bar = header(client(OPERATOR).get("/").text)
    group = opening(bar, r'<div class="[^"]*ml-auto[^"]*">')
    classes = set(classes_of(group))
    assert {"max-sm:shrink-0", "max-sm:whitespace-nowrap", "sm:flex-wrap"} <= classes, classes
    assert not classes & {"shrink-0", "whitespace-nowrap"}, "el grupo no se parte en ningún ancho"


def test_the_page_says_it_is_in_spanish() -> None:
    # Hyphenation (`hyphens-auto`) needs the language.
    assert re.search(r'<html lang="es"', client(EDITOR).get("/").text)


def test_the_jobs_list_stays_on_screen_under_sm() -> None:
    from tests.test_web_jobs import HTMX, job, setup

    test_client, _, jobs = setup()
    jobs.mine = [job()]
    text = test_client.get("/trabajos/mios", headers=HTMX).text
    details = set(classes_of(opening(text, r"<details\b[^>]*>")))
    assert "sm:relative" in details and "relative" not in details, "bajo sm: la lista se ancla al resumen"
    # The popover frame of `ui.dialog_frame` (d-7985ee-00fa04), the list inside it.
    listed = set(classes_of(opening(text, r'<div id="my-jobs-list"[^>]*>')))
    assert {"absolute", "max-sm:inset-x-4", "max-sm:top-full", "sm:right-0", "sm:w-80"} <= listed, listed
    assert not listed & {"right-0", "w-80"}
    # It anchors to the header's row, the positioned ancestor under sm:.
    row = opening(header(client(EDITOR).get("/").text), r"<header\b[^>]*>\s*<div\b[^>]*>")
    inner = re.search(r"<div\b[^>]*>", row)
    assert inner and "max-sm:relative" in classes_of(inner.group())


def test_app_js_closes_the_menu_on_back_and_on_escape() -> None:
    from pathlib import Path

    js = (Path(__file__).resolve().parent.parent / "src/web/static/app.js").read_text()
    show = js[js.index("addEventListener('pageshow'"):]
    show = show[:show.index("\n  });")]
    assert 'header nav details[open]' in show and "removeAttribute('open')" in show, \
        "volver atrás deja el «Menú» abierto"
    keys = re.search(r"addEventListener\('keydown', function \(evt\) \{(.*?)\n  \}\);", js, re.S)
    assert keys and "'Escape'" in keys.group(1) and 'header nav details[open]' in keys.group(1)
    assert "removeAttribute('open')" in keys.group(1) and "summary" in keys.group(1) and ".focus()" in keys.group(1)


def test_logout_is_its_icon_under_sm() -> None:
    bar = header(client(EDITOR).get("/").text)
    link = re.search(r'<a\b[^>]*href="/v1/logout"[^>]*>.*?</a>', bar, re.S)
    assert link and "touch-target" in classes_of(link.group())
    assert 'title="Salir"' in link.group() and "log-out" in used_icons(link.group())
    assert re.search(r'<span class="max-sm:sr-only">Salir</span>', link.group()), "«Salir» no pasa a sr-only bajo sm:"


def test_the_jobs_indicator_is_its_icon_and_count_under_sm() -> None:
    from tests.test_web_jobs import HTMX, job, setup

    test_client, _, jobs = setup()
    jobs.mine = [job(), job(kind="server_update", payload={"server_id": "SRV1"})]
    text = test_client.get("/trabajos/mios", headers=HTMX).text
    summary = opening(text, r"<summary\b[^>]*>.*?</summary>")
    assert "touch-target" in classes_of(summary) and "whitespace-nowrap" in classes_of(summary)
    # The ▶ of a <summary> took a line of its own at 360 px: no marker under sm:.
    assert {"max-sm:list-none", "max-sm:[&::-webkit-details-marker]:hidden"} <= set(classes_of(summary)), \
        "el indicador conserva el ▶ en angosto"
    assert used_icons(summary) <= ICONS and used_icons(summary), "el indicador no tiene ícono"
    count = re.search(r'<span id="my-jobs-count" title="2 en curso">2<span class="max-sm:sr-only"> en curso</span></span>', summary)
    assert count, "la cuenta no queda sola bajo sm: con «en curso» para el lector de pantalla"
    # The every-3s refresh replaces the count out of band, in the same form.
    listed = test_client.get("/trabajos/mios?lista=1", headers=HTMX).text
    assert re.search(r'<span id="my-jobs-count" hx-swap-oob="true" title="2 en curso">2<span class="max-sm:sr-only"> en curso</span></span>', listed)


def test_nothing_in_the_bar_truncates_or_wraps_under_sm() -> None:
    for actor in (EDITOR, OPERATOR):
        bar = header(client(actor).get("/").text)
        tokens = [c for tag in re.findall(r"<[a-z]+\b[^>]*>", bar) for c in classes_of(tag)]
        assert "truncate" not in tokens, "algo de la barra se trunca en angosto (usar sm:truncate)"
        assert not any(t.startswith("max-w-[") for t in tokens), "un max-w fijo corta texto en angosto"


def test_every_icon_in_the_bar_is_in_icons_txt() -> None:
    for actor in (EDITOR, OPERATOR):
        bar = header(client(actor).get("/").text)
        assert used_icons(bar) and used_icons(bar) <= ICONS, used_icons(bar) - ICONS


# D9: the «Menú».

def test_the_desktop_nav_is_hidden_under_sm() -> None:
    nav = desktop_nav(header(client(EDITOR).get("/").text))
    assert "max-sm:hidden" in classes_of(opening(nav, r"<nav\b[^>]*>"))
    assert re.findall(r'<a href="([^"]*)"', nav) == SECTIONS


def test_under_sm_the_sections_open_from_a_menu_button_with_the_same_destinations() -> None:
    bar = header(client(EDITOR).get("/como-funciona").text)
    menu = narrow_menu(bar)
    assert "sm:hidden" in classes_of(opening(menu, r"<nav\b[^>]*>")), "el menú angosto se ve también desde sm:"
    assert 'aria-label="Secciones"' in opening(menu, r"<nav\b[^>]*>")
    summary = opening(menu, r"<summary\b[^>]*>.*?</summary>")
    assert "touch-target" in classes_of(summary)
    visible = " ".join(re.sub(r"<[^>]+>", " ", summary).split())
    assert visible == "Menú · Cómo funciona", visible
    assert re.findall(r'<a href="([^"]*)"', menu) == re.findall(r'<a href="([^"]*)"', desktop_nav(bar)) == SECTIONS


def test_the_menu_list_is_vertical_with_44_px_rows_and_marks_the_current_section() -> None:
    menu = narrow_menu(header(client(EDITOR).get("/como-funciona").text))
    ul = opening(menu, r"<ul\b[^>]*>")
    assert "flex-col" in classes_of(ul)
    links = re.findall(r"<a\b[^>]*>", menu)
    assert len(links) == 7
    for tag in links:
        assert "min-h-11" in classes_of(tag), f"una fila del menú no mide 44 px: {tag}"
    current = [tag for tag in links if 'aria-current="page"' in tag]
    assert len(current) == 1 and 'href="/como-funciona"' in current[0]
    assert {"border-accent", "font-semibold"} <= set(classes_of(current[0]))


def test_the_menu_says_only_menu_where_no_section_is_current() -> None:
    menu = narrow_menu(header(client(EDITOR).get("/ajustes").text))
    summary = opening(menu, r"<summary\b[^>]*>.*?</summary>")
    assert " ".join(re.sub(r"<[^>]+>", " ", summary).split()) == "Menú"
    assert 'aria-current="page"' not in menu
