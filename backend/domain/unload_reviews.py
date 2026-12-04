from core.errors import DomainError

from domain import batches, checkpoints, forecast_store, runs, unload_store

REQUIRED_SPOTS = {"face", "rim", "back"}


def detail(conn, review_id):
    review = unload_store.get(conn, review_id)
    return {**review, "samples": unload_store.samples(conn, review_id)}


def begin(conn, run_id, owner_id):
    run = runs.get(conn, run_id, lock=True)
    runs.require(run, "polishing")
    estimate = forecast_store.by_revision(conn, run_id, run["revision"])
    if estimate is None or estimate["state"] != "estimated":
        raise DomainError(409, "A completed forecast matching the active checkpoints is required")
    live = checkpoints.recent_features(conn, run_id)
    if any(row["ra_um"] > row["target_ra_um"] for row in live):
        raise DomainError(409, "Every loaded batch must reach its measured target before requesting unload")
    floor = unload_store.prior_floor(conn, run_id)
    if floor is not None and any(row["elapsed_min"] <= floor for row in live):
        raise DomainError(409, "After a failed unload, every batch needs a checkpoint later than the rejected drum minute")
    review = conn.execute(
        "INSERT INTO unload_reviews(run_id,forecast_id,opened_by,progress_floor_min) VALUES (%s,%s,%s,%s) RETURNING *",
        (run_id, estimate["id"], owner_id, max(row["elapsed_min"] for row in live)),
    ).fetchone()
    conn.execute("UPDATE polish_runs SET state='unload_review' WHERE id=%s", (run_id,))
    return review


def open_review(conn, review_id):
    first = unload_store.get(conn, review_id)
    run = runs.get(conn, first["run_id"], lock=True)
    return run, unload_store.get(conn, review_id)


def sample(conn, review_id, sample_rows, reviewer):
    run, review = open_review(conn, review_id)
    runs.require(run, "unload_review")
    if review["state"] != "awaiting_samples" or reviewer == review["opened_by"]:
        raise DomainError(409, "Unload spots need an open review and an independent checker")
    loaded = {batch["id"] for batch in batches.for_run(conn, run["id"])}
    if any(row.batch_id not in loaded for row in sample_rows):
        raise DomainError(422, "Sample batch is not part of this unloading review")
    unload_store.record(conn, run["id"], review_id, sample_rows)
    return detail(conn, review_id)


def decide(conn, review_id, reviewer):
    run, review = open_review(conn, review_id)
    if review["state"] != "awaiting_samples":
        return detail(conn, review_id)
    runs.require(run, "unload_review")
    if reviewer == review["opened_by"]:
        raise DomainError(409, "The unload requester cannot sign the decision")

    loaded = batches.for_run(conn, run["id"])
    samples = unload_store.samples(conn, review_id)
    found = {(row["batch_id"], row["spot"]) for row in samples}
    required = {(batch["id"], spot) for batch in loaded for spot in REQUIRED_SPOTS}
    if found != required:
        raise DomainError(409, "Every batch needs face, rim and back measurements")
    passed = all(row["passes"] for row in samples)
    conn.execute(
        "UPDATE unload_reviews SET state=%s,decided_by=%s,decided_at=now() WHERE id=%s",
        ("passed" if passed else "failed", reviewer, review_id),
    )
    if passed:
        conn.execute("UPDATE polish_runs SET state='unloaded' WHERE id=%s", (run["id"],))
        conn.execute("UPDATE shell_batches SET state='released' WHERE id=ANY(%s)", ([row["id"] for row in loaded],))
    else:
        conn.execute("UPDATE polish_runs SET state='polishing',revision=revision+1 WHERE id=%s", (run["id"],))
    return detail(conn, review_id)
