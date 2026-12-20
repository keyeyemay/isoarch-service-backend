import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://isoarch_user:isoarch_password@localhost:5432/isoarch_db",
)
MINIO_ENDPOINT = os.environ.get("MINIO_ENDPOINT", "http://localhost:9000")
MEDIA_BUCKET = os.environ.get("MEDIA_BUCKET", "isoarchservice")
SESSION_TTL_SECONDS = int(os.environ.get("SESSION_TTL_SECONDS", "86400"))
if SESSION_TTL_SECONDS <= 0:
    raise ValueError("SESSION_TTL_SECONDS must be positive")
SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
DEFAULT_IMAGE_URL = "/static/images/default_signature.png"
DEFAULT_VIDEO_URL = "/static/videos/default_signature.mp4"

MINIO_ROOT_USER = os.environ.get("MINIO_ROOT_USER", "root")
MINIO_ROOT_PASSWORD = os.environ.get("MINIO_ROOT_PASSWORD", "rootpassword")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_VIDEO_BYTES = 64 * 1024 * 1024
MAX_VIDEO_SECONDS = 60

# Нативное приложение (Tauri) обращается к API напрямую по IP локальной сети.
BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
BIND_PORT = int(os.environ.get("BIND_PORT", "8000"))
CORS_ORIGINS = [origin.strip() for origin in os.environ.get(
    "CORS_ORIGINS", "tauri://localhost,http://tauri.localhost,http://localhost:1420").split(",") if origin.strip()]
