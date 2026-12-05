from unittest.mock import Mock
from uuid import UUID

import pytest

from service.api import create_app
from service.domain import Refusal, Tariff


@pytest.fixture
def api():
    cloud = Mock()
    cloud.hold.return_value = 73
    cloud.reserve.return_value = "vm-17"
    records = []
    client = create_app(cloud, records.append, Tariff()).test_client()
    return client, cloud, records


def submit(api, payload):
    return api[0].post("/reservations", json=payload)


def refusal(response, status, code):
    assert response.status_code == status
    assert response.json["code"] == code
    assert response.json["message"].strip()


def test_A1_success(api, payload):
    _, cloud, records = api
    response = submit(api, payload)
    assert response.status_code == 201
    rid = response.json["reservationId"]
    UUID(rid)
    assert response.json == dict(reservationId=rid, totalCost=6000, billingStartsIn=73)
    cloud.check_quota.assert_called_once_with("user-1")
    cloud.hold.assert_called_once_with("user-1", 6000, rid)
    cloud.reserve.assert_called_once()
    assert len(records) == 1
    assert records[0].reservation_id == rid
    assert records[0].resource_id == "vm-17"


def test_A2_discount_reaches_billing(api, payload):
    response = submit(api, dict(payload, durationHours=100))
    assert response.status_code == 201
    assert response.json["totalCost"] == 9000
    api[1].hold.assert_called_once_with("user-1", 9000, response.json["reservationId"])


def test_A3_invalid_before_any_external_call(api, payload):
    refusal(submit(api, dict(payload, durationHours=0)), 400, "INVALID_REQUEST")
    assert api[1].mock_calls == []
    assert api[2] == []


def test_A4_quota_rejection(api, payload):
    _, cloud, records = api
    cloud.check_quota.side_effect = Refusal("QUOTA_EXCEEDED", "Quota exceeded", 403)
    refusal(submit(api, payload), 403, "QUOTA_EXCEEDED")
    cloud.check_quota.assert_called_once_with("user-1")
    cloud.hold.assert_not_called()
    cloud.reserve.assert_not_called()
    assert records == []


def test_A5_insufficient_funds(api, payload):
    _, cloud, records = api
    cloud.hold.side_effect = Refusal("INSUFFICIENT_FUNDS", "Insufficient funds", 402)
    refusal(submit(api, payload), 402, "INSUFFICIENT_FUNDS")
    cloud.reserve.assert_not_called()
    assert records == []


def test_A6_no_capacity_releases_same_hold(api, payload):
    _, cloud, records = api
    cloud.reserve.side_effect = Refusal("NO_CAPACITY", "No capacity", 503)
    refusal(submit(api, payload), 503, "NO_CAPACITY")
    cloud.hold.assert_called_once()
    cloud.release_hold.assert_called_once_with(*cloud.hold.call_args.args)
    assert records == []
