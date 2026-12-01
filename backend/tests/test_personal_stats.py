from decimal import Decimal

import pytest


pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("isolated_database")]


STATS_PATH = "/api/me/stats"


def stats(client):
    response = client.get(STATS_PATH)
    assert response.status_code == 200
    return response.get_json()


@pytest.fixture
def impact_batches(records):
    from app import app, Batch, db, User

    with app.app_context():
        other_donor = User(email="stats-donor@example.org", password_hash="unused", role="donor")
        db.session.add(other_donor)
        db.session.flush()

        # The legacy reservation belongs to another charity but counts for this donor.
        db.session.add_all([
            Batch(title="Reserved", pickup_date="2026-11-11", status="reserved",
                  donor_id=records["donor"], charity_id=records["charity"],
                  quantity_kg=Decimal("0.25")),
            Batch(title="Collected", pickup_date="2026-11-11", status="collected",
                  donor_id=records["donor"], charity_id=records["charity"],
                  quantity_kg=Decimal("0.50")),
            Batch(title="Unknown weight", pickup_date="2026-11-11", status="reserved",
                  donor_id=records["donor"], charity_id=records["other"]),
            Batch(title="Different donor", pickup_date="2026-11-11", status="reserved",
                  donor_id=other_donor.id, charity_id=records["other"],
                  quantity_kg=Decimal("2.00")),
        ])
        db.session.commit()


def test_stats_require_a_current_user(client, sign_in):
    assert client.get(STATS_PATH).status_code == 401
    sign_in(client, 999999, "donor")
    assert client.get(STATS_PATH).status_code == 401


def test_donor_counts_all_own_batches_but_only_sums_impact(client, records, impact_batches, sign_in):
    sign_in(client, records["donor"], "charity")  # The database role controls the response.
    assert stats(client) == {
        "role": "donor",
        "batches_posted": 4,
        "batches_reserved_or_collected": 3,
        "total_kg": 0.75,
    }


def test_charity_counts_only_own_reservations_including_collected(client, records, impact_batches, sign_in):
    sign_in(client, records["charity"])
    assert stats(client) == {"role": "charity", "reservations": 2, "total_kg": 0.75}


@pytest.mark.parametrize(("role", "counts"), [
    ("donor", {"batches_posted": 0, "batches_reserved_or_collected": 0}),
    ("charity", {"reservations": 0}),
])
def test_empty_impact_returns_numeric_zeros(client, sign_in, role, counts):
    from app import app, db, User

    with app.app_context():
        user = User(email="empty-stats@example.org", password_hash="unused", role=role)
        db.session.add(user)
        db.session.commit()
        user_id = user.id
    sign_in(client, user_id, role)
    assert stats(client) == {"role": role, **counts, "total_kg": 0}


def test_unknown_weights_count_but_sum_to_zero(client, records, sign_in):
    from app import app, Batch, db

    with app.app_context():
        batch = db.session.get(Batch, records["batch"])
        batch.quantity_kg = None
        db.session.commit()

    sign_in(client, records["charity"])
    assert client.post(f'/api/batches/{records["batch"]}/reserve').status_code == 200
    assert stats(client) == {"role": "charity", "reservations": 1, "total_kg": 0}

    sign_in(client, records["donor"], "donor")
    assert stats(client) == {
        "role": "donor",
        "batches_posted": 1,
        "batches_reserved_or_collected": 1,
        "total_kg": 0,
    }


def test_stats_update_when_a_charity_reserves_a_batch(client, records, sign_in):
    from app import app, Batch, db

    with app.app_context():
        batch = db.session.get(Batch, records["batch"])
        batch.quantity_kg = Decimal("0.25")
        db.session.commit()

    sign_in(client, records["donor"], "donor")
    assert stats(client) == {
        "role": "donor",
        "batches_posted": 1,
        "batches_reserved_or_collected": 0,
        "total_kg": 0,
    }

    sign_in(client, records["charity"])
    assert stats(client) == {"role": "charity", "reservations": 0, "total_kg": 0}
    assert client.post(f'/api/batches/{records["batch"]}/reserve').status_code == 200
    assert stats(client) == {"role": "charity", "reservations": 1, "total_kg": 0.25}

    sign_in(client, records["donor"], "donor")
    assert stats(client) == {
        "role": "donor",
        "batches_posted": 1,
        "batches_reserved_or_collected": 1,
        "total_kg": 0.25,
    }


def test_stats_are_documented_in_openapi(client):
    assert client.get("/docs").status_code == 200
    spec = client.get("/openapi.json").get_json()
    responses = spec["paths"][STATS_PATH]["get"]["responses"]
    assert "401" in responses
    content = responses["200"]["content"]["application/json"]
    assert set(content["examples"]) == {"donor", "charity"}

    schema_name = content["schema"]["$ref"].rsplit("/", 1)[-1]
    schema = spec["components"]["schemas"][schema_name]
    assert set(schema["required"]) == {"role", "total_kg"}
    assert schema["properties"]["role"]["enum"] == ["donor", "charity"]
    assert schema["properties"]["total_kg"]["type"] == "number"
