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
    for label in ("Ajustes", "Color de acento", "Índigo", "Verde", "Guardar", "Se guardan en este navegador."):
        assert label in text, label
    assert re.search(r'<form\b[^>]*method="post"[^>]*action="/ajustes"', text)
    indigo = re.search(r'<input\b[^>]*type="radio"[^>]*name="accent"[^>]*value="indigo"[^>]*>', text)
    green = re.search(r'<input\b[^>]*type="radio"[^>]*name="accent"[^>]*value="green"[^>]*>', text)
    assert indigo and green
    assert " checked" in indigo.group() and " checked" not in green.group(), "sin cookie, el índigo está elegido"


# Every accent «Ajustes» offers, in its order, with its visible name (owner, 2026-12-01: indigo and green;
# d-7985ee-2e2be0: violet and fuchsia).
ACCENT_NAMES = {"indigo": "Índigo", "green": "Verde", "violet": "Violeta", "fuchsia": "Fucsia"}


def test_the_accent_offers_the_owner_s_themes_in_order() -> None:
    labels = re.findall(r"<label\b[^>]*>(.*?)</label>", fieldset_of(client(EDITOR).get("/ajustes").text, "accent"),
                        re.S)
    values = [re.search(r'value="([^"]+)"', label).group(1) for label in labels]  # type: ignore[union-attr]
    assert values == list(ACCENT_NAMES)


@pytest.mark.parametrize("accent", list(ACCENT_NAMES))
def test_each_option_has_a_swatch_of_its_colour_and_its_name(accent: str) -> None:
    """Each option shows its colour's swatch beside its name, in the same label as its radio."""
    labels = re.findall(r"<label\b[^>]*>(.*?)</label>", fieldset_of(client(EDITOR).get("/ajustes").text, "accent"),
                        re.S)
    label = next((label for label in labels if f'value="{accent}"' in label), None)
    assert label, accent
    assert re.search(rf'<span\b[^>]*class="[^"]*\bbg-swatch-{accent}\b[^"]*"[^>]*aria-hidden="true"', label)
    assert ACCENT_NAMES[accent] in re.sub(r"<[^>]+>", " ", label)


@pytest.mark.parametrize("accent", ["green", "violet", "fuchsia"])
def test_an_accent_is_chosen_when_the_cookie_says_it(accent: str) -> None:
    text = with_accent(client(EDITOR), accent).get("/ajustes").text
    chosen = re.search(rf'<input\b[^>]*value="{accent}"[^>]*>', text)
    assert chosen and " checked" in chosen.group()
    assert text.count(" checked") == 3, "un solo acento elegido, más fechas y detalles"


@pytest.mark.parametrize("accent", ["green", "violet", "fuchsia"])
@pytest.mark.parametrize("path", ["/", "/ajustes"])
def test_the_accent_cookie_marks_the_html_element(path: str, accent: str) -> None:
    assert f'data-accent="{accent}"' in html_tag(with_accent(client(EDITOR), accent).get(path).text)


@pytest.mark.parametrize("accent", ["violet", "fuchsia"])
def test_saving_a_new_accent_sets_its_cookie(accent: str) -> None:
    response = client(EDITOR).post("/ajustes", data={"accent": accent}, headers=SAME_ORIGIN)
    assert response.status_code == 303 and response.headers["location"] == "/ajustes?guardado=1"
    assert set_cookies(response)["accent"].startswith(f"accent={accent};")


@pytest.mark.parametrize("value", [None, "indigo", "red", "Green", "verde", "", "Violet", "violeta", "fucsia",
                                   "purple", 'violet" onload="x'])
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
    assert fieldset and "Elige Índigo, Verde, Violeta o Fucsia." in fieldset.group()
    radios = re.findall(r'<input\b[^>]*type="radio"[^>]*>', fieldset.group())
    assert len(radios) == 4 and all('aria-invalid="true"' in radio for radio in radios)
    described = re.search(r'<fieldset\b[^>]*aria-describedby="([^"]*)"', fieldset.group())
    assert described and "accent-error" in described.group(1).split()
    assert re.search(r'<p\b[^>]*id="accent-error"[^>]*>\s*Elige Índigo, Verde, Violeta o Fucsia\.', fieldset.group())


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


# --- «Fechas» (D17) and «Detalles técnicos» (D16), owner 2026-12-01 -------------------------------
# Two more settings in the same form, kept as the accent is: a cookie per setting, read on the
# server. «Fechas»: `dates` = `relative` (the default, «Relativas») or `absolute` («Fecha y hora»).
# «Detalles técnicos»: `tech` = `off` (the default, «Ocultos») or `on` («Visibles»), which marks
# `<html data-tech="on">` and shows ids, slugs, sha512 and the loader's exact version in their line.
# A save sets only what the form sent; a value out of its list is refused by its own field.

SETTINGS = {
    "dates": ("Fechas", [("relative", "Relativas"), ("absolute", "Fecha y hora")], "Elige Relativas o Fecha y hora."),
    "tech": ("Detalles técnicos", [("off", "Ocultos"), ("on", "Visibles")], "Elige Ocultos o Visibles."),
}


def test_the_tech_setting_names_the_slug_as_the_panel_does() -> None:
    """Review C, Important 4 (P9): the slug has one name in the panel, «nombre corto»; never «slug»."""
    shown = " ".join(re.sub(r"<[^>]+>", " ", fieldset_of(client(EDITOR).get("/ajustes").text, "tech")).split())
    assert "Visibles muestra ids, nombres cortos, la huella de cada archivo" in shown and "slug" not in shown


def fieldset_of(text: str, name: str) -> str:
    for fieldset in re.findall(r"<fieldset\b.*?</fieldset>", text, re.S):
        if f'name="{name}"' in fieldset:
            return str(fieldset)
    raise AssertionError(f"no hay un fieldset con {name}")


def radio(fieldset: str, value: str) -> str:
    found = re.search(rf'<input\b[^>]*type="radio"[^>]*value="{value}"[^>]*>', fieldset)
    assert found, value
    return found.group()


def cookie_attributes(cookie: str) -> dict[str, str]:
    return {part.strip().split("=")[0].lower(): part.strip() for part in cookie.split(";")[1:]}


def set_cookies(response: object) -> dict[str, str]:
    """Each cookie the response sets: its name -> the whole header."""
    headers = response.headers.get_list("set-cookie")  # type: ignore[attr-defined]
    return {header.split("=", 1)[0]: header for header in headers}


@pytest.mark.parametrize("name", list(SETTINGS))
def test_each_setting_has_its_legend_options_and_the_default_recommended(name: str) -> None:
    legend, options, _ = SETTINGS[name]
    text = client(EDITOR).get("/ajustes").text
    fieldset = fieldset_of(text, name)
    assert re.search(rf"<legend\b[^>]*>{legend}</legend>", fieldset)
    labels = re.findall(r"<label\b[^>]*>(.*?)</label>", fieldset, re.S)
    assert len(labels) == len(options)
    for (value, label), markup in zip(options, labels):
        assert f'value="{value}"' in markup and label in markup
    (default, _), (other, _) = options
    assert " checked" in radio(fieldset, default) and " checked" not in radio(fieldset, other)
    assert "(recomendado)" in labels[0] and "(recomendado)" not in labels[1]
    hint = re.search(r'<fieldset\b[^>]*aria-describedby="([^"]*)"', fieldset)
    assert hint and f"{name}-hint" in hint.group(1).split()
    assert re.search(rf'<p\b[^>]*id="{name}-hint"', fieldset)


def test_the_form_says_once_where_the_settings_are_kept() -> None:
    text = client(EDITOR).get("/ajustes").text
    # Three settings: «Se guardan» (owner, 2026-12-01).
    assert text.count("Se guardan en este navegador.") == 1 and "Se guarda en este navegador." not in text
    for fieldset in re.findall(r"<fieldset\b.*?</fieldset>", text, re.S):
        described = re.search(r'aria-describedby="([^"]*)"', fieldset)
        assert described and "settings-hint" in described.group(1).split()


@pytest.mark.parametrize(("name", "value"), [("dates", "absolute"), ("tech", "on")])
def test_the_chosen_option_is_checked_from_its_cookie(name: str, value: str) -> None:
    test_client = client(EDITOR)
    test_client.cookies.set(name, value)
    assert " checked" in radio(fieldset_of(test_client.get("/ajustes").text, name), value)


@pytest.mark.parametrize(("name", "value"), [("dates", "absolute"), ("dates", "relative"), ("tech", "on"), ("tech", "off")])
def test_saving_a_setting_keeps_it_in_its_cookie(name: str, value: str) -> None:
    response = client(EDITOR).post("/ajustes", data={name: value}, headers=SAME_ORIGIN)
    assert response.status_code == 303 and response.headers["location"] == "/ajustes?guardado=1"
    cookies = set_cookies(response)
    assert list(cookies) == [name], "solo se guarda lo que el formulario mandó"
    assert cookies[name].startswith(f"{name}={value};")
    attributes = cookie_attributes(cookies[name])
    assert attributes["path"] == "Path=/"
    assert attributes["samesite"].lower() == "samesite=lax"
    assert attributes["max-age"] == f"Max-Age={ONE_YEAR}"
    assert "httponly" in attributes and "secure" in attributes


def test_the_whole_form_saves_every_setting() -> None:
    response = client(OPERATOR).post("/ajustes", data={"accent": "green", "dates": "absolute", "tech": "on"},
                                     headers=SAME_ORIGIN)
    assert response.status_code == 303
    cookies = set_cookies(response)
    assert cookies["accent"].startswith("accent=green;")
    assert cookies["dates"].startswith("dates=absolute;")
    assert cookies["tech"].startswith("tech=on;")


@pytest.mark.parametrize("name", list(SETTINGS))
def test_an_unknown_value_is_refused_by_its_own_field(name: str) -> None:
    _, _, error = SETTINGS[name]
    response = client(EDITOR).post("/ajustes", data={"accent": "green", name: "x"}, headers=SAME_ORIGIN)
    assert response.status_code == 422
    assert "set-cookie" not in response.headers, "un campo inválido no guarda ninguno"
    fieldset = fieldset_of(response.text, name)
    assert error in fieldset
    radios = re.findall(r'<input\b[^>]*type="radio"[^>]*>', fieldset)
    assert len(radios) == 2 and all('aria-invalid="true"' in r for r in radios)
    described = re.search(r'<fieldset\b[^>]*aria-describedby="([^"]*)"', fieldset)
    assert described and f"{name}-error" in described.group(1).split()
    assert re.search(rf'<p\b[^>]*id="{name}-error"[^>]*>\s*{re.escape(error)}', fieldset)
    # The other fields are not marked.
    accent = fieldset_of(response.text, "accent")
    assert "aria-invalid" not in accent and "accent-error" not in accent


@pytest.mark.parametrize("path", ["/", "/ajustes"])
def test_the_tech_cookie_marks_the_html_element(path: str) -> None:
    test_client = client(EDITOR)
    test_client.cookies.set("tech", "on")
    assert 'data-tech="on"' in html_tag(test_client.get(path).text)


@pytest.mark.parametrize("value", [None, "off", "On", "1", "yes", ""])
def test_any_other_tech_value_shows_no_details(value: str | None) -> None:
    test_client = client(EDITOR)
    if value is not None:
        test_client.cookies.set("tech", value)
    assert "data-tech" not in html_tag(test_client.get("/").text)


def test_a_saved_fecha_y_hora_makes_the_dates_absolute() -> None:
    """D17 end to end: the cookie the form sets is the one `ui.when` reads."""
    test_client = client(EDITOR)
    response = test_client.post("/ajustes", data={"dates": "absolute"}, headers=SAME_ORIGIN)
    test_client.cookies.set("dates", set_cookies(response)["dates"].split(";")[0].split("=", 1)[1])
    page = test_client.get("/ajustes").text
    assert " checked" in radio(fieldset_of(page, "dates"), "absolute")


# --- «Ver más» (P19) and `tech-on:` (D16) ---------------------------------------------------------

def render_more(source: str, **context: object) -> str:
    from src.web import templates

    return templates.env.from_string('{% import "_macros.html" as ui %}' + source).render(**context)


def request_with(cookie: str = "") -> object:
    from starlette.requests import Request

    headers = [(b"cookie", cookie.encode())] if cookie else []
    return Request({"type": "http", "method": "GET", "path": "/", "headers": headers, "query_string": b""})


def test_ver_mas_opens_the_exact_details_with_any_input() -> None:
    """P19: with the setting off each row has a «Ver más» that shows what is exact. A <details>: the
    pointer, the finger and the keyboard open it, and it works without JavaScript; never a `title`."""
    from src.web import request_context

    request_context(request_with())  # type: ignore[arg-type]
    text = render_more('{% call ui.more("mod-p1") %}<code>sodium</code>{% endcall %}')
    details = re.fullmatch(r'<details id="mod-p1" data-more[^>]*>\s*<summary\b([^>]*)>Ver más</summary>\s*'
                           r'(.*?)\s*</details>', text, re.S)
    assert details, text
    assert "touch-target" in details.group(1) and "focus-visible:outline" in details.group(1)
    assert "<code>sodium</code>" in details.group(2)
    assert "title=" not in text


def test_with_tech_on_the_details_are_in_line() -> None:
    from src.web import request_context

    try:
        assert request_context(request_with("tech=on"))["tech"] == "on"  # type: ignore[arg-type]
        text = render_more('{% call ui.more("mod-p1") %}<code>sodium</code>{% endcall %}')
        assert "<details" not in text and "Ver más" not in text
        assert re.fullmatch(r'<span id="mod-p1" data-more[^>]*><code>sodium</code></span>', text), text
    finally:
        # Review B, N-5: a failed assertion must not leave the details in line for later renders.
        request_context(request_with())  # type: ignore[arg-type]


TECH_ON_VARIANT = re.compile(r"""@custom-variant\s+tech-on\s*\(\s*&:where\(\s*\[data-tech=["']on["']\]\s*\*\s*\)\s*\)\s*;""")


def test_app_css_defines_the_tech_on_variant() -> None:
    """`tech-on:inline` shows a detail in line inside `<html data-tech="on">`, as `accent-green:` does."""
    from src.web import TEMPLATES_DIR as templates_dir

    assert TECH_ON_VARIANT.search((templates_dir.parent / "assets" / "app.css").read_text())
