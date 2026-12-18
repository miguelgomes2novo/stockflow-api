"""Consultas SQL e regras de negócio de estoque, independentes de HTTP."""
import sqlite3
from pathlib import Path

from app.database import connection
from app.schemas import MovementCreate, ProductCreate


class NotFound(Exception):
    """Registro solicitado inexistente."""


class Conflict(Exception):
    """Operação incompatível com o estado atual do estoque."""


class InventoryRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    @staticmethod
    def _product(conn: sqlite3.Connection, product_id: int) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if row is None:
            raise NotFound("Produto não encontrado.")
        return row

    def create(self, data: ProductCreate) -> dict:
        try:
            with connection(self.db_path) as conn:
                cursor = conn.execute(
                    "INSERT INTO products(sku, name, description, price_cents, minimum_quantity) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (data.sku, data.name, data.description, data.price_cents, data.minimum_quantity),
                )
                return dict(self._product(conn, cursor.lastrowid))
        except sqlite3.IntegrityError as exc:
            if "products.sku" in str(exc):
                raise Conflict("SKU já cadastrado.") from exc
            raise

    def get(self, product_id: int) -> dict:
        with connection(self.db_path) as conn:
            return dict(self._product(conn, product_id))

    def list_products(self, search: str, low_stock: bool, limit: int, offset: int) -> list[dict]:
        pattern = f"%{search}%"
        with connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM products WHERE (name LIKE ? OR sku LIKE ?) "
                "AND (? = 0 OR quantity <= minimum_quantity) ORDER BY id LIMIT ? OFFSET ?",
                (pattern, pattern, low_stock, limit, offset),
            ).fetchall()
            return [dict(row) for row in rows]

    def update(self, product_id: int, data: ProductCreate) -> dict:
        try:
            with connection(self.db_path) as conn:
                cursor = conn.execute(
                    "UPDATE products SET sku=?, name=?, description=?, price_cents=?, minimum_quantity=? "
                    "WHERE id=?",
                    (data.sku, data.name, data.description, data.price_cents, data.minimum_quantity, product_id),
                )
                if cursor.rowcount == 0:
                    raise NotFound("Produto não encontrado.")
                return dict(self._product(conn, product_id))
        except sqlite3.IntegrityError as exc:
            if "products.sku" in str(exc):
                raise Conflict("SKU já cadastrado.") from exc
            raise

    def delete(self, product_id: int) -> None:
        try:
            with connection(self.db_path) as conn:
                cursor = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
                if cursor.rowcount == 0:
                    raise NotFound("Produto não encontrado.")
        except sqlite3.IntegrityError as exc:
            raise Conflict("Produto com histórico de movimentações não pode ser excluído.") from exc

    def move(self, product_id: int, user_id: int, data: MovementCreate) -> dict:
        with connection(self.db_path) as conn:
            # Reserva a escrita antes de ler o saldo. Evita duas saídas simultâneas inconsistentes.
            conn.execute("BEGIN IMMEDIATE")
            product = self._product(conn, product_id)
            delta = data.quantity if data.kind == "IN" else -data.quantity
            new_quantity = product["quantity"] + delta
            if new_quantity < 0:
                raise Conflict("Saldo insuficiente.")
            if new_quantity > 2_000_000_000:
                raise Conflict("Saldo excede o limite permitido.")
            conn.execute("UPDATE products SET quantity = ? WHERE id = ?", (new_quantity, product_id))
            cursor = conn.execute(
                "INSERT INTO movements(product_id, user_id, kind, quantity, note) VALUES (?, ?, ?, ?, ?)",
                (product_id, user_id, data.kind, data.quantity, data.note),
            )
            return dict(conn.execute("SELECT * FROM movements WHERE id = ?", (cursor.lastrowid,)).fetchone())

    def history(self, product_id: int, limit: int, offset: int) -> list[dict]:
        with connection(self.db_path) as conn:
            self._product(conn, product_id)
            rows = conn.execute(
                "SELECT * FROM movements WHERE product_id=? ORDER BY id DESC LIMIT ? OFFSET ?",
                (product_id, limit, offset),
            ).fetchall()
            return [dict(row) for row in rows]

    def summary(self) -> dict:
        with connection(self.db_path) as conn:
            rows = conn.execute("SELECT quantity, minimum_quantity, price_cents FROM products").fetchall()
            return {
                "products": len(rows),
                "total_units": sum(row["quantity"] for row in rows),
                "low_stock": sum(row["quantity"] <= row["minimum_quantity"] for row in rows),
                "total_value_cents": sum(row["quantity"] * row["price_cents"] for row in rows),
            }
