from core.errors import DomainError


def listing(conn):
    return conn.execute("SELECT * FROM shell_batches ORDER BY code").fetchall()


def register(conn, batch):
    return conn.execute(
        "INSERT INTO shell_batches(code,family,recipe,mass_kg,target_ra_um) VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (batch.code, batch.family, batch.recipe, batch.mass_kg, batch.target_ra_um),
    ).fetchone()


def waiting_locked(conn, batch_ids):
    batches = conn.execute("SELECT * FROM shell_batches WHERE id=ANY(%s) ORDER BY id FOR UPDATE", (batch_ids,)).fetchall()
    if len(batches) != len(batch_ids):
        raise DomainError(404, "At least one shell batch is missing")
    if any(batch["state"] != "waiting" for batch in batches):
        raise DomainError(409, "A shell batch has already been loaded or released")
    return batches


def for_run(conn, run_id):
    return conn.execute(
        "SELECT b.* FROM shell_batches b JOIN run_batches r ON r.batch_id=b.id WHERE r.run_id=%s ORDER BY b.code",
        (run_id,),
    ).fetchall()
