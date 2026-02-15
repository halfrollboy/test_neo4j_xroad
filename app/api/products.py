from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import db_dep
from app.database import Neo4jDatabase
from app.models.product import Product, ProductCreate, ProductUpdate
from app.services import product_service


router = APIRouter(prefix="/api/products", tags=["products"])


class SubProductCreate(BaseModel):
    child_id: UUID
    quantity: int = Field(default=1, ge=1)
    is_optional: bool = False


class SubProductItem(BaseModel):
    product: Product
    quantity: int
    is_optional: bool


class SimilarProductCreate(BaseModel):
    similar_id: UUID
    score: float = Field(default=1.0, ge=0.0)


class TotalCostResponse(BaseModel):
    product_id: UUID
    total_cost: int
    currency: str


class ProductDetailsResponse(BaseModel):
    product: Product
    sub_products: list[SubProductItem]
    similar_products: list[Product]
    total_cost: int


@router.post("", response_model=Product, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    db: Neo4jDatabase = Depends(db_dep),
) -> Product:
    return await product_service.create_product(db, payload)


@router.get("", response_model=list[Product])
async def list_products(
    search: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Neo4jDatabase = Depends(db_dep),
) -> list[Product]:
    return await product_service.list_products(
        db,
        search=search,
        category=category,
        limit=limit,
        offset=offset,
    )


@router.get("/{product_id}", response_model=Product)
async def get_product(
    product_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> Product:
    try:
        return await product_service.get_product(db, product_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@router.patch("/{product_id}", response_model=Product)
async def update_product(
    product_id: UUID,
    payload: ProductUpdate,
    db: Neo4jDatabase = Depends(db_dep),
) -> Product:
    try:
        return await product_service.update_product(db, product_id, payload)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@router.delete("/{product_id}")
async def delete_product(
    product_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> dict[str, bool]:
    deleted = await product_service.delete_product(db, product_id)
    return {"deleted": deleted}


@router.get("/{product_id}/details", response_model=ProductDetailsResponse)
async def product_details(
    product_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> ProductDetailsResponse:
    try:
        product = await product_service.get_product(db, product_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    included = await product_service.list_included_products(
        db,
        parent_id=product_id,
    )
    similar = await product_service.list_similar_products(
        db,
        product_id=product_id,
    )
    total = await product_service.product_total_cost(
        db,
        product_id=product_id,
    )

    return ProductDetailsResponse(
        product=product,
        sub_products=[
            SubProductItem(
                product=child,
                quantity=link.quantity,
                is_optional=link.is_optional,
            )
            for link, child in included
        ],
        similar_products=similar,
        total_cost=total,
    )


@router.get("/{product_id}/sub-products", response_model=list[SubProductItem])
async def list_sub_products(
    product_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> list[SubProductItem]:
    included = await product_service.list_included_products(
        db,
        parent_id=product_id,
    )
    return [
        SubProductItem(
            product=child,
            quantity=link.quantity,
            is_optional=link.is_optional,
        )
        for link, child in included
    ]


@router.post("/{product_id}/sub-products", response_model=SubProductItem)
async def add_sub_product(
    product_id: UUID,
    payload: SubProductCreate,
    db: Neo4jDatabase = Depends(db_dep),
) -> SubProductItem:
    try:
        await product_service.add_sub_product(
            db,
            parent_id=product_id,
            child_id=payload.child_id,
            quantity=payload.quantity,
            is_optional=payload.is_optional,
        )
        child = await product_service.get_product(db, payload.child_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    return SubProductItem(
        product=child,
        quantity=payload.quantity,
        is_optional=payload.is_optional,
    )


@router.delete("/{product_id}/sub-products/{child_id}")
async def remove_sub_product(
    product_id: UUID,
    child_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> dict[str, bool]:
    deleted = await product_service.remove_sub_product(
        db,
        parent_id=product_id,
        child_id=child_id,
    )
    return {"deleted": deleted}


@router.get("/{product_id}/similar-products", response_model=list[Product])
async def list_similar_products(
    product_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> list[Product]:
    return await product_service.list_similar_products(
        db,
        product_id=product_id,
    )


@router.post("/{product_id}/similar-products")
async def add_similar_product(
    product_id: UUID,
    payload: SimilarProductCreate,
    db: Neo4jDatabase = Depends(db_dep),
) -> dict[str, bool]:
    ok = await product_service.add_similar_product(
        db,
        product_id=product_id,
        similar_id=payload.similar_id,
        score=payload.score,
    )
    if not ok:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"ok": True}


@router.get("/{product_id}/total-cost", response_model=TotalCostResponse)
async def product_total_cost(
    product_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> TotalCostResponse:
    try:
        product = await product_service.get_product(db, product_id)
        total = await product_service.product_total_cost(
            db,
            product_id=product_id,
        )
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    return TotalCostResponse(
        product_id=product_id,
        total_cost=total,
        currency=product.currency,
    )
