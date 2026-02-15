from __future__ import annotations

from typing import Optional
from uuid import UUID

import strawberry
from strawberry.types import Info

from app.graphql.context import GraphQLContext
from app.graphql.types.scalars import DateTime
from app.models.product import Product as ProductModel
from app.services import product_service

@strawberry.input
class ProductCreateInput:
    name: str
    description: Optional[str] = None
    unit_price: int = 0
    currency: str = "RUB"
    category: Optional[str] = None
    sku: Optional[str] = None


@strawberry.input
class ProductUpdateInput:
    name: Optional[str] = None
    description: Optional[str] = None
    unit_price: Optional[int] = None
    currency: Optional[str] = None
    category: Optional[str] = None
    sku: Optional[str] = None


@strawberry.type
class ProductType:
    id: strawberry.ID
    name: str
    description: Optional[str]
    unit_price: int
    currency: str
    category: Optional[str]
    sku: Optional[str]
    created_at: DateTime
    updated_at: DateTime

    @strawberry.field
    async def sub_products(self, info: Info) -> list["IncludedProductType"]:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        rows = await product_service.list_included_products(
            db,
            parent_id=UUID(str(self.id)),
        )
        return [
            IncludedProductType(
                product=to_product_type(child),
                quantity=link.quantity,
                is_optional=link.is_optional,
            )
            for link, child in rows
        ]

    @strawberry.field
    async def similar_products(self, info: Info) -> list["ProductType"]:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        sims = await product_service.list_similar_products(
            db,
            product_id=UUID(str(self.id)),
        )
        return [to_product_type(p) for p in sims]


@strawberry.type
class IncludedProductType:
    product: ProductType
    quantity: int
    is_optional: bool


def to_product_type(model: ProductModel) -> ProductType:
    return ProductType(
        id=strawberry.ID(str(model.id)),
        name=model.name,
        description=model.description,
        unit_price=model.unit_price,
        currency=model.currency,
        category=model.category,
        sku=model.sku,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )

