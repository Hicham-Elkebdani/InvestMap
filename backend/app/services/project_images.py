from io import BytesIO
from uuid import uuid4

from fastapi import HTTPException
from PIL import Image, ImageOps

from app.config import settings
from app.services import supabase


def save_cover(content: bytes) -> str:
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "Image limitée à 5 Mo.")
    try:
        with Image.open(BytesIO(content), formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > 20_000_000:
                raise ValueError()
            image.thumbnail((1600, 1600))
            output = BytesIO()
            ImageOps.exif_transpose(image).convert("RGB").save(output, "JPEG", quality=86)
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "Image JPEG, PNG ou WebP invalide ou trop grande.") from None
    key = f"project-images/covers/{uuid4()}.jpg"
    if settings.INVESTMAP_SUPABASE:
        supabase.upload(key, output.getvalue(), "image/jpeg")
    else:
        path = settings.STORAGE_PATH / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(output.getvalue())
    return key
