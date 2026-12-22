from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.domain.exceptions import (
    GameStateVersionConflictError,
    PlayerNotFoundError,
)
from app.domain.repositories.unit_of_work import UnitOfWork


@dataclass(frozen=True)
class GameStateResult:
    data: dict[str, Any]
    version: int


class GetGameStateUseCase:
    """
    Возвращает произвольное состояние игры игрока.

    game_state хранится как JSON и может содержать любые параметры. 
    Сервер не интерпретирует содержимое, 
    что позволяет подключать любые клиенты без изменения серверной модели
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(self, player_id: UUID) -> GameStateResult:
        async with self.uow:
            player = await self.uow.players.get_by_id(player_id)
            if player is None:
                raise PlayerNotFoundError(player_id)
            return GameStateResult(
                data=dict(player.game_state),
                version=player.game_state_version,
            )


class UpdateGameStateUseCase:
    """
    Полностью заменяет состояние игры с проверкой версии.

    Клиент присылает версию, полученную из GET. Если за это время состояние изменилось,
    возвращаем 409 - клиент должен перечитать состояние и повторить
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(
        self,
        player_id: UUID,
        data: dict[str, Any],
        expected_version: int,
    ) -> GameStateResult:
        async with self.uow:
            updated = await self.uow.players.update_game_state(
                player_id, data, expected_version,
            )
            if updated is None:
                player = await self.uow.players.get_by_id(player_id)
                if player is None:
                    raise PlayerNotFoundError(player_id)
                raise GameStateVersionConflictError(
                    expected_version, player.game_state_version,
                )

            new_data, new_version = updated
            await self.uow.commit()
            return GameStateResult(data=new_data, version=new_version)


class IncrementCounterUseCase:
    """
    Атомарно увеличивает числовой счётчик в game_state.

    Частный случай UpdateGameState для кликеров и подобных механик.
    Инкремент выполняется одной операцией UPDATE в БД
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(
        self, player_id: UUID, key: str, delta: int = 1
    ) -> GameStateResult:
        async with self.uow:
            updated = await self.uow.players.increment_counter(
                player_id, key, delta,
            )
            if updated is None:
                raise PlayerNotFoundError(player_id)
            new_data, new_version = updated
            await self.uow.commit()
            return GameStateResult(data=new_data, version=new_version)
