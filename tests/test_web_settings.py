"""«Ajustes» (owner, 2026-12-01): the accent colour, kept per browser in a cookie.

Indigo stays the default accent; a green accent theme is offered, «improved»: every state that reads
green carries a check icon and its text (P2). The choice is an `accent` cookie, read on the server, so
`<html data-accent>` arrives with the page: no flash and no inline script (the CSP, d-7985ee-491c83).
Any signed-in role may change it: it only touches the person's browser, no service writes.
"""
import re

import pytest
from fastapi.testclient import TestClient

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


def test_saving_indigo_deletes_the_cookie() -> None:
    response = with_accent(client(OPERATOR), "green").post("/ajustes", data={"accent": "indigo"}, headers=SAME_ORIGIN)
    assert response.status_code == 303
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("accent=") and "Max-Age=0" in cookie and "Path=/" in cookie


def test_an_unknown_accent_is_refused_by_its_field() -> None:
    response = client(EDITOR).post("/ajustes", data={"accent": "red"}, headers=SAME_ORIGIN)
    assert response.status_code == 422
    assert "set-cookie" not in response.headers
    fieldset = re.search(r"<fieldset\b.*?</fieldset>", response.text, re.S)
    assert fieldset and "Elige Índigo o Verde." in fieldset.group()
    assert 'aria-invalid="true"' in fieldset.group() or "aria-describedby" in fieldset.group()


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
    link = re.search(r'<a\b[^>]*href="/ajustes"[^>]*>\s*' + re.escape(EDITOR.name) + r"\s*</a>", text)
    assert link, "el nombre de la persona no es un enlace a /ajustes"
    classes = re.search(r'class="([^"]*)"', link.group())
    assert classes and {"truncate", "touch-target"} <= set(classes.group(1).split())
    assert f'title="{EDITOR.name}"' in link.group()


def test_the_settings_are_not_in_the_main_menu() -> None:
    text = client(EDITOR).get("/").text
    nav = re.search(r'<nav aria-label="Secciones".*?</nav>', text, re.S)
    assert nav and 'href="/ajustes"' not in nav.group()


def test_the_settings_page_needs_a_session() -> None:
    response = client(None).get("/ajustes")
    assert response.status_code == 303
    assert response.headers["location"] == "/v1/login?redirect=/ajustes"
