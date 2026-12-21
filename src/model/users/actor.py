from dataclasses import dataclass, field
from typing import Optional

from pydantic import BaseModel, Field

from src.model.users.api_key import ApiKeyPermissions


class ActorRef(BaseModel):
    """Who did something, as stored: the identity is `iss` + `sub`; `name` is only for display. Done with an API key,
    also the key's id and name (API keys plan, task 8): the audit names it, and a job a key queued runs as that key
    again. Never the secret. Both default to None, so what was stored before keys still reads."""
    iss: str = Field(description="The identity provider that signed the person in (OIDC `iss`); with `sub`, who it "
                     "is.")
    sub: str = Field(description="The person's id at that provider (OIDC `sub`); with `iss`, who it is.")
    name: str = Field(description="The person's name then, for display only.")
    key_id: Optional[str] = Field(default=None, description="The id of the API key it was done with; null when it was "
                                  "done in a session.")
    key_name: Optional[str] = Field(default=None, description="That API key's name; null when it was done in a "
                                    "session.")


@dataclass(frozen=True)
class ActorKey:
    """The API key a request came with (d-7985ee-36a9c9): its id and name, what it may do in each area, and which
    packs it reaches: every one with `all_packs`, otherwise `bundle_ids` (d-7985ee-167102). Never the secret."""
    id: str
    name: str
    # Not hashed: a pydantic model is not hashable, and the id already tells keys apart.
    permissions: ApiKeyPermissions = field(hash=False)
    all_packs: bool
    bundle_ids: frozenset[str]
    # Marked «De operador» when it was created (d-7985ee-1488b6): only such a key may carry the operator role.
    operator: bool = False


@dataclass(frozen=True)
class Actor:
    """The caller of a request, derived on every request (never stored): from the session, or from an API key and
    its owner. A request with a key is an operator only when the key was marked so (d-7985ee-8c565a, 1488b6):
    `is_operator` is forced false for an unmarked key, so no check downstream can forget it. Whether the owner of a
    marked key still is one is the key service's to say (d-7985ee-8333a3)."""
    iss: str
    sub: str
    name: str
    groups: frozenset[str]
    is_operator: bool
    key: Optional[ActorKey] = None

    def __post_init__(self) -> None:
        if self.key is not None and not self.key.operator and self.is_operator:
            object.__setattr__(self, "is_operator", False)

    def ref(self) -> ActorRef:
        if self.key is None:
            return ActorRef(iss=self.iss, sub=self.sub, name=self.name)
        return ActorRef(iss=self.iss, sub=self.sub, name=self.name, key_id=self.key.id, key_name=self.key.name)
