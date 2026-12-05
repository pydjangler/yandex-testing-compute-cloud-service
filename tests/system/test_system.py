import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg
import pytest
import requests
from psycopg.rows import dict_row

from tests.support import StubControl


@pytest.fixture
def system():
    stub = StubControl()
    stub.reset()
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row) as db:
        db.execute("TRUNCATE reservations")
        yield stub, db


def submit(payload):
    return requests.post(os.environ["API_URL"] + "/reservations", json=payload, timeout=15)


def rows(db):
    return db.execute("SELECT * FROM reservations").fetchall()


def test_S1_complete_reservation(system, payload):
    stub, db = system
    stub.reset(billingStartsIn=91)
    response = submit(payload)
    assert response.status_code == 201
    rid = response.json()["reservationId"]
    assert response.json() == dict(reservationId=rid, totalCost=6000, billingStartsIn=91)
    record, = rows(db)
    reserve, = stub.events("Reserve")
    hold, = stub.events("Hold")
    assert str(record["reservation_id"]) == hold["request"]["reservationId"] == rid
    assert record["resource_id"] == reserve["response"]["resourceId"]
    assert record["total_cost"] == hold["request"]["amount"] == 6000
    assert record["billing_starts_in"] == 91


def test_S2_capacity_rollback(system, payload):
    stub, db = system
    stub.reset(capacity=0)
    response = submit(payload)
    assert response.status_code == 503 and response.json()["code"] == "NO_CAPACITY"
    state = stub.state()
    assert [e["name"] for e in state["events"]] == ["Quota", "Hold", "Reserve", "Release"]
    assert state["events"][1]["request"]["reservationId"] == state["events"][3]["request"]["reservationId"]
    assert not state["holds"] and not state["resources"] and not rows(db)


def test_S3_database_failure_compensates_both_steps(system, payload):
    stub, db = system
    # Временное ограничение заставляет именно PostgreSQL отклонить INSERT.
    db.execute("ALTER TABLE reservations ADD CONSTRAINT reject_test_user CHECK (user_id <> 'user-1')")
    try:
        response = submit(payload)
    finally:
        db.execute("ALTER TABLE reservations DROP CONSTRAINT reject_test_user")
    assert response.status_code == 500 and response.json()["message"]
    state = stub.state()
    assert [e["name"] for e in state["events"]] == ["Quota", "Hold", "Reserve", "Free", "Release"]
    assert not state["holds"] and not state["resources"] and not rows(db)


def test_S4_race_for_last_resource(system, payload):
    stub, db = system
    # Заглушка дополнительно ждёт оба запроса непосредственно перед выделением ресурса.
    stub.reset(capacity=1, synchronizeReservations=True)
    start = Barrier(2)

    def compete(user):
        start.wait(timeout=5)
        return user, submit(dict(payload, userId=user))

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(compete, ("user-1", "user-2")))
    (winner, success), (loser, failure) = sorted(responses, key=lambda pair: pair[1].status_code)
    assert (success.status_code, failure.status_code) == (201, 503)
    assert failure.json()["code"] == "NO_CAPACITY"
    record, = rows(db)
    rid = success.json()["reservationId"]
    assert str(record["reservation_id"]) == rid and record["user_id"] == winner
    state = stub.state()
    assert set(state["holds"]) == set(state["resources"]) == {rid}
    assert state["resources"][rid]["resourceId"] == record["resource_id"]
    assert sorted(e["status"] for e in stub.events("Reserve")) == [201, 503]
    release, = stub.events("Release")
    loser_hold, = [e for e in stub.events("Hold") if e["request"]["userId"] == loser]
    assert release["request"] == {**loser_hold["request"], "operationType": "Release"}


def test_S5_insufficient_funds_no_side_effects(system, payload):
    stub, db = system
    stub.reset(balance=0)
    response = submit(payload)
    assert response.status_code == 402 and response.json()["code"] == "INSUFFICIENT_FUNDS"
    state = stub.state()
    assert [e["name"] for e in state["events"]] == ["Quota", "Hold"]
    assert not state["holds"] and not state["resources"] and not rows(db)
