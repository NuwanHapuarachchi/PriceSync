"""Screenshot endpoint.

Fixes BUG-3: module-level S3 client, catches BotoCoreError, gates fallback on creds.
"""

import logging
import os
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse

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
def get_screenshot_url(event_id: UUID, db: DbSession, request: Request) -> dict[str, str]:
    event = db.get(PriceEvent, event_id)
    if not event or not event.screenshot_s3:
        raise HTTPException(status_code=404, detail="Screenshot not found")

    # Dynamically detect AWS credentials via boto3 (handles IAM roles on EC2)
    import boto3
    try:
        has_aws_creds = boto3.Session().get_credentials() is not None
    except Exception:
        has_aws_creds = False

    if settings.s3_evidence_bucket and has_aws_creds:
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
            pass
        except Exception as exc:
            logger.error("Unexpected error generating screenshot URL: %s", exc, exc_info=True)
            pass

    # Local fallback serving
    local_path = event.screenshot_s3
    if local_path and os.path.exists(local_path):
        base_url = str(request.base_url).rstrip("/")
        return {"url": f"{base_url}{settings.api_prefix}/screenshots/{event_id}/image"}

    # Return local URL as a fallback if file is not found (preserves original behavior)
    return {"url": f"local://{event.screenshot_s3}"}


@router.get("/{event_id}/image")
def get_screenshot_image(event_id: UUID, db: DbSession):
    event = db.get(PriceEvent, event_id)
    if not event or not event.screenshot_s3:
        raise HTTPException(status_code=404, detail="Screenshot not found")

    # 1. If we have S3 credentials, redirect to S3 presigned URL
    import boto3
    try:
        has_aws_creds = boto3.Session().get_credentials() is not None
    except Exception:
        has_aws_creds = False

    if settings.s3_evidence_bucket and has_aws_creds:
        try:
            s3 = _get_s3_client()
            url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": settings.s3_evidence_bucket, "Key": event.screenshot_s3},
                ExpiresIn=300,
            )
            return RedirectResponse(url)
        except Exception:
            pass

    # 2. Otherwise serve from local file if it exists
    local_path = event.screenshot_s3
    if local_path and os.path.exists(local_path):
        return FileResponse(local_path, media_type="image/png")

    raise HTTPException(status_code=404, detail="Screenshot file not found")
