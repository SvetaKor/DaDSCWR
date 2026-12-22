from fastapi import Depends
from fastapi_steam import SteamAuth
from fastapi_sso.sso.yandex import YandexSSO

from app.adapters.repositories.sqlalchemy_uow import SqlAlchemyUnitOfWork
from app.adapters.services.bcrypt_password_hasher import BcryptPasswordHasher
from app.infrastructure.database import async_session_factory
from app.use_cases.register_user import RegisterUserUseCase
from app.use_cases.link_platform import LinkPlatformUseCase
from app.use_cases.unlink_platform import UnlinkPlatformUseCase
from app.use_cases.delete_account import DeleteAccountUseCase
from app.use_cases.authenticate_with_password import AuthenticateWithPasswordUseCase
from app.use_cases.login_with_steam import LoginWithSteamUseCase
from app.use_cases.set_password import SetPasswordUseCase
from app.use_cases.game_state import (
    GetGameStateUseCase, UpdateGameStateUseCase, IncrementCounterUseCase,
)
from app.use_cases.refresh_tokens import RefreshTokensUseCase
from app.use_cases.logout import LogoutUseCase
from app.use_cases.login_with_yandex import LoginWithYandexUseCase

from app.config import settings

_hasher = BcryptPasswordHasher()

# --- Database ---
def get_uow() -> SqlAlchemyUnitOfWork:
    return SqlAlchemyUnitOfWork(async_session_factory)


# --- Адаптеры ---

# --- Steam ---
_steam_auth_login = SteamAuth(
    api_key=settings.steam_api_key,
    redirect_uri=settings.steam_return_url,
)

_steam_auth_link = SteamAuth(
    api_key=settings.steam_api_key,
    redirect_uri="http://localhost:8000/auth/steam/link/callback",
)

def get_steam_auth_login() -> SteamAuth:
    return _steam_auth_login

def get_steam_auth_link() -> SteamAuth:
    return _steam_auth_link

# --- Yandex ---
_yandex_sso = YandexSSO(
    client_id=settings.yandex_client_id,
    client_secret=settings.yandex_client_secret,
    redirect_uri=settings.yandex_redirect_uri,
    allow_insecure_http=True,
    scope=["login:email", "login:info"],
)

_yandex_sso_link = YandexSSO(
    client_id=settings.yandex_client_id,
    client_secret=settings.yandex_client_secret,
    redirect_uri=settings.yandex_link_redirect_uri,
    allow_insecure_http=True,
    scope=["login:email", "login:info"],
)

def get_yandex_sso() -> YandexSSO:
    return _yandex_sso

def get_yandex_sso_link() -> YandexSSO:
    return _yandex_sso_link


# --- Use cases ---
def get_register_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return RegisterUserUseCase(uow, _hasher)


def get_login_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return AuthenticateWithPasswordUseCase(uow, _hasher)


def get_login_with_steam_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return LoginWithSteamUseCase(uow)


def get_link_platform_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return LinkPlatformUseCase(uow)


def get_unlink_platform_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return UnlinkPlatformUseCase(uow)


def get_delete_account_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return DeleteAccountUseCase(uow)


def get_set_password_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return SetPasswordUseCase(uow, _hasher)


def get_game_state_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return GetGameStateUseCase(uow)

def get_update_game_state_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return UpdateGameStateUseCase(uow)

def get_increment_counter_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return IncrementCounterUseCase(uow)


def get_refresh_tokens_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return RefreshTokensUseCase(uow)


def get_logout_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return LogoutUseCase(uow)


def get_login_with_yandex_use_case(uow: SqlAlchemyUnitOfWork = Depends(get_uow)):
    return LoginWithYandexUseCase(uow)
