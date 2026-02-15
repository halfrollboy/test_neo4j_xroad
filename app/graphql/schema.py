from __future__ import annotations

import strawberry

from app.graphql.resolvers.product_resolver import (
    ProductMutation,
    ProductQuery,
)
from app.graphql.resolvers.receipt_resolver import (
    ReceiptMutation,
    ReceiptQuery,
)


@strawberry.type
class Query(ProductQuery, ReceiptQuery):
    pass


@strawberry.type
class Mutation(ProductMutation, ReceiptMutation):
    pass


schema = strawberry.Schema(query=Query, mutation=Mutation)
