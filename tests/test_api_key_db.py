"""API keys in MongoDB, task 1 of the API keys plan: the unique hash, finding by key, listing an owner's keys,
revoking, counting every key and deleting only a spent one (d-7985ee-170188), and reading documents stored before
a field existed (no-simultaneous-deploy)."""
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from pymongo.errors import DuplicateKeyError

from src.database.api_key import ApiKeyDatabase
from src.library.auth.api_key import generate_key, key_hash, visible_prefix
from src.model.users import ApiKey, ApiKeyPermissions
from tests.conftest import MongoRunner

pytestmark = pytest.mark.network

T0 = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
ISS = "https://id.example"


def _key(secret: str, sub: str = "u1", name: str = "ci", created: datetime = T0, **fields: Any) -> ApiKey:
    return ApiKey(iss=ISS, sub=sub, name=name, hash=key_hash(secret), prefix=visible_prefix(secret),
                  created_at=created, expires_at=created + timedelta(days=30), **fields)


def test_two_keys_with_the_same_hash_are_refused(mongo: MongoRunner) -> None:
    db = ApiKeyDatabase()
    secret = generate_key()

    async def scenario() -> int:
        await db.key_insert(_key(secret, name="one"))
        with pytest.raises(DuplicateKeyError):
            await db.key_insert(_key(secret, sub="u2", name="two"))
        return await ApiKey.find_all().count()

    assert mongo(scenario) == 1


def test_a_key_is_found_by_its_secret_and_an_unknown_one_is_not(mongo: MongoRunner) -> None:
    db = ApiKeyDatabase()
    secret = generate_key()

    async def scenario() -> tuple[Any, Any, Any]:
        stored = await db.key_insert(_key(secret, permissions=ApiKeyPermissions(notes="edit"), bundle_ids=["b1"]))
        found = await db.key_find(secret)
        return stored, found, await db.key_find(generate_key())

    stored, found, unknown = mongo(scenario)
    assert found is not None and found.id == stored.id
    assert secret not in repr(found.model_dump(mode="json"))
    assert found.permissions.notes == "edit" and found.bundle_ids == ["b1"] and found.all_packs is False
    assert unknown is None


def test_the_stored_document_never_holds_the_secret(mongo: MongoRunner) -> None:
    """Even handed the secret under a field the model lacks, the stored document has only its hash."""
    db = ApiKeyDatabase()
    secret = generate_key()

    async def scenario() -> Any:
        fields = _key(secret).model_dump() | {"secret": secret, "key": secret}
        await db.key_insert(ApiKey.model_validate(fields))
        return await ApiKey.get_pymongo_collection().find_one({"hash": key_hash(secret)})

    raw = mongo(scenario)
    assert raw is not None and secret not in repr(raw) and secret[len("mpc_"):] not in repr(raw)
    assert raw["permissions"]["import"] == "none"


def test_an_owner_lists_only_their_keys_oldest_first(mongo: MongoRunner) -> None:
    db = ApiKeyDatabase()

    async def scenario() -> tuple[list[str], list[str]]:
        await db.key_insert(_key(generate_key(), name="late", created=T0 + timedelta(hours=1)))
        await db.key_insert(_key(generate_key(), name="early", created=T0))
        await db.key_insert(_key(generate_key(), sub="u2", name="other"))
        await db.key_insert(_key(generate_key(), name="other issuer").model_copy(update={"iss": "https://x"}))
        return ([k.name for k in await db.key_list(ISS, "u1")], [k.name for k in await db.key_list(ISS, "u2")])

    assert mongo(scenario) == (["early", "late"], ["other"])


def test_revoking_stamps_the_time_once_and_a_revoked_key_is_still_found(mongo: MongoRunner) -> None:
    """The service decides what a revoked key may do (task 3); the base keeps it, so the audit and the list
    still name it, and counts it (d-7985ee-170188)."""
    db = ApiKeyDatabase()
    secret = generate_key()

    async def scenario() -> tuple[Any, Any, Any, Any]:
        stored = await db.key_insert(_key(secret))
        first = await db.key_revoke(str(stored.id), T0 + timedelta(minutes=5))
        again = await db.key_revoke(str(stored.id), T0 + timedelta(minutes=9))
        missing = await db.key_revoke("0" * 24, T0)
        return first, again, missing, await db.key_find(secret)

    first, again, missing, found = mongo(scenario)
    stamp = (T0 + timedelta(minutes=5)).replace(tzinfo=None)
    assert first is not None and first.revoked_at is not None and first.revoked_at.replace(tzinfo=None) == stamp
    assert again is not None and again.revoked_at is not None and again.revoked_at.replace(tzinfo=None) == stamp
    assert missing is None
    assert found is not None and found.revoked_at is not None


def test_every_key_counts_and_only_a_spent_one_is_deleted(mongo: MongoRunner) -> None:
    """d-7985ee-170188: the cap counts revoked and expired keys too; deleting takes only a revoked or expired
    key, never an active one, in one conditional write."""
    db = ApiKeyDatabase()
    now = T0 + timedelta(days=1)

    async def scenario() -> tuple[int, bool, bool, bool, bool, int]:
        active = await db.key_insert(_key(generate_key(), name="active"))
        revoked = await db.key_insert(_key(generate_key(), name="revoked"))
        await db.key_revoke(str(revoked.id), T0)
        expired = await db.key_insert(_key(generate_key(), name="expired", created=T0 - timedelta(days=40)))
        await db.key_insert(_key(generate_key(), sub="u2", name="someone else's"))
        before = await db.key_count(ISS, "u1")
        return (before,
                await db.key_delete_spent(str(active.id), now),
                await db.key_delete_spent(str(revoked.id), now),
                await db.key_delete_spent(str(expired.id), now),
                await db.key_delete_spent(str(revoked.id), now),
                await db.key_count(ISS, "u1"))

    assert mongo(scenario) == (3, False, True, True, False, 1)


def test_a_document_stored_before_a_field_existed_still_reads(mongo: MongoRunner) -> None:
    """no-simultaneous-deploy: a key written by an older version lacks the newer fields; it reads with each
    one's default, and the defaults fail closed (no area, no pack)."""
    secret = generate_key()

    async def scenario() -> Any:
        await ApiKey.get_pymongo_collection().insert_one({
            "iss": ISS, "sub": "u1", "name": "old", "hash": key_hash(secret),
            "created_at": T0, "expires_at": T0 + timedelta(days=30)})
        return await ApiKeyDatabase().key_find(secret)

    found = mongo(scenario)
    assert found is not None and found.name == "old"
    assert found.permissions == ApiKeyPermissions() and found.all_packs is False and found.bundle_ids == []
    assert found.prefix == "" and found.last_used_at is None and found.revoked_at is None


def test_last_used_is_stamped_only_when_the_last_stamp_is_old_enough(mongo: MongoRunner) -> None:
    """API keys task 8: `key_touch` writes in one conditional update, so two requests in the same minute stamp once
    even when they race."""
    db = ApiKeyDatabase()

    async def scenario() -> tuple[list[bool], Any]:
        key = await db.key_insert(_key(generate_key()))
        minute = timedelta(minutes=1)
        first = await db.key_touch(str(key.id), T0, T0 - minute)
        racing = await db.key_touch(str(key.id), T0 + timedelta(seconds=1), T0 + timedelta(seconds=1) - minute)
        later = await db.key_touch(str(key.id), T0 + minute, T0)
        missing = await db.key_touch("not-an-id", T0, T0)
        stored = await db.key_get(str(key.id))
        return [first, racing, later, missing], stored.last_used_at if stored else None

    stamps, last = mongo(scenario)
    assert stamps == [True, False, True, False]
    assert last is not None and last.replace(tzinfo=timezone.utc) == T0 + timedelta(minutes=1)
