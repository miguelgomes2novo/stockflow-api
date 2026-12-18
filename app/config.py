"""Configurações da aplicação."""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_path: Path
    secret: str
    token_minutes: int = 30

    def __post_init__(self) -> None:
        if len(self.secret) < 32:
            raise ValueError("STOCK_SECRET deve ter pelo menos 32 caracteres.")
        if self.token_minutes <= 0:
            raise ValueError("A duração do token deve ser positiva.")

    @classmethod
    def from_env(cls) -> "Settings":
        """Lê a configuração sem armazenar segredos no repositório."""
        return cls(
            db_path=Path(os.getenv("STOCK_DB", "stock.db")),
            secret=os.getenv("STOCK_SECRET", ""),
        )
