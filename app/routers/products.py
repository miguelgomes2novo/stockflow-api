"""Rotas CRUD, movimentações de estoque e indicadores."""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.config import Settings
from app.repository import InventoryRepository
from app.schemas import MovementCreate, MovementRead, ProductCreate, ProductRead, ProductUpdate, Summary
from app.security import current_user, get_settings

router = APIRouter(tags=["Estoque"], dependencies=[Depends(current_user)])


def get_repository(settings: Annotated[Settings, Depends(get_settings)]) -> InventoryRepository:
    return InventoryRepository(settings.db_path)


Repo = Annotated[InventoryRepository, Depends(get_repository)]
ProductId = Annotated[int, Path(gt=0)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.post("/products", response_model=ProductRead, status_code=201)
def create_product(data: ProductCreate, repo: Repo):
    return repo.create(data)


@router.get("/products", response_model=list[ProductRead])
def list_products(repo: Repo, search: Annotated[str, Query(max_length=120)] = "",
                  low_stock: bool = False, limit: Limit = 50, offset: Offset = 0):
    return repo.list_products(search, low_stock, limit, offset)


@router.get("/products/{product_id}", response_model=ProductRead)
def get_product(product_id: ProductId, repo: Repo):
    return repo.get(product_id)


@router.put("/products/{product_id}", response_model=ProductRead)
def update_product(product_id: ProductId, data: ProductUpdate, repo: Repo):
    return repo.update(product_id, data)


@router.delete("/products/{product_id}", status_code=204, response_class=Response)
def delete_product(product_id: ProductId, repo: Repo):
    repo.delete(product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/products/{product_id}/movements", response_model=MovementRead, status_code=201)
def create_movement(product_id: ProductId, data: MovementCreate, repo: Repo,
                    user_id: Annotated[int, Depends(current_user)]):
    return repo.move(product_id, user_id, data)


@router.get("/products/{product_id}/movements", response_model=list[MovementRead])
def list_movements(product_id: ProductId, repo: Repo, limit: Limit = 50, offset: Offset = 0):
    return repo.history(product_id, limit, offset)


@router.get("/inventory/summary", response_model=Summary)
def inventory_summary(repo: Repo):
    return repo.summary()
