"""Modelos Pydantic: contratos e validação dos dados HTTP."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SKU = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40, to_upper=True)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Description = Annotated[str, StringConstraints(max_length=500)]
NonNegative = Annotated[int, Field(ge=0, le=2_000_000_000, strict=True)]
Positive = Annotated[int, Field(gt=0, le=2_000_000_000, strict=True)]
Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=50)]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProductCreate(InputModel):
    sku: SKU
    name: Name
    description: Description = ""
    price_cents: NonNegative
    minimum_quantity: NonNegative = 0


class ProductUpdate(ProductCreate):
    """PUT substitui os dados cadastrais, sem alterar o saldo."""


class ProductRead(ProductCreate):
    id: int
    quantity: int
    created_at: str


class MovementCreate(InputModel):
    kind: Literal["IN", "OUT"]
    quantity: Positive
    note: Description = ""


class MovementRead(MovementCreate):
    id: int
    product_id: int
    user_id: int
    created_at: str


class Login(InputModel):
    username: Username
    password: Annotated[str, StringConstraints(min_length=1, max_length=256)]


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class Summary(BaseModel):
    products: int
    total_units: int
    low_stock: int
    total_value_cents: int
