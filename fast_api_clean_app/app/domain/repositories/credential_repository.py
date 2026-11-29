from typing import Protocol
from uuid import UUID

from app.domain.entities.credential import Credential, CredentialType


class CredentialRepository(Protocol):
    """
    Интерфейс репозитория реквизитов для входа.

    Определяет операции доступа к агрегату Credential, необходимые сценариям (Use Cases). 
    Не содержит информации о том, как именно хранятся данные
    """

    async def get_by_player_and_type(
        self, player_id: UUID, cred_type: CredentialType
    ) -> Credential | None:
        """
        Возвращает реквизиты по паре (player_id, cred_type) или None, 
        если таких реквизитов нет.

        Используется при входе по email/паролю (тип PASSWORD)
        и при подключении второго способа входа
        """
        ...

    async def save(self, credential: Credential) -> None:
        """
        Сохраняет реквизиты: создаёт, если их нет, или обновляет
        """
        ...

    async def delete(self, credential_id: UUID) -> None:
        """
        Удаляет реквизиты по ID.

        Используется при смене пароля и при удалении аккаунта
        """
        ...
