def create(conn, item):
    entry = conn.execute(
        "INSERT INTO polishing_trials(reference,family,recipe,mass_kg,load_kg,target_ra_um) "
        "VALUES (%s,%s,%s,%s,%s,%s) RETURNING *",
        (item.reference, item.family, item.recipe, item.mass_kg, item.load_kg, item.target_ra_um),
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


def matching(conn, recipe):
    return conn.execute("SELECT id,family FROM polishing_trials WHERE recipe=%s ORDER BY id DESC LIMIT 512",
                        (recipe,)).fetchall()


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
