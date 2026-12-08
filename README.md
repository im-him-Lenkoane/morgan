# M26 Stockvels website – phase one

Public marketing site, product catalogue, location polls, applications and an admin CMS, built from
*M26 Website – Developer Handoff*. Visual style follows masa.org.za (white, red, yellow, black borders,
hard-edge buttons) with an original M26 logo.

## Run it on Windows 11 (VS Code)
1. Install Python 3.10+ (tick "Add to PATH").
2. Double-click `run.bat` (or in the VS Code terminal run it). It creates a virtual environment, installs Flask and starts the site.
3. Open http://127.0.0.1:5000 . Admin is at http://127.0.0.1:5000/admin
4. **First run prints a temporary admin password in the terminal** (login `admin@m26.local`). Change it under *My account*.

## What is built (handoff section → where)
| Spec | Implementation |
|---|---|
| §4 sitemap | All routes: `/ /about /how-it-works /products /products/<slug> /locations /polls /apply /downloads /updates /contact /privacy /terms /login` plus `/sitemap.xml`, `/robots.txt`, custom 404 |
| §3/§5/§6 products | Everything comes from the `product` table. One record feeds cards, detail page and homepage. Admin validates monthly × term = total and total × members = target; an override needs a written reason and is written to the audit log. Seeded with the four products from §5 |
| §7 CMS | Admin → Products (publish, schedule, feature, archive, order, preview), Documents (upload, versions with history, public/member access), FAQs, Locations, Provinces, Updates (draft/schedule/publish/archive), Pages + SEO fields, Settings (homepage hero, banner, section order, contact, footer), Users and roles, Audit log |
| §8 polls | Selection and nomination polls, open/close dates, results mode (hidden / final / live), moderated nominations, one vote per email (stored only as a salted hash), emailed confirmation link, honeypot, maths check and rate limiting, "indicative only" notice |
| §9 applications | Form with declarations and consent record → reference number `M26-YYYY-XXXXXX` → acknowledgement email → admin queue with search, filter, CSV export, status changes with reasons, notes, history, applicant emails. Applicants can check status with reference + email |
| §10/§11 | `/login` shows a controlled "Coming soon" page; no member/learner data exists in phase one |
| §12 roles | super_admin, content_editor, application_officer, poll_admin, finance_officer (placeholder for phase 4) |
| §14 security | CSRF tokens, hashed passwords, TOTP 2FA (required for super_admin and finance_officer when `M26_REQUIRE_MFA=1`), role checks, login rate limits, output escaping, security headers, uploaded files kept outside `/static` and served only through access-checked routes, no card data, no payments |
| §15 | No returns language, no payments, no hard-coded products, no dashboards |

## Configuration (environment variables)
`M26_SECRET` (session/vote-hash key; auto-generated into `instance/secret.key` if unset),
`M26_HTTPS=1` (secure cookies, set in production), `M26_REQUIRE_MFA` (default 1; `run.bat` sets 0 for local dev only),
`M26_SMTP_HOST / PORT / USER / PASS / FROM` (without SMTP, emails are saved to Admin → Outbox so you can test).
Set **Site URL** in Admin → Settings for correct canonical links and sitemap.

## Before going live (not done here, by design)
- Legal review of all wording, privacy notice and terms (the seeded text is marked DRAFT). Spec §21 legal gate applies.
- Replace the placeholder contact details in Settings; confirm brand colours and supply the final logo (`static/img/logo.svg`).
- Host behind HTTPS with a production server (e.g. `waitress` on Windows or `gunicorn` on Linux), not the Flask dev server.
- SMS acknowledgement is not wired (email only): add a provider in `util.send_mail`.
- Move from SQLite to PostgreSQL if the client's hosting requires it (`db.py` holds the plain-SQL schema). Set up encrypted backups of `instance/m26.db` and `instance/private_uploads/`.
- Consent-aware analytics, image compression and a tested restore procedure are deployment tasks.

## Layout
`app.py` public routes · `admin.py` CMS · `db.py` schema + seed · `util.py` helpers · `templates/` · `static/css/m26.css` (theme variables at top)
