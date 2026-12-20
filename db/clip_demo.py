"""Демо-услуги с фото и кратким описанием на английском для поиска по картинке (CLIP/SigLIP).

Поле description_en (50–100 символов, только английский) сравнивается моделью SigLIP с картинкой,
которую гость загружает в нативном приложении. Фото лежат в static/images/clip/ и при запуске
загружаются в MinIO под ключами clip/<имя>.jpg. Источники и лицензии — static/images/clip/CREDITS.md.

    python -m scripts.seed_clip_demo     # то же, что делается при запуске main.py
"""
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from models import IsotopicSignature, User

CLIP_IMAGE_DIR = Path("static/images/clip")
DEFAULT_VIDEO = "default_signature.mp4"

# Записи 1–4 уже есть в базовом сиде: им дописываются фото и английское описание.
EXISTING = {
    "Погребение №14 (Бронза)": ("cows",
        "A photo of cattle grazing in a green field; Bronze Age herders ate beef"),
    "Погребение №7 (Железный век)": ("stockfish",
        "Dried cod fish hanging on wooden racks; Iron Age coastal people ate fish"),
    "Курган №2 (Скифы)": ("millet",
        "A bag of small yellow millet grains; Scythians ate millet and barley porridge"),
    "Погребение №21 (Неолит)": ("skull",
        "A photo of a human skull; Neolithic bone collagen shows a meat-rich diet"),
}

# (название, описание, description_en, фото, δ15N, δ13C, автор, дата)
NEW = [
    ("Курган у Днепра (Бронза)",
     "Курган эпохи бронзы в степи. Рацион погребённых — мясо травоядных и молочные продукты.",
     "A grassy burial mound on the steppe at sunset, an ancient Bronze Age kurgan",
     "kurgan", 9.8, -19.0, 1, datetime(2024, 7, 3, 12, 0)),
    ("Ритуальная яма с черепами коней (Сарматы)",
     "Яма с черепами лошадей рядом с погребением. Высокая доля конины и кобыльего молока в рационе.",
     "Rows of horse skulls in a Sarmatian ritual pit; they ate horse meat and milk",
     "horse_skulls", 10.4, -18.6, 2, datetime(2024, 8, 14, 9, 30)),
    ("Калибровочный образец лаборатории",
     "Эталонный образец коллагена, измеренный на изотопном масс-спектрометре для калибровки серии.",
     "Laboratory mass spectrometer machine measuring isotopes in bone collagen",
     "spectrometer", 8.0, -20.0, 1, datetime(2024, 2, 20, 15, 0)),
    ("Амфоры Гермонассы (Античность)",
     "Погребение античного города. Рацион с пшеницей, оливковым маслом, вином и морской рыбой.",
     "A large ancient clay amphora jar for wine and olive oil among stone ruins",
     "amphora", 10.9, -17.4, 3, datetime(2023, 10, 5, 10, 0)),
    ("Стоянка охотников на мамонтов (Палеолит)",
     "Кости человека с палеолитической стоянки. Очень высокая доля мяса мамонта и других крупных травоядных.",
     "A photo of a mammoth skeleton; Paleolithic hunters ate mammoth meat",
     "mammoth", 12.1, -19.8, 2, datetime(2024, 4, 11, 11, 0)),
    ("Погребение пастуха (Энеолит)",
     "Пастушеское погребение. Рацион — баранина, овечье молоко и сыр, немного дикорастущих растений.",
     "A flock of white sheep; Eneolithic herders lived on mutton and sheep milk",
     "sheep", 10.1, -19.3, 3, datetime(2024, 9, 1, 8, 0)),
    ("Поселение земледельцев (Трипольская культура)",
     "Раннеземледельческое поселение. Основа рациона — пшеница и ячмень: хлеб и каша, мало мяса.",
     "Golden ears of ripe wheat in a field; early farmers ate wheat bread",
     "wheat", 7.2, -20.6, 1, datetime(2023, 12, 12, 13, 0)),
    ("Рыбацкая стоянка на Оке (Неолит)",
     "Стоянка на берегу реки. Значения δ¹⁵N указывают на большую долю пресноводной рыбы.",
     "A freshwater bream fish caught in a river; Neolithic fishers ate river fish",
     "bream", 13.2, -22.4, 2, datetime(2024, 5, 23, 16, 0)),
    ("Погребение №33 с сосудом (Бронза)",
     "Скелет в скорченной позе с глиняным сосудом. Смешанный рацион: мясо, молоко, злаки.",
     "A human skeleton lying in an excavated grave next to a clay pot",
     "grave", 9.6, -18.9, 3, datetime(2024, 6, 2, 10, 30)),
    ("Средневековый посад (Новгород)",
     "Горожане средневекового посада. Основа рациона — ржаной хлеб и каши, немного рыбы.",
     "A loaf of dark rye bread on a board; medieval townspeople ate rye bread",
     "rye_bread", 8.7, -20.9, 1, datetime(2024, 1, 30, 14, 0)),
    ("Раскопки городища (Железный век)",
     "Городище на лесном холме. Смешанный рацион земледельцев и охотников.",
     "Archaeologists digging an Iron Age hillfort on a hill near a pine forest",
     "excavation", 9.0, -20.3, 2, datetime(2023, 9, 18, 9, 0)),
]


def image_key(slug: str) -> str:
    return f"clip/{slug}.jpg"


def seed_clip_demo(db: Session, refresh: bool = False) -> int:
    """Идемпотентно: дописывает фото и description_en записям 1–4 и добавляет новые демо-услуги.
    Изменённые вручную описания не перезаписываются, если не передан refresh=True
    (вернуть эталонные тексты после демонстрации). Возвращает число изменений."""
    changed = 0
    if db.query(User).count() == 0:
        return 0
    for title, (slug, text_en) in EXISTING.items():
        record = db.query(IsotopicSignature).filter_by(title=title).order_by(IsotopicSignature.id).first()
        if record is None or (record.description_en is not None and not refresh):
            continue
        if record.description_en == text_en:
            continue
        record.description_en = text_en
        if record.image_file in (None, "default_signature.png"):
            record.image_file = image_key(slug)
        changed += 1
    user_ids = {row[0] for row in db.query(User.id)}
    fallback_user = min(user_ids)
    for title, description, text_en, slug, n15, c13, creator, created in NEW:
        existing = db.query(IsotopicSignature).filter_by(image_file=image_key(slug)).first()
        if existing is not None:
            if refresh and existing.description_en != text_en:
                existing.description_en = text_en
                changed += 1
            continue
        db.add(IsotopicSignature(
            title=title, description=description, description_en=text_en, status="published",
            image_file=image_key(slug), video_file=DEFAULT_VIDEO, delta_n15=n15, delta_c13=c13,
            creator_id=creator if creator in user_ids else fallback_user,
            created_at=created, formed_at=created,
        ))
        changed += 1
    db.commit()
    return changed


def clip_media() -> list[tuple[str, Path]]:
    """(ключ в MinIO, путь к файлу) для всех фото демо-услуг."""
    slugs = [slug for slug, _ in EXISTING.values()] + [row[3] for row in NEW]
    return [(image_key(slug), CLIP_IMAGE_DIR / f"{slug}.jpg") for slug in slugs]
