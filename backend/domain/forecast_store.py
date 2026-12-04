from core.errors import DomainError


def by_revision(conn, run_id, revision):
    return conn.execute("SELECT * FROM polishing_forecasts WHERE run_id=%s AND revision=%s", (run_id, revision)).fetchone()


def get(conn, forecast_id):
    info = conn.execute("SELECT * FROM polishing_forecasts WHERE id=%s", (forecast_id,)).fetchone()
    if info is None:
        raise DomainError(404, "Polishing forecast not found")
    return info


def predictions(conn, forecast_id):
    return conn.execute(
        "SELECT batch_id,checkpoint_min,remaining_minutes FROM batch_forecasts WHERE forecast_id=%s ORDER BY batch_id",
        (forecast_id,),
    ).fetchall()


def persist(conn, info, predictions, mae, training_count):
    end_time = max(checkpoint + minutes for _, checkpoint, minutes in predictions)
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO batch_forecasts(forecast_id,run_id,batch_id,checkpoint_min,remaining_minutes) "
            "VALUES (%s,%s,%s,%s,%s)",
            [(info["id"], info["run_id"], *row) for row in predictions],
        )
    conn.execute(
        "UPDATE polishing_forecasts SET state='estimated',holdout_mae_minutes=%s,checkpoint_total=%s,"
        "stop_at_elapsed_min=%s WHERE id=%s",
        (mae, training_count, end_time, info["id"]),
    )
