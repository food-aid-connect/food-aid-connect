from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from marshmallow import ValidationError

import batch_details
from batch_details import BatchCreateSchema


pytestmark = pytest.mark.unit
TODAY = date(2026, 12, 1)


@pytest.fixture
def load_batch(monkeypatch):
    class FixedDate(date):
        @classmethod
        def today(cls):
            return TODAY

    monkeypatch.setattr(batch_details, "date", FixedDate)
    schema = BatchCreateSchema()

    def load(**overrides):
        payload = {
            "title": "Seasonal apples",
            "quantity_kg": "12.500",
            "pickup_date": TODAY.isoformat(),
            "use_by_date": TODAY.isoformat(),
        }
        return schema.load(payload | overrides)

    return load


@pytest.mark.parametrize("weight", ["0.001", "0.002", "9999999.998", "9999999.999"])
def test_accepts_weight_within_inclusive_limits(load_batch, weight):
    assert load_batch(quantity_kg=weight)["quantity_kg"] == Decimal(weight)


@pytest.mark.parametrize("weight", ["0.000", "10000000.000", "-1", "NaN", "Infinity"])
def test_rejects_invalid_weight(load_batch, weight):
    with pytest.raises(ValidationError) as error:
        load_batch(quantity_kg=weight)
    assert set(error.value.messages) == {"quantity_kg"}


@pytest.mark.parametrize("category", [
    "Bread and bakery", "Fruit and vegetables", "Canned and dry goods",
    "Dairy", "Prepared meals", "Other", None,
])
def test_accepts_supported_categories(load_batch, category):
    assert load_batch(category=category)["category"] == category


@pytest.mark.parametrize("category", ["Fruit", "dairy", "", "Dairy ", 1])
def test_rejects_invalid_categories(load_batch, category):
    with pytest.raises(ValidationError) as error:
        load_batch(category=category)
    assert set(error.value.messages) == {"category"}


@pytest.mark.parametrize("pickup_offset,use_by_offset", [(0, 0), (0, 1), (1, 1)])
def test_accepts_use_by_today_or_later_and_pickup_by_use_by(load_batch, pickup_offset, use_by_offset):
    pickup = TODAY + timedelta(days=pickup_offset)
    use_by = TODAY + timedelta(days=use_by_offset)
    result = load_batch(pickup_date=pickup.isoformat(), use_by_date=use_by.isoformat())
    assert result["pickup_date"] == pickup
    assert result["use_by_date"] == use_by


@pytest.mark.parametrize("field,offset,message", [
    ("use_by_date", -1, "Use-by date cannot be earlier than today."),
    ("pickup_date", 1, "Pickup date cannot be later than use-by date."),
])
def test_rejects_dates_immediately_outside_limits(load_batch, field, offset, message):
    value = (TODAY + timedelta(days=offset)).isoformat()
    with pytest.raises(ValidationError) as error:
        load_batch(**{field: value})
    assert error.value.messages == {field: [message]}


@pytest.mark.parametrize("field", ["pickup_date", "use_by_date"])
@pytest.mark.parametrize("value", [None, "not-a-date", "2026-02-30"])
def test_rejects_unusable_dates(load_batch, field, value):
    with pytest.raises(ValidationError) as error:
        load_batch(**{field: value})
    assert set(error.value.messages) == {field}


@pytest.mark.parametrize("start,end", [
    ("09:00:00", "09:00:00.000001"),
    ("00:00:00", "23:59:59"),
    ("09:00:00", None),
    (None, "09:00:00"),
    (None, None),
])
def test_accepts_ordered_local_or_optional_pickup_times(load_batch, start, end):
    result = load_batch(pickup_start=start, pickup_end=end)
    assert result["pickup_start"] == (time.fromisoformat(start) if start else None)
    assert result["pickup_end"] == (time.fromisoformat(end) if end else None)


@pytest.mark.parametrize("start,end,message", [
    ("09:00:00", "09:00:00", "Pickup end must be later than pickup start."),
    ("09:00:00", "08:59:59.999999", "Pickup end must be later than pickup start."),
    ("23:59:59", "00:00:00", "Pickup end must be later than pickup start."),
    ("09:00:00+02:00", None, "Use local pickup times without a timezone."),
    (None, "09:00:00+00:00", "Use local pickup times without a timezone."),
])
def test_rejects_invalid_pickup_windows(load_batch, start, end, message):
    with pytest.raises(ValidationError) as error:
        load_batch(pickup_start=start, pickup_end=end)
    assert error.value.messages == {"_schema": [message]}


@pytest.mark.parametrize("field", ["pickup_start", "pickup_end"])
@pytest.mark.parametrize("value", ["not-a-time", "24:00:00"])
def test_rejects_invalid_pickup_times(load_batch, field, value):
    with pytest.raises(ValidationError) as error:
        load_batch(**{field: value})
    assert set(error.value.messages) == {field}
