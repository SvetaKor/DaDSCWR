from uuid import UUID

from app.adapters.controllers.schemas import (
    RegisterRequest, LoginRequest, RefreshRequest,
)
from app.adapters.controllers.dependencies import (
    get_register_use_case,
    get_login_use_case,
    get_login_with_steam_use_case,
    get_link_platform_use_case,
    get_unlink_platform_use_case,
    get_delete_account_use_case,
    get_set_password_use_case,
    get_game_state_use_case,
    get_update_game_state_use_case,
    get_increment_counter_use_case,
    get_refresh_tokens_use_case,
    get_logout_use_case,
    get_steam_auth_login,
    get_steam_auth_link,
    get_login_with_yandex_use_case,
    get_yandex_sso,
    get_yandex_sso_link,
    get_uow,
)
from app.adapters.repositories.sqlalchemy_uow import SqlAlchemyUnitOfWork

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi import Request, Response
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi_steam import SteamAuth, SteamUser
from fastapi_sso.sso.yandex import YandexSSO

from app.domain.entities.credential import CredentialType

from app.use_cases.register_user import RegisterUserUseCase, RegisterUserCommand
from app.use_cases.link_platform import LinkPlatformUseCase
from app.use_cases.unlink_platform import UnlinkPlatformUseCase
from app.use_cases.delete_account import DeleteAccountUseCase
from app.use_cases.set_password import SetPasswordCommand, SetPasswordUseCase
from app.use_cases.authenticate_with_password import (
    AuthenticateWithPasswordUseCase, AuthenticateWithPasswordCommand,
)
from app.use_cases.game_state import (
    GetGameStateUseCase, UpdateGameStateUseCase, IncrementCounterUseCase,
)

from app.use_cases.refresh_tokens import (
    RefreshTokensCommand, RefreshTokensUseCase,
)
from app.use_cases.logout import LogoutCommand, LogoutUseCase

from app.use_cases.login_with_yandex import (
    LoginWithYandexCommand, LoginWithYandexUseCase,
)

from app.adapters.controllers.schemas import GameStateRequest

from app.adapters.controllers.schemas import SetPasswordRequest

from app.adapters.controllers.auth_dependencies import get_current_player
from app.use_cases.login_with_steam import LoginWithSteamCommand, LoginWithSteamUseCase

from app.domain.entities.player import Player
from app.domain.value_objects.platform_type import PlatformType

from app.domain.exceptions import (
    EmailAlreadyTakenError, 
    InvalidCredentialsError,
    PlayerInactiveError, 
    WeakPasswordError,
    PlatformAlreadyLinkedError,
    PlatformAlreadyLinkedToAnotherPlayerError,
    PlayerNotFoundError,
)

from app.config import settings


router = APIRouter(prefix="/auth", tags=["auth"])


# --- Password ---

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    use_case: RegisterUserUseCase = Depends(get_register_use_case),
):
    try:
        result = await use_case.execute(
            RegisterUserCommand(body.email, body.password, body.display_name)
        )
    except EmailAlreadyTakenError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, exc.message)
    except WeakPasswordError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, exc.message)
    return {
        "player_id": result.player_id,
        "access_token": result.tokens.access_token,
        "refresh_token": result.tokens.refresh_token,
        "token_type": result.tokens.token_type,
        "expires_in": result.tokens.expires_in,
    }


@router.post("/login")
async def login(
    body: LoginRequest,
    use_case: AuthenticateWithPasswordUseCase = Depends(get_login_use_case),
):
    try:
        result = await use_case.execute(
            AuthenticateWithPasswordCommand(body.email, body.password)
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, exc.message)
    except PlayerInactiveError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, exc.message)
    return {
        "player_id": result.player_id,
        "access_token": result.tokens.access_token,
        "refresh_token": result.tokens.refresh_token,
        "token_type": result.tokens.token_type,
        "expires_in": result.tokens.expires_in,
    }


# --- About player ---

@router.get("/me")
async def me(
    player: Player = Depends(get_current_player),
    uow: SqlAlchemyUnitOfWork = Depends(get_uow),
):
    async with uow:
        cred = await uow.credentials.get_by_player_and_type(
            player.id, CredentialType.PASSWORD,
        )
    return {
        "id": str(player.id),
        "email": player.email,
        "display_name": player.display_name,
        "status": player.status.value,
        "has_password": cred is not None,
        "created_at": player.created_at.isoformat(),
    }

@router.post("/me/password", status_code=status.HTTP_200_OK)
async def set_password(
    body: SetPasswordRequest,
    player: Player = Depends(get_current_player),
    use_case: SetPasswordUseCase = Depends(get_set_password_use_case),
):
    await use_case.execute(
        SetPasswordCommand(
            player_id=player.id,
            email=body.email,
            password=body.password,
        )
    )
    return {"status": "password_set"}

@router.get("/me/platforms")
async def my_platforms(player: Player = Depends(get_current_player)):
    return [
        {"platform": l.platform.value, "platform_user_id": l.platform_user_id}
        for l in player.platform_links
    ]

@router.delete("/me/platforms/{platform}")
async def unlink(
    platform: str,
    player: Player = Depends(get_current_player),
    use_case: UnlinkPlatformUseCase = Depends(get_unlink_platform_use_case),
):
    platform_type = PlatformType.from_string(platform)
    await use_case.execute(player.id, platform_type)
    return {"status": "unlinked"}


from fastapi_steam import SteamAuth, SteamUser


# --- Steam логин ---

@router.get("/steam/login")
async def steam_login(
    request: Request,
    steam: SteamAuth = Depends(get_steam_auth_login),
):
    token = steam.generate_state()
    request.session["steam_state"] = token
    return steam.redirect(state=token) # 307 на Steam


@router.get("/steam/callback")
async def steam_callback(
    request: Request,
    steam: SteamAuth = Depends(get_steam_auth_login),
    use_case: LoginWithSteamUseCase = Depends(get_login_with_steam_use_case),
):
    # State одноразовый
    state = request.session.pop("steam_state", None)

    def _fail(code: str) -> RedirectResponse:
        return RedirectResponse(
            f"{settings.frontend_url}/#steam_login_error={code}"
        )

    if not state:
        return _fail("state_lost")

    try:
        user: SteamUser = await steam.authenticate(request, state=state)
    except HTTPException:
        return _fail("steam_auth_failed")

    try:
        result = await use_case.execute(
            LoginWithSteamCommand(steam_id=user.steam_id)
        )
    except PlayerInactiveError:
        return _fail("player_inactive")

    redirect = (
        f"{settings.frontend_url}/"
        f"#access_token={result.tokens.access_token}"
        f"&refresh_token={result.tokens.refresh_token}"
    )
    return RedirectResponse(redirect)


# --- Steam привязка к существующему аккаунту ---

@router.get("/steam/link")
async def steam_link_initiate(
    request: Request,
    player: Player = Depends(get_current_player),
    steam: SteamAuth = Depends(get_steam_auth_link),
):
    token = steam.generate_state()
    request.session["steam_link_state"] = token
    request.session["steam_link_player_id"] = str(player.id)

    redirect_response = steam.redirect(state=token)
    redirect_url = redirect_response.headers["location"]
    return JSONResponse({"redirect_url": redirect_url})


@router.get("/steam/link/callback")
async def steam_link_callback(
    request: Request,
    steam: SteamAuth = Depends(get_steam_auth_link),
    use_case: LinkPlatformUseCase = Depends(get_link_platform_use_case),
):
    state = request.session.get("steam_link_state")
    player_id_str = request.session.get("steam_link_player_id")

    def _fail(code: str) -> RedirectResponse:
        return RedirectResponse(
            f"{settings.frontend_url}/#steam_link_error={code}"
        )

    if not state or not player_id_str:
        return _fail("state_lost")

    try:
        player_id = UUID(player_id_str)
    except ValueError:
        return _fail("invalid_state")

    try:
        user: SteamUser = await steam.authenticate(request, state=state)
    except HTTPException:
        return _fail("steam_auth_failed")

    try:
        await use_case.execute(player_id, PlatformType.STEAM, user.steam_id)
    except PlatformAlreadyLinkedError:
        return _fail("already_linked")
    except PlatformAlreadyLinkedToAnotherPlayerError:
        return _fail("linked_to_another")
    except PlayerNotFoundError:
        return _fail("player_not_found")

    return RedirectResponse(f"{settings.frontend_url}/#steam_linked=true")


# --- Яндекс логин ---

@router.get("/yandex/login")
async def yandex_login(
    sso: YandexSSO = Depends(get_yandex_sso),
):
    async with sso:
        return await sso.get_login_redirect()


@router.get("/yandex/callback")
async def yandex_callback(
    request: Request,
    sso: YandexSSO = Depends(get_yandex_sso),
    use_case: LoginWithYandexUseCase = Depends(get_login_with_yandex_use_case),
):
    def _fail(code: str) -> RedirectResponse:
        return RedirectResponse(
            f"{settings.frontend_url}/#yandex_login_error={code}"
        )

    try:
        async with sso:
            user = await sso.verify_and_process(request)
    except HTTPException:
        return _fail("yandex_auth_failed")

    if user is None or not user.id:
        return _fail("yandex_no_user")

    try:
        result = await use_case.execute(
            LoginWithYandexCommand(
                yandex_id=user.id,
                display_name=user.display_name,
            )
        )
    except PlayerInactiveError:
        return _fail("player_inactive")

    redirect = (
        f"{settings.frontend_url}/"
        f"#access_token={result.tokens.access_token}"
        f"&refresh_token={result.tokens.refresh_token}"
    )
    return RedirectResponse(redirect)


# --- Яндекс привязка к существующему аккаунту ---

@router.post("/yandex/link/prepare", status_code=status.HTTP_200_OK)
async def yandex_link_prepare(
    request: Request,
    player: Player = Depends(get_current_player),
):
    """
    Регистрирует намерение привязать Яндекс для текущего игрока.
    Игрок сохраняется в сессии, чтобы /yandex/link знал, к кому привязывать
    """
    request.session["yandex_link_player_id"] = str(player.id)
    return {"status": "ready"}


@router.get("/yandex/link")
async def yandex_link_initiate(
    request: Request,
    sso: YandexSSO = Depends(get_yandex_sso_link),
):
    if not request.session.get("yandex_link_player_id"):
        return RedirectResponse(
            f"{settings.frontend_url}/#yandex_link_error=state_lost"
        )
    async with sso:
        return await sso.get_login_redirect()


@router.get("/yandex/link/callback")
async def yandex_link_callback(
    request: Request,
    sso: YandexSSO = Depends(get_yandex_sso_link),
    use_case: LinkPlatformUseCase = Depends(get_link_platform_use_case),
):
    player_id_str = request.session.pop("yandex_link_player_id", None)

    def _fail(code: str) -> RedirectResponse:
        return RedirectResponse(
            f"{settings.frontend_url}/#yandex_link_error={code}"
        )

    if not player_id_str:
        return _fail("state_lost")

    try:
        player_id = UUID(player_id_str)
    except ValueError:
        return _fail("invalid_state")

    try:
        async with sso:
            user = await sso.verify_and_process(request)
    except HTTPException:
        return _fail("yandex_auth_failed")

    if user is None or not user.id:
        return _fail("yandex_no_user")

    try:
        await use_case.execute(player_id, PlatformType.YANDEX, user.id)
    except PlatformAlreadyLinkedError:
        return _fail("already_linked")
    except PlatformAlreadyLinkedToAnotherPlayerError:
        return _fail("linked_to_another")
    except PlayerNotFoundError:
        return _fail("player_not_found")

    return RedirectResponse(f"{settings.frontend_url}/#yandex_linked=true")


# --- Refresh tokens ---

@router.post("/refresh")
async def refresh_tokens(
    body: RefreshRequest,
    use_case: RefreshTokensUseCase = Depends(get_refresh_tokens_use_case),
):
    result = await use_case.execute(RefreshTokensCommand(body.refresh_token))
    return {
        "access_token": result.tokens.access_token,
        "refresh_token": result.tokens.refresh_token,
        "token_type": result.tokens.token_type,
        "expires_in": result.tokens.expires_in,
    }

@router.post("/logout")
async def logout(
    body: RefreshRequest,
    use_case: LogoutUseCase = Depends(get_logout_use_case),
):
    await use_case.execute(LogoutCommand(body.refresh_token))
    return {"status": "logged out"}


# --- Универсальное состояние игры ---

@router.get("/me/game-state")
async def get_game_state(
    player: Player = Depends(get_current_player),
    use_case: GetGameStateUseCase = Depends(get_game_state_use_case),
):
    result = await use_case.execute(player.id)
    return {"data": result.data, "version": result.version}


MAX_GAME_STATE_BYTES = 65_536

@router.put("/me/game-state")
async def update_game_state(
    request: Request,
    body: GameStateRequest,
    player: Player = Depends(get_current_player),
    use_case: UpdateGameStateUseCase = Depends(get_update_game_state_use_case),
):
    raw = await request.body()
    if len(raw) > MAX_GAME_STATE_BYTES:
        raise HTTPException(
            413, f"Game state too large (max {MAX_GAME_STATE_BYTES} bytes)"
        )
    result = await use_case.execute(player.id, body.data, body.version)
    return {"data": result.data, "version": result.version}


@router.post("/me/game-state/counters/{key}/increment")
async def increment_counter(
    key: str,
    player: Player = Depends(get_current_player),
    use_case: IncrementCounterUseCase = Depends(get_increment_counter_use_case),
):
    result = await use_case.execute(player.id, key, 1)
    return {"data": result.data, "version": result.version}


# --- Удаление аккаунта ---

@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    player: Player = Depends(get_current_player),
    use_case: DeleteAccountUseCase = Depends(get_delete_account_use_case),
):
    await use_case.execute(player.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
