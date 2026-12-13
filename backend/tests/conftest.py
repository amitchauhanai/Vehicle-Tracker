
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401 (registers all tables)
from app.config import Settings, get_settings
from app.database import Base, get_db
from app.main import app as fastapi_app


TEST_API_KEY = "test-key-for-automated-tests-only"


@pytest.fixture()
def session_factory():
    """A fresh, empty in-memory database for every test.
    Your real database is never touched.
    """
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)

    yield sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    engine.dispose()


@pytest.fixture()
def client(session_factory):

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db

    # Tests use their own API key, never the one from your .env
    fastapi_app.dependency_overrides[get_settings] = (
        lambda: Settings(ingest_api_key=TEST_API_KEY)
    )

    # Background tasks use the test database too
    fastapi_app.state.session_factory = session_factory

    # Disable the background camera watcher during tests
    fastapi_app.state.run_status_watcher = False

    with TestClient(fastapi_app) as test_client:
        # Send the API key with every request by default
        test_client.headers["X-API-Key"] = TEST_API_KEY
        yield test_client

    fastapi_app.dependency_overrides.clear()


@pytest.fixture()
def db_session(session_factory):
    """Lets a test look directly inside the database."""
    db = session_factory()
    yield db
    db.close()
