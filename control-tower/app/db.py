"""Connexion à la base et session SQLAlchemy."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        from sqlalchemy.pool import StaticPool

        kwargs = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
    return create_engine(url, **kwargs)


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


# Colonnes ajoutées à des tables déjà créées (create_all n'ajoute pas de colonne).
ADDED_COLUMNS = {
    "chat_messages": {"images": "JSON", "mission_id": "INTEGER REFERENCES missions(id)"},
    "pieces_jointes": {"video": "VARCHAR(200)"},
    "projects": {"track": "VARCHAR(16) NOT NULL DEFAULT 'entreprise'"},
    "features": {
        "observations": "TEXT NOT NULL DEFAULT ''",
        "observations_at": "TIMESTAMP WITH TIME ZONE",
    },
}


def init_db() -> None:
    """Crée les tables et colonnes manquantes. En V2, Alembic prendra le relais pour les migrations."""
    from sqlalchemy import inspect, text

    from . import models  # noqa: F401  (enregistre les tables)

    Base.metadata.create_all(engine)
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, columns in ADDED_COLUMNS.items():
            existing = {c["name"] for c in inspector.get_columns(table)}
            for name, ddl in columns.items():
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
