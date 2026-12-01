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


def test_the_operator_badge_is_its_shield_under_sm() -> None:
    bar = header(client(OPERATOR).get("/").text)
    badge = re.search(r'<span\b[^>]*title="Puede escribir en los servidores"[^>]*>.*?Operador.*?</span>\s*</span>', bar, re.S)
    assert badge, "no está la insignia «Operador»"
    assert "shield" in used_icons(badge.group())
    assert re.search(r'<span class="max-sm:sr-only">Operador</span>', badge.group()), "«Operador» no pasa a sr-only bajo sm:"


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
