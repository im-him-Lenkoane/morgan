-- Run once in the Supabase SQL Editor. It adds FAQs; your existing data is kept.
alter table public.items drop constraint items_kind_check;
alter table public.items add constraint items_kind_check
  check (kind in ('portfolio','project','service','staff','career','page','faq'));
insert into public.items (kind, title, body, sort) values
('faq','What does Morgan26 do?','We develop residential property and manage buildings, including student accommodation.',1),
('faq','Who is Kopano Residential for?','Its units are planned for sale to stokvels. Send us an enquiry for details.',2),
('faq','What does building management include?','Caretaking, electricity, rent collection, water, sanitation and waste management.',3);
