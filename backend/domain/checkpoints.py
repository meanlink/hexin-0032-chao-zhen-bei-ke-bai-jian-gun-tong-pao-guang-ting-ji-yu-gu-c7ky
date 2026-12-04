from core.errors import DomainError

from domain import batches, runs


def listing(conn, run_id):
    return conn.execute(
        "SELECT batch_id,elapsed_min,ra_um FROM roughness_checkpoints WHERE run_id=%s ORDER BY batch_id,elapsed_min",
        (run_id,),
    ).fetchall()


def record(conn, run_id, body):
    run = runs.get(conn, run_id, lock=True)
    runs.require(run, "polishing")
    last = {row["id"]: None for row in batches.for_run(conn, run_id)}
    for row in listing(conn, run_id):
        last[row["batch_id"]] = row["elapsed_min"]
    for item in body:
        if item.batch_id not in last:
            raise DomainError(422, "Checkpoint batch is not loaded in this drum")
        previous = last[item.batch_id]
        if previous is None and item.elapsed_min != 0:
            raise DomainError(422, "A batch needs a minute-zero roughness checkpoint")
        if previous is not None and item.elapsed_min <= previous:
            raise DomainError(409, "Checkpoints must follow that batch's latest drum minute")
        last[item.batch_id] = item.elapsed_min
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO roughness_checkpoints(run_id,batch_id,elapsed_min,ra_um) VALUES (%s,%s,%s,%s)",
            [(run_id, row.batch_id, row.elapsed_min, row.ra_um) for row in body],
        )
    return conn.execute(
        "UPDATE polish_runs SET revision=revision+1 WHERE id=%s RETURNING id, revision", (run_id,),
    ).fetchone()


def recent_features(conn, run_id):
    return conn.execute(
        "SELECT b.id AS batch_id,b.family,b.recipe,b.mass_kg,b.target_ra_um, r.load_kg, "
        "base.ra_um AS initial_ra, latest.ra_um, latest.elapsed_min FROM run_batches x "
        "JOIN shell_batches b ON b.id=x.batch_id JOIN polish_runs r ON r.id=x.run_id "
        "LEFT JOIN roughness_checkpoints base ON base.run_id=x.run_id AND base.batch_id=x.batch_id AND base.elapsed_min=0 "
        "LEFT JOIN LATERAL (SELECT ra_um,elapsed_min FROM roughness_checkpoints WHERE run_id=x.run_id "
        "AND batch_id=x.batch_id ORDER BY elapsed_min DESC LIMIT 1) latest ON true WHERE x.run_id=%s ORDER BY b.id",
        (run_id,),
    ).fetchall()
