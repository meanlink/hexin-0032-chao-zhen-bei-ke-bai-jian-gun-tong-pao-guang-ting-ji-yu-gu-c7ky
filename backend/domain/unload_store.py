from core.errors import DomainError


def get(conn, review_id):
    entry = conn.execute("SELECT * FROM unload_reviews WHERE id=%s", (review_id,)).fetchone()
    if entry is None:
        raise DomainError(404, "Unload review not found")
    return entry


def samples(conn, review_id):
    return conn.execute(
        "SELECT s.batch_id,s.spot,s.ra_um,b.target_ra_um,s.ra_um<=b.target_ra_um AS passes "
        "FROM unload_spots s JOIN shell_batches b ON b.id=s.batch_id WHERE s.review_id=%s "
        "ORDER BY b.code,s.spot",
        (review_id,),
    ).fetchall()


def prior_floor(conn, run_id):
    row = conn.execute(
        "SELECT max(progress_floor_min) AS minute FROM unload_reviews WHERE run_id=%s AND state='failed'", (run_id,),
    ).fetchone()
    return row["minute"]


def record(conn, run_id, review_id, sample_rows):
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO unload_spots(review_id,run_id,batch_id,spot,ra_um) VALUES (%s,%s,%s,%s,%s)",
            [(review_id, run_id, row.batch_id, row.spot, row.ra_um) for row in sample_rows],
        )
