# Morgan26 website: developer guide

## Purpose
Public site and admin area for Morgan26 (Pty) Ltd, a residential property development and management company. Live at morgan26.co.za.
"Portfolio" holds developments. "Projects" holds non-core programmes (for example MASA).

## Stack
- Static HTML, CSS and plain JavaScript. No framework, bundler or build step.
- Vercel serves the files from the repository root and deploys on each commit.
- Supabase provides Postgres, Auth and Storage. The browser calls it directly.
- supabase-js 2.45.4 from jsDelivr. Inter Tight from Google Fonts.

## Architecture
Browser -> Vercel CDN (files)
Browser -> Supabase (data, login, pictures), protected by Row Level Security (RLS)

There is no server of our own, so **the database rules are the security boundary**. Hiding a button is not protection.

## Files
| File | Role |
|---|---|
| `*.html` | Small shells. `data-page` on `<body>` selects what is rendered |
| `config.js` | Supabase URL and publishable key |
| `common.js` | Database client, `el()` DOM helper, `safeUrl()` |
| `app.js`, `style.css` | Public site |
| `admin.js`, `admin.css` | Admin area (`/admin`) |
| `vercel.json` | Clean URLs, security headers, blocks `.md` and `.sql` |
| `placeholder.svg`, `logo.png` | Images |
| `schema.sql`, `update.sql`, `hardening.sql` | Database history, run in that order |

## Data model
- `items`: all content. `kind` is portfolio, project, service, staff, career, page or faq. Pages are found by `slug` (home, about, contact, terms, privacy). For staff, `title` is the name and `category` the role.
- `enquiries`: contact form messages.
- `admins`: who may manage content, plus `full_name` and `job_title`.
- Storage bucket `images`: public read, admin write, JPG/PNG/WebP, 5 MB.

## Access rules
| Who | items | enquiries | admins | images |
|---|---|---|---|---|
| Visitor | read published | insert only | none | view |
| Admin | full | read, delete | own row: read, edit name and title | full |

`is_admin()` checks the signed-in user against `admins`. Admins are added by SQL only.

## Request flow
- Public: `app.js` loads published items once, caches them in `sessionStorage` for 60 seconds, then renders. Detail pages use `/item?id=<uuid>`.
- Admin: log in, `is_admin()`, then load items and enquiries. Automatic logout after 30 idle minutes. Pictures are resized to 1600 px WebP before upload.

## Rules for contributors
- Never put a secret or `service_role` key in this repository.
- Add text with `el()` or text nodes. Do not use `innerHTML`.
- The Content Security Policy blocks inline scripts and style attributes. Add any new external host to `vercel.json`.
- New tables need RLS, policies and explicit grants.
- Add database changes as a new `.sql` file; do not edit ones already run.
- A new content kind needs: the database check constraint, `KINDS` in `admin.js`, and rendering in `app.js`.
- Design: black, white and greys; no emojis or gradients.
- Internal links have no `.html`.

## Working locally
Use a server with clean URL support (`vercel dev`). Use a separate Supabase project for testing.

## Testing after a change
1. Home, list pages, a detail page and the menu load without console errors.
2. Contact form sends and appears in admin.
3. Admin can add, edit, hide and delete an entry with a picture.
4. Signed out, hidden items and enquiries cannot be read.

## Known limits and next steps
- No automated tests, load test or independent security review yet.
- No two-factor login for site admins; adding Supabase TOTP is the next priority.
- The enquiry limit reduces floods but is no substitute for a CAPTCHA.
- The CDN script has no integrity hash; self-hosting it would remove that risk.
- Replaced or deleted pictures are removed on a best-effort basis.
- Capacity and backups depend on the Vercel and Supabase plans.
