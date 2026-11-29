from typing import Protocol
from uuid import UUID

from app.domain.entities.refresh_token import RefreshToken


class RefreshTokenRepository(Protocol):
    """
    Интерфейс репозитория refresh-токенов.

    Определяет операции доступа к агрегату RefreshToken, необходимые сценариям (Use Cases). 
    Реализация обязана гарантировать, что get_by_hash использует блокировку строки (FOR UPDATE) 
    для защиты от race conditions при параллельных refresh-запросах
    """

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        """
        Возвращает refresh-токен по SHA-256-хешу или None, если не найден.

        Реализация должна блокировать строку (SELECT ... FOR UPDATE),
        чтобы два параллельных запроса с одним токеном не могли оба
        пройти проверку used
        """
        ...

    async def save(self, token: RefreshToken) -> None:
        """
        Сохраняет refresh-токен: создаёт, если его нет, или обновляет
        """
        ...

    async def revoke_family(self, family_id: UUID) -> None:
        """
        Отзывает все токены одной family.

        Используется при обнаружении повторного использования
        refresh-токена (reuse detection): компрометация одного токена
        означает компрометацию всей цепочки от одного логина
        """
        ...

    async def revoke(self, token_id: UUID) -> None:
        """
        Отзывает один конкретный refresh-токен по ID.

        Используется при логауте — отзывается только текущая сессия,
        остальные устройства продолжают работать
        """
        ...
