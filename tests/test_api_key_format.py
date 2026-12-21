"""API keys, task 1 of the API keys plan: the format, the hash and the model (d-7985ee-36a9c9).

A key is `mpc_` plus `secrets.token_urlsafe(32)` (43 base64url characters, 256 bits); only the SHA-256 of the
whole key is stored, and nothing that holds the secret is ever stored, logged or audited (risk 5 of the plan)."""
import asyncio
import hashlib
import string
from datetime import datetime, timedelta, timezone
from typing import Any, get_args

import pytest

from src.database.api_key import ApiKeyDatabase
from src.library.auth.api_key import (
    KEY_LENGTH,
    KEY_PREFIX,
    generate_key,
    is_well_formed,
    key_hash,
    visible_prefix,
)
from src.library.diagnostics import redact
from src.model.users import ApiKey, ApiKeyPermissions

T0 = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
URLSAFE = set(string.ascii_letters + string.digits + "-_")
AREAS = ("modpacks", "builds", "notes", "knowledge", "replacements", "import", "servers")


def _key(**fields: Any) -> ApiKey:
    # model_construct: a Beanie Document is not instantiated without init_beanie (tests/test_web_base.py).
    secret = fields.pop("secret", generate_key())
    base: dict[str, Any] = dict(iss="https://id.example", sub="u1", name="ci", hash=key_hash(secret),
                                prefix=visible_prefix(secret), created_at=T0, expires_at=T0 + timedelta(days=30))
    return ApiKey.model_construct(**(base | fields))


def test_a_key_is_the_prefix_and_43_base64url_characters_of_32_random_bytes() -> None:
    keys = {generate_key() for _ in range(200)}
    assert len(keys) == 200
    assert KEY_PREFIX == "mpc_" and KEY_LENGTH == len("mpc_") + 43
    for key in keys:
        assert key.startswith("mpc_") and len(key) == KEY_LENGTH
        body = key[len("mpc_"):]
        assert set(body) <= URLSAFE and "=" not in body
        assert is_well_formed(key)


def test_the_hash_is_sha256_of_the_whole_key() -> None:
    key = generate_key()
    assert key_hash(key) == hashlib.sha256(key.encode()).hexdigest()
    # The whole key, prefix included: the body alone hashes to something else.
    assert key_hash(key) != hashlib.sha256(key[len("mpc_"):].encode()).hexdigest()


def test_the_hash_does_not_depend_on_the_session_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """secrets-survive-rotation: rotating SESSION_SECRET must not invalidate every stored key."""
    key = generate_key()
    monkeypatch.setenv("SESSION_SECRET", "one")
    first = key_hash(key)
    monkeypatch.setenv("SESSION_SECRET", "two")
    assert key_hash(key) == first == hashlib.sha256(key.encode()).hexdigest()


@pytest.mark.parametrize("bad", [
    "",
    "mpc_",
    "MPC_" + "a" * 43,
    "mpk_" + "a" * 43,
    "mpc_" + "a" * 42,
    "mpc_" + "a" * 44,
    "mpc_" + "a" * 42 + "=",
    "mpc_" + "a" * 42 + "+",
    "mpc_" + "a" * 42 + "/",
    " mpc_" + "a" * 43,
    "mpc_" + "a" * 43 + "\n",
    "Bearer mpc_" + "a" * 43,
    "mpc_" + "a" * 42 + "é",
])
def test_a_malformed_key_is_refused(bad: str) -> None:
    assert not is_well_formed(bad)


def test_a_malformed_key_is_refused_without_touching_the_database() -> None:
    """No Beanie here: a query would raise. A malformed key comes back None before any query; a well-formed
    one reaches the query, which is what shows the format check, not the missing database, stopped it."""
    db = ApiKeyDatabase()
    assert asyncio.run(db.key_find("mpc_" + "a" * 42 + "=")) is None
    assert asyncio.run(db.key_find("not a key")) is None
    with pytest.raises(Exception):
        asyncio.run(db.key_find(generate_key()))


def test_the_visible_prefix_names_the_key_and_keeps_most_of_the_secret_hidden() -> None:
    key = generate_key()
    prefix = visible_prefix(key)
    assert key.startswith(prefix) and prefix.startswith("mpc_")
    # At least 200 of the 256 bits stay hidden: 6 bits per base64url character.
    assert (KEY_LENGTH - len(prefix)) * 6 >= 200


def test_the_model_has_no_field_for_the_secret() -> None:
    """Its fields are exactly these, none of them for the secret, and a field it does not declare is dropped,
    never kept (`extra` left at pydantic's "ignore"; tests/test_api_key_db.py checks the stored document)."""
    assert set(ApiKey.model_fields) == {
        "id", "revision_id", "iss", "sub", "name", "hash", "prefix", "permissions", "all_packs", "bundle_ids",
        "created_at", "expires_at", "last_used_at", "revoked_at", "operator"}
    assert ApiKey.model_config.get("extra", "ignore") == "ignore"
    secret = generate_key()
    stored = _key(secret=secret).model_dump(mode="json")
    assert secret not in repr(stored)
    assert stored["hash"] == hashlib.sha256(secret.encode()).hexdigest()


def test_the_secret_is_never_logged_audited_or_stored() -> None:
    """Task 1's part of risk 5: the stored document has no copy of the secret, and `redact` hides a key pasted
    anywhere in a text, with or without `Bearer` in front. Task 8 adds the audit and the jobs."""
    secret = generate_key()
    assert secret not in repr(_key(secret=secret).model_dump(mode="json"))
    for text in (f"pack name {secret} here", f"Bearer {secret}", f"x={secret}", f"'{secret}'",
                 f"key:{secret},next", f"{secret}"):
        cleaned = redact(text)
        assert secret not in cleaned and secret[len("mpc_"):] not in cleaned
        assert secret[len("mpc_"):len("mpc_") + 12] not in cleaned
    # A key cut short still leaks most of its bits: it is hidden too.
    assert secret[:30] not in redact(f"see {secret[:30]}")
    assert redact("the mpc_ prefix and mpc_a") == "the mpc_ prefix and mpc_a"


def test_every_area_is_none_read_or_edit_and_servers_never_edit() -> None:
    fields = {field.alias or name: field for name, field in ApiKeyPermissions.model_fields.items()}
    assert tuple(fields) == AREAS
    assert ApiKeyPermissions().model_dump() == {area: "none" for area in AREAS}
    for area in AREAS[:-1]:
        assert set(get_args(fields[area].annotation)) == {"none", "read", "edit"}
        assert ApiKeyPermissions.model_validate({area: "edit"}).model_dump()[area] == "edit"
    assert set(get_args(fields["servers"].annotation)) == {"none", "read"}
    assert ApiKeyPermissions.model_validate({"import_": "read"}).model_dump(mode="json")["import"] == "read"
    assert ApiKeyPermissions(servers="read").servers == "read"
    with pytest.raises(ValueError):
        ApiKeyPermissions(servers="edit")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        ApiKeyPermissions(modpacks="write")  # type: ignore[arg-type]


def test_a_new_key_fails_closed_no_area_no_pack_not_used_not_revoked() -> None:
    key = _key()
    assert key.permissions == ApiKeyPermissions()
    assert key.all_packs is False and key.bundle_ids == []
    assert key.last_used_at is None and key.revoked_at is None


def test_the_hash_is_a_unique_index_and_keys_are_found_by_owner() -> None:
    indexes = [index.document for index in ApiKey.Settings.indexes]
    assert {"key": {"hash": 1}, "unique": True, "name": "hash_1"} in [
        {"key": dict(i["key"]), "unique": i.get("unique", False), "name": i["name"]} for i in indexes]
    assert any(list(dict(i["key"])) == ["iss", "sub"] for i in indexes)
    assert ApiKey.Settings.use_cache is False
