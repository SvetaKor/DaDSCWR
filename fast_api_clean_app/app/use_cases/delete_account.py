from uuid import UUID

from app.domain.exceptions import PlayerNotFoundError
from app.domain.repositories.unit_of_work import UnitOfWork


class DeleteAccountUseCase:
    """
    Жёсткое удаление аккаунта с каскадным удалением связанных сущностей
    """
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    async def execute(self, player_id: UUID) -> None:
        async with self.uow:
            player = await self.uow.players.get_by_id(player_id)
            if player is None:
                raise PlayerNotFoundError(player_id)
            await self.uow.players.delete(player_id)
            await self.uow.commit()
