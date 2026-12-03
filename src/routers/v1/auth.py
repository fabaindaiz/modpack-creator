from fastapi import APIRouter, Request, Query
from fastapi.responses import RedirectResponse
from dependency_injector.wiring import Provide, inject
from src.dependences import *
from src.exceptions import *
from src.library.auth.redirect import LOCAL_PATH
from src.library.utils import as_utc

router = APIRouter(
    tags=["auth"],
)

@router.get('/login')
@inject
async def login(
        request: Request,
        redirect: str = Query("/", description="Redirect URL after login", pattern=LOCAL_PATH),
        authlib_oauth: OAuth = Depends(Provide[Dependences.authlib_oauth])
    ):
    redirect_uri = request.url_for('login_callback').include_query_params(redirect=redirect)
    return await authlib_oauth.oauth2.authorize_redirect(request, redirect_uri)

@router.get('/login/callback')
@inject
async def login_callback(
        request: Request,
        redirect: str = Query("/", description="Redirect URL after login", pattern=LOCAL_PATH),
        authlib_oauth: OAuth = Depends(Provide[Dependences.authlib_oauth]),
        users: UsersService = Depends(Provide[Dependences.usersService])
    ):
    try:
        token = await authlib_oauth.oauth2.authorize_access_token(request)
    except OAuthError as error:
        raise HTTP_401_UNAUTHORIZED(error.description)
    claims = token.get('userinfo')
    if not claims:
        raise HTTP_401_UNAUTHORIZED("The identity provider returned no ID token claims")
    database_user = await users.login(claims)
    request.session['user'] = database_user.model_dump_json()
    # This login's groups, read once here: the role comes from the session's copy on every
    # request, never from the stored user (d-7985ee-edef1e).
    request.session['groups'] = list(database_user.groups)
    # When this login happened, for the actions that need a recent one (d-7985ee-33ba13).
    if database_user.last_login_at is not None:
        request.session['login_at'] = as_utc(database_user.last_login_at).isoformat()
    return RedirectResponse(url=redirect)

@router.get('/logout')
async def logout(
        request: Request,
        redirect: str = Query("/", description="Redirect URL after login", pattern=LOCAL_PATH)
        ):
    request.session.pop('user', None)
    request.session.pop('groups', None)
    request.session.pop('login_at', None)
    return RedirectResponse(url=redirect)