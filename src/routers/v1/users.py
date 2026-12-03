from fastapi import APIRouter
from src.model.users import UsersInternal
from src.routers.v1.openapi import errors
from src.dependences import *

router = APIRouter(
    tags=["users"],
)

@router.get('/users/me', response_model=UsersInternal, responses=errors())
@inject
async def users_me(
        users: UsersService = Depends(Provide[Dependences.usersService]),
        current_user: UsersInternal = Depends(get_current_user)
        ):
    """The caller's own user: name, email, identity provider, groups of the last login and when it was. Needs a
    session or any API key, whatever its permissions. It shows no other user, and none of the caller's API keys."""
    response = await users.user_get(str(current_user.id))
    return response
