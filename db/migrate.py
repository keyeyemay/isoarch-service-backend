from pathlib import Path
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from db.session import engine


def ensure_database(bind=engine):
    """Create the PostgreSQL database of this branch on first start (the container creates only isoarch_db)."""
    if bind.dialect.name != "postgresql":
        return
    name = bind.url.database
    admin = create_engine(bind.url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            exists = connection.execute(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}).scalar()
            if not exists:
                connection.exec_driver_sql(f'CREATE DATABASE "{name}"')
    finally:
        admin.dispose()


def upgrade_database(bind=engine):
    ensure_database(bind)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    with bind.connect() as connection:
        sqlite = bind.dialect.name == "sqlite"
        # SQLite batch alterations rebuild tables; FK checks resume afterwards.
        if sqlite:
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()
        try:
            with connection.begin():
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
                if sqlite and connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall():
                    raise RuntimeError("Migration found invalid foreign keys")
        finally:
            if sqlite:
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                connection.commit()
