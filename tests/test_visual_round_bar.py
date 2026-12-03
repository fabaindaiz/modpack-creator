"""The top bar of the visual round (d-7985ee-dcc0da; plan 2026-12-02-ronda-visual, task 2; REQ-22). The owner saw
the bar «no se muestra entera y requiere scroll lateral»: the sections row scrolled sideways inside its box. Now two
rows at every width (the name and the person's items above, the sections below, from 1536 px too), the sections
compacted by steps (no icons under 1024 px, less padding under 768 px) and, as the net for large text or a new
section, wrapped onto a second line instead of scrolled. These tests read the HTML; whether it fits is the sweep's
`section_scroll` (scripts/visual_sweep.py), at 360, 1024 and 1280 px.
"""
import re

from src.model.users import Actor
from tests._actors import EDITOR, OPERATOR
from tests.test_web_base import client
from tests.test_web_header import classes_of, desktop_nav, header, narrow_menu, opening


def bar_of(actor: Actor = EDITOR, path: str = "/") -> str:
    return header(client(actor).get(path).text)


def test_the_sections_row_wraps_and_never_scrolls_sideways() -> None:
    for actor in (EDITOR, OPERATOR):
        nav = desktop_nav(bar_of(actor))
        nav_classes = classes_of(opening(nav, r"<nav\b[^>]*>"))
        ul_classes = classes_of(opening(nav, r"<ul\b[^>]*>"))
        scrolls = [c for c in nav_classes + ul_classes if re.search(r"(^|:)overflow-(x-)?(auto|scroll)$", c)]
        assert not scrolls, f"la fila de secciones se desplaza de lado (REQ-22): {scrolls}"
        assert "flex-wrap" in ul_classes, ul_classes
        assert "flex-nowrap" not in " ".join(ul_classes), ul_classes


def test_the_sections_take_a_row_of_their_own_at_every_width() -> None:
    """d-7985ee-dcc0da: two rows also from 1536 px. No breakpoint brings the row back beside the name."""
    nav_classes = classes_of(opening(desktop_nav(bar_of()), r"<nav\b[^>]*>"))
    assert {"order-last", "w-full"} <= set(nav_classes)
    back = [c for c in nav_classes if ":" in c and re.search(r":(order-|w-auto|flex-1|mx-0)", c)]
    assert not back, f"una variante devuelve las secciones a la fila del nombre: {back}"


def test_the_sections_compact_by_steps() -> None:
    """Under 1024 px no icons; under 768 px less padding; every label on one line (`wrapped_labels`)."""
    nav = desktop_nav(bar_of())
    links = re.findall(r"<a\b[^>]*>.*?</a>", nav, re.S)
    assert len(links) == 7
    for link in links:
        classes = classes_of(opening(link, r"<a\b[^>]*>"))
        assert "whitespace-nowrap" in classes, link
        assert "px-2.5" in classes and "max-md:px-1.5" in classes, classes
        icons = re.findall(r"<svg\b[^>]*>", link)
        assert len(icons) == 1 and "max-lg:hidden" in classes_of(icons[0]), icons


def test_the_menu_stays_under_sm() -> None:
    """D9: under `sm:` the sections go behind «Menú»; the row is hidden there."""
    bar = bar_of()
    assert "max-sm:hidden" in classes_of(opening(desktop_nav(bar), r"<nav\b[^>]*>"))
    menu = narrow_menu(bar)
    assert "sm:hidden" in classes_of(opening(menu, r"<nav\b[^>]*>"))
    assert "Menú" in opening(menu, r"<summary\b[^>]*>.*?</summary>")
