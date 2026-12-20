from sqlalchemy.orm import Session, selectinload
from models import IsotopicSignature


def published_query(db: Session):
    return db.query(IsotopicSignature).filter(IsotopicSignature.status == "published")


def first_published(db: Session):
    return published_query(db).order_by(IsotopicSignature.id.asc()).first()


def by_id(db: Session, signature_id: int):
    return db.get(IsotopicSignature, signature_id)


def next_published(db: Session, signature_id: int):
    return (published_query(db).filter(IsotopicSignature.id > signature_id)
            .order_by(IsotopicSignature.id.asc()).first()) or first_published(db)


def draft_for_user(db: Session, user_id: int):
    return db.query(IsotopicSignature).filter_by(creator_id=user_id, status="draft").first()


def filtered_published(db: Session, c13_max: float | None = None, filter_value: str = "",
                       with_en: bool = False):
    query = published_query(db)
    if c13_max is not None:
        query = query.filter(IsotopicSignature.delta_c13 <= c13_max)
    if filter_value:
        query = query.filter(IsotopicSignature.title.ilike(f"%{filter_value}%"))
    if with_en:
        query = query.filter(IsotopicSignature.description_en.is_not(None))
    return query


def search_published(db: Session, c13_max: float | None = None, filter_value: str = "",
                     limit: int = 10, offset: int = 0, with_en: bool = False):
    """One page of published services and the total number matching the filters."""
    query = filtered_published(db, c13_max, filter_value, with_en)
    total = query.order_by(None).count()
    items = (query.options(selectinload(IsotopicSignature.likes))
             .order_by(IsotopicSignature.id.asc()).offset(offset).limit(limit).all())
    return items, total


def published_ids(db: Session) -> list[int]:
    return [row[0] for row in published_query(db).with_entities(IsotopicSignature.id)]


def published_by_ids(db: Session, ids: list[int]):
    if not ids:
        return []
    return published_query(db).filter(IsotopicSignature.id.in_(ids)).all()


def clip_candidates(db: Session, c13_max: float | None = None, filter_value: str = "", limit: int = 500):
    """Published services with an English description: the set ranked by the image search."""
    query = filtered_published(db, c13_max, filter_value, with_en=True)
    total = query.order_by(None).count()
    items = (query.options(selectinload(IsotopicSignature.likes))
             .order_by(IsotopicSignature.id.asc()).limit(limit).all())
    return items, total
