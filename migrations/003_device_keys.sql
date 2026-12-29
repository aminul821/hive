-- Per-device ingest credentials. Only a SHA-256 hash is stored; NULL = revoked.
CREATE TABLE IF NOT EXISTS public.device_keys (
    device_id  VARCHAR(30) PRIMARY KEY REFERENCES public.devices(id) ON DELETE CASCADE,
    key_hash   VARCHAR(64),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- No policies: only the backend (direct database connection) can read this.
ALTER TABLE public.device_keys ENABLE ROW LEVEL SECURITY;
