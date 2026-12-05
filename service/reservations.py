from contextlib import ExitStack
from dataclasses import dataclass
from uuid import uuid4

from service.domain import Request


@dataclass(frozen=True)
class Reservation:
    reservation_id: str
    request: Request
    resource_id: str
    total_cost: int
    billing_starts_in: int


def reserve_instance(spec, cloud, save, tariff):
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
    return dict(reservationId=rid, totalCost=amount, billingStartsIn=starts_in)
