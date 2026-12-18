"""CLI administrativa: python -m app.create_user admin."""
import argparse
import getpass
import sqlite3

from app.config import Settings
from app.database import connection, initialize
from app.security import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Cria um usuário da API.")
    parser.add_argument("username")
    args = parser.parse_args()
    username = args.username.strip()
    if not 3 <= len(username) <= 50:
        parser.error("O usuário deve ter entre 3 e 50 caracteres.")
    password = getpass.getpass("Senha (mínimo de 12 caracteres): ")
    if not 12 <= len(password) <= 256:
        parser.error("A senha deve ter entre 12 e 256 caracteres.")
    if password != getpass.getpass("Confirme a senha: "):
        parser.error("As senhas não coincidem.")
    settings = Settings.from_env()
    initialize(settings.db_path)
    try:
        with connection(settings.db_path) as conn:
            conn.execute("INSERT INTO users(username, password_hash) VALUES (?, ?)",
                         (username, hash_password(password)))
    except sqlite3.IntegrityError:
        parser.error("Usuário já cadastrado.")
    print(f"Usuário {username} criado com sucesso.")


if __name__ == "__main__":
    main()
