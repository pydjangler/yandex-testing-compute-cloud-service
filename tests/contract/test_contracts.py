import os

import pytest

from service.api import create_app
from service.clients import Cloud
from service.domain import Tariff
from tests.support import StubControl


@pytest.fixture
def contract():
    stub = StubControl()
    stub.reset()
    url = os.environ["STUB_URL"]
    cloud = Cloud(url, url, url)
    records = []
    client = create_app(cloud, records.append, Tariff()).test_client()
    return stub, client, records


def submit(contract, payload):
    return contract[1].post("/reservations", json=payload)


def test_C1_hold_request(contract, payload):
    stub, _, _ = contract
    response = submit(contract, payload)
    assert response.status_code == 201
    hold, = stub.events("Hold")
    assert hold["request"] == dict(userId="user-1", amount=6000,
                                   reservationId=response.json["reservationId"], operationType="Hold")


def test_C2_infrastructure_response(contract, payload):
    stub, _, records = contract
    assert submit(contract, payload).status_code == 201
    event, = stub.events("Reserve")
    data = event["response"]
    assert event["status"] == 201
    assert isinstance(data["resourceId"], str) and data["resourceId"]
    assert (data["zone"], data["instanceType"], data["status"]) == ("zone-a", "small", "reserved")
    record, = records
    assert record.resource_id == data["resourceId"]


def test_C3_quota_request(contract, payload):
    stub, _, _ = contract
    assert submit(contract, payload).status_code == 201
    event, = stub.events("Quota")
    assert event["request"] == dict(userId="user-1", resourceType="instance", requestedCount=1)


def test_C4_capacity_error(contract, payload):
    stub, _, _ = contract
    stub.reset(capacity=0)
    response = submit(contract, payload)
    event, = stub.events("Reserve")
    assert event["status"] == 503
    assert event["response"]["code"] == "NO_CAPACITY"
    assert event["response"]["message"]
    assert response.status_code == 503 and response.json == event["response"]


def test_C5_billing_start_in_public_response(contract, payload):
    stub, _, _ = contract
    stub.reset(billingStartsIn=127)
    response = submit(contract, payload)
    event, = stub.events("Hold")
    assert event["status"] == 200
    assert type(event["response"]["billingStartsIn"]) is int
    assert response.status_code == 201
    assert response.json["billingStartsIn"] == event["response"]["billingStartsIn"] == 127


def test_C6_billing_error(contract, payload):
    stub, _, _ = contract
    stub.reset(balance=5999)
    response = submit(contract, payload)
    event, = stub.events("Hold")
    assert event["status"] == 402
    assert event["response"]["code"] == "INSUFFICIENT_FUNDS"
    assert event["response"]["message"]
    assert response.status_code == 402 and response.json == event["response"]


def test_C7_quota_decision(contract, payload):
    stub, _, _ = contract
    for allowed in (False, True):
        stub.reset(allowed=allowed)
        response = submit(contract, payload)
        event, = stub.events("Quota")
        assert event["response"]["allowed"] is allowed
        if allowed:
            assert response.status_code == 201 and stub.events("Reserve")
        else:
            assert response.status_code == 403 and response.json["code"] == "QUOTA_EXCEEDED"
            assert not stub.events("Hold")


def test_C8_release_request(contract, payload):
    stub, _, _ = contract
    stub.reset(capacity=0)
    assert submit(contract, payload).status_code == 503
    hold, = stub.events("Hold")
    release, = stub.events("Release")
    assert release["path"] == hold["path"]
    assert release["request"] == dict(userId="user-1", amount=6000,
                                      reservationId=hold["request"]["reservationId"],
                                      operationType="Release")
