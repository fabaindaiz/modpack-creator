"""D5 (F2, task 3): a form that fails validation draws itself again with the error under its field,
not a generic notice in the corner. The field says `aria-invalid` and `aria-describedby` the error;
the error is `ui.field_error`. `INVALID_FORM` stays the last resort for a form that cannot say."""
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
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


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's focus")
def test_a_refused_form_gets_the_focus_on_its_first_invalid_field(tmp_path: Path) -> None:
    """Review I-5: the redrawn form replaces the one that was clicked, so the focus would drop to <body>
    and nothing would be read. app.js's own focusRefusedForm, run in node over stand-in elements: the
    first `aria-invalid` field of the form the response retargeted takes the focus."""
    js = (Path(__file__).resolve().parent.parent / "src/web/static/app.js").read_text()
    body = js[js.index("  function focusRefusedForm"):]
    body = body[:body.index("\n  }\n") + 4]
    harness = tmp_path / "focus.js"
    harness.write_text(body + """
var focused = [];
var field = {focus: function () { focused.push('field'); }};
var form = {querySelector: function (selector) { return selector === '[aria-invalid="true"]' ? field : null; }};
global.document = {querySelector: function (selector) { return selector === '#add-ref-form' ? form : null; }};
function xhr(status, retarget) { return {status: status, getResponseHeader: function (name) { return name === 'HX-Retarget' ? retarget : null; }}; }
focusRefusedForm(xhr(422, '#add-ref-form'));   // refused form: focus
focusRefusedForm(xhr(422, null));              // a notice: nothing
focusRefusedForm(xhr(200, '#add-ref-form'));   // a pin dialog (HX-Retarget, 200): nothing
focusRefusedForm(xhr(422, '#gone'));           // the form is not there: nothing, and no error
console.log(JSON.stringify(focused));
""")
    run = subprocess.run(["node", str(harness)], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(run.stdout) == ["field"]
    assert "focusRefusedForm(evt.detail.xhr)" in js and "htmx:afterSwap" in js[js.index("focusRefusedForm(evt.detail.xhr)") - 300:]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's swap rules")
def test_a_refused_form_replaces_itself_where_the_response_says(tmp_path: Path) -> None:
    """Review B, M-6: app.js's own `htmx:beforeSwap` rules, run in node. A 422 in HTML with
    `HX-Retarget` swaps where htmx already points it (the form), untouched; the same 422 without it is
    a notice in the form's slot; a JSON 422 never reaches the page, retarget or not."""
    js = (Path(__file__).resolve().parent.parent / "src/web/static/app.js").read_text()
    start = js.index("  function isHtml")
    rules = js[start:js.index("\n  }\n", start) + 4]
    start = js.index("  document.addEventListener('htmx:beforeSwap', function (evt) {\n    var status")
    rules += js[start:js.index("\n  });\n", start) + 6]
    harness = tmp_path / "swap.js"
    harness.write_text("""
var NOTICE_STATUSES = [403, 404, 409, 422, 429, 502, 503, 504];
var shown = [];
function noticeTarget(elt) { return 'slot-of-' + elt; }
function showTemplate(id, extra, elt) { shown.push(id); }
var handlers = {};
var document = {addEventListener: function (name, fn) { handlers[name] = fn; }};
""" + rules + """
function swap(status, type, retarget) {
  var headers = {'Content-Type': type, 'HX-Retarget': retarget};
  var detail = {xhr: {status: status, getResponseHeader: function (n) { return headers[n] || null; }},
    requestConfig: {elt: 'add-ref-form'}, target: 'the-form', shouldSwap: false};
  shown = [];
  handlers['htmx:beforeSwap']({detail: detail});
  return {swap: detail.shouldSwap, target: detail.target, override: detail.swapOverride || null, shown: shown};
}
console.log(JSON.stringify([
  swap(422, 'text/html; charset=utf-8', '#add-ref-form'),
  swap(422, 'text/html; charset=utf-8', null),
  swap(422, 'application/json', '#add-ref-form')]));
""")
    run = subprocess.run(["node", str(harness)], capture_output=True, text=True, timeout=30, check=True)
    retargeted, notice, json_error = json.loads(run.stdout)
    assert retargeted == {"swap": True, "target": "the-form", "override": None, "shown": []}
    assert notice == {"swap": True, "target": "slot-of-add-ref-form", "override": "innerHTML", "shown": []}
    assert json_error == {"swap": False, "target": "the-form", "override": None, "shown": ["notice-client-error"]}


def test_the_error_is_what_the_field_is_described_by() -> None:
    """Review I-5, markup: a screen reader reads the error when the field takes the focus."""
    client = setup_all(EDITOR)[0]
    response = client.post(f"/modpacks/{BUNDLE_ID}/projects", headers={**HTMX, "HX-Trigger": "add-ref-form"},
                           data={"ref": "a b"})
    field = tag(response.text, "add-ref")
    assert 'aria-invalid="true"' in field and 'aria-describedby="add-ref-error"' in field
    assert 'id="add-ref-error"' in response.text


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
    # Review C, Important 4: the field is «O por nombre corto o id», and its error names the same.
    assert_error_under(response.text, "add-ref", "Escribe solo el nombre corto o el id del mod, sin espacios ni símbolos.")
    assert 'value="no es un slug"' in response.text, "lo escrito se conserva"
    assert modpack.calls == []


def test_add_by_id_with_nothing_sent_shows_its_error_too() -> None:
    client = setup_all(EDITOR)[0]
    response = client.post(f"/modpacks/{BUNDLE_ID}/projects", headers={**HTMX, "HX-Trigger": "add-ref-form"}, data={})
    assert response.status_code == 422
    assert_error_under(response.text, "add-ref", "Escribe el nombre corto o el id del mod.")


def test_a_search_hit_keeps_its_notice() -> None:
    """Another form posts to the same route: with no field of its own to show it, the notice stays."""
    client = setup_all(EDITOR)[0]
    response = client.post(f"/modpacks/{BUNDLE_ID}/projects", headers={**HTMX, "HX-Trigger": "hit-add-x"}, data={"ref": "a b"})
    assert response.status_code == 422 and NOTICE in response.text and "HX-Retarget" not in response.headers


def test_import_shows_its_error_under_the_field() -> None:
    client, fake = import_setup()
    response = client.post("/modpacks/importar", headers={**HTMX, "HX-Trigger": "import-ref-form"}, data={"ref": "  "})
    assert response.status_code == 422 and fake.calls == []
    # Only the failing form is redrawn: what is typed in the others stays where it is (review M-4).
    assert response.headers["HX-Retarget"] == "#import-ref-form" and response.headers["HX-Reswap"] == "outerHTML"
    # Review C, Important 4: the field's hint says «La URL, el nombre corto o el id».
    assert_error_under(response.text, "import-ref", "Escribe la URL, el nombre corto o el id del modpack de Modrinth.")
    assert 'id="import-ref-form"' in response.text and 'id="import-file' not in response.text
    assert 'id="import-code' not in response.text and 'id="import-forms"' not in response.text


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


def test_an_editor_gets_the_forbidden_answer_not_the_form_and_its_server_list() -> None:
    """Review M-3: the role is the service's, and it answers before the invalid-value path. Review B,
    N-6: the route asks it through the operator-only read of the linkable servers, never by calling
    the write (`server_link_bundle`) with the invalid id."""
    from src.exceptions import HTTP_403_FORBIDDEN

    client, _, _, _, ptero = setup_all(EDITOR)
    ptero.servers = [PterodactylServer.model_construct(id="srv1", name="Secreto", bundle_id=None,
                                                       is_suspended=False, status=None)]
    writes: list[Any] = []

    async def forbidden(*args: Any, **kwargs: Any) -> None:
        raise HTTP_403_FORBIDDEN("Esta acción requiere operador")

    async def write(*args: Any, **kwargs: Any) -> None:
        writes.append(args)
        raise HTTP_403_FORBIDDEN("Esta acción requiere operador")

    ptero.linkable_servers = forbidden  # type: ignore[method-assign, assignment]
    ptero.server_link_bundle = write  # type: ignore[method-assign, assignment]
    for headers in ({**HTMX, "HX-Trigger": "link-server-form"}, HTMX):
        response = client.post(f"/modpacks/{BUNDLE_ID}/servidores", headers=headers, data={"server_id": "no valido!"})
        assert response.status_code == 403 and "Secreto" not in response.text and "HX-Retarget" not in response.headers
    assert writes == [], "the role was probed with a write"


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
    assert fieldset and re.search(r'<p\b[^>]*id="accent-error"[^>]*>\s*Elige Índigo, Verde, Violeta o Fucsia\.', fieldset.group())
    # Only the refused field is marked: Ajustes has three fieldsets since task 1b (tests/test_web_settings.py).
    radios = re.findall(r'<input\b[^>]*type="radio"[^>]*>', fieldset.group())
    assert radios and all('aria-invalid="true"' in radio for radio in radios)


def test_the_generic_notice_stays_as_the_last_resort() -> None:
    """A route with no field to show the error under still answers with INVALID_FORM."""
    client = setup_all(EDITOR)[0]
    response = client.post("/modpacks", headers=HTMX, data={"version": "1.21.1", "loader": "fabric"})
    assert response.status_code == 422 and "Revisa los datos del formulario." in response.text
