from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_AVATAR_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_AVATAR_FORMATS = {"JPEG", "PNG", "WEBP"}


def validate_avatar_file(uploaded_file) -> None:
    ext = Path(uploaded_file.name).suffix.lower()
    if ext not in ALLOWED_AVATAR_EXTENSIONS:
        raise ValidationError("Avatar must be a JPG, PNG, or WebP image.")

    if uploaded_file.size > settings.AVATAR_MAX_BYTES:
        max_mb = settings.AVATAR_MAX_BYTES // (1024 * 1024)
        raise ValidationError(f"Avatar file size must be under {max_mb} MB.")

    # Verify the decoded bytes so renamed non-image files cannot bypass extension checks.
    position = uploaded_file.tell()
    try:
        with Image.open(uploaded_file) as img:
            img_format = img.format
            img.verify()
    except (UnidentifiedImageError, OSError):
        raise ValidationError("Uploaded file is not a valid image.")
    finally:
        uploaded_file.seek(position)

    if img_format not in ALLOWED_AVATAR_FORMATS:
        raise ValidationError("Avatar must be a JPG, PNG, or WebP image.")
