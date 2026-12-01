from datetime import date, timedelta

import pytest


pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("isolated_database")]


# TESTS COLLECT: A CHARITY CONFIRMS THAT IT COLLECTED A RESERVED BATCH

# Note to self: the message in response should always be the same we wrote in the corresponding route


# HELPERS ------------------------------------------------------------------------------------------------------

# Function that creates the small json file for creating a valid batch
# Dates are computed from today, so the tests do not break as time passes
def valid_batch_json(title):
    return {
        "title": title,
        "pickup_date": date.today().isoformat(),
        "quantity_kg": 2.5,
        "use_by_date": (date.today() + timedelta(days=1)).isoformat(),
    }


# Function that makes a charity reserve a batch, as the first step of the tests
def reserve_batch(client, batch_id, sign_in, charity_id):
    sign_in(client, charity_id, role="charity")
    response = client.post(f"/api/batches/{batch_id}/reserve")

    assert response.status_code == 200


# Function that makes the donor post a new batch and returns its id
def post_batch(client, sign_in, donor_id, title):
    sign_in(client, donor_id, role="donor")
    response = client.post("/api/batches", json=valid_batch_json(title))

    assert response.status_code == 201
    return response.get_json()["id"]


# POST COLLECT TESTS ------------------------------------------------------------------------------------------------------

# TEST POST 200
# 200 OK: The request was successful, and the response contains what was requested
# Here, the charity that reserved the batch collected it
def test_collect_batch_returns_200(client, records, sign_in):
    reserve_batch(client, records["batch"], sign_in, records["charity"])
    response = client.post(f"/api/batches/{records['batch']}/collect")

    assert response.status_code == 200

    # get_json() turns the answer into a Python dictionary
    data = response.get_json()
    assert data["message"] == "Batch collected successfully"
    assert data["batch_id"] == records["batch"]
    assert data["status"] == "collected"
    assert data["charity_id"] == records["charity"]

    # The batch is now collected, and still linked to the charity
    response = client.get(f"/api/batches/{records['batch']}")

    assert response.get_json()["status"] == "collected"
    assert response.get_json()["charity_id"] == records["charity"]


# TEST POST 401
# 401 Unauthorized: The user is not logged in
# Here, nobody can collect a batch without logging in
def test_collect_batch_without_login_returns_401(client, records, sign_in):
    reserve_batch(client, records["batch"], sign_in, records["charity"])
    client.post("/api/logout")
    response = client.post(f"/api/batches/{records['batch']}/collect")

    assert response.status_code == 401

    # get_json() turns the answer into a Python dictionary
    assert response.get_json()["message"] == "Please log in to collect a batch"


# TEST POST 403 (donor)
# 403 Forbidden: The user is connected but doesn't have the rights
# Here, a donor is not allowed to collect a batch
def test_collect_batch_as_donor_returns_403(client, records, sign_in):
    reserve_batch(client, records["batch"], sign_in, records["charity"])
    sign_in(client, records["donor"], role="donor")
    response = client.post(f"/api/batches/{records['batch']}/collect")

    assert response.status_code == 403

    # get_json() turns the answer into a Python dictionary
    assert response.get_json()["message"] == "Only charities can collect batches"


# TEST POST 403 (other charity)
# 403 Forbidden: The user is connected but doesn't have the rights
# Here, a charity that did not reserve the batch is not allowed to collect it
def test_collect_batch_by_another_charity_returns_403(client, records, sign_in):
    reserve_batch(client, records["batch"], sign_in, records["charity"])
    sign_in(client, records["other"], role="charity")
    response = client.post(f"/api/batches/{records['batch']}/collect")

    assert response.status_code == 403

    # get_json() turns the answer into a Python dictionary
    assert response.get_json()["message"] == "Only the charity that reserved the batch can collect it"

    # The batch is still reserved by the first charity
    response = client.get(f"/api/batches/{records['batch']}")

    assert response.get_json()["status"] == "reserved"
    assert response.get_json()["charity_id"] == records["charity"]


# TEST POST 404
# 404 Not Found: The requested item does not exist
# Here, a charity cannot collect a nonexisting batch
def test_collect_missing_batch_returns_404(client, records, sign_in):
    sign_in(client, records["charity"], role="charity")
    response = client.post("/api/batches/999/collect")

    assert response.status_code == 404

    # get_json() turns the answer into a Python dictionary
    assert response.get_json()["message"] == "Batch not found"


# TEST POST 409 (not reserved)
# 409 Conflict: Conflicts with the current state
# Here, the request is valid, but the batch is still available
# so there is nothing to collect yet
def test_collect_available_batch_returns_409(client, records, sign_in):
    sign_in(client, records["charity"], role="charity")
    response = client.post(f"/api/batches/{records['batch']}/collect")

    assert response.status_code == 409

    # get_json() turns the answer into a Python dictionary
    assert response.get_json()["message"] == "The batch must be reserved"


# TEST POST 409 (already collected)
# Here, the batch was already collected, so it cannot be collected twice
def test_collect_batch_twice_returns_409(client, records, sign_in):
    reserve_batch(client, records["batch"], sign_in, records["charity"])
    response = client.post(f"/api/batches/{records['batch']}/collect")

    assert response.status_code == 200

    response = client.post(f"/api/batches/{records['batch']}/collect")

    assert response.status_code == 409

    # get_json() turns the answer into a Python dictionary
    assert response.get_json()["message"] == "The batch must be reserved"


# GET RESERVATIONS TEST ------------------------------------------------------------------------------------------------------

# TEST GET 200
# Here, the list of reservations of a charity contains its reserved AND collected batches,
# and does not contain the batches reserved by another charity
def test_reservations_list_includes_collected_batches(client, records, sign_in):
    # records["batch"] stays reserved, the second batch is reserved then collected
    second_id = post_batch(client, sign_in, records["donor"], "Soup")
    reserve_batch(client, records["batch"], sign_in, records["charity"])
    reserve_batch(client, second_id, sign_in, records["charity"])
    response = client.post(f"/api/batches/{second_id}/collect")

    assert response.status_code == 200

    # A third batch is reserved by the other charity, so it must not appear in the list
    third_id = post_batch(client, sign_in, records["donor"], "Pasta")
    reserve_batch(client, third_id, sign_in, records["other"])

    sign_in(client, records["charity"], role="charity")
    response = client.get("/api/me/reservations")

    assert response.status_code == 200

    # get_json() turns the answer into a Python list of dictionaries
    data = response.get_json()
    assert [(batch["id"], batch["status"]) for batch in data] == [
        (records["batch"], "reserved"), (second_id, "collected")
    ]


# STATISTICS TEST ------------------------------------------------------------------------------------------------------

# TEST GET 200
# Here, a collected batch still counts in the personal statistics of the charity and of the donor
# (the batch of "records" weighs 10 kg)
def test_collected_batch_still_counts_in_statistics(client, records, sign_in):
    reserve_batch(client, records["batch"], sign_in, records["charity"])
    response = client.post(f"/api/batches/{records['batch']}/collect")

    assert response.status_code == 200

    # get_json() turns the answer into a Python dictionary
    assert client.get("/api/me/stats").get_json() == {
        "role": "charity", "reservations": 1, "total_kg": 10.0
    }

    sign_in(client, records["donor"], role="donor")

    assert client.get("/api/me/stats").get_json() == {
        "role": "donor", "batches_posted": 1,
        "batches_reserved_or_collected": 1, "total_kg": 10.0
    }


# OPENAPI TEST ------------------------------------------------------------------------------------------------------

# Here, the collect route is documented with all its possible answers
def test_openapi_documents_collection(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200

    operation = response.get_json()["paths"]["/api/batches/{batch_id}/collect"]["post"]
    assert {"200", "401", "403", "404", "409"} <= operation["responses"].keys()