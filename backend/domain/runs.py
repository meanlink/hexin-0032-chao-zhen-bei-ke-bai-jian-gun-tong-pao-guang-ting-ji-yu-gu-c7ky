import math

from core.errors import DomainError

from domain import batches


def get(conn, run_id, *, lock=False):
    query = "SELECT * FROM polish_runs WHERE id=%s" + (" FOR UPDATE" if lock else "")
    row = conn.execute(query, (run_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Polishing run not found")
    return row


def require(run, state):
    if run["state"] != state:
        raise DomainError(409, f"This operation requires a {state} run")


def start(conn, drum_id, batch_ids, operator):
    drum = conn.execute("SELECT * FROM drums WHERE id=%s FOR UPDATE", (drum_id,)).fetchone()
    if drum is None:
        raise DomainError(404, "Drum not found")
    if conn.execute(
        "SELECT id FROM polish_runs WHERE drum_id=%s AND state<>'unloaded'", (drum_id,),
    ).fetchone():
        raise DomainError(409, "The drum already has an active polishing run")
    loaded = batches.waiting_locked(conn, batch_ids)
    recipes = {batch["recipe"] for batch in loaded}
    if len(recipes) != 1:
        raise DomainError(409, "Shell batches using different media recipes cannot share a drum")
    mass = round(math.fsum(row["mass_kg"] for row in loaded), 8)
    if mass > drum["capacity_kg"]:
        raise DomainError(409, "Combined batch mass exceeds the drum rating")
    run = conn.execute(
        "INSERT INTO polish_runs(drum_id,operator_id,load_kg,recipe) VALUES (%s,%s,%s,%s) RETURNING *",
        (drum_id, operator, mass, recipes.pop()),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO run_batches(run_id,batch_id) VALUES (%s,%s)",
                           [(run["id"], batch_id) for batch_id in batch_ids])
    conn.execute("UPDATE shell_batches SET state='loaded' WHERE id=ANY(%s)", (batch_ids,))
    return run


def detail(conn, run_id):
    run = get(conn, run_id, lock=True)
    return {**run, "batches": batches.for_run(conn, run_id)}
