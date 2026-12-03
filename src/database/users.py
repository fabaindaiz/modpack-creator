from beanie import PydanticObjectId
from beanie.operators import In
from beanie.odm.documents import FindMany
from collections.abc import Sequence
from datetime import datetime
from pymongo import ReturnDocument
from typing import Iterable, Optional
from src.model.users import (
    UsersInternal,
    UsersProvider,
)
from src.exceptions import *

class UsersDatabase():
    async def user_get(self, user_id: str) -> UsersInternal:
        """
        Get a user by their ID.
        
        :param user_id: The ID of the user to retrieve.
        :return: The UsersInternal object.
        """
        document = await UsersInternal.get(user_id)
        if not document:
            raise ValueError(f"User with id '{user_id}' not found.")
        return document

    async def user_find(self, iss: str, sub: str) -> Optional[UsersInternal]:
        """
        The user with this identity (issuer and subject), or None: what an API key's owner is looked up by.

        :param iss: The issuer.
        :param sub: The subject.
        :return: The UsersInternal object, or None.
        """
        return await UsersInternal.find_one({"provider.iss": iss, "provider.sub": sub})

    async def user_insert(self, user: UsersInternal) -> UsersInternal:
        """
        Create a new user in the database.
        
        :param user: The UsersInternal object to create.
        :return: The created UsersInternal object.
        """
        return await UsersInternal.create(user)
    
    async def user_from_provider(self, usersProvider: UsersProvider, *, groups: Sequence[str],
                                 login_at: datetime) -> UsersInternal:
        """
        Get the user an already authorized provider identity belongs to, by issuer and subject,
        and store this login on it: the provider's claims (with `email_verified`), the groups and
        the time replace the previous login's (d-7985ee-84f6d6).

        Users stored before identities carried a subject are matched once by issuer and email,
        and the subject is written to them. Otherwise the user is created.

        :param usersProvider: The UsersProvider object containing user data.
        :param groups: The IdP groups of this login.
        :param login_at: When this login happened.
        :return: The UsersInternal object, as stored after this login.
        """
        login = {"provider": usersProvider.model_dump(mode="json"), "groups": list(groups), "last_login_at": login_at}
        # Raw collection: a legacy provider has no subject, so it does not validate as a UsersInternal.
        collection = UsersInternal.get_pymongo_collection()
        user = await collection.find_one_and_update(
            {"provider.iss": usersProvider.iss, "provider.sub": usersProvider.sub},
            {"$set": login},
            return_document=ReturnDocument.AFTER,
        )
        if user:
            return UsersInternal.model_validate(user)
        legacy = await collection.find_one_and_update(
            {"provider.iss": usersProvider.iss, "provider.sub": {"$exists": False}, "email": usersProvider.email},
            {"$set": {**login, "name": usersProvider.name}},
            return_document=ReturnDocument.AFTER,
        )
        if legacy:
            return UsersInternal.model_validate(legacy)
        created = usersProvider.users_export()
        created.groups = list(groups)
        created.last_login_at = login_at
        return await UsersInternal.insert(created)