from core.errors import DomainError
from core.jobs import enqueue

from domain import checkpoints, forecast_store, recipe_models, runs, time_forest

TASK = "polish_remaining_time"


def schedule(conn, run_id):
    run = runs.get(conn, run_id, lock=True)
    runs.require(run, "polishing")
    existing = forecast_store.by_revision(conn, run_id, run["revision"])
    if existing is not None:
        old = conn.execute("SELECT status FROM jobs WHERE id=%s", (existing["job_id"],)).fetchone()
        if old["status"] == "failed":
            retry = enqueue(conn, TASK, {"run_id": run_id, "revision": run["revision"]})
            return conn.execute(
                "UPDATE polishing_forecasts SET job_id=%s WHERE id=%s RETURNING *", (retry["id"], existing["id"]),
            ).fetchone()
        return existing

    live = checkpoints.recent_features(conn, run_id)
    if any(row["elapsed_min"] is None or row["elapsed_min"] < 10 for row in live):
        raise DomainError(409, "Each batch needs a baseline and a checkpoint at or after drum minute ten")
    model = recipe_models.active_for(conn, run["recipe"])
    if model is None:
        raise DomainError(409, "This recipe has no active model version; ask the process team to train one")
    job = enqueue(conn, TASK, {"run_id": run_id, "revision": run["revision"]})
    return conn.execute(
        "INSERT INTO polishing_forecasts(run_id,revision,job_id,trial_ids,model_id,model_version) "
        "VALUES (%s,%s,%s,%s,%s,%s) RETURNING *",
        (run_id, run["revision"], job["id"], model["trial_ids"], model["id"], model["version"]),
    ).fetchone()


def execute(conn, run_id, revision):
    current = runs.get(conn, run_id, lock=True)
    pending = forecast_store.by_revision(conn, run_id, revision)
    if pending is None:
        raise DomainError(404, "Forecast request not found")
    if current["state"] != "polishing" or current["revision"] != revision:
        conn.execute("UPDATE polishing_forecasts SET state='stale' WHERE id=%s", (pending["id"],))
        return {"forecast_id": pending["id"], "state": "stale"}
    if pending["model_id"] is None:
        raise DomainError(409, "This forecast predates versioned models; request a fresh estimate")
    model = recipe_models.get(conn, pending["model_id"])
    estimates = time_forest.predict(
        recipe_models.load_model(model), checkpoints.recent_features(conn, run_id),
    )
    forecast_store.persist(conn, pending, estimates, model["overall_mae"], model["training_rows"])
    return detail(conn, pending["id"])


def detail(conn, forecast_id):
    row = forecast_store.get(conn, forecast_id)
    current = runs.get(conn, row["run_id"])
    return {
        **row,
        "current_revision": current["revision"] == row["revision"],
        "predictions": forecast_store.predictions(conn, forecast_id),
    }
