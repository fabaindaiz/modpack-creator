"""The API keys page, `/ajustes/claves` (d-7985ee-309db6; task 7 of the API keys plan).

- Creating needs a login less than 10 minutes old, made real with the IdP (d-7985ee-bc0725): the page sends the
  person to `/v1/login?recent=1`, which asks the IdP for `max_age=600`, and the callback keeps the ID token's
  `auth_time`, the moment the person last typed their credentials. That moment, not the panel's session, is what
  the service checks. A session without it is an old login (d-7985ee-33ba13).
- The secret is shown once, in the answer to creating, never stored and never shown again.
- The cap of 10 counts every key; a spent one is deleted to make room (d-7985ee-170188).
- An editor sees and manages their own keys; an operator sees everyone's and revokes or deletes any
  (d-7985ee-195bf5). The service checks it, not the route.
- With `API_KEYS` off the page says so and offers no form (d-7985ee-016ae3).

The key service is the real one over the double of `tests/test_api_keys_service.py`, which has the base's refusals.
"""
import asyncio
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, cast

import pytest
from beanie import PydanticObjectId
from dependency_injector import providers
from fastapi.testclient import TestClient

from src.library.auth import api_key as api_key_module
from src.library.auth.api_key import generate_key, key_hash, visible_prefix
from src.library.web_security import CSP
from src.model.modpack import ModpackBundle
from src.model.users import ApiKey, ApiKeyPermissions
from src.model.users.actor import Actor
from src.model.utils import MinecraftLoaders
from src.services.api_keys import ApiKeyService
from src.services.users import UsersService
from tests._actors import EDITOR, OPERATOR, RecordingAudit, session_for
from tests._session import session_cookie
from tests.test_api_keys_service import FakeKeys, FakeUsersDB, offline_documents, stored_user

SAME_ORIGIN = {"Sec-Fetch-Site": "same-origin"}
HTMX = {**SAME_ORIGIN, "HX-Request": "true"}
RELOGIN = "/v1/login?redirect=/ajustes/claves%3Freautenticado%3D1&recent=1"
SURVIVAL = PydanticObjectId()
CREATIVE = PydanticObjectId()


class FakeModpacks:
    async def bundle_find(self, actor: object = None) -> list[ModpackBundle]:
        return [ModpackBundle.model_construct(id=SURVIVAL, name="Survival", version="1.20.1",
                                              loader=MinecraftLoaders.fabric),
                ModpackBundle.model_construct(id=CREATIVE, name="Creative", version="1.21.1",
                                              loader=MinecraftLoaders.neoforge)]


class World:
    def __init__(self) -> None:
        self.keys = FakeKeys()
        self.audit = RecordingAudit()
        self.service = ApiKeyService(cast(Any, self.keys),
                                     UsersService(cast(Any, FakeUsersDB(stored_user(EDITOR), stored_user(OPERATOR)))),
                                     self.audit)

    def seed(self, owner: Actor, name: str, *, revoked: bool = False, expired: bool = False) -> ApiKey:
        now = datetime.now(timezone.utc)
        secret = generate_key()
        key = ApiKey(iss=owner.iss, sub=owner.sub, name=name, hash=key_hash(secret), prefix=visible_prefix(secret),
                     permissions=ApiKeyPermissions(modpacks="edit", notes="read"), all_packs=True,
                     created_at=now - timedelta(days=40 if expired else 1),
                     expires_at=now - timedelta(days=1) if expired else now + timedelta(days=29),
                     revoked_at=now - timedelta(hours=1) if revoked else None)
        return asyncio.run(self.keys.key_insert(key))

    def active(self, key: ApiKey) -> bool:
        stored = self.keys.keys.get(str(key.id))
        return stored is not None and stored.revoked_at is None


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> Any:
    offline_documents(monkeypatch)
    monkeypatch.setattr(api_key_module, "API_KEYS", True)
    import main

    built = World()
    main.container.apiKeyService.override(providers.Object(built.service))
    main.container.modpackService.override(providers.Object(FakeModpacks()))
    yield built
    main.container.apiKeyService.reset_override()
    main.container.modpackService.reset_override()


def client(actor: Actor, auth_age: Optional[timedelta] = timedelta(minutes=2)) -> TestClient:
    """A browser signed in as `actor`, whose last authentication at the IdP was `auth_age` ago (None: a session
    from before `auth_time` was kept)."""
    import main

    session = session_for(actor)
    if auth_age is not None:
        session["auth_time"] = (datetime.now(timezone.utc) - auth_age).isoformat()
    test_client = TestClient(main.app, base_url="https://testserver", follow_redirects=False)
    test_client.cookies.set("session", session_cookie(session))
    return test_client


NEW_KEY = {"name": "Mi script", "expires": "30", "perm_modpacks": "edit", "perm_builds": "none",
           "perm_notes": "read", "perm_knowledge": "none", "perm_replacements": "none", "perm_import": "none",
           "perm_servers": "read", "scope": "all"}


# --- Listing ---------------------------------------------------------------------------------------

def test_an_editor_sees_only_their_own_keys(world: World) -> None:
    world.seed(EDITOR, "Clave de Eddie")
    world.seed(OPERATOR, "Clave de Olga")
    response = client(EDITOR).get("/ajustes/claves")
    assert response.status_code == 200
    assert "Clave de Eddie" in response.text
    assert "Clave de Olga" not in response.text


def test_an_operator_sees_every_key_with_its_owner(world: World) -> None:
    world.seed(EDITOR, "Clave de Eddie")
    world.seed(OPERATOR, "Clave de Olga")
    text = client(OPERATOR).get("/ajustes/claves").text
    assert "Clave de Eddie" in text and "Clave de Olga" in text
    assert "Eddie Editor" in text, "el operador ve el dueño de cada clave"


def test_the_list_shows_the_prefix_and_never_the_hash(world: World) -> None:
    key = world.seed(EDITOR, "Clave de Eddie")
    text = client(EDITOR).get("/ajustes/claves").text
    assert key.prefix in text
    assert key.hash not in text


def test_the_settings_page_links_to_the_keys() -> None:
    import main

    test_client = TestClient(main.app, base_url="https://testserver", follow_redirects=False)
    test_client.cookies.set("session", session_cookie(session_for(EDITOR)))
    assert 'href="/ajustes/claves"' in test_client.get("/ajustes").text


# --- Creating: a recent login ----------------------------------------------------------------------

@pytest.mark.parametrize("auth_age", [timedelta(minutes=20), None], ids=["viejo", "sin-auth_time"])
def test_creating_without_a_recent_login_sends_to_the_login_and_back(world: World,
                                                                    auth_age: Optional[timedelta]) -> None:
    browser = client(EDITOR, auth_age)
    plain = browser.post("/ajustes/claves", data=NEW_KEY, headers=SAME_ORIGIN)
    assert plain.status_code == 303 and plain.headers["location"] == RELOGIN
    htmx = browser.post("/ajustes/claves", data=NEW_KEY, headers=HTMX)
    assert htmx.headers.get("HX-Redirect") == RELOGIN
    assert world.keys.keys == {}, "nada se creó"


def test_the_page_without_a_recent_login_offers_the_login_instead_of_the_form(world: World) -> None:
    text = client(EDITOR, timedelta(minutes=20)).get("/ajustes/claves").text
    assert f'href="{RELOGIN.replace("&", "&amp;")}"' in text
    assert not re.search(r'<form\b[^>]*hx-post="/ajustes/claves"', text)


def test_coming_back_still_without_a_recent_login_says_so_instead_of_looping(world: World) -> None:
    text = client(EDITOR, timedelta(minutes=20)).get("/ajustes/claves?reautenticado=1").text
    assert "no confirmó un inicio de sesión reciente" in text


def test_the_tokens_auth_time_is_kept_and_a_token_without_it_drops_the_old_one() -> None:
    from src.library.auth.recent import AUTH_TIME, auth_time_of, keep_auth_time

    authenticated = datetime(2026, 12, 3, 11, 58, tzinfo=timezone.utc)
    session: dict[str, Any] = {AUTH_TIME: "2026-01-01T00:00:00+00:00"}
    keep_auth_time(session, {"auth_time": int(authenticated.timestamp())})
    assert auth_time_of(session) == authenticated
    keep_auth_time(session, {})
    assert AUTH_TIME not in session and auth_time_of(session) is None


@pytest.mark.parametrize("auth_time", ["soon", True, None, [1], 10 ** 20])
def test_a_malformed_auth_time_is_not_kept(auth_time: Any) -> None:
    from src.library.auth.recent import AUTH_TIME, keep_auth_time

    session: dict[str, Any] = {AUTH_TIME: "2026-01-01T00:00:00+00:00"}
    keep_auth_time(session, {"auth_time": auth_time})
    assert AUTH_TIME not in session


@pytest.mark.parametrize("stored", ["ayer", "2026-12-03T11:58:00", 1733227080, None])
def test_a_session_with_an_unreadable_auth_time_is_an_old_login(stored: Any) -> None:
    from src.library.auth.recent import AUTH_TIME, auth_time_of

    assert auth_time_of({AUTH_TIME: stored}) is None


def test_the_recent_login_asks_for_ten_minutes() -> None:
    from src.library.auth.recent import MAX_AGE
    from src.services import api_keys

    assert MAX_AGE == 600 and api_keys.RECENT_LOGIN.total_seconds() == MAX_AGE



# --- Creating: the secret, once --------------------------------------------------------------------

def test_creating_with_a_recent_login_shows_the_secret_once(world: World) -> None:
    browser = client(EDITOR)
    response = browser.post("/ajustes/claves", data=NEW_KEY, headers=HTMX)
    assert response.status_code == 200
    secrets = re.findall(r"mpc_[A-Za-z0-9_-]{43}", response.text)
    assert len(set(secrets)) == 1
    secret = secrets[0]
    assert "no-store" in response.headers.get("Cache-Control", "")
    (stored,) = world.keys.keys.values()
    assert stored.hash == key_hash(secret) and stored.name == "Mi script"
    assert stored.permissions.modpacks == "edit" and stored.permissions.servers == "read"
    assert stored.all_packs is True
    # Reloading the page never brings it back.
    again = browser.get("/ajustes/claves")
    assert secret not in again.text and "Mi script" in again.text


def test_a_key_for_chosen_modpacks_keeps_only_those(world: World) -> None:
    form = {**NEW_KEY, "scope": "some", "bundle_ids": [str(SURVIVAL)]}
    assert client(EDITOR).post("/ajustes/claves", data=form, headers=HTMX).status_code == 200
    (stored,) = world.keys.keys.values()
    assert stored.all_packs is False and stored.bundle_ids == [str(SURVIVAL)]


def test_the_form_offers_the_seven_areas_and_servers_only_reads(world: World) -> None:
    text = client(EDITOR).get("/ajustes/claves").text
    for area in ("modpacks", "builds", "notes", "knowledge", "replacements", "import", "servers"):
        assert re.search(rf'<select\b[^>]*name="perm_{area}"', text), area
    servers = re.search(r'<select\b[^>]*name="perm_servers".*?</select>', text, re.S)
    assert servers and 'value="edit"' not in servers.group()
    for label in ("Modpacks", "Publicar builds", "Notas", "Conocimiento", "Reemplazos globales", "Importar",
                  "Servidores"):
        assert label in text, label


def test_a_servers_edit_level_is_refused(world: World) -> None:
    response = client(EDITOR).post("/ajustes/claves", data={**NEW_KEY, "perm_servers": "edit"}, headers=HTMX)
    assert response.status_code == 422
    assert world.keys.keys == {}


def test_the_eleventh_key_is_refused_with_the_message(world: World) -> None:
    for n in range(10):
        world.seed(EDITOR, f"Clave {n}", revoked=n < 3)
    browser = client(EDITOR)
    response = browser.post("/ajustes/claves", data=NEW_KEY, headers=HTMX)
    assert response.status_code == 409
    assert "Ya tienes 10 claves de API, contando las revocadas y las caducadas: borra una para crear otra." in response.text
    assert len(world.keys.keys) == 10
    page = browser.get("/ajustes/claves").text
    assert "borra una revocada o caducada para crear otra" in page
    assert not re.search(r'<form\b[^>]*hx-post="/ajustes/claves"', page)


# --- Revoking and deleting -------------------------------------------------------------------------

def test_revoke_and_delete_come_with_their_confirmation_dialogs(world: World) -> None:
    active = world.seed(EDITOR, "Activa")
    revoked = world.seed(EDITOR, "Revocada", revoked=True)
    expired = world.seed(EDITOR, "Caducada", expired=True)
    text = client(EDITOR).get("/ajustes/claves").text
    assert re.search(rf'data-dialog-open="revoke-{active.id}"', text)
    assert re.search(rf'<dialog id="revoke-{active.id}"[^>]*>\s*<form[^>]*hx-post="/ajustes/claves/{active.id}/revocar"',
                     text)
    for spent in (revoked, expired):
        assert re.search(rf'<dialog id="delete-{spent.id}"[^>]*>\s*<form[^>]*hx-post="/ajustes/claves/{spent.id}/borrar"',
                         text), spent.name
        assert f"revoke-{spent.id}" not in text, "una clave que ya no sirve no se revoca"
    assert f"delete-{active.id}" not in text, "una clave activa no se borra: primero se revoca"


def test_revoking_is_immediate_and_deleting_makes_room(world: World) -> None:
    key = world.seed(EDITOR, "Activa")
    browser = client(EDITOR)
    revoked = browser.post(f"/ajustes/claves/{key.id}/revocar", headers=HTMX)
    assert revoked.status_code == 200 and not world.active(key)
    assert "Clave revocada." in revoked.text
    deleted = browser.post(f"/ajustes/claves/{key.id}/borrar", headers=HTMX)
    assert deleted.status_code == 200 and str(key.id) not in world.keys.keys
    assert "Clave borrada." in deleted.text
    assert [event[0] for event in world.audit.events] == ["api_key.revoke", "api_key.delete"]


def test_without_htmx_a_write_comes_back_to_the_page(world: World) -> None:
    key = world.seed(EDITOR, "Activa")
    response = client(EDITOR).post(f"/ajustes/claves/{key.id}/revocar", headers=SAME_ORIGIN)
    assert response.status_code == 303 and response.headers["location"] == "/ajustes/claves"


def test_an_editor_cannot_revoke_or_delete_someone_elses_key(world: World) -> None:
    active = world.seed(OPERATOR, "Clave de Olga")
    spent = world.seed(OPERATOR, "Vieja de Olga", revoked=True)
    browser = client(EDITOR)
    assert browser.post(f"/ajustes/claves/{active.id}/revocar", headers=HTMX).status_code == 403
    assert world.active(active)
    assert browser.post(f"/ajustes/claves/{spent.id}/borrar", headers=HTMX).status_code == 403
    assert str(spent.id) in world.keys.keys


def test_an_operator_revokes_and_deletes_anyones_key(world: World) -> None:
    key = world.seed(EDITOR, "Clave de Eddie")
    browser = client(OPERATOR)
    assert browser.post(f"/ajustes/claves/{key.id}/revocar", headers=HTMX).status_code == 200
    assert not world.active(key)
    assert browser.post(f"/ajustes/claves/{key.id}/borrar", headers=HTMX).status_code == 200
    assert str(key.id) not in world.keys.keys


# --- The switch ------------------------------------------------------------------------------------

def test_with_keys_off_the_page_says_so_and_cannot_create(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    key = world.seed(EDITOR, "Activa")
    monkeypatch.setattr(api_key_module, "API_KEYS", False)
    browser = client(EDITOR)
    text = browser.get("/ajustes/claves").text
    assert "Las claves de API están apagadas en este servidor" in text
    assert not re.search(r'<form\b[^>]*hx-post="/ajustes/claves"', text)
    assert f"revoke-{key.id}" in text, "apagadas, una clave filtrada se sigue revocando"
    response = browser.post("/ajustes/claves", data=NEW_KEY, headers=HTMX)
    assert response.status_code == 403
    assert len(world.keys.keys) == 1


# --- Same origin and the CSP -----------------------------------------------------------------------

def test_every_write_passes_the_same_origin_check(world: World) -> None:
    key = world.seed(EDITOR, "Activa")
    spent = world.seed(EDITOR, "Revocada", revoked=True)
    browser = client(EDITOR)
    cross = {"Sec-Fetch-Site": "cross-site", "HX-Request": "true"}
    for path, data in (("/ajustes/claves", NEW_KEY), (f"/ajustes/claves/{key.id}/revocar", None),
                       (f"/ajustes/claves/{spent.id}/borrar", None)):
        assert browser.post(path, data=data, headers=cross).status_code == 403, path
    assert len(world.keys.keys) == 2 and world.active(key)


def test_the_page_holds_the_csp_and_the_copy_button_uses_app_js(world: World) -> None:
    response = client(EDITOR).post("/ajustes/claves", data=NEW_KEY, headers=SAME_ORIGIN)
    assert response.status_code == 200
    assert response.headers["Content-Security-Policy"] == CSP
    text = response.text
    assert not re.search(r"<script\b(?![^>]*\bsrc=)", text), "ningún script inline"
    assert not re.search(r"\sstyle=", text), "ningún style= inline"
    button = re.search(r'<button\b[^>]*data-copy="new-key-secret"[^>]*>', text)
    assert button, "el botón de copiar apunta al campo del secreto"
    assert re.search(r'<input\b[^>]*id="new-key-secret"[^>]*readonly', text)
    from src.web import STATIC_DIR

    assert "data-copy" in (STATIC_DIR / "app.js").read_text(encoding="utf-8")
