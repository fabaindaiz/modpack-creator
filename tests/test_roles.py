import asyncio
import json
from types import SimpleNamespace

import pytest

from src.exceptions import HTTP_401_UNAUTHORIZED, HTTP_403_FORBIDDEN
from src.library.auth.roles import OPERATOR_METHODS, actor_from_session, operator_only
from tests._actors import EDITOR, OPERATOR, session_for

OPERATOR_GROUPS = frozenset({"modpack-operators"})


def test_member_of_operator_group_is_operator() -> None:
    actor = actor_from_session(session_for(OPERATOR), OPERATOR_GROUPS)
    assert actor.is_operator
    assert (actor.iss, actor.sub, actor.name) == (OPERATOR.iss, OPERATOR.sub, OPERATOR.name)


def test_allowed_but_not_operator_is_editor() -> None:
    assert not actor_from_session(session_for(EDITOR), OPERATOR_GROUPS).is_operator


def test_legacy_session_without_groups_is_editor() -> None:
    actor = actor_from_session(session_for(OPERATOR, legacy=True), OPERATOR_GROUPS)
    assert not actor.is_operator
    assert actor.groups == frozenset()


def test_empty_operator_groups_makes_nobody_operator() -> None:
    assert not actor_from_session(session_for(OPERATOR), frozenset()).is_operator


def test_session_without_user_is_401() -> None:
    with pytest.raises(HTTP_401_UNAUTHORIZED):
        actor_from_session(session_for(None), OPERATOR_GROUPS)


def session_with(**changes: str) -> dict[str, object]:
    """The editor's session with fields of the stored user changed (`iss`/`sub` in `provider`)."""
    session = session_for(EDITOR)
    user = json.loads(str(session["user"]))
    for key, value in changes.items():
        if key in ("iss", "sub"):
            user["provider"][key] = value
        else:
            user[key] = value
    session["user"] = json.dumps(user)
    return session


def test_empty_display_name_falls_back_to_the_email() -> None:
    """The IdP's `name` can be empty: that person still gets in, shown by email."""
    actor = actor_from_session(session_with(name=""), OPERATOR_GROUPS)
    assert (actor.iss, actor.sub, actor.name) == (EDITOR.iss, EDITOR.sub, f"{EDITOR.sub}@idp.test")


def test_empty_display_name_and_email_fall_back_to_the_subject() -> None:
    actor = actor_from_session(session_with(name="", email=""), OPERATOR_GROUPS)
    assert actor.name == EDITOR.sub


@pytest.mark.parametrize("field", ["iss", "sub"])
def test_empty_issuer_or_subject_is_401(field: str) -> None:
    """The identity is `iss` + `sub`: without either there is nobody to attribute anything to."""
    with pytest.raises(HTTP_401_UNAUTHORIZED):
        actor_from_session(session_with(**{field: ""}), OPERATOR_GROUPS)


@pytest.mark.parametrize(("actor", "stored_groups"), [
    (EDITOR, ["modpack-admins", "modpack-operators"]),
    (OPERATOR, []),
])
def test_the_session_role_comes_from_the_session_groups_not_the_stored_ones(actor, stored_groups) -> None:
    """d-7985ee-edef1e stays intact for the session: the groups stored on the user are for the
    API keys (d-7985ee-84f6d6), and the session never reads them."""
    session = session_for(actor)
    user = json.loads(str(session["user"]))
    user["groups"] = stored_groups
    user["last_login_at"] = "2026-12-01T10:00:00Z"
    session["user"] = json.dumps(user)
    assert actor_from_session(session, OPERATOR_GROUPS).is_operator == actor.is_operator
    assert actor_from_session(session, OPERATOR_GROUPS).groups == actor.groups


RAN: list[int] = []


class Dummy:
    @operator_only
    async def act(self, actor, value):
        RAN.append(value)
        return value


def test_operator_only_refuses_editor_before_running() -> None:
    RAN.clear()
    with pytest.raises(HTTP_403_FORBIDDEN):
        asyncio.run(Dummy().act(EDITOR, 1))
    with pytest.raises(HTTP_403_FORBIDDEN):
        asyncio.run(Dummy().act(actor=EDITOR, value=1))
    assert RAN == []


def test_operator_only_runs_for_operator() -> None:
    assert asyncio.run(Dummy().act(OPERATOR, 7)) == 7
    assert asyncio.run(Dummy().act(actor=OPERATOR, value=8)) == 8


def test_operator_only_registers_the_method() -> None:
    assert "Dummy.act" in OPERATOR_METHODS


def test_operator_only_needs_an_actor_parameter() -> None:
    with pytest.raises(TypeError):
        @operator_only
        async def act(self, value):
            return None


def test_operator_only_needs_an_async_method() -> None:
    # A sync method would return before the check could be awaited: refused when decorated.
    with pytest.raises(TypeError):
        @operator_only
        def act(self, actor):
            return None


@pytest.mark.network
def test_new_session_still_reads_as_user(mongo) -> None:
    from src.dependences import get_current_user

    async def scenario() -> None:
        request = SimpleNamespace(session=session_for(OPERATOR), headers={})
        user = await get_current_user(request=request, credentials=None, users=None, keys=None)  # type: ignore[arg-type]
        assert user.provider.sub == OPERATOR.sub

    mongo(scenario)
