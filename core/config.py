import os

# Отдельная БД ветки доп. ЛР «Межсервисное взаимодействие» в том же контейнере PostgreSQL:
# ветка ai-native-clip (Tauri) держит isoarch_db на своей миграции 0003, схемы веток расходятся.
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://isoarch_user:isoarch_password@localhost:5432/isoarch_async_db",
)
MINIO_ENDPOINT = os.environ.get("MINIO_ENDPOINT", "http://localhost:9000")
MEDIA_BUCKET = os.environ.get("MEDIA_BUCKET", "isoarchservice")
SESSION_TTL_SECONDS = int(os.environ.get("SESSION_TTL_SECONDS", "86400"))
if SESSION_TTL_SECONDS <= 0:
    raise ValueError("SESSION_TTL_SECONDS must be positive")
SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
DEFAULT_IMAGE_URL = "/static/images/default_signature.png"
DEFAULT_MODEL_URL = "/static/models/default_signature.glb"

MINIO_ROOT_USER = os.environ.get("MINIO_ROOT_USER", "root")
MINIO_ROOT_PASSWORD = os.environ.get("MINIO_ROOT_PASSWORD", "rootpassword")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_MODEL_BYTES = 32 * 1024 * 1024

# Асинхронный сервис (Rust) поворачивает 3D-модель и возвращает углы методом PUT /services/{id}/rotation.
ASYNC_SERVICE_URL = os.environ.get("ASYNC_SERVICE_URL", "http://127.0.0.1:8001")
# Псевдоавторизация асинхронного сервиса: константный ключ на 8 байт.
ASYNC_TOKEN = os.environ.get("ASYNC_TOKEN", "IsoArch8")
