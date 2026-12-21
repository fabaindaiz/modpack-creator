"""The catalog of service errors (F2 task 2; spec P9, P10, P19; d-7985ee-9352c3): a service raises in
English, because /v1 is read by scripts, and the panel shows the Spanish text of the catalog, with the
English original one click away («Ver detalle») next to the request id."""
import re
from typing import Any

import pytest
from dependency_injector import providers
from fastapi.testclient import TestClient

from src.exceptions import HTTP_403_FORBIDDEN, HTTP_409_CONFLICT, HTTP_422_UNPROCESSABLE_ENTITY
from tests._actors import EDITOR
from tests.test_redesign_copy import error_messages, error_sources, is_english, relative
from tests.test_web_base import FailingPterodactyl, client, default_fakes, reset_overrides  # noqa: F401

GENERIC = "No se pudo completar la acción."
HX = {"HX-Request": "true"}


def visible(text: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", text).split())


def test_every_english_service_error_has_a_spanish_text() -> None:
    """Each English literal of src/services and src/routers/web has an entry, its holes filled in."""
    from src.web.messages import in_catalog

    missing = [f"{relative(path)}: {message}" for path in error_sources()
               for message in error_messages(path.read_text()) if is_english(message) and not in_catalog(message)]
    assert not missing, "\n".join(missing)


def test_the_new_english_messages_are_in_the_catalog_too() -> None:
    """Messages that reach the panel from outside src/services: the activity cursor (src/database),
    the database's «not found», the HTTP client's and the worker's."""
    from src.web.messages import translate

    for english in ("'abc' is not a page cursor", "Bundle '64f0' not found", "Job '64f0' not found",
                    "Note '64f0' not found", "Server '64f0' not found", "Rate limited: Too Many Requests",
                    "Request has failed with connection error: x", "no handler for server_scan",
                    "the lease expired on the last attempt", "the backup did not finish in time",
                    "Pterodactyl is read-only here: set PTERODACTYL_WRITES to 'enabled' to write"):
        text, original = translate(english)
        assert text != GENERIC and original == english, english


def test_an_undo_that_cannot_happen_names_the_action_not_a_letter() -> None:
    from src.web.messages import translate

    assert translate("The update never reached its swap step: nothing to roll back with A")[0] == (
        "La instalación no llegó a ese paso: no hay nada que deshacer volviendo al build anterior.")
    assert translate("The update never reached its backup step: nothing to roll back with B")[0] == (
        "La instalación no llegó a ese paso: no hay nada que deshacer restaurando el respaldo.")


def test_the_operator_message_is_translated() -> None:
    from src.web.messages import translate

    assert translate("This action requires the operator role") == (
        "Esta acción requiere el rol de operador.",
        "This action requires the operator role")


def test_an_unknown_english_message_is_generic_with_the_original_in_detail() -> None:
    from src.web.messages import translate

    assert translate("Frobnicator exploded while parsing the thing") == (
        GENERIC, "Frobnicator exploded while parsing the thing")
    assert translate("Rate limit") == (GENERIC, "Rate limit")
    assert translate("") == (GENERIC, None)
    # Spanish passes as it is, without a detail.
    assert translate("Ya se deshizo volviendo al build anterior: solo queda restaurar el respaldo.") == ("Ya se deshizo volviendo al build anterior: solo queda restaurar el respaldo.", None)
    assert translate("Sin cambios") == ("Sin cambios", None)


def test_patterns_keep_their_data_and_do_not_match_a_neighbour() -> None:
    from src.web.messages import translate

    slot, _ = translate("no backup slot left (3 of 3)")
    assert "3 de 3" in slot
    project, _ = translate("Modrinth has no project sodium-extra")
    assert "sodium-extra" in project
    # Two neighbours: «has no build» and «has no build to compare with» are not the same text.
    plain, _ = translate("Bundle 'b1' has no build")
    compare, _ = translate("Bundle 'b1' has no build to compare with")
    numbered, _ = translate("Bundle 'b1' has no build 7")
    assert len({plain, compare, numbered}) == 3 and "7" in numbered and "comparar" in compare
    # The three «not linked» messages are three texts, as in English.
    linked = {translate(f"Server 's1' is not linked to a bundle{tail}")[0]
              for tail in ("", ": link it before importing", ": name one, or link it")}
    assert len(linked) == 3
    # A message only begins like an entry: never half translated.
    assert translate("Bundle 'b1' has no build, and more") == (GENERIC, "Bundle 'b1' has no build, and more")


def test_a_failed_check_is_translated_inside_its_sentence() -> None:
    from src.web.messages import translate

    update, _ = translate("it did not reach running: server stopped, waiting for rollback A or B")
    assert "Volver al build anterior" in update and "Restaurar el respaldo" in update and "marcha" in update
    # The undo names its action, as the panel's buttons do (owner, 2026-12-02), not «la opción B».
    assert translate("rollback A: it restarted")[0] == "Al volver al build anterior, el servidor se reinició."
    assert translate("rollback B: it restarted")[0] == "Al restaurar el respaldo, el servidor se reinició."
    assert translate("rollback B: it did not reach running")[0] == (
        "Al restaurar el respaldo, el servidor no llegó a quedar en marcha.")


def test_the_job_error_drops_the_type_prefix() -> None:
    from src.web.messages import job_error_text

    stored = "HTTP_409_CONFLICT: 409: Bundle 'b1' has no build"
    text, detail = job_error_text(stored)
    assert text == job_error_text("Bundle 'b1' has no build")[0] and text != GENERIC
    assert detail == stored
    text, detail = job_error_text("KeyError: 'filename'")
    assert (text, detail) == (GENERIC, "KeyError: 'filename'")
    assert job_error_text("Modrinth respondió con un error (502)") == ("Modrinth respondió con un error (502)", "")


@pytest.mark.parametrize(("old", "new"), [
    ("JobFailed: a.jar downloaded from Modrinth does not match the build: no se actualizó",
     "JobFailed: a.jar downloaded from Modrinth does not match the build: nothing was installed"),
    ("JobFailed: the server did not stop, not even killed: a person has to look at it",
     "JobFailed: the server did not stop, not even when killed: a person has to look at it"),
    ("JobFailed: the staging folder no longer holds a.jar, b.jar: no se actualizó",
     "JobFailed: the staging folder no longer holds a.jar, b.jar: nothing was installed"),
    ("JobFailed: a.jar has no sha512 or size in the build: no se actualizó",
     "JobFailed: a.jar has no sha512 or size in the build: nothing was installed"),
    ("LeaseLost: job 6650f0c2a1b2c3d4e5f60718 is no longer worker-1's",
     "LeaseLost: job 6650f0c2a1b2c3d4e5f60718 is no longer held by worker-1"),
    ("HTTP_500_INTERNAL_SERVER_ERROR: 500: Request has failed with unhandled: boom",
     "HTTP_500_INTERNAL_SERVER_ERROR: 500: Request has failed with an unhandled error: boom"),
    ("ValueError: Game versions Modrinth does not list: 1.99, 2.0",
     "ValueError: Modrinth does not list these game versions: 1.99, 2.0"),
])
def test_a_job_error_stored_before_the_f2_wording_reads_as_its_new_form(old: str, new: str) -> None:
    """A job's error is stored when it fails (src/services/jobs.py) and outlives the deploy that reworded its
    raise: the text main wrote reads the same Spanish as the text this branch writes, not GENERIC."""
    from src.web.messages import job_error_text

    text, detail = job_error_text(old)
    assert text == job_error_text(new)[0] and text != GENERIC, text
    assert detail == old


def test_the_job_error_filter_is_registered() -> None:
    from src.web import templates

    rendered = templates.env.from_string("{{ (e | job_error)[0] }}").render(e="ValueError: the backup failed")
    assert "respaldo" in rendered and "ValueError" not in rendered


def test_the_panel_shows_the_spanish_text_with_the_original_and_the_request_id() -> None:
    _, modpack, jobs = default_fakes()
    fakes = (FailingPterodactyl(HTTP_409_CONFLICT("Bundle 'b1' has no build")), modpack, jobs)
    response = client(EDITOR, fakes).get("/", headers=HX)
    assert response.status_code == 409
    body = response.text
    shown = visible(body.split("<details")[0])
    assert "Bundle" not in shown and "El modpack no tiene builds." in shown
    assert "Ver detalle" in body and "Bundle &#39;b1&#39; has no build" in body
    assert response.headers["X-Request-ID"] in body


def test_an_unknown_english_error_on_a_page_is_generic_never_raw() -> None:
    _, modpack, jobs = default_fakes()
    fakes = (FailingPterodactyl(HTTP_403_FORBIDDEN("The frobnicator is not ready")), modpack, jobs)
    response = client(EDITOR, fakes).get("/")
    assert response.status_code == 403 and "<html" in response.text
    shown = visible(response.text.split("<details")[0])
    assert GENERIC in response.text and "frobnicator" not in shown
    assert "The frobnicator is not ready" in response.text and response.headers["X-Request-ID"] in response.text


def test_a_spanish_error_passes_without_a_detail() -> None:
    _, modpack, jobs = default_fakes()
    fakes = (FailingPterodactyl(HTTP_422_UNPROCESSABLE_ENTITY("Elige un modpack primero.")), modpack, jobs)
    response = client(EDITOR, fakes).get("/", headers=HX)
    assert "Elige un modpack primero." in response.text and "font-mono\">Elige" not in response.text


def test_a_spanish_error_still_shows_its_request_id() -> None:
    """Review M-2: with no English original there is still a request id, and it is not lost."""
    _, modpack, jobs = default_fakes()
    fakes = (FailingPterodactyl(HTTP_422_UNPROCESSABLE_ENTITY("Elige un modpack primero.")), modpack, jobs)
    for headers in (HX, {}):
        response = client(EDITOR, fakes).get("/", headers=headers)
        # The id is in sight with «Copiar id» (d-7985ee-4a7337), no longer under «Ver detalle».
        assert "Copiar id" in response.text and response.headers["X-Request-ID"] in response.text


def test_a_short_spanish_message_passes_as_it_is() -> None:
    """Review I-2: English needs evidence. A Spanish message without accents nor a listed Spanish
    word («Ese modpack no existe», src/routers/web/modpacks.py) passes unchanged."""
    from src.web.messages import job_error_text, translate

    for spanish in ("Ese modpack no existe", "Modrinth no respondio", "Nombre invalido"):
        assert translate(spanish) == (spanish, None), spanish
        assert job_error_text(spanish) == (spanish, ""), spanish
    # English with its evidence still reads as English.
    for english in ("Rate limit", "Connection refused", "Frobnicator exploded while parsing the thing"):
        assert translate(english) == (GENERIC, english), english


def test_every_spanish_message_the_web_routers_raise_passes_as_it_is() -> None:
    """Each literal of src/routers/web that is not English and has no entry reaches
    the person as written, its holes filled in."""
    from src.web.messages import in_catalog, translate

    changed = [f"{relative(path)}: {message}" for path in error_sources() if "routers" in path.parts
               for message in error_messages(path.read_text())
               if not is_english(message) and not in_catalog(message)
               and translate(filled := message.replace("{}", "x"))[0] != filled.strip()]
    assert not changed, "\n".join(changed)


def test_a_missing_replacement_rule_is_translated() -> None:
    """Review M-1: the replacement rule's 404 has its entry."""
    from src.web.messages import translate

    text, original = translate("No replacement rule for project 'sodium'")
    assert text == "No hay una regla de reemplazo para el proyecto sodium." and original is not None


def test_v1_still_answers_in_english() -> None:
    """The /v1 routes come in at start (main's lifespan): mounted here, on main's own app with its
    middleware, as main mounts them, and taken out again."""
    import main

    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1
    from tests._actors import EDITOR

    class Raising:
        async def build_get(self, bundle_id: str, number: int, *, actor: Any = None) -> Any:
            raise HTTP_409_CONFLICT("Bundle 'b1' has no build")

    main.container.modpackService.override(providers.Object(Raising()))
    app = main.app
    routes = list(app.router.routes)
    include_routers_v1(app)
    app.dependency_overrides[get_current_actor] = lambda: EDITOR
    try:
        response = TestClient(app, base_url="https://testserver").get("/v1/modpack/65f0c0ffee0000000000abcd/build/2")
    finally:
        main.container.modpackService.reset_override()
        app.router.routes[:] = routes
        app.dependency_overrides.pop(get_current_actor, None)
    assert response.status_code == 409
    # The request's id rides along (d-7985ee-4a7337); the detail and the code are as they were.
    assert response.json() == {"detail": "Bundle 'b1' has no build", "code": "conflict",
                               "request_id": response.headers["X-Request-ID"]}
