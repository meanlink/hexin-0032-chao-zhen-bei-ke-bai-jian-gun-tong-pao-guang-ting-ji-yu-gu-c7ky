ALTER TABLE polishing_trials ADD COLUMN sealed boolean NOT NULL DEFAULT false;

CREATE TABLE recipe_models (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recipe text NOT NULL CHECK (recipe IN ('fine', 'medium')),
    version integer NOT NULL CHECK (version >= 1),
    job_id bigint NOT NULL UNIQUE REFERENCES jobs(id),
    state text NOT NULL DEFAULT 'training'
        CHECK (state IN ('training', 'active', 'retired', 'rejected', 'superseded', 'failed')),
    trial_ids bigint[] NOT NULL CHECK (cardinality(trial_ids) >= 12),
    sealed_ids bigint[] NOT NULL CHECK (cardinality(sealed_ids) >= 2),
    model_blob bytea,
    family_mae jsonb,
    overall_mae double precision CHECK (overall_mae >= 0),
    training_rows integer CHECK (training_rows > 0),
    error text,
    submitted_at timestamptz NOT NULL DEFAULT now(),
    decided_at timestamptz,
    UNIQUE (recipe, version),
    CHECK ((state = 'training') = (decided_at IS NULL))
);
CREATE UNIQUE INDEX one_active_model_per_recipe ON recipe_models(recipe) WHERE state = 'active';

DELETE FROM polishing_forecasts WHERE state = 'queued';
DELETE FROM jobs WHERE status = 'queued' AND kind = 'polish_remaining_time';
ALTER TABLE polishing_forecasts
    ADD COLUMN model_id bigint REFERENCES recipe_models(id),
    ADD COLUMN model_version integer CHECK (model_version >= 1);
ALTER TABLE polishing_forecasts RENAME COLUMN holdout_mae_minutes TO sealed_mae_minutes;
