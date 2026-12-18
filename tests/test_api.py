"""Testes de integração executados em um banco temporário."""
import tempfile
import unittest
from pathlib import Path

import jwt
from fastapi.testclient import TestClient

from app.config import Settings
from app.database import connection
from app.main import create_app
from app.security import hash_password, verify_password


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password_hash = hash_password("test-password-123")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(Path(self.temp.name) / "test.db", "test-key-" * 5)
        self.client = self.enterContext(TestClient(create_app(self.settings)))
        with connection(self.settings.db_path) as conn:
            conn.execute("INSERT INTO users(username, password_hash) VALUES (?, ?)",
                         ("tester", self.password_hash))
        result = self.client.post("/auth/token", json={"username": "tester", "password": "test-password-123"})
        self.assertEqual(result.status_code, 200)
        self.headers = {"Authorization": f"Bearer {result.json()['access_token']}"}
        self.data = {"sku": "abc-01", "name": "Mouse", "price_cents": 2590, "minimum_quantity": 2}

    def create(self):
        response = self.client.post("/products", json=self.data, headers=self.headers)
        self.assertEqual(response.status_code, 201)
        return response.json()

    def movement(self, product_id, kind, quantity):
        return self.client.post(f"/products/{product_id}/movements",
                                json={"kind": kind, "quantity": quantity}, headers=self.headers)

    def test_health(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})

    def test_login_invalid(self):
        response = self.client.post("/auth/token", json={"username": "tester", "password": "wrong"})
        self.assertEqual(response.status_code, 401)

    def test_requires_authentication(self):
        self.assertEqual(self.client.get("/products").status_code, 401)
        self.assertEqual(self.client.get("/products", headers={"Authorization": "Bearer bad"}).status_code, 401)

    def test_expired_token(self):
        token = jwt.encode({"sub": "1", "iat": 1, "exp": 2}, self.settings.secret, algorithm="HS256")
        self.assertEqual(self.client.get("/products", headers={"Authorization": f"Bearer {token}"}).status_code, 401)

    def test_password_hash(self):
        self.assertNotEqual(self.password_hash, "test-password-123")
        self.assertTrue(verify_password("test-password-123", self.password_hash))
        self.assertFalse(verify_password("invalid", self.password_hash))

    def test_crud(self):
        product = self.create()
        pid = product["id"]
        self.assertEqual(product["sku"], "ABC-01")
        self.assertEqual(product["quantity"], 0)
        self.assertEqual(self.client.get(f"/products/{pid}", headers=self.headers).status_code, 200)
        update = {**self.data, "name": "Mouse sem fio"}
        response = self.client.put(f"/products/{pid}", json=update, headers=self.headers)
        self.assertEqual(response.json()["name"], update["name"])
        self.assertEqual(self.client.delete(f"/products/{pid}", headers=self.headers).status_code, 204)
        self.assertEqual(self.client.get(f"/products/{pid}", headers=self.headers).status_code, 404)

    def test_duplicate_and_invalid_input(self):
        self.create()
        self.assertEqual(self.client.post("/products", json=self.data, headers=self.headers).status_code, 409)
        invalid = {**self.data, "sku": "X", "price_cents": -1}
        self.assertEqual(self.client.post("/products", json=invalid, headers=self.headers).status_code, 422)
        self.assertEqual(self.client.post("/products", json={**self.data, "quantity": 5}, headers=self.headers).status_code, 422)

    def test_movements_and_history(self):
        pid = self.create()["id"]
        self.assertEqual(self.movement(pid, "IN", 10).status_code, 201)
        self.assertEqual(self.movement(pid, "OUT", 7).status_code, 201)
        self.assertEqual(self.movement(pid, "OUT", 4).status_code, 409)
        self.assertEqual(self.movement(pid, "IN", 0).status_code, 422)
        product = self.client.get(f"/products/{pid}", headers=self.headers).json()
        self.assertEqual(product["quantity"], 3)
        history = self.client.get(f"/products/{pid}/movements", headers=self.headers).json()
        self.assertEqual([item["kind"] for item in history], ["OUT", "IN"])
        self.assertEqual(self.client.delete(f"/products/{pid}", headers=self.headers).status_code, 409)
        self.assertEqual(self.movement(999, "IN", 1).status_code, 404)

    def test_filters_pagination_and_summary(self):
        pid = self.create()["id"]
        self.client.post("/products", json={**self.data, "sku": "B", "name": "Teclado"}, headers=self.headers)
        self.movement(pid, "IN", 3)
        low = self.client.get("/products?low_stock=true", headers=self.headers).json()
        self.assertEqual(len(low), 1)
        self.assertEqual(low[0]["sku"], "B")
        self.assertEqual(len(self.client.get("/products?search=mouse", headers=self.headers).json()), 1)
        self.assertEqual(len(self.client.get("/products?limit=1&offset=1", headers=self.headers).json()), 1)
        summary = self.client.get("/inventory/summary", headers=self.headers).json()
        self.assertEqual(summary, {"products": 2, "total_units": 3, "low_stock": 1, "total_value_cents": 7770})

    def test_openapi(self):
        self.assertEqual(self.client.get("/openapi.json").status_code, 200)


if __name__ == "__main__":
    unittest.main()
