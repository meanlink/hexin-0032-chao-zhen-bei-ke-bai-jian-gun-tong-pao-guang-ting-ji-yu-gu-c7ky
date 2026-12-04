CREATE TABLE unload_reviews (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id bigint NOT NULL REFERENCES polish_runs(id),
    forecast_id bigint NOT NULL UNIQUE,
    opened_by bigint NOT NULL REFERENCES users(id),
    progress_floor_min integer NOT NULL CHECK (progress_floor_min >= 0),
    state text NOT NULL DEFAULT 'awaiting_samples' CHECK (state IN ('awaiting_samples', 'failed', 'passed')),
    decided_by bigint REFERENCES users(id),
    decided_at timestamptz,
    FOREIGN KEY (forecast_id, run_id) REFERENCES polishing_forecasts(id, run_id),
    UNIQUE (id, run_id),
    CHECK ((state = 'awaiting_samples') = (decided_by IS NULL AND decided_at IS NULL))
);

CREATE TABLE unload_spots (
    review_id bigint NOT NULL,
    run_id bigint NOT NULL,
    batch_id bigint NOT NULL,
    spot text NOT NULL CHECK (spot IN ('face', 'rim', 'back')),
    ra_um double precision NOT NULL CHECK (ra_um BETWEEN 0.1 AND 30),
    PRIMARY KEY (review_id, batch_id, spot),
    FOREIGN KEY (review_id, run_id) REFERENCES unload_reviews(id, run_id),
    FOREIGN KEY (run_id, batch_id) REFERENCES run_batches(run_id, batch_id)
);
