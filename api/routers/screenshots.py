"""Screenshot endpoint.

Fixes BUG-3: module-level S3 client, catches BotoCoreError, gates fallback on creds.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException

from api.config import settings
from api.dependencies import DbSession
from api.models.price_event import PriceEvent

router = APIRouter(prefix="/screenshots", tags=["screenshots"])
logger = logging.getLogger(__name__)

# Module-level S3 client (S12 fix: avoid per-request creation)
_s3_client = None


def _get_s3_client():
    global _s3_client
    if _s3_client is None:
        import boto3
        _s3_client = boto3.client(
            "s3",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id or None,
            aws_secret_access_key=settings.aws_secret_access_key or None,
        )
    return _s3_client


@router.get("/{event_id}")
def get_screenshot_url(event_id: UUID, db: DbSession) -> dict[str, str]:
    event = db.get(PriceEvent, event_id)
    if not event or not event.screenshot_s3:
        raise HTTPException(status_code=404, detail="Screenshot not found")

    # BUG-3 fix: gate fallback on whether AWS creds are configured, not bucket name
    has_aws_creds = bool(settings.aws_access_key_id or settings.aws_secret_access_key)
    if not settings.s3_evidence_bucket or not has_aws_creds:
        return {"url": f"local://{event.screenshot_s3}"}

    try:
        from botocore.exceptions import BotoCoreError, ClientError
        s3 = _get_s3_client()
        url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.s3_evidence_bucket, "Key": event.screenshot_s3},
            ExpiresIn=3600,
        )
        return {"url": url}
    except (ClientError, BotoCoreError) as exc:
        logger.warning("Failed to generate presigned URL for %s: %s", event.screenshot_s3, exc)
        raise HTTPException(status_code=502, detail="Screenshot service temporarily unavailable") from exc
    except Exception as exc:
        logger.error("Unexpected error generating screenshot URL: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal error generating screenshot URL") from exc
