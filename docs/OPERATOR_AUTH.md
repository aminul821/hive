# Operator authentication setup

HoneyChain validates Supabase Auth access tokens server-side by calling
`GET {SUPABASE_URL}/auth/v1/user`. The browser must send the resulting
access token as `Authorization: Bearer <access-token>`. Never put the
Supabase service-role key in frontend code.

## Configure

Set these server environment variables:

- `SUPABASE_URL`: project URL, e.g. `https://PROJECT.supabase.co`
- `SUPABASE_ANON_KEY`: project anon/publishable key (not service-role key)

Apply `migrations/001_user_profiles.sql` in the Supabase SQL Editor. New
Supabase Auth users receive a `viewer` profile automatically. Promote the
first trusted administrator from the SQL Editor:

```sql
update public.user_profiles
set role = 'admin'
where user_id = '<UUID shown for the user in Supabase Auth>';
```

Roles are `admin`, `beekeeper`, and `viewer`. Admin and beekeeper roles
can currently create batches, register bottles, create harvest records, and
run harvest evaluations. Viewer users and unauthenticated callers cannot.
Sensor ingestion remains separately protected by `DEVICE_INGEST_KEY`;
public QR verification and read-only traceability endpoints remain public.

## Client flow

Use Supabase Auth sign-in (email/password or the configured provider) in
the client. Send the returned access token on protected API requests:

```http
Authorization: Bearer <access-token>
```

## Current boundary / follow-up

This first RBAC layer gates write operations by role. It does not yet
implement per-apiary/per-hive ownership, user invitation/admin management
screens, refresh-token handling in the Flask server, or tenant-scoped
record filtering. Do not treat the beekeeper role as tenant isolation
until those ownership checks are implemented. Use Supabase Auth's client
SDK for login and refresh; never store passwords in the Flask database.
