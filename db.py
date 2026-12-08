"""Database schema + first-run seed. SQLite for easy local use; the schema is plain SQL
and ports directly to PostgreSQL (swap INTEGER PRIMARY KEY for SERIAL, etc.)."""
import os, secrets, sqlite3
from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS admin_user(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT,
  password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'content_editor', active INTEGER DEFAULT 1,
  totp_secret TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS setting(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS page(id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL, body TEXT,
  meta_description TEXT, canonical TEXT, social_image TEXT, noindex INTEGER DEFAULT 0, published INTEGER DEFAULT 1,
  updated TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS province(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, sort_order INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS product(id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, name TEXT NOT NULL, category TEXT,
  summary TEXT, description TEXT, purpose TEXT, target_participant TEXT, operation TEXT,
  members INTEGER, monthly INTEGER, term INTEGER DEFAULT 12, total_pp INTEGER, group_target INTEGER, override_reason TEXT,
  use_of_funds TEXT, status TEXT DEFAULT 'planning', app_open TEXT, app_close TEXT, eligibility TEXT,
  fees_conditions TEXT, risks TEXT, contact_route TEXT, related TEXT, meta_description TEXT,
  featured INTEGER DEFAULT 0, sort_order INTEGER DEFAULT 0, published INTEGER DEFAULT 0, publish_at TEXT,
  archived INTEGER DEFAULT 0, updated TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS product_doc(id INTEGER PRIMARY KEY, doc_key TEXT NOT NULL, product_id INTEGER, title TEXT NOT NULL,
  description TEXT, version TEXT DEFAULT '1.0', category TEXT DEFAULT 'Notice', access TEXT DEFAULT 'public',
  filename TEXT, stored_name TEXT, pub_date TEXT, published INTEGER DEFAULT 0, is_current INTEGER DEFAULT 1,
  created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS faq(id INTEGER PRIMARY KEY, product_id INTEGER, question TEXT NOT NULL, answer TEXT,
  sort_order INTEGER DEFAULT 0, published INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS location(id INTEGER PRIMARY KEY, province TEXT NOT NULL, town TEXT NOT NULL, product_id INTEGER,
  project_status TEXT DEFAULT 'Proposed', poll_id INTEGER, notes TEXT, sort_order INTEGER DEFAULT 0, published INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS poll(id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT, province TEXT,
  kind TEXT DEFAULT 'selection', opens TEXT, closes TEXT, results_mode TEXT DEFAULT 'final', status TEXT DEFAULT 'draft',
  rules TEXT);
CREATE TABLE IF NOT EXISTS poll_option(id INTEGER PRIMARY KEY, poll_id INTEGER NOT NULL, label TEXT NOT NULL,
  approved INTEGER DEFAULT 1, sort_order INTEGER DEFAULT 0, nominated_by_hash TEXT);
CREATE TABLE IF NOT EXISTS poll_vote(id INTEGER PRIMARY KEY, poll_id INTEGER NOT NULL, option_id INTEGER NOT NULL,
  voter_hash TEXT NOT NULL, token TEXT, confirmed INTEGER DEFAULT 0, created TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(poll_id, voter_hash));
CREATE TABLE IF NOT EXISTS application(id INTEGER PRIMARY KEY, ref TEXT UNIQUE NOT NULL, full_name TEXT NOT NULL, email TEXT NOT NULL,
  phone TEXT, province TEXT, town TEXT, product_id INTEGER, preferred_location TEXT, message TEXT,
  status TEXT DEFAULT 'New', consent_version TEXT, consent_at TEXT, declarations TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS application_history(id INTEGER PRIMARY KEY, application_id INTEGER NOT NULL, kind TEXT, status TEXT,
  note TEXT, by_user TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS news(id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL, body TEXT,
  status TEXT DEFAULT 'draft', publish_at TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS enquiry(id INTEGER PRIMARY KEY, name TEXT, email TEXT, message TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY, to_addr TEXT, subject TEXT, body TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, user TEXT, action TEXT,
  entity TEXT, entity_id TEXT, detail TEXT);
"""

PROVINCES = ["Eastern Cape", "Free State", "Gauteng", "KwaZulu-Natal", "Limpopo", "Mpumalanga",
             "North West", "Northern Cape", "Western Cape"]

SETTINGS = {
 "site_name": "M26 Stockvels", "site_url": "http://127.0.0.1:5000",
 "tagline": "Community stockvel groups, built together.",
 "hero_title": "Pool together. Build together.",
 "hero_text": "M26 Stockvels are community groups that pool monthly contributions to start and run local business streams. Register your interest, vote for your town and follow each group's progress.",
 "hero_cta1_label": "Register interest", "hero_cta1_url": "/apply",
 "hero_cta2_label": "Browse products", "hero_cta2_url": "/products",
 "banner_text": "Phase one: expressions of interest only. No money is collected on this website.",
 "home_sections": "streams,how,featured,polls,location",
 "contact_email": "info@example.co.za", "contact_phone": "", "contact_address": "",
 "privacy_contact": "privacy@example.co.za", "social_facebook": "", "social_x": "", "social_youtube": "",
 "footer_text": "Proposed contribution structures are subject to legal and financial approval.",
 "member_portal_enabled": "0",
}

HOW = """M26 Stockvels are formed as groups. Each group agrees on a monthly contribution for a fixed 12-month cycle.

## How a group forms
- Choose a product that suits you and register your interest.
- We confirm your application with a reference number.
- When enough people from an area have registered, a group moves to the forming stage.
- Before anyone contributes, written agreements and legal checks must be completed.

## Important notices
- Figures shown on this site are a proposed contribution structure and are not final legal terms.
- Nothing on this website is a promise of returns, dividends, capital recovery, jobs or store openings.
- Approval to proceed is not membership and is not permission to pay any money."""

ABOUT = """M26 is a community programme that helps ordinary people take part in local business streams through stockvel-style groups.

This website explains our products, shows where groups are being proposed, lets communities vote on locations and collects applications.

We do not publish internal governance papers on this site. Official documents for each product are available on its page and on the Downloads page."""

PRIVACY = """DRAFT – to be approved through South African legal review before launch.

## What we collect
Only what we need: your name, contact details, province/town, the product you are interested in and your consent. Poll votes are stored as a one-way hash of your email so we can apply a one-vote rule without keeping your address.

## Why
To process your expression of interest, contact you about it, and run indicative location polls.

## Your rights under POPIA
You may ask to access, correct or delete your information. Contact the privacy contact shown in the footer.

## Retention
Applications are kept only as long as needed for the purpose above and then deleted or anonymised."""

TERMS = """DRAFT – to be approved through South African legal review before launch.

## Nature of this website
This website is a marketing and administration channel. Applications are expressions of interest subject to approval. Approval to proceed is not final membership.

## No money online
This website does not accept contributions or payments.

## No guarantees
Nothing here guarantees returns, dividends, capital recovery, employment or the opening of any store or business. Contribution figures are proposed and may change.

## Polls
Polls are indicative only. They are not a binding promise that the winning location will receive a project."""

PRODUCTS = [
 ("convenience-store-group", "Convenience Store Group", "Retail", 50, 150,
  "A group of 50 pooling toward a community convenience store.",
  "The group pools monthly contributions toward establishing and stocking a convenience store serving the local community.", 1),
 ("specialised-wholesale-group", "Specialised Wholesale Group", "Wholesale", 50, 250,
  "A group of 50 pooling toward a specialised wholesale operation.",
  "The group pools monthly contributions toward a wholesale operation focused on a defined product range supplying local retailers.", 1),
 ("wholesale-to-store-logistics-group", "Wholesale-to-Store Logistics Group", "Logistics", 100, 500,
  "A group of 100 pooling toward last-mile delivery from wholesalers to stores.",
  "The group pools monthly contributions toward vehicles and systems that move stock from wholesalers to stores.", 1),
 ("supplier-to-wholesale-logistics-group", "Supplier-to-Wholesale Logistics Group", "Logistics", 100, 1200,
  "A group of 100 pooling toward bulk transport from suppliers to wholesalers.",
  "The group pools monthly contributions toward bulk freight capacity between suppliers and wholesalers.", 0),
]
RISKS = ("Contributions are not guaranteed to produce any return. The business may take longer than planned, cost more than "
         "planned or not proceed. Figures are a proposed contribution structure only, pending legal and financial approval.")


def seed(conn):
    if conn.execute("SELECT COUNT(*) FROM province").fetchone()[0] == 0:
        conn.executemany("INSERT INTO province(name,sort_order) VALUES(?,?)", [(p, i) for i, p in enumerate(PROVINCES)])
        for k, v in SETTINGS.items():
            conn.execute("INSERT OR IGNORE INTO setting VALUES(?,?)", (k, v))
        for slug, title, body in (("about", "About M26", ABOUT), ("how-it-works", "How it works", HOW),
                                  ("privacy", "Privacy notice", PRIVACY), ("terms", "Terms and disclaimers", TERMS)):
            conn.execute("INSERT INTO page(slug,title,body,meta_description) VALUES(?,?,?,?)", (slug, title, body, title + " – M26 Stockvels"))
        for i, (slug, name, cat, n, m, summ, desc, feat) in enumerate(PRODUCTS):
            conn.execute("""INSERT INTO product(slug,name,category,summary,description,purpose,target_participant,members,monthly,term,
              total_pp,group_target,use_of_funds,status,eligibility,fees_conditions,risks,featured,sort_order,published)
              VALUES(?,?,?,?,?,?,?,?,?,12,?,?,?,?,?,?,?,?,?,1)""",
              (slug, name, cat, summ, desc, desc, "South African adults who want to take part in a community group.", n, m, m * 12, m * 12 * n,
               "Summary of use of funds to be published with the approved budget.", "accepting applications",
               "18 years or older with a valid South African ID. Further criteria to be confirmed.",
               "Any fees and conditions will be set out in the written agreement before anyone contributes.", RISKS, feat, i))
            pid = conn.execute("SELECT id FROM product WHERE slug=?", (slug,)).fetchone()[0]
            conn.execute("INSERT INTO faq(product_id,question,answer) VALUES(?,?,?)",
                         (pid, "Do I pay anything now?", "No. This website only collects expressions of interest. No money is collected online."))
        conn.execute("INSERT INTO faq(product_id,question,answer) VALUES(NULL,?,?)",
                     ("Is this an investment?", "The site describes a proposed community contribution structure. Nothing is guaranteed, and legal terms will be confirmed before anyone contributes."))
        conn.execute("INSERT INTO news(slug,title,body,status) VALUES('welcome','Welcome to the M26 website','We are now taking expressions of interest for the first four products.','published')")
    if conn.execute("SELECT COUNT(*) FROM admin_user").fetchone()[0] == 0:
        pw = secrets.token_urlsafe(10)
        conn.execute("INSERT INTO admin_user(email,name,password_hash,role) VALUES(?,?,?,?)",
                     ("admin@m26.local", "Site administrator", generate_password_hash(pw), "super_admin"))
        print("\n" + "=" * 60 + f"\n FIRST RUN – admin login: admin@m26.local\n Temporary password: {pw}\n Change it after logging in at /admin\n" + "=" * 60 + "\n")
    conn.commit()


def init_db(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    seed(conn)
    conn.close()
