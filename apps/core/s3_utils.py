"""
AWS S3 utilities for file uploads and presigned URL generation.
"""
import uuid
import logging

import boto3
from django.conf import settings
from botocore.config import Config
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

# Maximum upload size: 10 MB
MAX_UPLOAD_SIZE = 10 * 1024 * 1024

ALLOWED_CONTENT_TYPES = {
    "image/jpeg", "image/png", "image/webp", "image/gif",
    "application/pdf",
}

# ──────────────────────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────────────────────

def _get_s3_client():
    """Return a configured boto3 S3 client using Django settings."""
    return boto3.client(
        "s3",
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=getattr(settings, "AWS_S3_REGION_NAME", "eu-west-1"),
        config=Config(signature_version="s3v4"),
    )


def _get_bucket():
    """Return the configured S3 bucket name."""
    return getattr(settings, "AWS_STORAGE_BUCKET_NAME", "roadhero-uploads")


def _get_region():
    """Return the configured S3 region."""
    return getattr(settings, "AWS_S3_REGION_NAME", "eu-west-1")


def _build_public_url(key):
    """Build the public S3 URL for a given object key."""
    return f"https://{_get_bucket()}.s3.{_get_region()}.amazonaws.com/{key}"


# ──────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────

def upload_file_to_s3(file_obj, folder="uploads"):
    """
    Upload a Django InMemoryUploadedFile directly to S3.
    Returns {"file_url": "https://..."} or None on failure.
    """
    s3_client = _get_s3_client()
    ext = file_obj.name.rsplit(".", 1)[-1] if "." in file_obj.name else "bin"
    key = f"{folder}/{uuid.uuid4().hex}.{ext}"

    try:
        s3_client.put_object(
            Bucket=_get_bucket(),
            Key=key,
            Body=file_obj.read(),
            ContentType=file_obj.content_type or "application/octet-stream",
        )
    except ClientError as e:
        logger.error("S3 upload failed: %s", e)
        return None

    return {"file_url": _build_public_url(key)}


def generate_presigned_post(file_name, content_type, expiration=3600):
    """
    Generate a presigned POST URL for browser-based uploads.
    Returns {"upload_url": "...", "fields": {...}, "final_file_url": "..."} or None.
    """
    s3_client = _get_s3_client()
    unique_name = f"{uuid.uuid4().hex}_{file_name}"

    try:
        response = s3_client.generate_presigned_post(
            Bucket=_get_bucket(),
            Key=unique_name,
            Fields={"Content-Type": content_type},
            Conditions=[{"Content-Type": content_type}],
            ExpiresIn=expiration,
        )
    except ClientError:
        return None

    return {
        "upload_url": response["url"],
        "fields": response["fields"],
        "final_file_url": _build_public_url(unique_name),
    }


def generate_presigned_put_url(file_name, content_type, expiration=3600):
    """
    Generate a presigned PUT URL for direct client uploads.
    Returns {"upload_url": "...", "final_file_url": "..."} or None.
    """
    s3_client = _get_s3_client()
    unique_name = f"{uuid.uuid4().hex}_{file_name}"

    try:
        url = s3_client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": _get_bucket(),
                "Key": unique_name,
                "ContentType": content_type,
            },
            ExpiresIn=expiration,
        )
    except ClientError:
        return None

    return {
        "upload_url": url,
        "final_file_url": _build_public_url(unique_name),
    }
