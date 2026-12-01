from sqlalchemy import inspect, text

from app.db.postgresDB import Base, SessionLocal, db_connection, engine


def init_model() -> None:
    """Create every missing table from app/models/pg_models.py, then the progress view.

    Tables that already exist are left untouched (data is never deleted).
    Prints what happened so you can see it in the terminal when the server starts.
    """
    from app.models.pg_models import PROGRESS_VIEW_SQL  # importing also registers all models on Base

    print("-" * 60)
    print(f"[DB] Connecting to PostgreSQL database '{engine.url.database}' "
          f"at {engine.url.host}:{engine.url.port} ...")
    existing = set(inspect(engine).get_table_names())
    wanted = sorted(Base.metadata.tables)
    missing = [t for t in wanted if t not in existing]

    if missing:
        print(f"[DB] Creating {len(missing)} table(s)...")
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(text(PROGRESS_VIEW_SQL))

    for t in missing:
        print(f"[DB]   + table created: {t}")
    if missing:
        print(f"[DB] Done. {len(missing)} new table(s) created, {len(wanted) - len(missing)} already existed.")
    else:
        print(f"[DB] All {len(wanted)} tables already exist. Nothing to create.")
    print("[DB] View ready: v_application_progress")
    print("-" * 60)


__all__ = ["Base", "SessionLocal", "db_connection", "engine", "init_model"]
