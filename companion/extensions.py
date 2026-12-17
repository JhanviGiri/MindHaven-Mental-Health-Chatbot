"""Database engine / session setup (plain SQLAlchemy 2.x - no Flask-SQLAlchemy needed)."""
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, scoped_session, sessionmaker


class Base(DeclarativeBase):
    pass


_engine = None
_Session = None


def init_db_engine(url: str):
    global _engine, _Session
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    _engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(_engine, "connect")
        def _fk_on(dbapi_conn, _):  # enforce foreign keys + cascades on SQLite
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    _Session = scoped_session(sessionmaker(bind=_engine, expire_on_commit=False))
    return _engine


def get_session():
    return _Session()


def remove_session():
    if _Session is not None:
        _Session.remove()


@contextmanager
def session_scope():
    s = get_session()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise


def create_all():
    from . import models  # noqa: F401  (register tables)
    Base.metadata.create_all(_engine)
