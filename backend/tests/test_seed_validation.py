import os
from pathlib import Path
import subprocess
import sys

import pytest

from seed import validate_demo_database


pytestmark = pytest.mark.unit
BACKEND = Path(__file__).resolve().parents[1]
ENVIRONMENT_VARIABLES = ("APP_ENV", "FLASK_ENV", "ENVIRONMENT", "ENV")


@pytest.fixture(autouse=True)
def clear_environment_flags(monkeypatch):
    for variable in ENVIRONMENT_VARIABLES:
        monkeypatch.delenv(variable, raising=False)


@pytest.mark.parametrize('name', ['foodaid_demo', 'foodaid_seed_test',
                                  'foodaid_seed_test_' + 'a' * 32])
def test_disposable_database_names_allowed(name):
    assert validate_demo_database(f'postgresql+psycopg://localhost/{name}').database == name


@pytest.mark.parametrize("url", [None, "invalid", "sqlite:///food.db",
    "postgresql+psycopg://localhost/foodaid", "postgresql+psycopg://localhost/production",
    "postgresql+psycopg://remote.example.org/foodaid_demo",
    "postgresql+psycopg:///foodaid_demo",
    "postgresql+psycopg://localhost/foodaid_demo?dbname=foodaid",
    "postgresql+psycopg://localhost/foodaid_demo?options=-csearch_path=public"])
def test_unsafe_database_rejected(url):
    with pytest.raises(ValueError):
        validate_demo_database(url)


@pytest.mark.parametrize("variable", ENVIRONMENT_VARIABLES)
def test_production_environment_rejected(monkeypatch, variable):
    monkeypatch.setenv(variable, "production")
    with pytest.raises(ValueError, match="production"):
        validate_demo_database("postgresql+psycopg://localhost/foodaid_demo")


@pytest.mark.parametrize("authority,host", [
    ("localhost", "localhost"),
    ("127.0.0.1:5433", "127.0.0.1"),
    ("[::1]", "::1"),
])
def test_loopback_hosts_allowed(authority, host):
    url = validate_demo_database(f"postgresql+psycopg://{authority}/foodaid_demo")
    assert url.drivername == "postgresql+psycopg"
    assert url.host == host


@pytest.mark.parametrize("url", [
    "postgresql://localhost/foodaid_demo",
    "postgresql+psycopg2://localhost/foodaid_demo",
    "postgresql+psycopg://localhost",
    "postgresql+psycopg://localhost/foodaid_seed_test_" + "a" * 31,
    "postgresql+psycopg://localhost/foodaid_seed_test_" + "a" * 33,
    "postgresql+psycopg://localhost/foodaid_seed_test_" + "g" * 32,
])
def test_refuses_wrong_driver_or_database_name(url):
    with pytest.raises(ValueError, match="Refusing reset"):
        validate_demo_database(url)


@pytest.mark.parametrize("value", ["prod", "  PrOdUcTiOn  "])
def test_production_flags_are_case_and_whitespace_insensitive(monkeypatch, value):
    monkeypatch.setenv("APP_ENV", value)
    with pytest.raises(ValueError, match="production"):
        validate_demo_database("postgresql+psycopg://localhost/foodaid_demo")


def test_import_and_rejected_cli_do_not_load_app():
    env = dict(os.environ, DATABASE_URL="not-a-valid-database-url")
    result = subprocess.run([sys.executable, '-c',
        'import sys; import seed; assert "app" not in sys.modules'],
        cwd=BACKEND, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    for args in ([], ['--help'], ['--reset-demo']):
        result = subprocess.run([sys.executable, 'seed.py', *args], cwd=BACKEND,
                                env=env, capture_output=True, text=True)
        assert result.returncode == (0 if args == ['--help'] else 2)
        assert 'Traceback' not in result.stderr
