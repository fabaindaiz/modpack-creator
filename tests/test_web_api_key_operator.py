"""The panel's side of operator keys (i-7985ee-fbe0d3): an operator sees the «De operador» checkbox, off by default
(d-7985ee-1488b6); an editor does not, and a forged field from an editor is refused by the service; the list shows
«Operador» beside a marked key (d-7985ee-207f52). Texts «sin ver» (d-7985ee-70ee61)."""
import re

from tests._actors import EDITOR, OPERATOR
from tests.test_web_api_keys import HTMX, NEW_KEY, World, client, world  # noqa: F401  world is a fixture


def checkbox(text: str) -> "re.Match[str] | None":
    return re.search(r'<input\b[^>]*name="operator"[^>]*>', text)


def test_an_operator_sees_the_checkbox_off_by_default(world: World) -> None:
    box = checkbox(client(OPERATOR).get("/ajustes/claves").text)
    assert box is not None and 'type="checkbox"' in box.group() and "checked" not in box.group()


def test_an_editor_does_not_see_the_checkbox(world: World) -> None:
    text = client(EDITOR).get("/ajustes/claves").text
    assert checkbox(text) is None
    assert "Una clave no es de operador ni escribe en un servidor" in text


def test_an_operator_creates_a_marked_key_and_the_list_says_so(world: World) -> None:
    browser = client(OPERATOR)
    assert browser.post("/ajustes/claves", data={**NEW_KEY, "operator": "1"}, headers=HTMX).status_code == 200
    (stored,) = world.keys.keys.values()
    assert stored.operator is True
    row = re.search(r"<tr>.*?Mi script.*?</tr>", browser.get("/ajustes/claves").text, re.S)
    assert row is not None and "Operador" in row.group()


def test_without_the_checkbox_an_operator_s_key_is_unmarked(world: World) -> None:
    assert client(OPERATOR).post("/ajustes/claves", data=NEW_KEY, headers=HTMX).status_code == 200
    (stored,) = world.keys.keys.values()
    assert stored.operator is False


def test_an_editor_forging_the_field_is_refused_and_nothing_is_stored(world: World) -> None:
    response = client(EDITOR).post("/ajustes/claves", data={**NEW_KEY, "operator": "1"}, headers=HTMX)
    assert response.status_code == 403
    assert world.keys.keys == {}
