from abc import ABC, abstractmethod
from datetime import datetime
from beanie import Document, Indexed
from pydantic import BaseModel, Field
from typing import Annotated, Literal, Optional
from src.library.datatypes import CustomEnum
from src.model.utils import AnswersItsId

class UsersProviderList(CustomEnum):
    AUTHENTIK = "authentik"

class UsersProviderBase(ABC, BaseModel):
    @abstractmethod
    def users_export(self) -> "UsersInternal":
        pass

    @abstractmethod
    def users_validate(self, model: "UsersProviderBase") -> bool:
        pass

class UsersProviderAuthentik(UsersProviderBase):
    type: Literal[UsersProviderList.AUTHENTIK] = Field(default=UsersProviderList.AUTHENTIK, description="The kind of "
                                                       "identity provider; always `authentik`.")
    iss: str = Field(description="The identity provider that signed the person in (OIDC `iss`).")
    sub: str = Field(description="The person's id at that provider (OIDC `sub`); with `iss`, who it is.")
    name: str = Field(description="The name the provider gave at the last login.")
    email: str = Field(description="The email the provider gave at the last login.")
    email_verified: bool = Field(description="Whether the provider says it verified that email.")

    def users_export(self) -> "UsersInternal":
        return UsersInternal(
            email=self.email,
            name=self.name,
            provider=self
        )
    
    def users_validate(self, model: "UsersProviderBase") -> bool:
        if not isinstance(model, UsersProviderAuthentik):
            return False
        return (
            self.iss == model.iss and
            self.sub == model.sub
        )

type UsersProvider = Annotated[
    UsersProviderAuthentik,
    Field(discriminator="type")
]

class UsersInternal(AnswersItsId, Document):
    email: str = Field(description="The user's email, as the identity provider gave it.")
    name: str = Field(description="The user's name, as the identity provider gave it.")

    provider: UsersProvider = Field(description="The identity provider the user signs in with, and who the user is "
                                    "there.")

    # The IdP groups of the last login, and when it was (d-7985ee-84f6d6): an API key checks its
    # owner against them on every use. The session never reads them (d-7985ee-edef1e). A user
    # stored before they existed reads with the defaults, and is not authorized for a key.
    groups: list[str] = Field(default_factory=list, description="The user's groups at the identity provider, as of "
                              "the last login.")
    last_login_at: Optional[datetime] = Field(default=None, description="When the user last signed in; null if never "
                                              "since this was recorded.")

    # Sin use_cache (i-7985ee-c7b593): la caché de Beanie no se invalida al escribir, así que un
    # cambio en el usuario tardaría hasta 10 minutos en valer, y distinto en cada worker.
    class Settings:
        use_cache = False
