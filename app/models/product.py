from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class Product(BaseModel):
    id: UUID
    name: str
    description: Optional[str] = None
    unit_price: int = Field(ge=0, description="Price in minor currency units (e.g. kopeks).")
    currency: str = Field(min_length=1, max_length=8, description="ISO-like currency code, e.g. RUB")
    category: Optional[str] = None
    sku: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ProductCreate(BaseModel):
    name: str
    description: Optional[str] = None
    unit_price: int = Field(ge=0)
    currency: str = Field(default="RUB", min_length=1, max_length=8)
    category: Optional[str] = None
    sku: Optional[str] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    unit_price: Optional[int] = Field(default=None, ge=0)
    currency: Optional[str] = Field(default=None, min_length=1, max_length=8)
    category: Optional[str] = None
    sku: Optional[str] = None


class IncludedProductLink(BaseModel):
    parent_id: UUID
    child_id: UUID
    quantity: int = Field(ge=1, default=1)
    is_optional: bool = False

