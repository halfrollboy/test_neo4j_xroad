from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from neo4j.graph import Node, Relationship

from app.database import Neo4jDatabase
from app.models.receipt import Receipt, ReceiptCreate, ReceiptStatus
from app.services import product_service


def _coerce_dt(value: Any) -> Any:
    if hasattr(value, "to_native"):
        return value.to_native()
    return value


def _receipt_from_node(node: Node) -> Receipt:
    data = dict(node)
    data["id"] = UUID(str(data["id"]))
    data["created_at"] = _coerce_dt(data.get("created_at")) or datetime.now(
        timezone.utc
    )
    return Receipt.model_validate(data)


@dataclass(frozen=True)
class ReceiptItem:
    product: product_service.Product
    quantity: int
    unit_price: int
    subtotal: int


def _make_receipt_number(now: datetime, receipt_id: UUID) -> str:
    return f"RCPT-{now.strftime('%Y%m%d-%H%M%S')}-{str(receipt_id)[:8]}"


async def create_receipt(db: Neo4jDatabase, payload: ReceiptCreate) -> Receipt:
    receipt_id = uuid4()
    now = datetime.now(timezone.utc)
    number = _make_receipt_number(now, receipt_id)

    # Validate products & compute totals (bundle cost = product_total_cost).
    items: list[dict[str, Any]] = []
    total_amount = 0
    for item in payload.items:
        # Raises if not found.
        await product_service.get_product(db, item.product_id)
        unit_price = await product_service.product_total_cost(
            db,
            product_id=item.product_id,
        )
        subtotal = int(unit_price) * int(item.quantity)
        total_amount += subtotal
        items.append(
            {
                "product_id": str(item.product_id),
                "quantity": int(item.quantity),
                "unit_price": int(unit_price),
                "subtotal": int(subtotal),
            }
        )

    query = """
    CREATE (r:Receipt {
      id: $id,
      number: $number,
      created_at: datetime(),
      status: $status,
      notes: $notes,
      total_amount: $total_amount,
      currency: $currency
    })
    WITH r
    UNWIND $items AS item
    MATCH (p:Product {id: item.product_id})
    CREATE (r)-[:HAS_ITEM {
      quantity: item.quantity,
      unit_price: item.unit_price,
      subtotal: item.subtotal
    }]->(p)
    RETURN r
    """
    params = {
        "id": str(receipt_id),
        "number": number,
        "status": ReceiptStatus.draft.value,
        "notes": payload.notes,
        "total_amount": int(total_amount),
        "currency": payload.currency,
        "items": items,
    }
    async with db.session() as session:
        result = await session.run(query, params)
        record = await result.single()
        if not record:
            raise ValueError("Failed to create receipt")
        return _receipt_from_node(record["r"])


async def get_receipt(db: Neo4jDatabase, receipt_id: UUID) -> Receipt:
    query = "MATCH (r:Receipt {id: $id}) RETURN r"
    async with db.session() as session:
        result = await session.run(query, {"id": str(receipt_id)})
        record = await result.single()
        if not record:
            raise KeyError("Receipt not found")
        return _receipt_from_node(record["r"])


async def list_receipts(
    db: Neo4jDatabase,
    *,
    status: Optional[ReceiptStatus] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Receipt]:
    query = """
    MATCH (r:Receipt)
    WHERE ($status IS NULL OR r.status = $status)
      AND ($date_from IS NULL OR r.created_at >= datetime($date_from))
      AND ($date_to IS NULL OR r.created_at <= datetime($date_to))
    RETURN r
    ORDER BY r.created_at DESC
    SKIP $offset
    LIMIT $limit
    """
    params = {
        "status": status.value if status else None,
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "limit": limit,
        "offset": offset,
    }
    async with db.session() as session:
        result = await session.run(query, params)
        records = [record async for record in result]
    return [_receipt_from_node(r["r"]) for r in records]


async def get_receipt_items(
    db: Neo4jDatabase,
    receipt_id: UUID,
) -> list[ReceiptItem]:
    query = """
    MATCH (r:Receipt {id: $id})-[i:HAS_ITEM]->(p:Product)
    RETURN i, p
    ORDER BY p.name ASC
    """
    async with db.session() as session:
        result = await session.run(query, {"id": str(receipt_id)})
        records = [record async for record in result]

    items: list[ReceiptItem] = []
    for rec in records:
        rel: Relationship = rec["i"]
        prod_node: Node = rec["p"]
        prod = product_service._product_from_node(prod_node)  # local helper
        props = dict(rel)
        quantity = int(props.get("quantity") or 1)
        unit_price = int(props.get("unit_price") or prod.unit_price)
        subtotal = int(props.get("subtotal") or (unit_price * quantity))
        items.append(
            ReceiptItem(
                product=prod,
                quantity=quantity,
                unit_price=unit_price,
                subtotal=subtotal,
            )
        )
    return items


async def recalculate_receipt_total(
    db: Neo4jDatabase,
    receipt_id: UUID,
) -> int:
    query = """
    MATCH (r:Receipt {id: $id})-[i:HAS_ITEM]->(:Product)
    WITH r, sum(coalesce(i.subtotal, 0)) AS total
    SET r.total_amount = total
    RETURN total
    """
    async with db.session() as session:
        result = await session.run(query, {"id": str(receipt_id)})
        record = await result.single()
        if not record or record["total"] is None:
            raise KeyError("Receipt not found")
        return int(record["total"])


async def finalize_receipt(db: Neo4jDatabase, receipt_id: UUID) -> Receipt:
    await recalculate_receipt_total(db, receipt_id)
    query = """
    MATCH (r:Receipt {id: $id})
    SET r.status = $status
    RETURN r
    """
    async with db.session() as session:
        result = await session.run(
            query,
            {
                "id": str(receipt_id),
                "status": ReceiptStatus.finalized.value,
            },
        )
        record = await result.single()
        if not record:
            raise KeyError("Receipt not found")
        return _receipt_from_node(record["r"])
