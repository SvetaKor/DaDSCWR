from dataclasses import dataclass

from app.domain.repositories.unit_of_work import UnitOfWork


@dataclass(frozen=True)
class LogoutCommand:
    refresh_token: str


class LogoutUseCase:
    """
    Отзывает конкретный refresh-токен (текущую сессию).

    Идемпотентен: если токен не найден или уже отозван - это не ошибка.
    Остальные сессии продолжают работать
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(self, command: LogoutCommand) -> None:
        async with self.uow:
            await self.uow.token_service.revoke_refresh(command.refresh_token)
            await self.uow.commit()
