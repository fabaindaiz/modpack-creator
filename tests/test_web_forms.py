"""D5 (F2, task 3): a form that fails validation draws itself again with the error under its field,
not a generic notice in the corner. The field says `aria-invalid` and `aria-describedby` the error;
the error is `ui.field_error`. `INVALID_FORM` stays the last resort for a form that cannot say."""
import re
from typing import Any

from jinja2 import Environment, FileSystemLoader

from src.model.pterodactyl import PterodactylServer
from src.web import TEMPLATES_DIR
from tests._actors import EDITOR, OPERATOR
from tests.test_web_import import setup as import_setup
from tests.test_web_modpacks import BUNDLE_ID, HTMX, setup_all

NOTICE = "data-notice"


def tag(html: str, field_id: str) -> str:
    """The opening tag of the element with this id."""
    found = re.search(r'<(?:input|select)\b[^>]*\bid="%s"[^>]*>' % re.escape(field_id), html)
    assert found, f"no hay un campo con id {field_id}"
    return found.group()


def assert_error_under(html: str, field_id: str, message: str) -> None:
    field = tag(html, field_id)
    assert 'aria-invalid="true"' in field, field
    described = re.search(r'aria-describedby="([^"]*)"', field)
    assert described and f"{field_id}-error" in described.group(1).split(), field
    error = re.search(r'<p\b[^>]*id="%s-error"[^>]*>\s*([^<]*?)\s*</p>' % re.escape(field_id), html)
    assert error and error.group(1) == message, html
    assert NOTICE not in html, "el error va bajo el campo, no en el aviso de la esquina"
    assert html.index(f'id="{field_id}"') < html.index(f'id="{field_id}-error"')


def test_the_macro_writes_the_error_with_its_id() -> None:
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR), autoescape=True)
    macro = env.from_string('{% import "_macros.html" as ui %}{{ ui.field_error("name", "Falta <algo>.") }}').render()
    assert macro == '<p id="name-error" class="text-sm text-danger">Falta &lt;algo&gt;.</p>'


def test_add_by_id_shows_its_error_under_the_field() -> None:
    client, modpack, _ = setup_all(EDITOR)[:3]
    response = client.post(f"/modpacks/{BUNDLE_ID}/projects", headers={**HTMX, "HX-Trigger": "add-ref-form"},
                           data={"ref": "no es un slug"})
    assert response.status_code == 422
    assert response.headers["HX-Retarget"] == "#add-ref-form" and response.headers["HX-Reswap"] == "outerHTML"
    assert_error_under(response.text, "add-ref", "Escribe solo el identificador del mod, sin espacios ni símbolos.")
    assert 'value="no es un slug"' in response.text, "lo escrito se conserva"
    assert modpack.calls == []


def test_add_by_id_with_nothing_sent_shows_its_error_too() -> None:
    client = setup_all(EDITOR)[0]
    response = client.post(f"/modpacks/{BUNDLE_ID}/projects", headers={**HTMX, "HX-Trigger": "add-ref-form"}, data={})
    assert response.status_code == 422
    assert_error_under(response.text, "add-ref", "Escribe el identificador del mod.")


def test_a_search_hit_keeps_its_notice() -> None:
    """Another form posts to the same route: with no field of its own to show it, the notice stays."""
    client = setup_all(EDITOR)[0]
    response = client.post(f"/modpacks/{BUNDLE_ID}/projects", headers={**HTMX, "HX-Trigger": "hit-add-x"}, data={"ref": "a b"})
    assert response.status_code == 422 and NOTICE in response.text and "HX-Retarget" not in response.headers


def test_import_shows_its_error_under_the_field() -> None:
    client, fake = import_setup()
    response = client.post("/modpacks/importar", headers={**HTMX, "HX-Trigger": "import-ref-form"}, data={"ref": "  "})
    assert response.status_code == 422 and fake.calls == []
    assert response.headers["HX-Retarget"] == "#import-forms" and response.headers["HX-Reswap"] == "outerHTML"
    assert_error_under(response.text, "import-ref", "Escribe la URL o el identificador del modpack de Modrinth.")
    # The other forms come back with it, intact.
    assert 'id="import-file"' in response.text and 'name="archivo"' in response.text


def test_import_with_no_file_shows_its_error_under_the_file() -> None:
    client, fake = import_setup()
    response = client.post("/modpacks/importar", headers={**HTMX, "HX-Trigger": "import-file-form"},
                           files={"archivo": ("", b"", "application/octet-stream")})
    assert response.status_code == 422 and fake.calls == []
    assert_error_under(response.text, "import-file", "Elige un archivo .mrpack o un zip.")


def test_import_that_cannot_tell_its_form_keeps_the_notice() -> None:
    client, fake = import_setup()
    response = client.post("/modpacks/importar", headers=HTMX, data={"ref": "  "})
    assert response.status_code == 422 and NOTICE in response.text and "HX-Retarget" not in response.headers


def test_link_server_shows_its_error_under_the_field() -> None:
    client, _, _, _, ptero = setup_all(OPERATOR)
    ptero.servers = [PterodactylServer.model_construct(id="srv1", name="Survival", bundle_id=None,
                                                       is_suspended=False, status=None)]
    response = client.post(f"/modpacks/{BUNDLE_ID}/servidores", headers={**HTMX, "HX-Trigger": "link-server-form"},
                           data={"server_id": "no valido!"})
    assert response.status_code == 422
    assert response.headers["HX-Retarget"] == "#link-server-form" and response.headers["HX-Reswap"] == "outerHTML"
    assert_error_under(response.text, "link-server", "Elige un servidor de la lista.")
    assert '<option value="srv1"' in response.text, "el formulario vuelve con su lista"
    assert getattr(ptero, "linked", []) == []


def test_link_server_from_another_form_keeps_the_notice() -> None:
    client = setup_all(OPERATOR)[0]
    response = client.post(f"/modpacks/{BUNDLE_ID}/servidores", headers=HTMX, data={"server_id": "no valido!"})
    assert response.status_code == 422 and NOTICE in response.text and "HX-Retarget" not in response.headers


def test_the_detail_page_ids_its_forms() -> None:
    client, _, _, _, ptero = setup_all(OPERATOR)
    ptero.servers = [PterodactylServer.model_construct(id="srv1", name="Survival", bundle_id=None,
                                                       is_suspended=False, status=None)]
    text = client.get(f"/modpacks/{BUNDLE_ID}").text
    assert re.search(r'<form\b[^>]*\bid="add-ref-form"', text) and 'id="add-ref-error"' not in text
    assert re.search(r'<form\b[^>]*\bid="link-server-form"', text)


def test_settings_shows_its_error_under_the_field() -> None:
    from tests.test_web_settings import SAME_ORIGIN, client as settings_client

    response = settings_client(EDITOR).post("/ajustes", data={"accent": "red"}, headers=SAME_ORIGIN)
    assert response.status_code == 422
    html: Any = response.text
    fieldset = re.search(r"<fieldset\b.*?</fieldset>", html, re.S)
    assert fieldset and re.search(r'<p\b[^>]*id="accent-error"[^>]*>\s*Elige Índigo o Verde\.', fieldset.group())
    # Only the refused field is marked: Ajustes has three fieldsets since task 1b (tests/test_web_settings.py).
    radios = re.findall(r'<input\b[^>]*type="radio"[^>]*>', fieldset.group())
    assert radios and all('aria-invalid="true"' in radio for radio in radios)


def test_the_generic_notice_stays_as_the_last_resort() -> None:
    """A route with no field to show the error under still answers with INVALID_FORM."""
    client = setup_all(EDITOR)[0]
    response = client.post("/modpacks", headers=HTMX, data={"version": "1.21.1", "loader": "fabric"})
    assert response.status_code == 422 and "Revisa los datos del formulario." in response.text
