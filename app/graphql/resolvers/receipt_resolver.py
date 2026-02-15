from __future__ import annotations

from typing import Optional
from uuid import UUID

import strawberry
from graphql import GraphQLError
from strawberry.types import Info

from app.graphql.context import GraphQLContext
from app.graphql.types.receipt import ReceiptItemInput, ReceiptStatusEnum, ReceiptType, to_receipt_type
from app.graphql.types.scalars import DateTime
from app.models.receipt import ReceiptCreate, ReceiptItemInput as ReceiptItemInputModel, ReceiptStatus
from app.services import receipt_service


def _to_status(status: Optional[ReceiptStatusEnum]) -> Optional[ReceiptStatus]:
    if status is None:
        return None
    return ReceiptStatus(status.value)


@strawberry.type
class ReceiptQuery:
    @strawberry.field
    async def receipts(
        self,
        info: Info,
        status: Optional[ReceiptStatusEnum] = None,
        date_from: Optional[DateTime] = None,
        date_to: Optional[DateTime] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ReceiptType]:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        rows = await receipt_service.list_receipts(
            db,
            status=_to_status(status),
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset,
        )
        return [to_receipt_type(r) for r in rows]

    @strawberry.field
    async def receipt(self, info: Info, id: strawberry.ID) -> ReceiptType:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        try:
            r = await receipt_service.get_receipt(db, UUID(str(id)))
            return to_receipt_type(r)
        except KeyError as e:
            raise GraphQLError(str(e)) from e


@strawberry.type
class ReceiptMutation:
    @strawberry.mutation
    async def create_receipt(
        self,
        info: Info,
        items: list[ReceiptItemInput],
        notes: Optional[str] = None,
        currency: str = "RUB",
    ) -> ReceiptType:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        model = ReceiptCreate(
            items=[
                ReceiptItemInputModel(product_id=UUID(str(i.product_id)), quantity=i.quantity)
                for i in items
            ],
            notes=notes,
            currency=currency,
        )
        created = await receipt_service.create_receipt(db, model)
        return to_receipt_type(created)

    @strawberry.mutation
    async def finalize_receipt(self, info: Info, id: strawberry.ID) -> ReceiptType:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        try:
            r = await receipt_service.finalize_receipt(db, UUID(str(id)))
            return to_receipt_type(r)
        except KeyError as e:
            raise GraphQLError(str(e)) from e

