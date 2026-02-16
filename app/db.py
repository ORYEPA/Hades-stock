from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlmodel import Session, SQLModel, create_engine

engine = create_engine("sqlite:///./stocks_follow.db", echo=False)


def _column_exists(conn: Connection, table_name: str, column_name: str) -> bool:
    rows = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
    return any(row[1] == column_name for row in rows)


def _run_migrations() -> None:
    with engine.begin() as conn:
        if not _column_exists(conn, "holding", "currency"):
            conn.execute(
                text("ALTER TABLE holding ADD COLUMN currency TEXT NOT NULL DEFAULT 'USD'")
            )
        if not _column_exists(conn, "holding", "invested_amount"):
            conn.execute(
                text("ALTER TABLE holding ADD COLUMN invested_amount REAL NOT NULL DEFAULT 0")
            )


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    _run_migrations()


def get_session():
    with Session(engine) as session:
        yield session
