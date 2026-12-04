CREATE TABLE polish_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    drum_id bigint NOT NULL REFERENCES drums(id),
    operator_id bigint NOT NULL REFERENCES users(id),
    load_kg double precision NOT NULL CHECK (load_kg > 0),
    recipe text NOT NULL CHECK (recipe IN ('fine', 'medium')),
    revision integer NOT NULL DEFAULT 0 CHECK (revision >= 0),
    state text NOT NULL DEFAULT 'polishing' CHECK (state IN ('polishing', 'unload_review', 'unloaded')),
    opened_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_live_run_per_drum ON polish_runs(drum_id) WHERE state <> 'unloaded';

CREATE TABLE run_batches (
    run_id bigint NOT NULL REFERENCES polish_runs(id),
    batch_id bigint NOT NULL REFERENCES shell_batches(id),
    PRIMARY KEY (run_id, batch_id)
);

CREATE TABLE roughness_checkpoints (
    run_id bigint NOT NULL,
    batch_id bigint NOT NULL,
    elapsed_min integer NOT NULL CHECK (elapsed_min BETWEEN 0 AND 720),
    ra_um double precision NOT NULL CHECK (ra_um BETWEEN 0.1 AND 30),
    PRIMARY KEY (run_id, batch_id, elapsed_min),
    FOREIGN KEY (run_id, batch_id) REFERENCES run_batches(run_id, batch_id)
);
