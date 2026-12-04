CREATE TABLE drums (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code text NOT NULL UNIQUE,
    capacity_kg double precision NOT NULL CHECK (capacity_kg BETWEEN 1 AND 100)
);

CREATE TABLE shell_batches (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code text NOT NULL UNIQUE,
    family text NOT NULL CHECK (family IN ('nacre', 'matte')),
    recipe text NOT NULL CHECK (recipe IN ('fine', 'medium')),
    mass_kg double precision NOT NULL CHECK (mass_kg BETWEEN 0.1 AND 100),
    target_ra_um double precision NOT NULL CHECK (target_ra_um BETWEEN 0.2 AND 8),
    state text NOT NULL DEFAULT 'waiting' CHECK (state IN ('waiting', 'loaded', 'released'))
);
