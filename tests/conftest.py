import os
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test_skillbridge.db"
os.environ["MONITORING_API_KEY"] = "test-monitor-key"

from src.database import Base, get_db  # noqa: E402
from src.main import app  # noqa: E402
from src.models import Batch, BatchStudent, BatchTrainer, Session, User  # noqa: E402
from src.auth import hash_password  # noqa: E402


SQLALCHEMY_DATABASE_URL = "sqlite:///./test_skillbridge.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_and_teardown_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    trainer = User(
        name="Trainer T",
        email="trainer@test.com",
        hashed_password=hash_password("secret123"),
        role="trainer",
        institution_id=1,
    )
    student = User(
        name="Student S",
        email="student@test.com",
        hashed_password=hash_password("secret123"),
        role="student",
        institution_id=1,
    )
    mo = User(
        name="Monitor M",
        email="monitor@test.com",
        hashed_password=hash_password("secret123"),
        role="monitoring_officer",
        institution_id=None,
    )
    db.add_all([trainer, student, mo])
    db.flush()

    batch = Batch(name="Batch Test", institution_id=1)
    db.add(batch)
    db.flush()
    db.add(BatchTrainer(batch_id=batch.id, trainer_id=trainer.id))
    db.add(BatchStudent(batch_id=batch.id, student_id=student.id))

    current_dt = datetime.utcnow()
    active_session = Session(
        batch_id=batch.id,
        trainer_id=trainer.id,
        title="Active Session",
        date=date.today(),
        start_time=(current_dt - timedelta(minutes=30)).time(),
        end_time=(current_dt + timedelta(minutes=30)).time(),
    )
    db.add(active_session)
    db.commit()
    db.close()
    yield


@pytest.fixture
def client():
    return TestClient(app)
