"""Three data badges leave the info tone (d-7985ee-f07e3e): «Vía X» (the way a mod comes through), «Fijado
<versión>» (the pin) and the Modrinth side of a mod's card were blue with a dot, the look of the «Por hacer»
state. Each is a datum: a neutral rectangle with no dot, on one line. Blue with a dot stays for an info state,
as «Por hacer» on the dashboard. Each case is the real page, rendered through its route."""
import re
from typing import Any

import pytest

from tests.test_visual_round_batch_c1 import bridged
from tests.test_visual_round_badges import SVG

# A badge as `ui.badge` writes it: its classes, its attributes and what it holds up to its closing tag (a
# badge never nests a span, save the screen reader's word after a state icon).
BADGE = re.compile(r'<span class="(inline-flex items-center [^"]*)"([^>]*)>(.*?)</span>', re.S)
INFO_CLASSES = {"bg-info-soft", "text-info", "ring-info/20"}


def badges(html: str) -> list[tuple[list[str], str, str]]:
    """Each badge of a page: its classes, its attributes and its text."""
    return [(classes.split(), attributes, inner) for classes, attributes, inner in BADGE.findall(html)]


def said(inner: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", inner).split())


def the_badge(html: str, starts: str) -> tuple[list[str], str]:
    found = [(classes, inner) for classes, _, inner in badges(html) if said(inner).startswith(starts)]
    assert len(found) == 1, (starts, [said(inner) for _, _, inner in badges(html)])
    return found[0]


def assert_a_datum(classes: list[str], inner: str) -> None:
    assert "rounded" in classes and "rounded-full" not in classes and "rounded-lg" not in classes, classes
    assert {"bg-subtle", "text-ink-soft"} <= set(classes), classes
    assert not INFO_CLASSES & set(classes), f"still in the info tone: {classes}"
    assert not any(c.startswith("ring") for c in classes), classes
    assert "whitespace-nowrap" in classes, "a short datum never wraps"
    assert not SVG.findall(inner), f"a datum draws no state dot: {inner}"


# --- The pack's page: the way in a mod's row and in the «Vía puente» view, and the pin ----------------------

def pack_page(prepare: Any, vista: str = "todos") -> str:
    from tests.test_web_modpacks import BUNDLE_ID, setup

    client, modpack, _ = setup()
    prepare(modpack)
    response = client.get(f"/modpacks/{BUNDLE_ID}", params={"vista": vista})
    assert response.status_code == 200, response.text[:500]
    return response.text


def through_a_bridge(modpack: Any) -> None:
    from tests.test_web_modpacks import row

    bridged(modpack)
    modpack.rows = [row("N", "NativeMod", "admin", side="include"),
                    row("F", "FabricMod", "admin", side="include", via="connector", native="alcanza")]


def via_view(html: str) -> str:
    start = html.index('data-vista="puente"')
    return html[start:html.index("</ul>", start)]


def test_the_way_in_a_mods_row_is_a_neutral_datum() -> None:
    from tests.test_web_modpacks import card

    assert_a_datum(*the_badge(card(pack_page(through_a_bridge), "F"), "Vía Connector (Fabric)"))


def test_the_way_in_the_via_view_is_a_neutral_datum() -> None:
    assert_a_datum(*the_badge(via_view(pack_page(through_a_bridge, "puente")), "Vía Connector (Fabric)"))


def test_the_pin_is_a_neutral_datum() -> None:
    from tests.test_web_modpacks import card, row
    from tests.test_web_pin_origins import origins

    def pinned(modpack: Any) -> None:
        modpack.rows = [row("P1", "MixinTrace Reborn", pinned=True, pinned_version="mt-pack", pin_origins=origins()),
                        row("P2", "Sodium")]

    assert_a_datum(*the_badge(card(pack_page(pinned), "P1"), "Fijado 1.0.4 · modpack"))


# --- The mod's card: the side Modrinth gives --------------------------------------------------------------

@pytest.mark.parametrize("path", ["/mods/AANobbMI", "/mods/AANobbMI/panel"])
def test_the_modrinth_side_is_a_neutral_datum(path: str) -> None:
    from tests.test_web_mods import HTMX, setup

    client, _ = setup()
    response = client.get(path, headers=HTMX)
    assert response.status_code == 200, response.text[:500]
    found = [(classes, inner) for classes, attributes, inner in badges(response.text)
             if 'title="El lado según Modrinth"' in attributes]
    assert len(found) == 1, found
    assert said(found[0][1]), "the side badge says the side"
    assert_a_datum(*found[0])


# --- «Por hacer» keeps the info state ---------------------------------------------------------------------

def test_por_hacer_keeps_its_info_state_with_its_dot() -> None:
    from tests._actors import OPERATOR
    from tests.test_web_base import client, default_fakes
    from tests.test_web_home import strip

    section = strip(client(OPERATOR, default_fakes()).get("/").text)
    found = [(classes, inner) for classes, _, inner in badges(section) if said(inner) == "Por hacer"]
    assert found, "the dashboard shows no «Por hacer» badge"
    for classes, inner in found:
        assert INFO_CLASSES <= set(classes) and "rounded-full" in classes, classes
        assert [name for _, name in SVG.findall(inner)] == ["circle-dot"], inner


def test_the_datum_check_sees_an_info_badge() -> None:
    from tests.test_visual_round_badges import render

    classes, inner = the_badge(render('{{ ui.badge("Vía Connector (Fabric)", "info") }}'), "Vía")
    with pytest.raises(AssertionError):
        assert_a_datum(classes, inner)
