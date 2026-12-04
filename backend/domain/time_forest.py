import math

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

FOREST_SEED = 32


def encode(row):
    return [
        row["family"] == "nacre", row["mass_kg"], row["load_kg"],
        row["target_ra_um"], row["elapsed_min"], row["initial_ra"], row["ra_um"],
        (row["initial_ra"] - row["ra_um"]) / row["elapsed_min"],
    ]


def fit_model(rows):
    forest = RandomForestRegressor(n_estimators=96, min_samples_leaf=2, random_state=FOREST_SEED, n_jobs=1)
    return forest.fit([encode(row) for row in rows], [row["remaining_min"] for row in rows])


def forecast(training, live):
    ids = sorted({row["id"] for row in training})
    holdout_ids = set(ids[::4])
    fit_rows = [row for row in training if row["id"] not in holdout_ids]
    check_rows = [row for row in training if row["id"] in holdout_ids]
    audit_model = fit_model(fit_rows)
    mae = float(mean_absolute_error(
        [row["remaining_min"] for row in check_rows], audit_model.predict([encode(row) for row in check_rows]),
    ))

    packed_model = fit_model(training)
    packed = packed_model.predict([encode(row) for row in live])
    estimates = [
        (row["batch_id"], row["elapsed_min"], 0 if row["ra_um"] <= row["target_ra_um"] else max(1, math.ceil(minutes)))
        for row, minutes in zip(live, packed, strict=True)
    ]
    return mae, estimates
