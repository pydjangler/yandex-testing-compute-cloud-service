"""HTTP-заглушки трёх провайдеров для учебного стенда. Один процесс, несколько потоков."""
from threading import Barrier, Lock
from uuid import uuid4

from flask import Flask, jsonify, request


app = Flask(__name__)
lock = Lock()


class State:
    def __init__(self, settings):
        self.allowed = settings.get("allowed", True)
        self.balance = settings.get("balance", 1_000_000)
        self.capacity = settings.get("capacity", 10)
        self.delay = settings.get("billingStartsIn", 30)
        self.gate = Barrier(2) if settings.get("synchronizeReservations") else None
        self.holds = {}
        self.resources = {}
        self.events = []

    def reply(self, name, payload, result, status=200):
        self.events.append(dict(name=name, path=request.path, request=payload,
                                response=result, status=status))
        return jsonify(result), status


state = State({})


@app.post("/control/reset")
def reset():
    global state
    with lock:
        state = State(request.get_json())
    return {}


@app.get("/control/state")
def snapshot():
    with lock:
        return jsonify(events=state.events, holds=state.holds, resources=state.resources)


@app.post("/quota/check")
def quota():
    data = request.get_json()
    with lock:
        return state.reply("Quota", data, dict(allowed=state.allowed))


@app.post("/billing/transactions")
def billing():
    data = request.get_json()
    user, amount, rid = data["userId"], data["amount"], data["reservationId"]
    with lock:
        if data["operationType"] == "Release":
            state.holds.pop(rid, None)
            return state.reply("Release", data, {})
        if data["operationType"] != "Hold":
            return dict(message="Unknown operationType"), 400
        held = sum(h["amount"] for h in state.holds.values() if h["userId"] == user)
        if rid not in state.holds and state.balance - held < amount:
            return state.reply("Hold", data, dict(code="INSUFFICIENT_FUNDS", message="Недостаточно средств"), 402)
        state.holds[rid] = dict(userId=user, amount=amount)
        return state.reply("Hold", data, dict(billingStartsIn=state.delay))


@app.post("/infrastructure/reservations")
def reserve():
    data = request.get_json()
    gate = state.gate
    if gate:
        gate.wait(timeout=6)
    with lock:
        rid = data["reservationId"]
        if rid not in state.resources:
            used = sum(r["zone"] == data["zone"] for r in state.resources.values())
            if used >= state.capacity:
                return state.reply("Reserve", data, dict(code="NO_CAPACITY", message="В зоне нет ресурсов"), 503)
            state.resources[rid] = dict(resourceId=str(uuid4()), zone=data["zone"],
                                        instanceType=data["instanceType"], status="reserved")
        return state.reply("Reserve", data, state.resources[rid], 201)


@app.post("/infrastructure/reservations/release")
def free():
    data = request.get_json()
    with lock:
        state.resources.pop(data["reservationId"], None)
        return state.reply("Free", data, {})
