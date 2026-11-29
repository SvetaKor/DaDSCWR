from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.domain.exceptions import PlayerNotFoundError
from app.domain.repositories.unit_of_work import UnitOfWork


@dataclass(frozen=True)
class GameStateResult:
    data: dict[str, Any]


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
            return GameStateResult(data=dict(player.game_state))


class UpdateGameStateUseCase:
    """
    Полностью заменяет состояние игры.

    Используется клиентом для сохранения прогресса
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(
        self, player_id: UUID, data: dict[str, Any]
    ) -> GameStateResult:
        async with self.uow:
            player = await self.uow.players.get_by_id(player_id)
            if player is None:
                raise PlayerNotFoundError(player_id)
            player.update_game_state(data)
            await self.uow.players.save(player)
            await self.uow.commit()
            return GameStateResult(data=dict(player.game_state))


class IncrementCounterUseCase:
    """
    Атомарно увеличивает числовой счётчик в game_state.

    Частный случай UpdateGameState для кликеров и подобных механик.
    Сервер выполняет инкремент в одной транзакции с блокировкой строки
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(
        self, player_id: UUID, key: str, delta: int = 1
    ) -> GameStateResult:
        async with self.uow:
            player = await self.uow.players.get_by_id(player_id)
            if player is None:
                raise PlayerNotFoundError(player_id)
            player.increment_counter(key, delta)
            await self.uow.players.save(player)
            await self.uow.commit()
            return GameStateResult(data=dict(player.game_state))
