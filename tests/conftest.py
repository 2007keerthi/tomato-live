"""Point tests at a throwaway database, then apply the real migrations."""

import os

os.environ["DATABASE_URL"] = "postgresql+psycopg://tomato:tomato@localhost:5432/tomato_test"
os.environ["REDIS_URL"] = "redis://localhost:6379/1"
os.environ["JWT_SECRET"] = "test-jwt-secret-must-be-32-characters-min"
os.environ["PAYMENT_WEBHOOK_SECRET"] = "whsec_aiopen_r2_test"

from sqlalchemy import create_engine, text

_admin = create_engine(
    "postgresql+psycopg://tomato:tomato@localhost:5432/postgres",
    isolation_level="AUTOCOMMIT",
    pool_pre_ping=True,
)
with _admin.connect() as connection:
    exists = connection.execute(text("SELECT 1 FROM pg_database WHERE datname = 'tomato_test'")).scalar()
    if not exists:
        connection.execute(text("CREATE DATABASE tomato_test"))
_admin.dispose()

from alembic import command
from alembic.config import Config

command.upgrade(Config("alembic.ini"), "head")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text as sql_text

from app.db import SessionLocal
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    db = SessionLocal()
    try:
        db.execute(sql_text("TRUNCATE TABLE users CASCADE"))
        db.commit()
    finally:
        db.close()
