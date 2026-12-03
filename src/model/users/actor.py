from dataclasses import dataclass, field
from typing import Optional

from pydantic import BaseModel

from src.model.users.api_key import ApiKeyPermissions


class ActorRef(BaseModel):
    """Who did something, as stored: the identity is `iss` + `sub`; `name` is only for display."""
    iss: str
    sub: str
    name: str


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


@dataclass(frozen=True)
class Actor:
    """The caller of a request, derived on every request (never stored): from the session, or from an API key and
    its owner. A request with a key is never an operator, whatever the owner's groups say (d-7985ee-4c05dc):
    `is_operator` is forced false when `key` is set, so no check downstream can forget it."""
    iss: str
    sub: str
    name: str
    groups: frozenset[str]
    is_operator: bool
    key: Optional[ActorKey] = None

    def __post_init__(self) -> None:
        if self.key is not None and self.is_operator:
            object.__setattr__(self, "is_operator", False)

    def ref(self) -> ActorRef:
        return ActorRef(iss=self.iss, sub=self.sub, name=self.name)
