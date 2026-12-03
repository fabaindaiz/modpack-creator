from datetime import datetime
from typing import Optional

from beanie import PydanticObjectId
from bson.errors import InvalidId

from src.library.auth.api_key import is_well_formed, key_hash
from src.model.users import ApiKey


def _object_id(key_id: str) -> Optional[PydanticObjectId]:
    try:
        return PydanticObjectId(key_id)
    except (InvalidId, TypeError):
        return None


class ApiKeyDatabase():
    """API keys as stored (d-7985ee-36a9c9): looked up by the hash of the key, never by the key itself. What a
    revoked or expired key may do is the service's decision; the base keeps them until they are deleted."""

    async def key_insert(self, key: ApiKey) -> ApiKey:
        """Store a new key. A second key with the same hash raises DuplicateKeyError (the unique index)."""
        return await ApiKey.insert(key)

    async def key_find(self, key: str) -> Optional[ApiKey]:
        """The stored key `key` hashes to, or None. A malformed key is None without a query."""
        if not is_well_formed(key):
            return None
        return await ApiKey.find_one(ApiKey.hash == key_hash(key))

    async def key_get(self, key_id: str) -> Optional[ApiKey]:
        """A key by its id, or None (also for an id that is not an ObjectId)."""
        object_id = _object_id(key_id)
        return await ApiKey.get(object_id) if object_id else None

    async def key_list(self, iss: str, sub: str) -> list[ApiKey]:
        """An owner's keys, revoked and expired ones included, oldest first."""
        return await ApiKey.find(ApiKey.iss == iss, ApiKey.sub == sub).sort("+created_at").to_list()

    async def key_list_every(self) -> list[ApiKey]:
        """Every key of every owner, oldest first: what an operator sees (d-7985ee-195bf5)."""
        return await ApiKey.find_all().sort("+created_at").to_list()

    async def key_count(self, iss: str, sub: str) -> int:
        """How many keys an owner has: every one, revoked and expired too (d-7985ee-170188)."""
        return await ApiKey.find(ApiKey.iss == iss, ApiKey.sub == sub).count()

    async def key_revoke(self, key_id: str, at: datetime) -> Optional[ApiKey]:
        """Stamp `revoked_at` once (revoking again keeps the first time); the key after it, or None if missing."""
        object_id = _object_id(key_id)
        if object_id is None:
            return None
        collection = ApiKey.get_pymongo_collection()
        await collection.update_one({"_id": object_id, "revoked_at": None}, {"$set": {"revoked_at": at}})
        document = await collection.find_one({"_id": object_id})
        return ApiKey.model_validate(document) if document else None

    async def key_touch(self, key_id: str, at: datetime, before: datetime) -> bool:
        """Stamp `last_used_at` = `at` only if it is unset or not after `before`, in one conditional write: requests
        racing in the same interval stamp once (API keys task 8). Whether it was stamped."""
        object_id = _object_id(key_id)
        if object_id is None:
            return False
        result = await ApiKey.get_pymongo_collection().update_one(
            {"_id": object_id, "$or": [{"last_used_at": None}, {"last_used_at": {"$lte": before}}]},
            {"$set": {"last_used_at": at}})
        return result.modified_count == 1

    async def key_delete_spent(self, key_id: str, now: datetime) -> bool:
        """Delete a key only if it is revoked or expired at `now`, in one conditional write, so an active key is
        never deleted (d-7985ee-170188). Whether it was deleted."""
        object_id = _object_id(key_id)
        if object_id is None:
            return False
        result = await ApiKey.get_pymongo_collection().delete_one(
            {"_id": object_id, "$or": [{"revoked_at": {"$ne": None}}, {"expires_at": {"$lte": now}}]})
        return result.deleted_count == 1
