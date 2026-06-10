from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from api.database import get_db

DbSession = Annotated[Session, Depends(get_db)]


def pagination(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
) -> dict[str, int]:
    return {"page": page, "page_size": page_size, "offset": (page - 1) * page_size}
