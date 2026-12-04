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


def family_mae(model, rows):
    scores = {}
    for family in sorted({row["family"] for row in rows}):
        group = [row for row in rows if row["family"] == family]
        scores[family] = float(mean_absolute_error(
            [row["remaining_min"] for row in group], model.predict([encode(row) for row in group]),
        ))
    return scores


def predict(model, live):
    minutes = model.predict([encode(row) for row in live])
    return [
        (
            row["batch_id"], row["elapsed_min"],
            0 if row["ra_um"] <= row["target_ra_um"] else max(1, math.ceil(estimate)),
        )
        for row, estimate in zip(live, minutes, strict=True)
    ]
