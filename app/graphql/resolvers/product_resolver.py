from __future__ import annotations

from typing import Optional
from uuid import UUID

import strawberry
from graphql import GraphQLError
from strawberry.types import Info

from app.graphql.context import GraphQLContext
from app.graphql.types.product import (
    ProductCreateInput,
    ProductType,
    ProductUpdateInput,
    to_product_type,
)
from app.models.product import ProductCreate, ProductUpdate
from app.services import product_service


@strawberry.type
class ProductQuery:
    @strawberry.field
    async def products(
        self,
        info: Info,
        search: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ProductType]:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        rows = await product_service.list_products(
            db,
            search=search,
            category=category,
            limit=limit,
            offset=offset,
        )
        return [to_product_type(p) for p in rows]

    @strawberry.field
    async def product(self, info: Info, id: strawberry.ID) -> ProductType:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        try:
            prod = await product_service.get_product(db, UUID(str(id)))
            return to_product_type(prod)
        except KeyError as e:
            raise GraphQLError(str(e)) from e

    @strawberry.field
    async def product_total_cost(self, info: Info, id: strawberry.ID) -> int:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        try:
            return await product_service.product_total_cost(
                db,
                product_id=UUID(str(id)),
            )
        except KeyError as e:
            raise GraphQLError(str(e)) from e


@strawberry.type
class ProductMutation:
    @strawberry.mutation
    async def create_product(
        self,
        info: Info,
        input: ProductCreateInput,
    ) -> ProductType:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        model = ProductCreate(**input.__dict__)
        created = await product_service.create_product(db, model)
        return to_product_type(created)

    @strawberry.mutation
    async def update_product(
        self, info: Info, id: strawberry.ID, input: ProductUpdateInput
    ) -> ProductType:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        model = ProductUpdate(**input.__dict__)
        try:
            updated = await product_service.update_product(
                db,
                UUID(str(id)),
                model,
            )
            return to_product_type(updated)
        except KeyError as e:
            raise GraphQLError(str(e)) from e

    @strawberry.mutation
    async def delete_product(self, info: Info, id: strawberry.ID) -> bool:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        return await product_service.delete_product(db, UUID(str(id)))

    @strawberry.mutation
    async def add_sub_product(
        self,
        info: Info,
        parent_id: strawberry.ID,
        child_id: strawberry.ID,
        quantity: int = 1,
        is_optional: bool = False,
    ) -> bool:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        await product_service.add_sub_product(
            db,
            parent_id=UUID(str(parent_id)),
            child_id=UUID(str(child_id)),
            quantity=quantity,
            is_optional=is_optional,
        )
        return True

    @strawberry.mutation
    async def remove_sub_product(
        self, info: Info, parent_id: strawberry.ID, child_id: strawberry.ID
    ) -> bool:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        return await product_service.remove_sub_product(
            db,
            parent_id=UUID(str(parent_id)),
            child_id=UUID(str(child_id)),
        )

    @strawberry.mutation
    async def add_similar_product(
        self,
        info: Info,
        product_id: strawberry.ID,
        similar_id: strawberry.ID,
        score: float = 1.0,
    ) -> bool:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        return await product_service.add_similar_product(
            db,
            product_id=UUID(str(product_id)),
            similar_id=UUID(str(similar_id)),
            score=score,
        )
