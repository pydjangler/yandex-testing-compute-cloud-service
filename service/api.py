from contextlib import ExitStack
from dataclasses import dataclass
from uuid import uuid4

from flask import Flask, request

from service.domain import Refusal, Request, validate


@dataclass(frozen=True)
class Reservation:
    reservation_id: str
    request: Request
    resource_id: str
    total_cost: int
    billing_starts_in: int


def create_app(cloud, save, tariff):
    app = Flask(__name__)

    @app.post("/reservations")
    def reserve():
        try:
            spec = validate(request.get_json(silent=True))
            rid = str(uuid4())
            amount = tariff.price(spec.instance_type, spec.duration_hours).total
            cloud.check_quota(spec.user_id)
            with ExitStack() as undo:
                starts_in = cloud.hold(spec.user_id, amount, rid)
                undo.callback(cloud.release_hold, spec.user_id, amount, rid)
                resource_id = cloud.reserve(spec, rid)
                undo.callback(cloud.release_resource, rid)
                save(Reservation(rid, spec, resource_id, amount, starts_in))
                undo.pop_all()
            return dict(reservationId=rid, totalCost=amount, billingStartsIn=starts_in), 201
        except Refusal as error:
            return dict(code=error.code, message=str(error)), error.status
        except Exception:
            app.logger.exception("Reservation failed")
            return dict(code="RESERVATION_FAILED", message="Не удалось завершить резервацию"), 500

    return app
