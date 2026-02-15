from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel

from app.api.deps import db_dep
from app.database import Neo4jDatabase
from app.models.product import Product
from app.models.receipt import Receipt, ReceiptCreate, ReceiptStatus
from app.services import pdf_service, receipt_service


router = APIRouter(prefix="/api/receipts", tags=["receipts"])


class ReceiptItemResponse(BaseModel):
    product: Product
    quantity: int
    unit_price: int
    subtotal: int


class ReceiptDetailsResponse(BaseModel):
    receipt: Receipt
    items: list[ReceiptItemResponse]


@router.post("", response_model=Receipt, status_code=status.HTTP_201_CREATED)
async def create_receipt(
    payload: ReceiptCreate,
    db: Neo4jDatabase = Depends(db_dep),
) -> Receipt:
    return await receipt_service.create_receipt(db, payload)


@router.get("", response_model=list[Receipt])
async def list_receipts(
    status: Optional[ReceiptStatus] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Neo4jDatabase = Depends(db_dep),
) -> list[Receipt]:
    return await receipt_service.list_receipts(
        db,
        status=status,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )


@router.get("/{receipt_id}", response_model=Receipt)
async def get_receipt(
    receipt_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> Receipt:
    try:
        return await receipt_service.get_receipt(db, receipt_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@router.get("/{receipt_id}/items", response_model=list[ReceiptItemResponse])
async def get_receipt_items(
    receipt_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> list[ReceiptItemResponse]:
    try:
        items = await receipt_service.get_receipt_items(db, receipt_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    return [
        ReceiptItemResponse(
            product=row.product,
            quantity=row.quantity,
            unit_price=row.unit_price,
            subtotal=row.subtotal,
        )
        for row in items
    ]


@router.get("/{receipt_id}/details", response_model=ReceiptDetailsResponse)
async def receipt_details(
    receipt_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> ReceiptDetailsResponse:
    try:
        receipt = await receipt_service.get_receipt(db, receipt_id)
        items = await receipt_service.get_receipt_items(db, receipt_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    return ReceiptDetailsResponse(
        receipt=receipt,
        items=[
            ReceiptItemResponse(
                product=row.product,
                quantity=row.quantity,
                unit_price=row.unit_price,
                subtotal=row.subtotal,
            )
            for row in items
        ],
    )


@router.post("/{receipt_id}/finalize", response_model=Receipt)
async def finalize_receipt(
    receipt_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> Receipt:
    try:
        return await receipt_service.finalize_receipt(db, receipt_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@router.get("/{receipt_id}/pdf")
async def receipt_pdf(
    receipt_id: UUID,
    db: Neo4jDatabase = Depends(db_dep),
) -> Response:
    try:
        receipt = await receipt_service.get_receipt(db, receipt_id)
        items = await receipt_service.get_receipt_items(db, receipt_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e

    pdf_bytes = pdf_service.render_receipt_pdf(receipt, items)
    filename = f"receipt-{receipt.number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )
