import csv, io, os, re, secrets, sqlite3
from datetime import datetime
from functools import wraps
from flask import Blueprint, current_app as A, g, render_template, request, redirect, url_for, flash, session, abort, Response
from werkzeug.security import check_password_hash, generate_password_hash
from util import limited, verify_totp, new_totp_secret, send_mail

bp = Blueprint("admin", __name__, url_prefix="/admin")
ROLES = {"super_admin": {"*"}, "content_editor": {"content"}, "application_officer": {"applications"},
         "poll_admin": {"polls"}, "finance_officer": {"finance"}}
MFA_ROLES = {"super_admin", "finance_officer"}
EXT = {".pdf", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg", ".txt"}
DOC_CATS = ["Notice", "Application form", "Budget", "Agreement template", "Report", "Other"]

def F(name, label, type="text", req=False, opts=None, help=""):
    return dict(name=name, label=label, type=type, req=req, opts=opts, help=help)
def provinces(): return [r["name"] for r in A.q("SELECT name FROM province ORDER BY sort_order")]
def prod_opts(): return [("", "— none —")] + [(r["id"], r["name"]) for r in A.q("SELECT id,name FROM product ORDER BY name")]
def poll_opts(): return [("", "— none —")] + [(r["id"], r["title"]) for r in A.q("SELECT id,title FROM poll ORDER BY id DESC")]
def pollreq_opts(): return [(r["id"], r["title"]) for r in A.q("SELECT id,title FROM poll ORDER BY id DESC")]
def stat(): return __import__("app").STATUSES

ENT = {
 "products": dict(table="product", title="Products", perm="content", order="sort_order,id", cols=["name", "category", "status", "members", "monthly", "published", "featured", "archived"],
   fields=lambda: [F("name", "Name", req=True), F("slug", "URL slug (auto if blank)"), F("category", "Category"), F("summary", "Summary", "textarea"),
     F("description", "Full description", "textarea"), F("purpose", "Purpose", "textarea"), F("target_participant", "Target participant"), F("operation", "Business operation", "textarea"),
     F("members", "Group size (members)", "int"), F("monthly", "Monthly contribution per person (R)", "int"), F("term", "Term (months)", "int"),
     F("total_pp", "Total per person (R) – blank = auto", "int"), F("group_target", "Group target (R) – blank = auto", "int"),
     F("override_reason", "Override explanation (required only if you override a calculated figure)", "textarea"),
     F("use_of_funds", "Use of funds summary", "textarea"), F("status", "Status", "select", opts=stat()),
     F("app_open", "Applications open (YYYY-MM-DD)", "date"), F("app_close", "Applications close (YYYY-MM-DD)", "date"),
     F("eligibility", "Eligibility criteria", "textarea"), F("fees_conditions", "Fees and conditions", "textarea"), F("risks", "Risks and disclaimers", "textarea"),
     F("contact_route", "Contact route"), F("related", "Related product slugs (comma separated)"), F("meta_description", "SEO meta description"),
     F("featured", "Featured on homepage", "bool"), F("sort_order", "Display order (lowest first)", "int"),
     F("published", "Published", "bool"), F("publish_at", "Schedule: publish from (YYYY-MM-DD HH:MM, optional)"), F("archived", "Archived", "bool")]),
 "faqs": dict(table="faq", title="FAQs", perm="content", order="product_id,sort_order,id", deletable=True, cols=["question", "product_id", "published"],
   fields=lambda: [F("product_id", "Product (blank = general FAQ)", "select", opts=prod_opts()), F("question", "Question", req=True),
     F("answer", "Answer", "textarea"), F("sort_order", "Order", "int"), F("published", "Published", "bool")]),
 "locations": dict(table="location", title="Locations & projects", perm="content", order="province,sort_order,town", deletable=True, cols=["province", "town", "project_status", "published"],
   fields=lambda: [F("province", "Province", "select", True, provinces()), F("town", "Town", req=True), F("product_id", "Proposed product", "select", opts=prod_opts()),
     F("project_status", "Project status", "select", opts=["Proposed", "Nominations open", "Poll open", "Under review", "Confirmed", "Paused", "Closed"]),
     F("poll_id", "Linked poll", "select", opts=poll_opts()), F("notes", "Public note", "textarea"), F("sort_order", "Order", "int"), F("published", "Published", "bool")]),
 "provinces": dict(table="province", title="Provinces", perm="content", order="sort_order,name", deletable=True, cols=["name", "sort_order"],
   fields=lambda: [F("name", "Name", req=True), F("sort_order", "Order", "int")]),
 "polls": dict(table="poll", title="Polls", perm="polls", order="id DESC", cols=["title", "kind", "province", "status", "opens", "closes", "results_mode"],
   fields=lambda: [F("title", "Title", req=True), F("description", "Description", "textarea"), F("province", "Province", "select", opts=[""] + provinces()),
     F("kind", "Poll type", "select", opts=["selection", "nomination"], help="Nomination polls let visitors suggest towns (moderated). Selection polls vote among approved towns."),
     F("opens", "Opens (YYYY-MM-DD)", "date"), F("closes", "Closes (YYYY-MM-DD)", "date"),
     F("results_mode", "Public results", "select", opts=["hidden", "final", "live"], help="hidden = admin only; final = shown after closing; live = shown while open."),
     F("status", "Status", "select", opts=["draft", "open", "closed", "archived"]), F("rules", "Rules shown to voters", "textarea")]),
 "poll_options": dict(table="poll_option", title="Poll options & nominations", perm="polls", order="poll_id DESC,approved,sort_order,label", deletable=True,
   cols=["label", "poll_id", "approved"], filter="poll_id",
   fields=lambda: [F("poll_id", "Poll", "select", True, pollreq_opts()), F("label", "Option / town", req=True),
     F("approved", "Approved (visible to voters)", "bool", help="Untick to hide a duplicate or abusive nomination."), F("sort_order", "Order", "int")]),
 "news": dict(table="news", title="Updates", perm="content", order="id DESC", cols=["title", "status", "publish_at"],
   fields=lambda: [F("title", "Title", req=True), F("slug", "URL slug (auto if blank)"), F("body", "Body", "textarea"),
     F("status", "Status", "select", opts=["draft", "published", "archived"]), F("publish_at", "Schedule: publish from (YYYY-MM-DD HH:MM, optional)")]),
 "pages": dict(table="page", title="Pages", perm="content", order="slug", cols=["slug", "title", "published"],
   fields=lambda: [F("slug", "URL slug", req=True), F("title", "Title", req=True),
     F("body", "Body", "textarea", help="Blank line = new paragraph. '## ' = heading. '- ' = bullet."), F("meta_description", "SEO meta description"),
     F("canonical", "Canonical URL (optional)"), F("social_image", "Social image URL (optional)"), F("noindex", "Hide from search engines", "bool"), F("published", "Published", "bool")]),
 "users": dict(table="admin_user", title="Staff users", perm="*", order="email", cols=["email", "name", "role", "active"],
   fields=lambda: [F("email", "Email", req=True), F("name", "Name"), F("role", "Role", "select", True, list(ROLES)), F("active", "Active (untick to revoke access)", "bool"),
     F("password", "Password (set/reset; min 10 characters)", "password")]),
}
SETTING_KEYS = None

def audit(action, entity="", eid="", detail=""):
    A.ex("INSERT INTO audit_log(user,action,entity,entity_id,detail) VALUES(?,?,?,?,?)",
         (g.user["email"] if getattr(g, "user", None) else "anon", action, entity, str(eid), detail[:1500]))

def allowed(perm): return "*" in ROLES[g.user["role"]] or perm in ROLES[g.user["role"]]

def need(perm):
    def deco(fn):
        @wraps(fn)
        def w(*a, **k):
            if not g.user: return redirect(url_for("admin.login"))
            if perm and not allowed(perm): abort(403)
            return fn(*a, **k)
        return w
    return deco

OPEN_EP = {"admin.login", "admin.mfa", "admin.logout"}

@bp.before_request
def load_user():
    g.user = None
    uid = session.get("uid")
    if uid:
        u = A.q1("SELECT * FROM admin_user WHERE id=? AND active=1", (uid,))
        if u: g.user = u
        else: session.pop("uid", None)
    if request.endpoint in OPEN_EP: return
    if not g.user: return redirect(url_for("admin.login"))
    if A.config["REQUIRE_MFA"] and g.user["role"] in MFA_ROLES and not g.user["totp_secret"] and request.endpoint != "admin.profile":
        flash("Your role requires two-factor authentication. Set it up below to continue.", "err")
        return redirect(url_for("admin.profile"))

@bp.app_context_processor
def inject():
    return dict(can=lambda p: bool(getattr(g, "user", None)) and allowed(p), ENT=ENT, user=getattr(g, "user", None))

# ---------- auth ----------
@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email, pw = request.form.get("email", "").strip().lower(), request.form.get("password", "")
        if limited("login:" + request.remote_addr, 8) or limited("login:" + email, 5):
            flash("Too many attempts. Wait ten minutes and try again.", "err")
        else:
            u = A.q1("SELECT * FROM admin_user WHERE lower(email)=? AND active=1", (email,))
            if u and check_password_hash(u["password_hash"], pw):
                session.clear(); session["_csrf"] = secrets.token_hex(16)
                if u["totp_secret"]: session["pre_mfa"] = u["id"]; return redirect(url_for("admin.mfa"))
                session["uid"] = u["id"]; g.user = u; audit("login"); return redirect(url_for("admin.dashboard"))
            check_password_hash("pbkdf2:sha256:1$x$y", pw)  # keep timing similar for unknown emails
            g.user = None; audit("login failed", detail=email); flash("Incorrect email or password.", "err")
    return render_template("admin/login.html")

@bp.route("/mfa", methods=["GET", "POST"])
def mfa():
    uid = session.get("pre_mfa")
    if not uid: return redirect(url_for("admin.login"))
    u = A.q1("SELECT * FROM admin_user WHERE id=?", (uid,))
    if request.method == "POST":
        if limited("mfa:" + str(uid), 6): flash("Too many attempts.", "err")
        elif verify_totp(u["totp_secret"], request.form.get("code")):
            session.pop("pre_mfa"); session["uid"] = uid; g.user = u; audit("login (2FA)"); return redirect(url_for("admin.dashboard"))
        else: flash("That code is not valid.", "err")
    return render_template("admin/mfa.html")

@bp.route("/logout", methods=["POST"])
def logout():
    session.clear(); return redirect(url_for("admin.login"))

@bp.route("/profile", methods=["GET", "POST"])
def profile():
    secret = session.get("new_totp")
    if request.method == "POST":
        act = request.form.get("act")
        if act == "password":
            if not check_password_hash(g.user["password_hash"], request.form.get("current", "")): flash("Current password is wrong.", "err")
            elif len(request.form.get("new", "")) < 10: flash("New password must be at least 10 characters.", "err")
            else:
                A.ex("UPDATE admin_user SET password_hash=? WHERE id=?", (generate_password_hash(request.form["new"]), g.user["id"]))
                audit("password changed", "users", g.user["id"]); flash("Password changed.", "ok")
        elif act == "start_mfa":
            session["new_totp"] = secret = new_totp_secret()
        elif act == "confirm_mfa" and secret:
            if verify_totp(secret, request.form.get("code")):
                A.ex("UPDATE admin_user SET totp_secret=? WHERE id=?", (secret, g.user["id"])); session.pop("new_totp")
                audit("2FA enabled", "users", g.user["id"]); flash("Two-factor authentication is on.", "ok"); return redirect(url_for("admin.dashboard"))
            flash("That code did not match. Check your authenticator app's clock and try again.", "err")
        return redirect(url_for("admin.profile")) if act == "password" else render_template("admin/profile.html", secret=secret)
    return render_template("admin/profile.html", secret=secret)

# ---------- dashboard ----------
@bp.route("/")
@need(None)
def dashboard():
    c = lambda sql: A.q1(sql)[0]
    stats = [("New applications", c("SELECT COUNT(*) FROM application WHERE status='New'"), "applications", "admin.applications"),
             ("Pending nominations", c("SELECT COUNT(*) FROM poll_option WHERE approved=0"), "polls", "admin.entity_list|poll_options"),
             ("Unpublished products", c("SELECT COUNT(*) FROM product WHERE published=0 AND archived=0"), "content", "admin.entity_list|products"),
             ("Enquiries", c("SELECT COUNT(*) FROM enquiry"), "content", "admin.enquiries")]
    return render_template("admin/dashboard.html", stats=[s for s in stats if allowed(s[2])])

# ---------- generic CRUD ----------
def options(f):
    o = f["opts"]() if callable(f["opts"]) else (f["opts"] or [])
    return [x if isinstance(x, tuple) else (x, x or "— any —") for x in o]

def slugify(s): return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")

def v_product(v, errs):
    m, t, tp, n, gt = (v.get(k) for k in ("monthly", "term", "total_pp", "members", "group_target"))
    reason, over = (v.get("override_reason") or "").strip(), False
    if m and t:
        calc = m * t
        if tp is None: v["total_pp"] = tp = calc
        elif tp != calc:
            over = True
            if not reason: errs.append(f"Total per person (R{tp:,}) does not equal monthly × term (R{calc:,}). Correct it, or give an override explanation.")
    if tp and n:
        calc = tp * n
        if gt is None: v["group_target"] = calc
        elif gt != calc:
            over = True
            if not reason: errs.append(f"Group target (R{gt:,}) does not equal total per person × members (R{calc:,}). Correct it, or give an override explanation.")
    v["_override"] = over

def collect(fields):
    v, errs = {}, []
    for f in fields:
        raw = request.form.get(f["name"], "")
        if f["type"] == "bool": v[f["name"]] = 1 if request.form.get(f["name"]) else 0
        elif f["type"] == "int":
            try: v[f["name"]] = int(raw) if raw.strip() else None
            except ValueError: errs.append(f"{f['label']} must be a whole number.")
        elif f["type"] == "select" and f["name"].endswith("_id"): v[f["name"]] = int(raw) if raw.isdigit() else None
        else: v[f["name"]] = raw.strip()
        if f["req"] and v.get(f["name"]) in (None, ""): errs.append(f"{f['label']} is required.")
    return v, errs

@bp.route("/e/<ent>")
def entity_list(ent):
    e = ENT.get(ent) or abort(404)
    if not allowed(e["perm"]): abort(403)
    sql, args = f"SELECT * FROM {e['table']}", []
    if e.get("filter") and request.args.get(e["filter"]): sql += f" WHERE {e['filter']}=?"; args.append(request.args[e["filter"]])
    rows = A.q(sql + f" ORDER BY {e['order']}", args)
    return render_template("admin/list.html", ent=ent, e=e, rows=rows)

@bp.route("/e/<ent>/new", methods=["GET", "POST"])
@bp.route("/e/<ent>/<int:rid>", methods=["GET", "POST"])
def entity_edit(ent, rid=None):
    e = ENT.get(ent) or abort(404)
    if not allowed(e["perm"]): abort(403)
    fields = e["fields"]()
    old = A.q1(f"SELECT * FROM {e['table']} WHERE id=?", (rid,)) if rid else None
    if rid and not old: abort(404)
    form = dict(old) if old else {}
    if ent == "poll_options" and not old and request.args.get("poll_id"): form["poll_id"] = int(request.args["poll_id"])
    if ent == "users" and rid and old: form.pop("password_hash", None)
    if request.method == "POST":
        v, errs = collect(fields); form = {**form, **v}
        if ent == "products": v_product(v, errs)
        if ent in ("products", "news") and not v.get("slug"): v["slug"] = slugify(v.get("name") or v.get("title"))
        if ent == "users":
            pw = v.pop("password", "")
            if pw and len(pw) < 10: errs.append("Password must be at least 10 characters.")
            if not old and not pw: errs.append("A password is required for a new user.")
            if old and old["id"] == g.user["id"] and (not v["active"] or v["role"] != old["role"]): errs.append("You cannot change your own role or deactivate yourself.")
        if not errs:
            over = v.pop("_override", False)
            cols = [k for k in v if k != "password"]
            vals = [v[k] for k in cols]
            if ent == "users" and pw: cols.append("password_hash"); vals.append(generate_password_hash(pw))
            diff = []
            if old:
                for k in cols:
                    if k == "password_hash": diff.append("password reset"); continue
                    o, n = old[k], v[k]
                    if (o or "") != (n or "") and str(o) != str(n):
                        diff.append(f"{k}: {str(o)[:60]!r} -> {str(n)[:60]!r}" if max(len(str(o)), len(str(n))) < 100 else f"{k}: text changed")
            if over: diff.append("CALCULATED VALUE OVERRIDDEN – reason: " + (v.get("override_reason") or ""))
            try:
                if old:
                    A.ex(f"UPDATE {e['table']} SET {','.join(c + '=?' for c in cols)} WHERE id=?", vals + [rid]); audit("update", ent, rid, "; ".join(diff) or "no field changes")
                else:
                    rid = A.ex(f"INSERT INTO {e['table']}({','.join(cols)}) VALUES({','.join('?' * len(cols))})", vals); audit("create", ent, rid, v.get("name") or v.get("title") or v.get("label") or v.get("email") or "")
                flash("Saved.", "ok")
                return redirect(url_for("admin.entity_list", ent=ent, **({"poll_id": v["poll_id"]} if ent == "poll_options" else {})))
            except sqlite3.IntegrityError:
                errs.append("That value (slug, email or name) is already in use.")
        for m in errs: flash(m, "err")
    return render_template("admin/form.html", ent=ent, e=e, fields=fields, form=form, rid=rid, options=options)

@bp.route("/e/<ent>/<int:rid>/delete", methods=["POST"])
def entity_delete(ent, rid):
    e = ENT.get(ent) or abort(404)
    if not allowed(e["perm"]) or not e.get("deletable"): abort(403)
    if ent == "poll_options" and A.q1("SELECT 1 FROM poll_vote WHERE option_id=?", (rid,)):
        flash("This option has votes. Untick 'Approved' to hide it instead.", "err"); return redirect(request.referrer or url_for("admin.dashboard"))
    A.ex(f"DELETE FROM {e['table']} WHERE id=?", (rid,)); audit("delete", ent, rid); flash("Deleted.", "ok")
    return redirect(url_for("admin.entity_list", ent=ent))

# ---------- documents (versioned) ----------
def save_upload(file):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in EXT: return None, "File type not allowed. Allowed: " + ", ".join(sorted(EXT))
    name = secrets.token_hex(16) + ext
    file.save(os.path.join(__import__("app").UPLOADS, name))
    return name, None

@bp.route("/docs")
@need("content")
def docs():
    rows = A.q("SELECT d.*, p.name product_name FROM product_doc d LEFT JOIN product p ON p.id=d.product_id ORDER BY d.doc_key, d.id DESC")
    return render_template("admin/docs.html", rows=rows)

@bp.route("/docs/new", methods=["GET", "POST"])
@bp.route("/docs/<int:did>", methods=["GET", "POST"])
@need("content")
def doc_edit(did=None):
    d = A.q1("SELECT * FROM product_doc WHERE id=?", (did,)) if did else None
    if did and not d: abort(404)
    if request.method == "POST":
        f = request.form
        if not f.get("title", "").strip(): flash("Title is required.", "err")
        else:
            vals = (f.get("product_id") or None, f["title"].strip(), f.get("description", "").strip(), f.get("category", "Other"), f.get("access", "public"),
                    f.get("pub_date") or datetime.now().strftime("%Y-%m-%d"), 1 if f.get("published") else 0)
            if d:
                A.ex("UPDATE product_doc SET product_id=?,title=?,description=?,category=?,access=?,pub_date=?,published=? WHERE id=?", vals + (did,))
                audit("update", "document", did, f"{f['title']} v{d['version']} published={vals[-1]} access={vals[4]}")
            else:
                file = request.files.get("file")
                if not file or not file.filename: flash("Please choose a file.", "err"); return render_template("admin/doc_form.html", d=d, hist=[], cats=DOC_CATS, prods=prod_opts())
                name, err = save_upload(file)
                if err: flash(err, "err"); return render_template("admin/doc_form.html", d=d, hist=[], cats=DOC_CATS, prods=prod_opts())
                did = A.ex("INSERT INTO product_doc(doc_key,product_id,title,description,category,access,pub_date,published,version,filename,stored_name) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                           (secrets.token_hex(6),) + vals + (f.get("version") or "1.0", file.filename, name))
                audit("create", "document", did, f["title"])
            flash("Saved.", "ok"); return redirect(url_for("admin.docs"))
    hist = A.q("SELECT * FROM product_doc WHERE doc_key=? ORDER BY id DESC", (d["doc_key"],)) if d else []
    return render_template("admin/doc_form.html", d=d, hist=hist, cats=DOC_CATS, prods=prod_opts())

@bp.route("/docs/<int:did>/replace", methods=["POST"])
@need("content")
def doc_replace(did):
    d = A.q1("SELECT * FROM product_doc WHERE id=?", (did,)) or abort(404)
    file = request.files.get("file")
    if not file or not file.filename or not request.form.get("version", "").strip():
        flash("Choose a file and enter the new version number.", "err"); return redirect(url_for("admin.doc_edit", did=did))
    name, err = save_upload(file)
    if err: flash(err, "err"); return redirect(url_for("admin.doc_edit", did=did))
    A.ex("UPDATE product_doc SET is_current=0 WHERE doc_key=?", (d["doc_key"],))      # old versions retained, just no longer current
    nid = A.ex("""INSERT INTO product_doc(doc_key,product_id,title,description,category,access,pub_date,published,version,filename,stored_name)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (d["doc_key"], d["product_id"], d["title"], d["description"], d["category"], d["access"],
                  datetime.now().strftime("%Y-%m-%d"), d["published"], request.form["version"].strip(), file.filename, name))
    audit("replace", "document", nid, f"{d['title']}: v{d['version']} -> v{request.form['version']}"); flash("New version uploaded. The previous version is kept in history.", "ok")
    return redirect(url_for("admin.doc_edit", did=nid))

@bp.route("/docs/<int:did>/toggle", methods=["POST"])
@need("content")
def doc_toggle(did):
    d = A.q1("SELECT * FROM product_doc WHERE id=?", (did,)) or abort(404)
    A.ex("UPDATE product_doc SET published=? WHERE id=?", (0 if d["published"] else 1, did))
    audit("unpublish" if d["published"] else "publish", "document", did, d["title"]); return redirect(url_for("admin.docs"))

# ---------- applications ----------
def app_query():
    sql, args = "SELECT a.*, p.name product_name FROM application a LEFT JOIN product p ON p.id=a.product_id WHERE 1=1", []
    for k, col in (("status", "a.status"), ("product", "a.product_id"), ("province", "a.province")):
        if request.args.get(k): sql += f" AND {col}=?"; args.append(request.args[k])
    if request.args.get("q"):
        sql += " AND (a.full_name LIKE ? OR a.email LIKE ? OR a.ref LIKE ? OR a.town LIKE ?)"; args += [f"%{request.args['q']}%"] * 4
    return sql + " ORDER BY a.id DESC", args

@bp.route("/applications")
@need("applications")
def applications():
    sql, args = app_query()
    return render_template("admin/applications.html", rows=A.q(sql + " LIMIT 500"), prods=prod_opts()[1:], provs=provinces())

@bp.route("/applications/export.csv")
@need("applications")
def applications_export():
    sql, args = app_query(); rows = A.q(sql, args)
    out = io.StringIO(); w = csv.writer(out)
    w.writerow(["Reference", "Created", "Status", "Name", "Email", "Phone", "Province", "Town", "Product", "Preferred location", "Consent version", "Consent at"])
    for r in rows:
        w.writerow([(c if not str(c).startswith(("=", "+", "-", "@")) else "'" + str(c)) for c in
                    (r["ref"], r["created"], r["status"], r["full_name"], r["email"], r["phone"], r["province"], r["town"], r["product_name"], r["preferred_location"], r["consent_version"], r["consent_at"])])
    audit("export", "applications", "", f"{len(rows)} rows, filters {dict(request.args)}")
    return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=m26-applications.csv"})

@bp.route("/applications/<int:aid>", methods=["GET", "POST"])
@need("applications")
def application(aid):
    a = A.q1("SELECT a.*, p.name product_name FROM application a LEFT JOIN product p ON p.id=a.product_id WHERE a.id=?", (aid,)) or abort(404)
    if request.method == "POST":
        note, act = request.form.get("note", "").strip(), request.form.get("act")
        if act == "status":
            st = request.form.get("status")
            if st not in __import__("app").APP_STATUSES: abort(400)
            if st in ("Declined", "Waitlisted", "Information requested") and not note: flash("A reason / message is required for this status.", "err")
            else:
                A.ex("UPDATE application SET status=? WHERE id=?", (st, aid))
                A.ex("INSERT INTO application_history(application_id,kind,status,note,by_user) VALUES(?,?,?,?,?)", (aid, "status", st, note, g.user["email"]))
                audit("status", "application", a["ref"], f"{a['status']} -> {st}")
                if request.form.get("notify"):
                    extra = f"\n\nMessage from our team: {note}" if note and st in ("Information requested", "Waitlisted", "Declined") else ""
                    send_mail(A.db(), A.config, a["email"], f"M26 application {a['ref']}: {st}",
                              f"Hello {a['full_name']},\n\nThe status of your application {a['ref']} is now: {st}.{extra}\n\n"
                              "Please note that approval to proceed is not final membership and is not permission to pay any money. "
                              "We will contact you about any next steps.\n\nM26 Stockvels")
                flash("Status updated.", "ok"); return redirect(url_for("admin.application", aid=aid))
        elif act == "note" and note:
            A.ex("INSERT INTO application_history(application_id,kind,status,note,by_user) VALUES(?,?,?,?,?)", (aid, request.form.get("kind", "note"), a["status"], note, g.user["email"]))
            audit("note", "application", a["ref"]); return redirect(url_for("admin.application", aid=aid))
    hist = A.q("SELECT * FROM application_history WHERE application_id=? ORDER BY id DESC", (aid,))
    return render_template("admin/application.html", a=a, hist=hist)

# ---------- polls results (admin sees everything) ----------
@bp.route("/polls/<int:pid>/results")
@need("polls")
def poll_results(pid):
    p = A.q1("SELECT * FROM poll WHERE id=?", (pid,)) or abort(404)
    res, total = A.tally(pid)
    pending = A.q("SELECT * FROM poll_option WHERE poll_id=? AND approved=0", (pid,))
    unconfirmed = A.q1("SELECT COUNT(*) FROM poll_vote WHERE poll_id=? AND confirmed=0", (pid,))[0]
    return render_template("admin/poll_results.html", p=p, res=res, total=total, pending=pending, unconfirmed=unconfirmed)

# ---------- misc ----------
@bp.route("/enquiries")
@need("content")
def enquiries(): return render_template("admin/table.html", title="Contact enquiries", rows=A.q("SELECT * FROM enquiry ORDER BY id DESC LIMIT 300"))
@bp.route("/outbox")
@need("*")
def outbox(): return render_template("admin/table.html", title="Email outbox (used when SMTP is not configured)", rows=A.q("SELECT * FROM outbox ORDER BY id DESC LIMIT 100"))
@bp.route("/audit")
@need("*")
def audit_log(): return render_template("admin/table.html", title="Audit log", rows=A.q("SELECT * FROM audit_log ORDER BY id DESC LIMIT 500"))

@bp.route("/settings", methods=["GET", "POST"])
@need("*")
def settings():
    from db import SETTINGS
    if request.method == "POST":
        old = A.settings(); changed = []
        for k in SETTINGS:
            nv = request.form.get(k, "").strip()
            if nv != old.get(k, ""):
                A.ex("INSERT INTO setting(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, nv)); changed.append(k)
        audit("settings", "settings", "", ", ".join(changed) or "no changes"); flash("Settings saved.", "ok"); return redirect(url_for("admin.settings"))
    return render_template("admin/settings.html", keys=list(SETTINGS))
