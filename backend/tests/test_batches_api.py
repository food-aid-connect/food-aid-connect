"""Tests for GET /api/batches (the list of batches).

They check:
- the list route and its status filter (available / reserved),
- the validation of an invalid status,
- how a reservation moves a batch from one list to the other,
- the OpenAPI documentation of the route,
- the expiry rule: a batch whose use-by date is before today is not
  listed as available.
"""
from datetime import date, timedelta

import pytest


pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("isolated_database")]


def add_batch(donor_id, title, use_by_date, status="available"):
    # Insert a batch directly in the database, so we can use a use-by date in the past
    from app import app, db, Batch

    with app.app_context():
        batch = Batch(title=title, pickup_date=date.today().isoformat(),
                      use_by_date=use_by_date, status=status, donor_id=donor_id)
        db.session.add(batch)
        db.session.commit()
        return batch.id


def listed_ids(client):
    # ids of the batches returned by the list of available batches
    return [batch["id"] for batch in client.get("/api/batches?status=available").get_json()]


def test_list_available_batches_returns_200():
    # The list route answers 200 and returns a JSON list (empty if there is no batch)
    from app import app

    client = app.test_client()
    response = client.get("/api/batches?status=available")
    assert response.status_code == 200
    assert isinstance(response.get_json(), list)


def test_invalid_status_returns_422():
    # A status other than "available" or "reserved" is refused with a validation error
    from app import app

    client = app.test_client()
    response = client.get("/api/batches?status=abc")
    assert response.status_code == 422
    assert response.get_json()["message"] == "Validation error"


def test_reservation_updates_filtered_batch_lists(client, records, sign_in):
    # At first the batch is in the available list and the reserved list is empty
    available = client.get("/api/batches?status=available").get_json()
    assert [batch["id"] for batch in available] == [records["batch"]]
    assert client.get("/api/batches?status=reserved").get_json() == []

    # A charity reserves the batch
    sign_in(client, records["charity"])
    assert client.post(f'/api/batches/{records["batch"]}/reserve').status_code == 200

    # Now the batch has moved to the reserved list, with the charity and the new status
    assert client.get("/api/batches?status=available").get_json() == []
    reserved = client.get("/api/batches?status=reserved").get_json()
    assert len(reserved) == 1
    assert reserved[0]["id"] == records["batch"]
    assert reserved[0]["charity_id"] == records["charity"]
    assert reserved[0]["status"] == "reserved"


def test_list_and_reservation_documented_together(client):
    # The OpenAPI file describes the "status" parameter (default and allowed values),
    # a list as the response, and the reservation route
    spec = client.get("/openapi.json").get_json()
    listing = spec["paths"]["/api/batches"]["get"]
    status = next(parameter for parameter in listing["parameters"] if parameter["name"] == "status")
    assert status["schema"]["default"] == "available"
    assert set(status["schema"]["enum"]) == {"available", "reserved"}
    assert listing["responses"]["200"]["content"]["application/json"]["schema"]["type"] == "array"
    assert "post" in spec["paths"]["/api/batches/{batch_id}/reserve"]


def test_expired_batch_is_not_listed(client, records):
    # A batch whose use-by date was yesterday must not appear in the available list
    expired_id = add_batch(records["donor"], "Expired bread", date.today() - timedelta(days=1))
    assert expired_id not in listed_ids(client)


def test_batch_expiring_today_is_listed(client, records):
    # A use-by date of today is still valid: the batch stays in the available list
    today_id = add_batch(records["donor"], "Bread expiring today", date.today())
    assert today_id in listed_ids(client)


def test_valid_batch_is_listed(client, records):
    # A use-by date in the future is valid: the batch is in the available list
    valid_id = add_batch(records["donor"], "Valid bread", date.today() + timedelta(days=1))
    assert valid_id in listed_ids(client)


def test_batch_without_use_by_date_is_listed(client, records):
    # The batch from the "records" fixture has no use-by date (the column is nullable),
    # so it must not be hidden by the expiry filter
    no_date_id = records["batch"]
    assert no_date_id in listed_ids(client)