from core.errors import DomainError


def create(conn, item):
    entry = conn.execute(
        "INSERT INTO polishing_trials(reference,family,recipe,mass_kg,load_kg,target_ra_um,sealed) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (item.reference, item.family, item.recipe, item.mass_kg, item.load_kg, item.target_ra_um, item.sealed),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO trial_curve_points(trial_id,elapsed_min,ra_um) VALUES (%s,%s,%s)",
            [(entry["id"], point.elapsed_min, point.ra_um) for point in item.points],
        )
    return {**entry, "points": len(item.points)}


def listing(conn):
    return conn.execute(
        "SELECT t.*, count(p.trial_id) AS points, max(p.elapsed_min) AS finished_min FROM polishing_trials t "
        "JOIN trial_curve_points p ON p.trial_id=t.id GROUP BY t.id ORDER BY t.id DESC LIMIT 100",
    ).fetchall()


def seal(conn, trial_id):
    row = conn.execute("SELECT * FROM polishing_trials WHERE id=%s FOR UPDATE", (trial_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Pilot trial not found")
    trained = conn.execute(
        "SELECT 1 FROM recipe_models WHERE state IN ('training','active') AND %s=ANY(trial_ids) LIMIT 1",
        (trial_id,),
    ).fetchone()
    if trained is not None:
        raise DomainError(409, "Trial already trained into a pending or active model and cannot be sealed")
    return conn.execute("UPDATE polishing_trials SET sealed=true WHERE id=%s RETURNING *", (trial_id,)).fetchone()


def training_rows(conn, ids):
    raw = conn.execute(
        "SELECT t.*, p.elapsed_min,p.ra_um FROM polishing_trials t JOIN trial_curve_points p ON p.trial_id=t.id "
        "WHERE t.id=ANY(%s) ORDER BY t.id,p.elapsed_min",
        (ids,),
    ).fetchall()
    groups = {}
    for row in raw:
        groups.setdefault(row["id"], []).append(row)

    features = []
    for rows in groups.values():
        start, end = rows[0], rows[-1]
        for row in rows[1:-1]:
            features.append({
                **row,
                "initial_ra": start["ra_um"],
                "remaining_min": end["elapsed_min"] - row["elapsed_min"],
            })
    return features
