from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from app.domain.repositories.player_repository import PlayerRepository
    from app.domain.repositories.credential_repository import CredentialRepository
    from app.domain.repositories.refresh_token_repository import RefreshTokenRepository
    from app.domain.services.token_service import TokenService


class UnitOfWork(Protocol):
    """
    Интерфейс Unit of Work.

    Определяет границу транзакции и набор репозиториев и сервисов, доступных внутри неё. 
    Гарантирует, что все операции use case выполняются в одной транзакции и атомарно фиксируются 
    через commit() или откатываются через rollback().

    Реализация обязана создавать репозитории и сервисы, разделяющие одну сессию БД, 
    чтобы изменения из разных репозиториев попадали в одну транзакцию
    """

    players: "PlayerRepository"
    credentials: "CredentialRepository"
    refresh_tokens: "RefreshTokenRepository"
    token_service: "TokenService"

    async def __aenter__(self) -> "UnitOfWork":
        """
        Открывает транзакцию и создаёт репозитории и сервисы
        """
        ...

    async def __aexit__(self, exc_type, exc, tb) -> None:
        """
        Закрывает транзакцию: rollback при исключении, освобождение
        ресурсов в любом случае
        """
        ...

    async def commit(self) -> None:
        """
        Фиксирует все изменения транзакции
        """
        ...

    async def rollback(self) -> None:
        """
        Откатывает все изменения транзакции
        """
        ...
