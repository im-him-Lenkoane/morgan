-- Run once in the Supabase SQL Editor. Keeps existing data.
alter table public.admins
  add column if not exists full_name text not null default '' check (char_length(full_name) <= 80),
  add column if not exists job_title text not null default '' check (char_length(job_title) <= 80);

revoke all on public.admins from anon, authenticated;
grant select on public.admins to authenticated;
grant update (full_name, job_title) on public.admins to authenticated;
create policy "own profile read" on public.admins for select to authenticated using (user_id = auth.uid());
create policy "own profile edit" on public.admins for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());

-- Contact form flood limit: 3 per contact and 100 in total per hour.
create index if not exists enquiries_created on public.enquiries (created_at);
create function public.limit_enquiries() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  new.created_at := now();
  if (select count(*) from public.enquiries where created_at > now() - interval '1 hour') >= 100
     or (select count(*) from public.enquiries where contact = new.contact and created_at > now() - interval '1 hour') >= 3 then
    raise exception 'Too many enquiries. Please try again later.';
  end if;
  return new;
end $$;
revoke execute on function public.limit_enquiries() from public, anon, authenticated;
create trigger enquiries_limit before insert on public.enquiries for each row execute function public.limit_enquiries();
