from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ReceiptStatus(str, Enum):
    draft = "draft"
    finalized = "finalized"


class Receipt(BaseModel):
    id: UUID
    number: str
    created_at: datetime
    status: ReceiptStatus = ReceiptStatus.draft
    notes: Optional[str] = None
    total_amount: int = Field(ge=0, default=0, description="Total in minor currency units.")
    currency: str = Field(default="RUB", min_length=1, max_length=8)


class ReceiptItemInput(BaseModel):
    product_id: UUID
    quantity: int = Field(ge=1, default=1)


class ReceiptCreate(BaseModel):
    items: list[ReceiptItemInput]
    notes: Optional[str] = None
    currency: str = Field(default="RUB", min_length=1, max_length=8)

