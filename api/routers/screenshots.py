from uuid import UUID

import boto3
from botocore.exceptions import ClientError
from fastapi import APIRouter, HTTPException

from api.config import settings
from api.dependencies import DbSession
from api.models.price_event import PriceEvent

router = APIRouter(prefix="/screenshots", tags=["screenshots"])


@router.get("/{event_id}")
def get_screenshot_url(event_id: UUID, db: DbSession) -> dict[str, str]:
    event = db.get(PriceEvent, event_id)
    if not event or not event.screenshot_s3:
        raise HTTPException(status_code=404, detail="Screenshot not found")

    if not settings.s3_evidence_bucket:
        return {"url": f"local://{event.screenshot_s3}"}

    try:
        s3 = boto3.client(
            "s3",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id or None,
            aws_secret_access_key=settings.aws_secret_access_key or None,
        )
        url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.s3_evidence_bucket, "Key": event.screenshot_s3},
            ExpiresIn=3600,
        )
        return {"url": url}
    except ClientError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
