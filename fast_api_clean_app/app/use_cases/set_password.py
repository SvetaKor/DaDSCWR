from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.exc import IntegrityError

from app.domain.entities.credential import Credential, CredentialType
from app.domain.exceptions import (
    EmailAlreadyTakenError,
    PasswordAlreadySetError,
    PlayerNotFoundError,
)
from app.domain.repositories.unit_of_work import UnitOfWork
from app.domain.services.password_hasher import PasswordHasher
from app.domain.services.password_policy import PasswordPolicy
from app.domain.value_objects.email import Email


@dataclass(frozen=True)
class SetPasswordCommand:
    player_id: UUID
    email: str
    password: str


class SetPasswordUseCase:
    """
    Добавляет email и пароль к аккаунту, у которого ещё нет пароля.
    После этого у игрока появляется второй способ входа
    """

    def __init__(
        self,
        uow: UnitOfWork,
        hasher: PasswordHasher,
        password_policy: PasswordPolicy | None = None,
    ) -> None:
        self.uow = uow
        self.hasher = hasher
        self.password_policy = password_policy or PasswordPolicy()

    async def execute(self, command: SetPasswordCommand) -> None:
        email = Email(command.email)
        self.password_policy.validate(command.password)

        async with self.uow:
            player = await self.uow.players.get_by_id(command.player_id)
            if player is None:
                raise PlayerNotFoundError(command.player_id)
            existing_cred = await self.uow.credentials.get_by_player_and_type(
                player.id, CredentialType.PASSWORD,
            )
            if player.email is not None or existing_cred is not None:
                raise PasswordAlreadySetError()

            if await self.uow.players.get_by_email(email.value) is not None:
                raise EmailAlreadyTakenError(email.value)

            # Заполняем email у Player
            player.email = email.value
            player.updated_at = datetime.now(timezone.utc)

            # Создаём credential
            credential = Credential.create_with_password(
                player_id=player.id,
                password_hash=self.hasher.hash(command.password),
            )

            await self.uow.players.save(player)
            await self.uow.credentials.save(credential)

            try:
                await self.uow.commit()
            except IntegrityError as exc:
                # Гонка: параллельно кто-то занял email или успел создать credential для этого же игрока
                await self.uow.rollback()
                raise EmailAlreadyTakenError(email.value) from exc
