from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base, create_db_engine, get_db
from app.db.seed import DEMO_PASSWORD, seed_database
from app.main import create_app


@pytest.fixture()
def db_engine(tmp_path: Path):
    db_file = tmp_path / "test_room_booking.db"
    eng = create_db_engine(f"sqlite:///{db_file}")
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=eng)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=eng, future=True)
    with session_factory() as db:
        seed_database(db)
    yield eng, session_factory
    eng.dispose()


@pytest.fixture()
def db_session(db_engine) -> Generator[Session, None, None]:
    _eng, session_factory = db_engine
    with session_factory() as db:
        yield db


@pytest.fixture()
def client(db_engine) -> Generator[TestClient, None, None]:
    _eng, session_factory = db_engine
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        with session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login_as(client: TestClient, username: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
