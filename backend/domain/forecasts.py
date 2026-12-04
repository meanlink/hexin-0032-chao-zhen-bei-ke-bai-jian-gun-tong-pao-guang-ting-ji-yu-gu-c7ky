from collections import Counter

from core.errors import DomainError
from core.jobs import enqueue

from domain import checkpoints, forecast_store, runs, time_forest, trials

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
    cohort = trials.matching(conn, run["recipe"])
    counts = Counter(row["family"] for row in cohort)
    if len(cohort) < 12 or any(counts[row["family"]] < 4 for row in live):
        raise DomainError(409, "This recipe needs twelve completed trials and four for each loaded shell family")
    job = enqueue(conn, TASK, {"run_id": run_id, "revision": run["revision"]})
    return conn.execute(
        "INSERT INTO polishing_forecasts(run_id,revision,job_id,trial_ids) VALUES (%s,%s,%s,%s) RETURNING *",
        (run_id, run["revision"], job["id"], [row["id"] for row in cohort]),
    ).fetchone()


def execute(conn, run_id, revision):
    current = runs.get(conn, run_id, lock=True)
    pending = forecast_store.by_revision(conn, run_id, revision)
    if current["state"] != "polishing" or current["revision"] != revision:
        conn.execute("UPDATE polishing_forecasts SET state='stale' WHERE id=%s", (pending["id"],))
        return {"forecast_id": pending["id"], "state": "stale"}
    training = trials.training_rows(conn, pending["trial_ids"])
    mae, estimates = time_forest.forecast(training, checkpoints.recent_features(conn, run_id))
    forecast_store.persist(conn, pending, estimates, mae, len(training))
    return detail(conn, pending["id"])


def detail(conn, forecast_id):
    row = forecast_store.get(conn, forecast_id)
    current = runs.get(conn, row["run_id"])
    return {
        **row,
        "current_revision": current["revision"] == row["revision"],
        "predictions": forecast_store.predictions(conn, forecast_id),
    }
