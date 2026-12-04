from core.errors import DomainError

from domain import forecasts


def run(conn, kind, payload):
    if kind != forecasts.TASK:
        raise DomainError(422, "Unknown finishing-floor task")
    return forecasts.execute(conn, payload["run_id"], payload["revision"])
