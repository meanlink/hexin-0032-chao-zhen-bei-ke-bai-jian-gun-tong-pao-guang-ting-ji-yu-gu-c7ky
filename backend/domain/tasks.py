from core.errors import DomainError

from domain import forecasts, recipe_models


def run(conn, kind, payload):
    if kind == forecasts.TASK:
        return forecasts.execute(conn, payload["run_id"], payload["revision"])
    if kind == recipe_models.TASK:
        return recipe_models.execute(conn, payload["recipe"], payload["version"])
    raise DomainError(422, "Unknown finishing-floor task")
