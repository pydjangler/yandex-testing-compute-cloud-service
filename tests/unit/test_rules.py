import pytest

from service.domain import Refusal, Tariff, validate


def test_U1_base_price():
    assert Tariff().price("small", 60) == (6000, 0, 6000)


def test_U2_discount_at_threshold():
    assert Tariff().price("small", 100) == (10000, 1000, 9000)


def test_U3_no_discount_below_threshold():
    assert Tariff().price("small", 99) == (9900, 0, 9900)


def test_U4_positive_whole_hours(payload):
    for hours in (0, -1, 2.5):
        with pytest.raises(Refusal) as error:
            validate(dict(payload, durationHours=hours))
        assert error.value.code == "INVALID_REQUEST"
    assert validate(dict(payload, durationHours=1)).duration_hours == 1


def test_U5_each_required_field(payload):
    for missing in payload:
        with pytest.raises(Refusal) as error:
            validate({k: v for k, v in payload.items() if k != missing})
        assert error.value.code == "INVALID_REQUEST"
        assert missing in str(error.value)


def test_U6_supported_type_and_zone(payload):
    for field, value in (("instanceType", "unknown-type"), ("zone", "unknown-zone")):
        with pytest.raises(Refusal) as error:
            validate({**payload, field: value})
        assert error.value.code == "INVALID_REQUEST"
