from typing import Optional


MAX_IMAGE_SIZE = 5 * 1024 * 1024
IMAGE_FORMATS = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
}


def detect_image_mime_type(image_data: bytes) -> Optional[str]:
    for mime_type, signature in IMAGE_FORMATS.items():
        if image_data.startswith(signature):
            return mime_type
    return None


def is_valid_image(content_type: Optional[str], image_data: bytes) -> bool:
    return (
        len(image_data) <= MAX_IMAGE_SIZE
        and content_type in IMAGE_FORMATS
        and detect_image_mime_type(image_data) == content_type
    )


def safe_image_filename(filename: str) -> str:
    basename = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
    safe_name = "".join(
        character for character in basename
        if ord(character) >= 32 and ord(character) != 127
    )[:255]
    return safe_name or "course-image"
