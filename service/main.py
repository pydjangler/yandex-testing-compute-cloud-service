import os

import psycopg

from service.api import create_app
from service.clients import Cloud
from service.domain import Tariff


def save(reservation):
    spec = reservation.request
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as db:
        db.execute("""
            INSERT INTO reservations
                (reservation_id, resource_id, user_id, instance_type, zone, os_image_id,
                 duration_hours, total_cost, billing_starts_in)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (reservation.reservation_id, reservation.resource_id, spec.user_id,
                  spec.instance_type, spec.zone, spec.os_image_id, spec.duration_hours,
                  reservation.total_cost, reservation.billing_starts_in))


app = create_app(
    Cloud(os.environ["QUOTA_URL"], os.environ["BILLING_URL"], os.environ["INFRA_URL"]),
    save,
    Tariff(int(os.getenv("DISCOUNT_THRESHOLD_HOURS", "100")), int(os.getenv("DISCOUNT_PERCENT", "10"))),
)
