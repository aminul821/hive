-- Shared rate-limit counters, so limits survive restarts and cover all workers.
CREATE TABLE IF NOT EXISTS public.rate_limits (
    bucket     VARCHAR(160) PRIMARY KEY,
    hits       INTEGER NOT NULL,
    expires_at DOUBLE PRECISION NOT NULL
);
ALTER TABLE public.rate_limits ENABLE ROW LEVEL SECURITY;
-- When the current owner got the gateway. Older readings stay hidden from them.
ALTER TABLE public.gateways ADD COLUMN IF NOT EXISTS owner_since TIMESTAMP;
