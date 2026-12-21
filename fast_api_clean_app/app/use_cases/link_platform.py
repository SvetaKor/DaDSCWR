from uuid import UUID

from sqlalchemy.exc import IntegrityError

from app.domain.entities.player import Player
from app.domain.exceptions import (
    PlayerNotFoundError,
    PlatformAlreadyLinkedError,
    PlatformAlreadyLinkedToAnotherPlayerError,
)
from app.domain.repositories.unit_of_work import UnitOfWork
from app.domain.value_objects.platform_type import PlatformType


class LinkPlatformUseCase:
    """
    Привязка платформенного аккаунта к существующему игроку.

    Используется, когда авторизованный игрок нажимает «привязать Steam» в личном кабинете. 
    Проверяет, что этот platform_user_id не привязан к другому игроку, 
    и что у текущего игрока платформа ещё не привязана
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(
        self,
        player_id: UUID,
        platform: PlatformType,
        platform_user_id: str,
        metadata: dict | None = None,
    ) -> Player:
        async with self.uow:
            player = await self.uow.players.get_by_id(player_id)
            if player is None:
                raise PlayerNotFoundError(player_id)

            existing = await self.uow.players.get_by_platform(
                platform, platform_user_id,
            )
            if existing is not None and existing.id != player.id:
                raise PlatformAlreadyLinkedToAnotherPlayerError(
                    platform, platform_user_id,
                )

            # Домен сам бросит PlatformAlreadyLinkedError, если у этого игрока платформа уже привязана
            player.link_platform(platform, platform_user_id, metadata=metadata)

            try:
                async with self.uow.savepoint():
                    await self.uow.players.save(player)
            except IntegrityError as exc:
                winner = await self.uow.players.get_by_platform(
                    platform, platform_user_id,
                )
                if winner is not None and winner.id != player.id:
                    raise PlatformAlreadyLinkedToAnotherPlayerError(
                        platform, platform_user_id,
                    ) from exc
                raise PlatformAlreadyLinkedError(platform) from exc

            await self.uow.commit()
            return player
