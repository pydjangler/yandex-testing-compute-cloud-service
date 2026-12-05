import time

import requests

from service.domain import Refusal


def post(url, payload, success, rejection=None):
    response = requests.post(url, json=payload, timeout=(3, 10))
    if rejection and response.status_code == rejection[0]:
        error = response.json()
        if error.get("code") == rejection[1] and isinstance(error.get("message"), str) and error["message"]:
            raise Refusal(rejection[1], error["message"], response.status_code)
    if response.status_code != success:
        raise ValueError(f"Unexpected status {response.status_code} from {url}")
    return response.json()


def release(url, payload):
    # Обе компенсации идемпотентны по reservationId.
    for attempt in range(3):
        try:
            post(url, payload, 200)
            return
        except (requests.RequestException, ValueError):
            if attempt == 2:
                raise
            time.sleep(0.1 * (attempt + 1))


def billing_operation(user_id, amount, rid, operation):
    return dict(userId=user_id, amount=amount, reservationId=rid, operationType=operation)


class Cloud:
    def __init__(self, quota_url, billing_url, infra_url):
        self.quota_url = quota_url.rstrip("/") + "/quota/check"
        self.billing_url = billing_url.rstrip("/") + "/billing/transactions"
        self.infra_url = infra_url.rstrip("/") + "/infrastructure/reservations"

    def check_quota(self, user_id):
        response = post(self.quota_url, dict(userId=user_id, requestedCount=1, resourceType="instance"), 200)
        if type(response.get("allowed")) is not bool:
            raise ValueError("Invalid quota decision")
        if not response["allowed"]:
            raise Refusal("QUOTA_EXCEEDED", "Квота пользователя исчерпана", 403)

    def hold(self, user_id, amount, rid):
        payload = billing_operation(user_id, amount, rid, "Hold")
        try:
            data = post(self.billing_url, payload, 200, (402, "INSUFFICIENT_FUNDS"))
            delay = data["billingStartsIn"]
            if type(delay) is not int or delay < 0:
                raise ValueError("Invalid billingStartsIn")
            return delay
        except Refusal:
            raise
        except Exception:
            # При потере ответа провайдер уже мог принять холд.
            self.release_hold(user_id, amount, rid)
            raise

    def release_hold(self, user_id, amount, rid):
        release(self.billing_url, billing_operation(user_id, amount, rid, "Release"))

    def reserve(self, spec, rid):
        payload = dict(reservationId=rid, userId=spec.user_id, instanceType=spec.instance_type,
                       zone=spec.zone, osImageId=spec.os_image_id, durationHours=spec.duration_hours)
        try:
            data = post(self.infra_url, payload, 201, (503, "NO_CAPACITY"))
            if (data.get("status") != "reserved" or data.get("zone") != spec.zone
                    or data.get("instanceType") != spec.instance_type
                    or not isinstance(data.get("resourceId"), str) or not data["resourceId"]):
                raise ValueError("Invalid infrastructure reservation")
            return data["resourceId"]
        except Refusal:
            raise
        except Exception:
            self.release_resource(rid)
            raise

    def release_resource(self, rid):
        release(self.infra_url + "/release", dict(reservationId=rid))
