from dataclasses import dataclass
from typing import NamedTuple


HOURLY_RUB = {"small": 100, "medium": 200}
ZONES = {"zone-a", "zone-b"}


class Refusal(Exception):
    def __init__(self, code: str, message: str, status: int):
        super().__init__(message)
        self.code = code
        self.status = status


class Price(NamedTuple):
    base: int
    discount: int
    total: int


@dataclass(frozen=True)
class Tariff:
    threshold: int = 100
    percent: int = 10

    def __post_init__(self):
        if self.threshold < 1 or not 0 <= self.percent <= 100:
            raise ValueError("Invalid discount configuration")

    def price(self, instance_type: str, hours: int) -> Price:
        base = HOURLY_RUB[instance_type] * hours
        discount = base * self.percent // 100 if hours >= self.threshold else 0
        return Price(base, discount, base - discount)


@dataclass(frozen=True)
class Request:
    user_id: str
    instance_type: str
    zone: str
    duration_hours: int
    os_image_id: str


def validate(data: object) -> Request:
    def invalid(message):
        return Refusal("INVALID_REQUEST", message, 400)

    if not isinstance(data, dict):
        raise invalid("Ожидается JSON-объект")
    for field in ("userId", "instanceType", "zone", "osImageId", "durationHours"):
        if field not in data:
            raise invalid(f"Отсутствует поле {field}")
        if field != "durationHours" and (
            not isinstance(data[field], str) or not data[field].strip()
        ):
            raise invalid(f"Поле {field} должно содержать непустую строку")
    hours = data["durationHours"]
    if type(hours) is not int or hours < 1:
        raise invalid("durationHours должно быть целым положительным числом")
    if data["instanceType"] not in HOURLY_RUB:
        raise invalid("Неподдерживаемый instanceType")
    if data["zone"] not in ZONES:
        raise invalid("Неподдерживаемая zone")
    return Request(data["userId"], data["instanceType"], data["zone"], hours, data["osImageId"])
