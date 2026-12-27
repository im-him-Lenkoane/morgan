-- Run once in the Supabase SQL Editor.
create table public.admins (user_id uuid primary key references auth.users on delete cascade);
alter table public.admins enable row level security;

create function public.is_admin() returns boolean language sql stable security definer set search_path = ''
as $$ select exists (select 1 from public.admins where user_id = auth.uid()) $$;
grant execute on function public.is_admin() to anon, authenticated;

create table public.items (
  id uuid primary key default gen_random_uuid(),
  kind text not null check (kind in ('portfolio','project','service','staff','career','page')),
  slug text unique,
  title text not null check (char_length(title) between 1 and 150),
  category text not null default '',
  summary text not null default '',
  body text not null default '' check (char_length(body) <= 10000),
  image_url text,
  visit_url text not null default '' check (visit_url = '' or visit_url like 'https://%'),
  sort int not null default 0,
  published boolean not null default true
);
create table public.enquiries (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 1 and 100),
  contact text not null check (char_length(contact) between 3 and 150),
  message text not null check (char_length(message) between 1 and 2000),
  consent boolean not null check (consent),
  created_at timestamptz not null default now()
);
alter table public.items enable row level security;
alter table public.enquiries enable row level security;

grant select on public.items to anon, authenticated;
grant insert, update, delete on public.items to authenticated;
grant insert on public.enquiries to anon, authenticated;
grant select, delete on public.enquiries to authenticated;

create policy "read published" on public.items for select using (published or public.is_admin());
create policy "admin add" on public.items for insert to authenticated with check (public.is_admin());
create policy "admin edit" on public.items for update to authenticated using (public.is_admin()) with check (public.is_admin());
create policy "admin delete" on public.items for delete to authenticated using (public.is_admin());
create policy "send enquiry" on public.enquiries for insert to anon, authenticated with check (consent);
create policy "admin read" on public.enquiries for select to authenticated using (public.is_admin());
create policy "admin remove" on public.enquiries for delete to authenticated using (public.is_admin());

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('images', 'images', true, 5242880, array['image/jpeg','image/png','image/webp']);
create policy "admin images" on storage.objects for all to authenticated
using (bucket_id = 'images' and public.is_admin()) with check (bucket_id = 'images' and public.is_admin());

insert into public.items (kind, slug, title, body) values
('page','home','Residential property, from ground to management','We develop and manage places to live.'),
('page','about','About Morgan26','Morgan26 (Pty) Ltd is a property development and management company specialising in residential properties.'),
('page','contact','Contact us','Email: [TO ADD]
Phone: [TO ADD]
Address: [TO ADD]'),
('page','terms','Terms of use','[To be drafted and checked by an attorney before launch.]'),
('page','privacy','Privacy notice','[POPIA privacy notice to be checked by an attorney before launch.]');

insert into public.items (kind, title, category, summary, visit_url) values
('portfolio','Bright1K','In planning','A residential development owned by Morgan26.',''),
('portfolio','Kopano Residential','In planning','Residential units to be sold to stokvels.',''),
('project','MASA','Men of Applied Sciences and Arts','A Morgan26 programme.','https://masa.org.za'),
('service','Building planning','Property development','',''),
('service','Construction','Property development','',''),
('service','Finishing','Property development','',''),
('service','Furnishing','Property development','',''),
('service','Building management','Property management','Caretaking, electricity, water, sanitation and waste management.',''),
('service','Residential property management','Property management','Rent collection and care of residential buildings.',''),
('service','Student accommodation management','Property management','Management of student residences.',''),
('staff','Name to be added','Property Development Department Manager','',''),
('staff','Name to be added','Property Management Department Manager','',''),
('staff','Name to be added','Property Manager','',''),
('staff','Name to be added','Construction Consultant','',''),
('staff','Name to be added','Drafting Team','','');
