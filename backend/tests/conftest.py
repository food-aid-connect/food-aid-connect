"""Use a disposable database even when DATABASE_URL points at production."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(scope="session")
def application():
    # Importing app creates tables. Keep it inside an integration-only fixture
    # so collection and -m unit can run without opening any database.
    with TemporaryDirectory(prefix="fac-reservation-tests-") as directory:
        postgres_url = os.environ.get("FAC_TEST_POSTGRES_URL")
        if postgres_url:
            url = make_url(postgres_url)
            if url.drivername != "postgresql+psycopg":
                raise ValueError("FAC_TEST_POSTGRES_URL must use postgresql+psycopg")
            schema = f"fac_test_{uuid4().hex}"
            setup_engine = create_engine(url)
            try:
                with setup_engine.begin() as connection:
                    connection.execute(CreateSchema(schema))
            finally:
                setup_engine.dispose()
            options = url.query.get("options", "")
            url = url.update_query_dict({"options": f"{options} -csearch_path={schema}".strip()})
            database_url = url.render_as_string(hide_password=False)
        else:
            database_url = f"sqlite:///{directory}/test.db"

        with pytest.MonkeyPatch.context() as environment:
            environment.setenv("DATABASE_URL", database_url)
            from app import app

        yield app


@pytest.fixture
def isolated_database(application):
    from app import db

    app = application
    app.config["TESTING"] = True
    with app.app_context():
        postgres = db.engine.dialect.name == "postgresql"
        if postgres:
            # Each test gets fresh tables, including concurrent requests using
            # separate connections. Keep schemas afterwards; never delete data.
            schema = f"fac_test_{uuid4().hex}"
            with db.engine.begin() as connection:
                connection.execute(CreateSchema(schema))
            db.engine.update_execution_options(schema_translate_map={None: schema})
        else:
            db.drop_all()
        db.create_all()
    yield
    with app.app_context():
        db.session.remove()
        if not postgres:
            db.drop_all()


@pytest.fixture
def client(isolated_database, application):
    return application.test_client()


@pytest.fixture
def records(isolated_database, application):
    from app import db, User, Batch

    with application.app_context():
        donor = User(email="donor@example.org", password_hash="unused", role="donor")
        charity = User(email="charity@example.org", password_hash="unused", role="charity")
        other = User(email="other@example.org", password_hash="unused", role="charity")
        db.session.add_all([donor, charity, other])
        db.session.flush()
        batch = Batch(title="Fresh bread", quantity_kg=Decimal("10"), pickup_date="2026-11-11",
                      donor_id=donor.id)
        db.session.add(batch)
        db.session.commit()
        return {"donor": donor.id, "charity": charity.id, "other": other.id, "batch": batch.id}


@pytest.fixture
def sign_in():
    def login(client, user_id, role="charity"):
        with client.session_transaction() as session:
            session["user_id"] = user_id
            session["role"] = role
            session["email"] = "test@example.org"
    return login
