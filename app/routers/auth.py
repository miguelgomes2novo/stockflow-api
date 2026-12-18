"""Endpoint para autenticar um usuário previamente cadastrado."""
from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import Settings
from app.database import connection
from app.schemas import Login, Token
from app.security import get_settings, issue_token, unauthorized, verify_password

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/token", response_model=Token)
def login(data: Login, settings: Annotated[Settings, Depends(get_settings)]) -> Token:
    with connection(settings.db_path) as conn:
        user = conn.execute("SELECT * FROM users WHERE username = ?", (data.username,)).fetchone()
    if user is None or not verify_password(data.password, user["password_hash"]):
        raise unauthorized()
    return Token(access_token=issue_token(user["id"], settings))
