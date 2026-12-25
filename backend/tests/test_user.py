import importlib
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DB_ADDR", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_NAME", "test")

from user_backend import db as db_pkg
from user_backend.__main__ import app
from user_backend.db import session as db_session
from user_backend.models.base import Base

user_router_mod = importlib.import_module("user_backend.routers.user")


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    class DummyDatabase:
        def __init__(self, url=None):
            self._session = None

        def __enter__(self):
            self._session = TestingSessionLocal()
            return self._session

        def __exit__(self, exc_type, exc_val, tb):
            if exc_type is not None:
                self._session.rollback()
            else:
                self._session.commit()
            self._session.close()
            self._session = None
            return False

    monkeypatch.setattr(db_session, "Database", DummyDatabase)
    if hasattr(db_pkg, "Database"):
        monkeypatch.setattr(db_pkg, "Database", DummyDatabase)
    monkeypatch.setattr(user_router_mod, "Database", DummyDatabase)

    with TestClient(app) as test_client:
        yield test_client

    engine.dispose()


def test_app_import_and_openapi(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "paths" in response.json()


def test_get_unexisted_user(client):
    response = client.get("/api/v1/users/9999")
    assert response.status_code in (404, 405)

