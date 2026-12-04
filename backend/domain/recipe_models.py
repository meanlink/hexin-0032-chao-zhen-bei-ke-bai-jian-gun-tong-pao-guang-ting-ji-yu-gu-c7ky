import pickle
from collections import Counter

from psycopg.types.json import Jsonb

from core.errors import DomainError
from core.jobs import enqueue
from domain import time_forest, trials

TASK = "train_recipe_model"
FAMILIES = ("nacre", "matte")
MIN_TRAINING = 12
MIN_TRAINING_PER_FAMILY = 4
MIN_SEALED_PER_FAMILY = 1
TOLERANCE = 1e-9

PUBLIC_FIELDS = (
    "id,recipe,version,job_id,state,trial_ids,sealed_ids,family_mae,overall_mae,"
    "training_rows,error,submitted_at,decided_at"
)


def _lock(conn, recipe):
    conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"recipe-model:{recipe}",))


def _cohort(conn, recipe, sealed):
    return conn.execute(
        "SELECT id,family FROM polishing_trials WHERE recipe=%s AND sealed=%s ORDER BY id",
        (recipe, sealed),
    ).fetchall()


def _result(row):
    return {
        "model_id": row["id"],
        "recipe": row["recipe"],
        "version": row["version"],
        "state": row["state"],
        "family_mae": row["family_mae"],
        "overall_mae": row["overall_mae"],
    }


def submit(conn, recipe):
    _lock(conn, recipe)
    trainable = _cohort(conn, recipe, sealed=False)
    counts = Counter(row["family"] for row in trainable)
    if len(trainable) < MIN_TRAINING or any(counts[family] < MIN_TRAINING_PER_FAMILY for family in FAMILIES):
        raise DomainError(409, "Training needs twelve unsealed trials with at least four per shell family")
    sealed = _cohort(conn, recipe, sealed=True)
    sealed_counts = Counter(row["family"] for row in sealed)
    if any(sealed_counts[family] < MIN_SEALED_PER_FAMILY for family in FAMILIES):
        raise DomainError(409, "Each shell family needs sealed pilot curves reserved for acceptance")
    version = conn.execute(
        "SELECT COALESCE(MAX(version),0)+1 AS next FROM recipe_models WHERE recipe=%s", (recipe,),
    ).fetchone()["next"]
    job = enqueue(conn, TASK, {"recipe": recipe, "version": version})
    return conn.execute(
        f"INSERT INTO recipe_models(recipe,version,job_id,trial_ids,sealed_ids) VALUES (%s,%s,%s,%s,%s) "
        f"RETURNING {PUBLIC_FIELDS}",
        (recipe, version, job["id"], [row["id"] for row in trainable], [row["id"] for row in sealed]),
    ).fetchone()


def execute(conn, recipe, version):
    _lock(conn, recipe)
    row = conn.execute(
        "SELECT * FROM recipe_models WHERE recipe=%s AND version=%s FOR UPDATE", (recipe, version),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Model version not found")
    if row["state"] != "training":
        return _result(row)
    try:
        training = trials.training_rows(conn, row["trial_ids"])
        sealed = trials.training_rows(conn, row["sealed_ids"])
        if not training or not sealed:
            raise DomainError(422, "Snapshotted curves no longer provide usable samples")
        model = time_forest.fit_model(training)
        candidate = time_forest.family_mae(model, sealed)
        if any(family not in candidate for family in FAMILIES):
            raise DomainError(422, "Sealed curves must cover every shell family")
    except DomainError as exc:
        failed = conn.execute(
            f"UPDATE recipe_models SET state='failed',error=%s,decided_at=now() WHERE id=%s "
            f"RETURNING {PUBLIC_FIELDS}",
            (exc.detail, row["id"]),
        ).fetchone()
        return _result(failed)

    counts = Counter(sample["family"] for sample in sealed)
    overall = sum(candidate[family] * counts[family] for family in candidate) / len(sealed)
    active = conn.execute(
        "SELECT * FROM recipe_models WHERE recipe=%s AND state='active'", (recipe,),
    ).fetchone()
    state = "active"
    if active is not None:
        if active["version"] > row["version"]:
            state = "superseded"
        else:
            incumbent = time_forest.family_mae(load_model(active), sealed)
            if any(candidate[family] > incumbent[family] + TOLERANCE for family in candidate):
                state = "rejected"
    if state == "active" and active is not None:
        conn.execute("UPDATE recipe_models SET state='retired' WHERE id=%s", (active["id"],))
    done = conn.execute(
        f"UPDATE recipe_models SET state=%s,model_blob=%s,family_mae=%s,overall_mae=%s,training_rows=%s,"
        f"decided_at=now() WHERE id=%s RETURNING {PUBLIC_FIELDS}",
        (state, pickle.dumps(model), Jsonb(candidate), overall, len(training), row["id"]),
    ).fetchone()
    return _result(done)


def load_model(row):
    return pickle.loads(row["model_blob"])


def active_for(conn, recipe):
    return conn.execute(
        "SELECT * FROM recipe_models WHERE recipe=%s AND state='active'", (recipe,),
    ).fetchone()


def get(conn, model_id):
    row = conn.execute("SELECT * FROM recipe_models WHERE id=%s", (model_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Model version not found")
    return row


def listing(conn, recipe):
    return conn.execute(
        f"SELECT {PUBLIC_FIELDS} FROM recipe_models WHERE recipe=%s ORDER BY version DESC", (recipe,),
    ).fetchall()


def detail(conn, recipe, version):
    row = conn.execute(
        f"SELECT {PUBLIC_FIELDS} FROM recipe_models WHERE recipe=%s AND version=%s", (recipe, version),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Model version not found")
    return row
