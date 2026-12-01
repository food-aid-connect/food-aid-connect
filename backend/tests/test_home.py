import pytest


pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("isolated_database")]


def test_home_returns_200():
    from app import app

    client = app.test_client()
    response = client.get("/")

    assert response.status_code == 200
