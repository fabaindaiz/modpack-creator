"""Operator keys (i-7985ee-fbe0d3): a key is an operator only when it was marked so at creation (d-7985ee-1488b6), by
an operator, and only while its owner's last login still puts them in `OIDC_OPERATOR_GROUPS` (d-7985ee-8333a3); an
unmarked key, or a marked one whose owner left the group, is an editor as before."""
from typing import Any

import pytest

from src.exceptions import HTTP_403_FORBIDDEN
from src.library.auth.roles import operator_only
from src.model.users import ApiKey, ApiKeyPermissions
from src.model.users.actor import Actor, ActorKey
from tests._actors import EDITOR, OPERATOR
from tests.test_api_keys_service import create, keys_on, make, run, stored_user  # noqa: F401  keys_on is autouse

OPERATOR_GROUPS = ("modpack-admins", "modpack-operators")


def key_actor(actor: Actor, *, operator: bool) -> Actor:
    key = ActorKey(id="k1", name="ci", permissions=ApiKeyPermissions(), all_packs=True, bundle_ids=frozenset(),
                   operator=operator)
    return Actor(iss=actor.iss, sub=actor.sub, name=actor.name, groups=actor.groups, is_operator=actor.is_operator,
                 key=key)


class Guarded:
    @operator_only
    async def act(self, actor: Actor) -> str:
        return "done"


def test_an_unmarked_key_is_never_an_operator_even_if_its_owner_is() -> None:
    assert not key_actor(OPERATOR, operator=False).is_operator
    with pytest.raises(HTTP_403_FORBIDDEN):
        run(Guarded().act(key_actor(OPERATOR, operator=False)))


def test_a_marked_key_of_an_operator_passes_operator_only() -> None:
    actor = key_actor(OPERATOR, operator=True)
    assert actor.is_operator and run(Guarded().act(actor)) == "done"


def test_an_operator_creates_a_marked_key_and_it_resolves_as_an_operator() -> None:
    service, keys, audit, _ = make(stored_user(OPERATOR, groups=OPERATOR_GROUPS))
    created = run(create(service, OPERATOR, operator=True))
    assert keys.keys[str(created.key.id)].operator is True
    assert audit.events[-1][2]["operator"] is True
    actor = run(service.key_resolve(created.secret))
    assert actor.key is not None and actor.key.operator and actor.is_operator


def test_an_unmarked_key_of_an_operator_resolves_as_an_editor() -> None:
    service, _, _, _ = make(stored_user(OPERATOR, groups=OPERATOR_GROUPS))
    created = run(create(service, OPERATOR))
    actor = run(service.key_resolve(created.secret))
    assert actor.key is not None and not actor.key.operator and not actor.is_operator


def test_an_editor_cannot_create_a_marked_key() -> None:
    service, keys, audit, _ = make(stored_user(EDITOR))
    with pytest.raises(HTTP_403_FORBIDDEN) as refused:
        run(create(service, EDITOR, operator=True))
    assert "operator" in str(refused.value.detail)
    assert keys.keys == {} and audit.events == []


def test_a_marked_key_whose_owner_left_the_operator_group_serves_as_an_editor() -> None:
    owner = stored_user(OPERATOR, groups=OPERATOR_GROUPS)
    service, _, _, _ = make(owner)
    created = run(create(service, OPERATOR, operator=True))
    owner.groups = ["modpack-admins"]  # the next login stored fewer groups
    actor = run(service.key_resolve(created.secret))
    assert actor.key is not None and actor.key.operator and not actor.is_operator
    with pytest.raises(HTTP_403_FORBIDDEN):
        run(Guarded().act(actor))


def test_a_job_a_marked_key_queued_runs_as_an_operator_again() -> None:
    service, _, _, _ = make(stored_user(OPERATOR, groups=OPERATOR_GROUPS))
    created = run(create(service, OPERATOR, operator=True))
    ref = run(service.key_resolve(created.secret)).ref()
    assert run(service.key_rebuild(ref)).is_operator


def test_a_key_stored_before_the_mark_reads_as_unmarked(monkeypatch: Any) -> None:
    stored = {"iss": "i", "sub": "s", "name": "n", "hash": "h", "created_at": "2026-12-01T00:00:00Z",
              "expires_at": "2027-01-01T00:00:00Z"}
    assert ApiKey.model_validate(stored).operator is False
