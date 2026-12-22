import csv
import io
from pathlib import Path

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from PIL import Image, UnidentifiedImageError

from .models import AuditLog

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_CATALOG_IMAGE_BYTES = 5 * 1024 * 1024


def csv_safe_cell(value) -> str:
    text = "" if value is None else str(value)
    # Prefix spreadsheet formula triggers so exported CSVs cannot execute formulas when opened.
    if text and text.startswith(FORMULA_PREFIXES):
        return f"'{text}"
    return text


def build_csv_response(filename: str, headers: list[str], rows: list[list]) -> HttpResponse:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([csv_safe_cell(h) for h in headers])
    for row in rows:
        writer.writerow([csv_safe_cell(cell) for cell in row])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def get_client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    return (request.META.get("REMOTE_ADDR") or "")[:45]


def record_audit_log(
    request,
    *,
    action: str,
    target_type: str,
    target_id: str,
    changes: dict | None = None,
) -> AuditLog:
    actor = request.user if request.user and request.user.is_authenticated else None
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        changes=changes or {},
        ip_address=get_client_ip(request),
    )


def validate_catalog_image(uploaded_file) -> None:
    ext = Path(uploaded_file.name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Image must be JPG, PNG, or WebP.")
    if uploaded_file.size > MAX_CATALOG_IMAGE_BYTES:
        raise ValidationError("Image file size must be under 5 MB.")
    position = uploaded_file.tell()
    try:
        with Image.open(uploaded_file) as img:
            img_format = img.format
            img.verify()
    except (UnidentifiedImageError, OSError):
        raise ValidationError("Uploaded file is not a valid image.")
    finally:
        uploaded_file.seek(position)
    if img_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError("Image must be JPG, PNG, or WebP.")
