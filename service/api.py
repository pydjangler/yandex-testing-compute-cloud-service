from flask import Flask, request

from service.domain import Refusal, validate
from service.reservations import reserve_instance


def create_app(cloud, save, tariff):
    app = Flask(__name__)

    @app.post("/reservations")
    def reserve():
        try:
            spec = validate(request.get_json(silent=True))
            return reserve_instance(spec, cloud, save, tariff), 201
        except Refusal as error:
            return dict(code=error.code, message=str(error)), error.status
        except Exception:
            app.logger.exception("Reservation failed")
            return dict(code="RESERVATION_FAILED", message="Не удалось завершить резервацию"), 500

    return app
