-- Apply once in the Supabase SQL Editor.
-- New Auth users receive the least-privileged viewer role.
create table if not exists public.user_profiles (
    user_id uuid primary key references auth.users(id) on delete cascade,
    display_name text not null default '',
    role text not null default 'viewer'
        check (role in ('admin', 'beekeeper', 'viewer')),
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

alter table public.user_profiles enable row level security;

-- The Flask server uses its database connection for profile reads.
-- Do not add public/anon policies that expose or mutate role assignments.
revoke all on public.user_profiles from anon, authenticated;

create or replace function public.create_hivetrust_profile()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    insert into public.user_profiles (user_id, display_name)
    values (
        new.id,
        coalesce(new.raw_user_meta_data ->> 'display_name', '')
    )
    on conflict (user_id) do nothing;
    return new;
end;
$$;

drop trigger if exists on_auth_user_created_hivetrust on auth.users;
create trigger on_auth_user_created_hivetrust
after insert on auth.users
for each row execute procedure public.create_hivetrust_profile();

-- After creating your first Supabase Auth user, promote that user manually:
-- update public.user_profiles set role = 'admin' where user_id = '<AUTH-USER-UUID>';
