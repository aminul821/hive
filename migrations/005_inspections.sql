CREATE TABLE IF NOT EXISTS public.inspections (
    id         SERIAL PRIMARY KEY,
    hive       VARCHAR(20) NOT NULL,
    owner_id   VARCHAR(36) NOT NULL,
    health     VARCHAR(10) NOT NULL,
    bee_frames DOUBLE PRECISION,
    harvest_kg DOUBLE PRECISION,
    notes      VARCHAR(500),
    created_at DOUBLE PRECISION NOT NULL
);
-- No policies: only the backend (direct database connection) can read this.
ALTER TABLE public.inspections ENABLE ROW LEVEL SECURITY;
