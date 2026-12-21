"""What a key marked «De operador» does (i-7985ee-fbe0d3): everything an operator does in the panel (d-7985ee-734fba),
the server writes no key did included, and a dangerous action as the panel does it, with the action's explicit
confirm (d-7985ee-ac53bb). An unmarked key, even an operator's, keeps every refusal it had."""
import asyncio
from typing import Any

import pytest
from fastapi import HTTPException

from src.library.auth.scopes import key_closed, key_dangerous
from src.model.users import ApiKeyPermissions
from src.model.users.actor import Actor, ActorKey
from tests._actors import OPERATOR
from tests.test_api_key_dangerous import DANGEROUS, J, OLD, A, outcome, patch, service


def operator_key(*, marked: bool = True, **levels: str) -> Actor:
    permissions = ApiKeyPermissions.model_validate({("import" if k == "import_" else k): v for k, v in levels.items()})
    return Actor(iss=OPERATOR.iss, sub=OPERATOR.sub, name=OPERATOR.name, groups=OPERATOR.groups, is_operator=True,
                 key=ActorKey(id="k9", name="op", permissions=permissions, all_packs=True, bundle_ids=frozenset(),
                              operator=marked))


OP_KEY = operator_key(modpacks="edit", builds="edit")
UNMARKED = operator_key(marked=False, modpacks="edit", builds="edit")


def test_a_marked_key_passes_what_no_key_did_and_an_unmarked_one_does_not() -> None:
    # Declared here: a `<locals>` name stays out of KEY_METHODS' inventory.
    class Servers:
        @key_closed("An API key never changes servers")
        async def server_create(self, uuid: str, actor: Any) -> str:
            return "created"

    assert asyncio.run(Servers().server_create("u", OP_KEY)) == "created"
    with pytest.raises(HTTPException) as refused:
        asyncio.run(Servers().server_create("u", UNMARKED))
    assert refused.value.status_code == 403


def test_key_dangerous_lets_a_marked_key_through_and_refuses_an_unmarked_one() -> None:
    key_dangerous(OP_KEY, "anything")
    with pytest.raises(HTTPException) as refused:
        key_dangerous(UNMARKED, "anything")
    assert (refused.value.status_code, getattr(refused.value, "code", "")) == DANGEROUS


def test_a_marked_key_confirms_a_downgrade_as_the_panel_does() -> None:
    svc, base = service()
    assert outcome(svc.bundle_update(A, patch(pins={J: OLD}), OP_KEY, confirm_downgrade=True)) == (200, "")
    assert "bundle_update" in base.writes


def test_without_the_confirm_a_marked_key_gets_the_panel_s_409_that_names_the_flag() -> None:
    svc, base = service()
    with pytest.raises(HTTPException) as refused:
        asyncio.run(svc.bundle_update(A, patch(pins={J: OLD}), OP_KEY))
    assert refused.value.status_code == 409 and "confirm_downgrade=true" in str(refused.value.detail)
    assert base.writes == []


@pytest.mark.parametrize("call", [
    lambda svc: svc.bundle_update(A, patch(loader="fabric"), OP_KEY),
    lambda svc: svc.bundle_update(A, patch(secondary_loaders=[]), OP_KEY),
    lambda svc: svc.via_set(A, J, True, OP_KEY, confirm=True),
    lambda svc: svc.project_remove(A, J, OP_KEY),
    lambda svc: svc.decision_set(A, J, False, OP_KEY),
    lambda svc: svc.build_recommend(A, 10, OP_KEY),
], ids=["loader", "bridges", "way", "remove-installed", "client-only", "recommend-older"])
def test_a_marked_key_does_each_dangerous_action_a_session_does(call: Any) -> None:
    svc, base = service()
    # As a session: done and written (M1's review asked for more than «not refused»).
    assert outcome(call(svc)) == (200, "")
    assert base.writes != []


@pytest.mark.parametrize("call", [
    lambda svc: svc.bundle_update(A, patch(loader="fabric"), UNMARKED),
    lambda svc: svc.via_set(A, J, True, UNMARKED, confirm=True),
    lambda svc: svc.project_remove(A, J, UNMARKED),
    lambda svc: svc.build_recommend(A, 10, UNMARKED),
], ids=["loader", "way", "remove-installed", "recommend-older"])
def test_an_unmarked_key_of_an_operator_is_still_refused(call: Any) -> None:
    svc, base = service()
    assert outcome(call(svc)) == DANGEROUS
    assert base.writes == []
