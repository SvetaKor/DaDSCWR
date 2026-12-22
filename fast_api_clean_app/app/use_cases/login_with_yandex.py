from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError

from app.domain.entities.player import Player
from app.domain.repositories.unit_of_work import UnitOfWork
from app.domain.services.token_service import TokenPair
from app.domain.value_objects.platform_type import PlatformType


@dataclass(frozen=True)
class LoginWithYandexCommand:
    yandex_id: str
    display_name: str | None = None


@dataclass(frozen=True)
class LoginWithYandexResult:
    player_id: str
    tokens: TokenPair


class LoginWithYandexUseCase:
    """
    Аутентификация через Яндекс OAuth.

    Если yandex_id уже привязан - возвращает существующего игрока.
    Если нет - создаёт нового игрока без email и пароля и привязывает Яндекс.
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(self, command: LoginWithYandexCommand) -> LoginWithYandexResult:
        async with self.uow:
            player = await self.uow.players.get_by_platform(
                PlatformType.YANDEX, command.yandex_id
            )

            if player is None:
                display_name = command.display_name or f"Yandex_{command.yandex_id[:8]}"
                player = Player.create(display_name=display_name, email=None)
                player.link_platform(PlatformType.YANDEX, command.yandex_id)

                try:
                    async with self.uow.savepoint():
                        await self.uow.players.save(player)
                except IntegrityError:
                    player = await self.uow.players.get_by_platform(
                        PlatformType.YANDEX, command.yandex_id
                    )
                    if player is None:
                        raise

            player.ensure_can_authenticate()

            tokens = await self.uow.token_service.issue_pair(player.id)
            await self.uow.commit()

            return LoginWithYandexResult(player_id=str(player.id), tokens=tokens)
