CREATE TABLE polishing_trials (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    reference text NOT NULL UNIQUE,
    family text NOT NULL CHECK (family IN ('nacre', 'matte')),
    recipe text NOT NULL CHECK (recipe IN ('fine', 'medium')),
    mass_kg double precision NOT NULL CHECK (mass_kg BETWEEN 0.1 AND 100),
    load_kg double precision NOT NULL CHECK (load_kg BETWEEN mass_kg AND 100),
    target_ra_um double precision NOT NULL CHECK (target_ra_um BETWEEN 0.2 AND 8)
);
CREATE TABLE trial_curve_points (
    trial_id bigint NOT NULL REFERENCES polishing_trials(id),
    elapsed_min integer NOT NULL CHECK (elapsed_min BETWEEN 0 AND 720),
    ra_um double precision NOT NULL CHECK (ra_um BETWEEN 0.1 AND 30),
    PRIMARY KEY (trial_id, elapsed_min)
);

CREATE TABLE polishing_forecasts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id bigint NOT NULL REFERENCES polish_runs(id),
    revision integer NOT NULL CHECK (revision >= 0),
    job_id bigint NOT NULL UNIQUE REFERENCES jobs(id),
    trial_ids bigint[] NOT NULL CHECK (cardinality(trial_ids) >= 12),
    state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued', 'estimated', 'stale')),
    holdout_mae_minutes double precision CHECK (holdout_mae_minutes >= 0),
    checkpoint_total integer CHECK (checkpoint_total > 0),
    stop_at_elapsed_min integer CHECK (stop_at_elapsed_min >= 0),
    UNIQUE (run_id, revision),
    UNIQUE (id, run_id)
);

CREATE TABLE batch_forecasts (
    forecast_id bigint NOT NULL,
    run_id bigint NOT NULL,
    batch_id bigint NOT NULL,
    checkpoint_min integer NOT NULL,
    remaining_minutes integer NOT NULL CHECK (remaining_minutes >= 0),
    PRIMARY KEY (forecast_id, batch_id),
    FOREIGN KEY (forecast_id, run_id) REFERENCES polishing_forecasts(id, run_id),
    FOREIGN KEY (run_id, batch_id, checkpoint_min)
        REFERENCES roughness_checkpoints(run_id, batch_id, elapsed_min)
);
