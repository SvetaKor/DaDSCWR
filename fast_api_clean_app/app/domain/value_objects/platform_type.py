from enum import Enum
from app.domain.exceptions import InvalidPlatformError


class PlatformType(str, Enum):
    """
    Перечисление поддерживаемых игровых платформ
    """

    STEAM = "steam"
    

    @classmethod
    def from_string(cls, value: str) -> "PlatformType":
        """
        Безопасный парсинг.

        Бросает InvalidPlatformError, если платформа не поддерживается
        """
        try:
            return cls(value.lower())
        except ValueError:
            raise InvalidPlatformError(f"Unsupported platform: {value}")
