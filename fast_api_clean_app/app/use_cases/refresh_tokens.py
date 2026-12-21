from dataclasses import dataclass
from datetime import datetime, timezone

from app.domain.exceptions import (
    InvalidRefreshTokenError,
    RefreshTokenExpiredError,
    RefreshTokenReuseError,
    RefreshTokenRevokedError,
)
from app.domain.repositories.unit_of_work import UnitOfWork
from app.domain.services.token_service import TokenPair


@dataclass(frozen=True)
class RefreshTokensCommand:
    refresh_token: str


@dataclass(frozen=True)
class RefreshTokensResult:
    player_id: str
    tokens: TokenPair


class RefreshTokensUseCase:
    """
    Обмен refresh-токена на новую пару access + refresh в той же family.
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(self, command: RefreshTokensCommand) -> RefreshTokensResult:
        async with self.uow:
            record = await self.uow.token_service.find_refresh(command.refresh_token)

            if record is None:
                raise InvalidRefreshTokenError()

            if record.revoked:
                raise RefreshTokenRevokedError()

            if record.used:
                # Компрометация: помечаем всю family и фиксируем, чтобы отзыв сохранился, даже если дальше бросим исключение
                await self.uow.refresh_tokens.revoke_family(record.family_id)
                await self.uow.commit()
                raise RefreshTokenReuseError()

            if record.expires_at < datetime.now(timezone.utc):
                raise RefreshTokenExpiredError()

            record.used = True
            await self.uow.refresh_tokens.save(record)

            tokens = await self.uow.token_service.issue_pair(
                record.player_id, family_id=record.family_id,
            )
            await self.uow.commit()

            return RefreshTokensResult(
                player_id=str(record.player_id),
                tokens=tokens,
            )
