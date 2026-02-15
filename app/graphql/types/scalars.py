from __future__ import annotations

from datetime import datetime

import strawberry


DateTime = strawberry.scalar(
    datetime,
    serialize=lambda v: v.isoformat(),
    parse_value=lambda v: datetime.fromisoformat(v),
    description="ISO 8601 datetime",
)
