import json
import struct
from fastapi import HTTPException, UploadFile
from core.config import MAX_IMAGE_BYTES, MAX_MODEL_BYTES

GLB_MIME = "model/gltf-binary"
# Браузеры часто не знают MIME для .glb и присылают пустой тип или octet-stream:
# формат проверяется по содержимому файла, а не по заявленному типу.
GLB_CLIENT_TYPES = {GLB_MIME, "application/octet-stream", ""}
GLB_JSON_CHUNK = 0x4E4F534A  # "JSON"


def check_glb(data: bytes):
    """Validate a binary glTF 2.0 container: header, declared length and the JSON chunk."""
    if len(data) < 20:
        raise ValueError("Truncated GLB")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2 or length != len(data):
        raise ValueError("Not a glTF 2.0 binary")
    chunk_length, chunk_type = struct.unpack_from("<II", data, 12)
    if chunk_type != GLB_JSON_CHUNK or 20 + chunk_length > len(data):
        raise ValueError("Missing JSON chunk")
    document = json.loads(data[20:20 + chunk_length])
    if not isinstance(document, dict) or not str(document.get("asset", {}).get("version", "")).startswith("2"):
        raise ValueError("Unsupported glTF asset")


def read_media(upload: UploadFile, kind: str) -> tuple[bytes, str]:
    limit = MAX_IMAGE_BYTES if kind == "image" else MAX_MODEL_BYTES
    data = upload.file.read(limit + 1)
    if not data:
        raise HTTPException(422, f"Empty {kind} file")
    if len(data) > limit:
        raise HTTPException(413, f"{kind} file is too large")
    mime = upload.content_type or ""
    if kind == "image":
        valid = ((mime == "image/png" and data.startswith(b"\x89PNG\r\n\x1a\n"))
                 or (mime == "image/jpeg" and data.startswith(b"\xff\xd8\xff"))
                 or (mime == "image/webp" and data.startswith(b"RIFF") and data[8:12] == b"WEBP"))
        if not valid:
            raise HTTPException(422, "Use a PNG, JPEG or WebP image")
        return data, mime
    try:
        if mime not in GLB_CLIENT_TYPES:
            raise ValueError("Not GLB")
        check_glb(data)
    except (ValueError, UnicodeDecodeError, struct.error, AttributeError) as exc:
        raise HTTPException(422, "Use a 3D model in GLB format (binary glTF 2.0)") from exc
    return data, GLB_MIME
