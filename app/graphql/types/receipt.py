from __future__ import annotations

from enum import Enum
from typing import Optional
from uuid import UUID

import strawberry
from strawberry.types import Info

from app.graphql.context import GraphQLContext
from app.graphql.types.product import ProductType, to_product_type
from app.graphql.types.scalars import DateTime
from app.models.receipt import Receipt as ReceiptModel
from app.models.receipt import ReceiptStatus
from app.services import receipt_service


@strawberry.enum
class ReceiptStatusEnum(str, Enum):
    draft = "draft"
    finalized = "finalized"


@strawberry.input
class ReceiptItemInput:
    product_id: strawberry.ID
    quantity: int = 1


@strawberry.type
class ReceiptItemType:
    product: ProductType
    quantity: int
    unit_price: int
    subtotal: int


@strawberry.type
class ReceiptType:
    id: strawberry.ID
    number: str
    created_at: DateTime
    status: ReceiptStatusEnum
    notes: Optional[str]
    total_amount: int
    currency: str

    @strawberry.field
    async def items(self, info: Info) -> list[ReceiptItemType]:
        ctx: GraphQLContext = info.context
        db = ctx["db"]
        rows = await receipt_service.get_receipt_items(
            db,
            receipt_id=UUID(str(self.id)),
        )
        return [
            ReceiptItemType(
                product=to_product_type(row.product),
                quantity=row.quantity,
                unit_price=row.unit_price,
                subtotal=row.subtotal,
            )
            for row in rows
        ]


def to_receipt_type(model: ReceiptModel) -> ReceiptType:
    status = (
        ReceiptStatusEnum.finalized
        if model.status == ReceiptStatus.finalized
        else ReceiptStatusEnum.draft
    )
    return ReceiptType(
        id=strawberry.ID(str(model.id)),
        number=model.number,
        created_at=model.created_at,
        status=status,
        notes=model.notes,
        total_amount=model.total_amount,
        currency=model.currency,
    )

