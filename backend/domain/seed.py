from domain.inputs import TrialInput
from domain.trials import create


def seed(conn):
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO drums(code,capacity_kg) VALUES (%s,%s) ON CONFLICT (code) DO NOTHING",
            [("DR-08", 8), ("DR-04", 4)],
        )
        cursor.executemany(
            "INSERT INTO shell_batches(code,family,recipe,mass_kg,target_ra_um) "
            "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (code) DO NOTHING",
            [
                ("SH-17A", "nacre", "fine", 3.2, 1.3),
                ("SH-17B", "matte", "fine", 2.1, 1.5),
                ("SH-17C", "nacre", "medium", 3, 1.7),
                ("SH-17D", "matte", "fine", 4.7, 1.4),
            ],
        )

    for i in range(36):
        reference = f"PILOT-SH-{i + 1:03d}"
        if conn.execute("SELECT id FROM polishing_trials WHERE reference=%s", (reference,)).fetchone():
            continue
        finish = 30 + (i % 5) * 10
        target = 1 + 0.1 * (i % 7)
        base = 4.4 + (i % 6) * 0.4
        points = [
            {"elapsed_min": t, "ra_um": round(target - 0.05 + (base - target + 0.05) * (1 - t / finish), 3)}
            for t in range(0, finish + 1, 10)
        ]
        create(conn, TrialInput(
            reference=reference,
            family="nacre" if i % 2 == 0 else "matte",
            recipe="medium" if i >= 24 else "fine",
            mass_kg=1.4 + (i % 8) * 0.32, load_kg=4.5 + (i % 9) * 0.31,
            target_ra_um=target, points=points,
        ))
