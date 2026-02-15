from __future__ import annotations

import asyncio
from uuid import uuid4

from app.database import get_db, init_constraints_and_indexes


async def merge_product(
    db,
    *,
    sku: str,
    name: str,
    unit_price: int,
    currency: str = "RUB",
    category: str | None = None,
    description: str | None = None,
) -> str:
    query = """
    MERGE (p:Product {sku: $sku})
    ON CREATE SET
      p.id = $id,
      p.created_at = datetime()
    SET
      p.name = $name,
      p.description = $description,
      p.unit_price = $unit_price,
      p.currency = $currency,
      p.category = $category,
      p.updated_at = datetime()
    RETURN p.id AS id
    """
    params = {
        "sku": sku,
        "id": str(uuid4()),
        "name": name,
        "description": description,
        "unit_price": int(unit_price),
        "currency": currency,
        "category": category,
    }
    async with db.session() as session:
        result = await session.run(query, params)
        record = await result.single()
        if not record:
            raise RuntimeError(f"Failed to merge product {sku}")
        return str(record["id"])


async def link_includes(
    db,
    *,
    parent_sku: str,
    child_sku: str,
    quantity: int = 1,
    is_optional: bool = False,
) -> None:
    query = """
    MATCH (parent:Product {sku: $parent_sku})
    MATCH (child:Product {sku: $child_sku})
    MERGE (parent)-[r:INCLUDES]->(child)
    SET r.quantity = $quantity,
        r.is_optional = $is_optional
    """
    async with db.session() as session:
        result = await session.run(
            query,
            {
                "parent_sku": parent_sku,
                "child_sku": child_sku,
                "quantity": int(quantity),
                "is_optional": bool(is_optional),
            },
        )
        await result.consume()


async def link_similar(
    db,
    *,
    a_sku: str,
    b_sku: str,
    score: float = 1.0,
) -> None:
    query = """
    MATCH (a:Product {sku: $a_sku})
    MATCH (b:Product {sku: $b_sku})
    MERGE (a)-[r:SIMILAR_TO]->(b)
    SET r.relevance_score = $score
    MERGE (b)-[r2:SIMILAR_TO]->(a)
    SET r2.relevance_score = $score
    """
    async with db.session() as session:
        result = await session.run(
            query,
            {
                "a_sku": a_sku,
                "b_sku": b_sku,
                "score": float(score),
            },
        )
        await result.consume()


async def main() -> None:
    db = await get_db()
    await init_constraints_and_indexes(db)

    await merge_product(
        db,
        sku="COURT-TENNIS",
        name="Теннисный корт",
        unit_price=500_000,  # 5 000.00 RUB (kopeks)
        category="court",
        description="Аренда корта",
    )
    await merge_product(
        db,
        sku="RACKET-TENNIS",
        name="Теннисная ракетка",
        unit_price=150_000,  # 1 500.00 RUB
        category="equipment",
    )
    await merge_product(
        db,
        sku="WATER-500ML",
        name="Бутылка воды",
        unit_price=10_000,  # 100.00 RUB
        category="drink",
    )
    await merge_product(
        db,
        sku="COURT-BADMINTON",
        name="Бадминтонный корт",
        unit_price=400_000,  # 4 000.00 RUB
        category="court",
    )

    await link_includes(
        db,
        parent_sku="COURT-TENNIS",
        child_sku="RACKET-TENNIS",
        quantity=2,
        is_optional=False,
    )
    await link_includes(
        db,
        parent_sku="COURT-TENNIS",
        child_sku="WATER-500ML",
        quantity=2,
        is_optional=True,
    )

    await link_similar(
        db,
        a_sku="COURT-TENNIS",
        b_sku="COURT-BADMINTON",
        score=0.7,
    )

    # Standalone script run: close the DB connection.
    await db.close()


if __name__ == "__main__":
    asyncio.run(main())