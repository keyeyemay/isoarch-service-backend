"""Добавить демо-услуги с фото и английским описанием (description_en) для поиска по картинке.

    python -m scripts.seed_clip_demo             # добавить недостающие
    python -m scripts.seed_clip_demo --refresh   # вернуть эталонные description_en после правок в Adminer

То же (без --refresh) выполняется при запуске main.py.
"""
import sys

from db.clip_demo import seed_clip_demo
from db.migrate import upgrade_database
from db.seed import seed_database, seed_media
from db.session import SessionLocal
from core.minio_client import init_minio


def main():
    upgrade_database()
    seed_database()
    with SessionLocal() as db:
        print(f"Изменено/добавлено записей: {seed_clip_demo(db, refresh="--refresh" in sys.argv)}")
    init_minio()
    seed_media()
    print("Фото загружены в MinIO (clip/*.jpg)")


if __name__ == "__main__":
    main()
