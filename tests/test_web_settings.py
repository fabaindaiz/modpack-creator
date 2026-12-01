"""«Ajustes» (owner, 2026-12-01): the accent colour, kept per browser in a cookie.

Indigo stays the default accent; a green accent theme is offered, «improved»: every state that reads
green carries a check icon and its text (P2). The choice is an `accent` cookie, read on the server, so
`<html data-accent>` arrives with the page: no flash and no inline script (the CSP, d-7985ee-491c83).
Any signed-in role may change it: it only touches the person's browser, no service writes.
"""
import re

import pytest
from fastapi.testclient import TestClient

from src.web import TEMPLATES_DIR
from tests._actors import EDITOR, OPERATOR
from tests.test_web_base import client

SAME_ORIGIN = {"Sec-Fetch-Site": "same-origin"}
HTML_TAG = re.compile(r"<html\b[^>]*>")
ONE_YEAR = 365 * 24 * 60 * 60


def html_tag(response_text: str) -> str:
    found = HTML_TAG.search(response_text)
    assert found, "la página no tiene <html>"
    return found.group()


def with_accent(test_client: TestClient, value: str) -> TestClient:
    test_client.cookies.set("accent", value)
    return test_client


@pytest.mark.parametrize("actor", [EDITOR, OPERATOR], ids=["editor", "operador"])
def test_the_settings_page_offers_the_accent_to_every_role(actor: object) -> None:
    response = client(actor).get("/ajustes")  # type: ignore[arg-type]
    assert response.status_code == 200
    text = response.text
    for label in ("Ajustes", "Color de acento", "Índigo", "Verde", "Guardar", "Se guarda en este navegador."):
        assert label in text, label
    assert re.search(r'<form\b[^>]*method="post"[^>]*action="/ajustes"', text)
    indigo = re.search(r'<input\b[^>]*type="radio"[^>]*name="accent"[^>]*value="indigo"[^>]*>', text)
    green = re.search(r'<input\b[^>]*type="radio"[^>]*name="accent"[^>]*value="green"[^>]*>', text)
    assert indigo and green
    assert " checked" in indigo.group() and " checked" not in green.group(), "sin cookie, el índigo está elegido"


def test_each_option_has_a_swatch_of_its_colour() -> None:
    text = client(EDITOR).get("/ajustes").text
    assert re.search(r'class="[^"]*\bbg-swatch-indigo\b', text)
    assert re.search(r'class="[^"]*\bbg-swatch-green\b', text)


def test_the_green_option_is_chosen_when_the_cookie_says_green() -> None:
    text = with_accent(client(EDITOR), "green").get("/ajustes").text
    green = re.search(r'<input\b[^>]*value="green"[^>]*>', text)
    assert green and " checked" in green.group()


@pytest.mark.parametrize("path", ["/", "/ajustes"])
def test_the_green_cookie_marks_the_html_element(path: str) -> None:
    assert 'data-accent="green"' in html_tag(with_accent(client(EDITOR), "green").get(path).text)


@pytest.mark.parametrize("value", [None, "indigo", "red", "Green", "verde", ""])
def test_any_other_cookie_value_is_indigo(value: str | None) -> None:
    test_client = client(EDITOR)
    if value is not None:
        with_accent(test_client, value)
    assert "data-accent" not in html_tag(test_client.get("/").text)


def test_saving_green_sets_the_cookie_and_comes_back_with_a_notice() -> None:
    response = client(EDITOR).post("/ajustes", data={"accent": "green"}, headers=SAME_ORIGIN)
    assert response.status_code == 303
    assert response.headers["location"] == "/ajustes?guardado=1"
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("accent=green;")
    attributes = {part.strip().split("=")[0].lower(): part.strip() for part in cookie.split(";")[1:]}
    assert attributes["path"] == "Path=/"
    assert attributes["samesite"].lower() == "samesite=lax"
    assert attributes["max-age"] == f"Max-Age={ONE_YEAR}"
    assert "httponly" in attributes and "secure" in attributes


def test_saving_indigo_keeps_the_choice_in_the_cookie() -> None:
    """Choosing indigo is a choice, kept like green: if the default ever changes, it still holds."""
    response = with_accent(client(OPERATOR), "green").post("/ajustes", data={"accent": "indigo"}, headers=SAME_ORIGIN)
    assert response.status_code == 303
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("accent=indigo;")
    attributes = {part.strip().split("=")[0].lower(): part.strip() for part in cookie.split(";")[1:]}
    assert attributes["path"] == "Path=/"
    assert attributes["samesite"].lower() == "samesite=lax"
    assert attributes["max-age"] == f"Max-Age={ONE_YEAR}"
    assert "httponly" in attributes and "secure" in attributes


def test_a_chosen_indigo_holds_when_the_default_is_another(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.web.DEFAULT_ACCENT", "green")
    assert "data-accent" not in html_tag(with_accent(client(EDITOR), "indigo").get("/").text)


def test_without_a_cookie_the_page_takes_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.web.DEFAULT_ACCENT", "green")
    assert 'data-accent="green"' in html_tag(client(EDITOR).get("/").text)


@pytest.mark.parametrize(("https_only", "secure"), [(None, True), ("true", True), ("false", False)],
                         ids=["default", "true", "false"])
def test_the_cookie_is_secure_as_the_session_is(monkeypatch: pytest.MonkeyPatch, https_only: str | None,
                                                 secure: bool) -> None:
    """main.py and settings.py read SESSION_HTTPS_ONLY the same way: plain HTTP (a local run) gets no Secure."""
    if https_only is None:
        monkeypatch.delenv("SESSION_HTTPS_ONLY", raising=False)
    else:
        monkeypatch.setenv("SESSION_HTTPS_ONLY", https_only)
    response = client(EDITOR).post("/ajustes", data={"accent": "green"}, headers=SAME_ORIGIN)
    attributes = {part.strip().split("=")[0].lower() for part in response.headers["set-cookie"].split(";")[1:]}
    assert ("secure" in attributes) is secure


def test_an_unknown_accent_is_refused_by_its_field() -> None:
    response = client(EDITOR).post("/ajustes", data={"accent": "red"}, headers=SAME_ORIGIN)
    assert response.status_code == 422
    assert "set-cookie" not in response.headers
    fieldset = re.search(r"<fieldset\b.*?</fieldset>", response.text, re.S)
    assert fieldset and "Elige Índigo o Verde." in fieldset.group()
    radios = re.findall(r'<input\b[^>]*type="radio"[^>]*>', fieldset.group())
    assert len(radios) == 2 and all('aria-invalid="true"' in radio for radio in radios)
    described = re.search(r'<fieldset\b[^>]*aria-describedby="([^"]*)"', fieldset.group())
    assert described and "accent-error" in described.group(1).split()
    assert re.search(r'<p\b[^>]*id="accent-error"[^>]*>\s*Elige Índigo o Verde\.', fieldset.group())


def test_a_save_from_another_site_is_refused() -> None:
    response = client(EDITOR).post("/ajustes", data={"accent": "green"}, headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 403
    assert "set-cookie" not in response.headers


def test_the_saved_notice_sits_in_the_section_not_the_global_stack() -> None:
    """D5: the result next to what changed; the stack at the top right is only for what is global."""
    text = client(EDITOR).get("/ajustes?guardado=1").text
    notices = re.search(r'<div id="notices"[^>]*>(.*?)</div>', text, re.S)
    assert notices and "Ajustes guardados." not in notices.group(1)
    section = re.search(r"<section\b.*?</section>", text, re.S)
    assert section and "Ajustes guardados." in section.group()
    assert "Ajustes guardados." not in client(EDITOR).get("/ajustes").text


def test_the_person_s_name_in_the_header_links_to_the_settings() -> None:
    text = client(EDITOR).get("/").text
    # From `sm:` the name, truncated inside; below it an icon with the name sr-only (tests/test_web_header.py).
    link = re.search(r'<a\b[^>]*href="/ajustes"[^>]*>\s*<svg\b.*?</svg>\s*<span class="max-sm:sr-only sm:truncate">'
                     + re.escape(EDITOR.name) + r"</span>\s*</a>", text, re.S)
    assert link, "el nombre de la persona no es un enlace a /ajustes, truncado por dentro"
    classes = re.search(r'class="([^"]*)"', link.group())
    assert classes and "touch-target" in classes.group(1).split()
    assert f'title="{EDITOR.name}"' in link.group()


CLIPS = {"truncate", "overflow-hidden", "overflow-clip"}


def test_no_touch_target_clips_its_own_hit_area() -> None:
    """`.touch-target::after` widens the hit area past the box (D6, 28 px); `overflow:hidden` on the same
    element clips it back. The truncation goes on an inner element."""
    hits = []
    for template in sorted(TEMPLATES_DIR.rglob("*.html")):
        for classes in re.findall(r'\bclass="([^"]*)"', template.read_text()):
            tokens = set(classes.split())
            if "touch-target" in tokens and tokens & CLIPS:
                hits.append(f"{template.relative_to(TEMPLATES_DIR)}: {classes}")
    assert not hits, hits


def test_the_settings_are_not_in_the_main_menu() -> None:
    text = client(EDITOR).get("/").text
    nav = re.search(r'<nav aria-label="Secciones".*?</nav>', text, re.S)
    assert nav and 'href="/ajustes"' not in nav.group()


def test_the_settings_page_needs_a_session() -> None:
    response = client(None).get("/ajustes")
    assert response.status_code == 303
    assert response.headers["location"] == "/v1/login?redirect=/ajustes"


def test_the_default_accent_is_marked_recommended() -> None:
    """P15: every setting brings a recommendation; the default option says «(recomendado)» (owner, 2026-12-01)."""
    text = client(EDITOR).get("/ajustes").text
    labels = re.findall(r"<label\b[^>]*>(.*?)</label>", text, re.S)
    indigo = [label for label in labels if 'value="indigo"' in label]
    green = [label for label in labels if 'value="green"' in label]
    assert indigo and "(recomendado)" in indigo[0]
    assert green and "(recomendado)" not in green[0]
