-- Record ownership. Existing rows remain NULL and are visible only to admins.
ALTER TABLE batches ADD COLUMN IF NOT EXISTS owner_id UUID NULL REFERENCES user_profiles(user_id);
ALTER TABLE gateways ADD COLUMN IF NOT EXISTS owner_id UUID NULL REFERENCES user_profiles(user_id);
ALTER TABLE harvest_records ADD COLUMN IF NOT EXISTS owner_id UUID NULL REFERENCES user_profiles(user_id);
CREATE INDEX IF NOT EXISTS ix_batches_owner_id ON batches(owner_id);
CREATE INDEX IF NOT EXISTS ix_gateways_owner_id ON gateways(owner_id);
CREATE INDEX IF NOT EXISTS ix_harvest_records_owner_id ON harvest_records(owner_id);
