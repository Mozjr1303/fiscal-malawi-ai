import os
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Setup test path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))
sys.path.insert(0, str(backend_dir.parent))

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User
from app.models.business import Business
from app.core.security import get_password_hash, create_access_token

TEST_DB_FILE = backend_dir / "test_fiscalguard.db"
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_FILE.as_posix()}"

engine_test = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine_test)

@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    if TEST_DB_FILE.exists():
        TEST_DB_FILE.unlink()
    Base.metadata.create_all(bind=engine_test)
    yield
    if TEST_DB_FILE.exists():
        try:
            TEST_DB_FILE.unlink()
        except Exception:
            pass

@pytest.fixture
def db():
    connection = engine_test.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()

@pytest.fixture
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

@pytest.fixture
def test_admin_user(db):
    user = db.query(User).filter(User.email == "test_admin@fiscalguard.mw").first()
    if not user:
        user = User(
            email="test_admin@fiscalguard.mw",
            full_name="Test Administrator",
            role="Administrator",
            password_hash=get_password_hash("TestPassword@123"),
            is_active=True
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user

@pytest.fixture
def admin_headers(test_admin_user):
    token = create_access_token(subject=test_admin_user.id, role=test_admin_user.role)
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def test_analyst_user(db):
    user = db.query(User).filter(User.email == "test_analyst@fiscalguard.mw").first()
    if not user:
        user = User(
            email="test_analyst@fiscalguard.mw",
            full_name="Test Analyst",
            role="Analyst",
            password_hash=get_password_hash("TestPassword@123"),
            is_active=True
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user

@pytest.fixture
def analyst_headers(test_analyst_user):
    token = create_access_token(subject=test_analyst_user.id, role=test_analyst_user.role)
    return {"Authorization": f"Bearer {token}"}
