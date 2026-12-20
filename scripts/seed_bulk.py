"""Fill isotopic_signatures with a large number of fake services (default 100 000).

    python -m scripts.seed_bulk                 # 100 000 записей
    python -m scripts.seed_bulk --count 150000

Run after the application has started once (schema and demo users exist).
Rows are inserted in batches inside one transaction per batch, so 100 000 rows take tens of seconds.
"""
import argparse
import random
import time
from datetime import datetime, timedelta

from faker import Faker
from sqlalchemy import insert, text

from db.migrate import upgrade_database
from db.seed import seed_database
from db.session import SessionLocal
from models import IsotopicSignature, User
from models.isotopic_signature import random_angle

KINDS = ["Погребение", "Курган", "Могильник", "Захоронение", "Некрополь", "Склеп"]
EPOCHS = ["Неолит", "Энеолит", "Бронза", "Железный век", "Скифы", "Сарматы", "Античность", "Средневековье"]
DIETS = [
    "смешанный рацион с преобладанием мяса травоядных",
    "высокая доля рыбы в рационе — вероятно, прибрежное поселение",
    "преимущественно растительный рацион (просо, ячмень)",
    "рацион с заметной долей пресноводной рыбы",
    "мясо травоядных и молочные продукты",
]
START = datetime(2020, 1, 1)
SPAN_SECONDS = int((datetime(2026, 12, 1) - START).total_seconds())


def random_status() -> str:
    # Мягко удалённые записи тоже нужны: каталог и лента должны их фильтровать.
    return "deleted" if random.random() < 0.05 else "published"


def random_date() -> datetime:
    return START + timedelta(seconds=random.randrange(SPAN_SECONDS))


def make_row(fake: Faker, creator_ids: list[int]) -> dict:
    status = random_status()
    created_at = random_date()
    formed_at = created_at + timedelta(hours=random.randint(1, 72))
    return {
        "title": f"{random.choice(KINDS)} №{random.randint(1, 999)} ({random.choice(EPOCHS)}), {fake.city()}",
        "description": f"{random.choice(DIETS).capitalize()}. {fake.paragraph(nb_sentences=2)}",
        "status": status,
        "image_file": "default_signature.png",
        "model_file": "default_signature.glb",
        # Начальное положение 3D-модели — случайное, как и при создании услуги через API.
        "rotation_x": random_angle(),
        "rotation_y": random_angle(),
        "delta_n15": round(random.uniform(5.0, 15.0), 1),
        "delta_c13": round(random.uniform(-25.0, -10.0), 1),
        "creator_id": random.choice(creator_ids),
        "created_at": created_at,
        "formed_at": formed_at,
        "completed_at": formed_at + timedelta(days=random.randint(1, 90)) if status == "deleted" else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--count", type=int, default=100_000, help="сколько услуг добавить (по умолчанию 100000)")
    parser.add_argument("--batch", type=int, default=5_000, help="размер пачки INSERT")
    parser.add_argument("--seed", type=int, default=None, help="зерно генератора для воспроизводимости")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)
        Faker.seed(args.seed)
    fake = Faker("ru_RU")

    upgrade_database()
    seed_database()
    started = time.perf_counter()
    with SessionLocal() as db:
        creator_ids = [row[0] for row in db.query(User.id)]
        before = db.query(IsotopicSignature).count()
        inserted = 0
        while inserted < args.count:
            size = min(args.batch, args.count - inserted)
            db.execute(insert(IsotopicSignature), [make_row(fake, creator_ids) for _ in range(size)])
            db.commit()
            inserted += size
            print(f"\r{inserted}/{args.count}", end="", flush=True)
        after = db.query(IsotopicSignature).count()
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("ANALYZE isotopic_signatures"))  # fresh statistics for the planner
            db.commit()
    print(f"\nДобавлено {after - before} услуг за {time.perf_counter() - started:.1f} с; всего в таблице {after}.")


if __name__ == "__main__":
    main()
