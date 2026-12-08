import os, re, secrets, sqlite3
from datetime import datetime
from flask import Flask, g, render_template, request, redirect, url_for, flash, session, abort, send_from_directory, Response
from db import init_db
from util import rich, rand, limited, voter_hash, send_mail, EMAIL_RE, PHONE_RE

BASE = os.path.dirname(os.path.abspath(__file__))
INST = os.path.join(BASE, "instance")
DB_PATH = os.path.join(INST, "m26.db")
UPLOADS = os.path.join(INST, "private_uploads")      # never inside /static: files are served only through access-checked routes
STATUSES = ["planning", "accepting applications", "forming", "fully subscribed", "under review", "established", "active", "paused", "closed"]
APP_STATUSES = ["New", "Information requested", "Under review", "Advanced", "Waitlisted", "Declined", "Withdrawn"]
CONSENT_VERSION = "2026-draft-1"


def create_app():
    os.makedirs(UPLOADS, exist_ok=True)
    app = Flask(__name__)
    key_file = os.path.join(INST, "secret.key")
    if not os.path.exists(key_file):
        open(key_file, "w").write(secrets.token_hex(32))
    app.config.update(SECRET_KEY=os.environ.get("M26_SECRET") or open(key_file).read(), MAX_CONTENT_LENGTH=16 * 1024 * 1024,
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      SESSION_COOKIE_SECURE=os.environ.get("M26_HTTPS", "0") == "1",
                      REQUIRE_MFA=os.environ.get("M26_REQUIRE_MFA", "1") == "1",
                      SMTP_HOST=os.environ.get("M26_SMTP_HOST"), SMTP_PORT=os.environ.get("M26_SMTP_PORT", 587),
                      SMTP_USER=os.environ.get("M26_SMTP_USER"), SMTP_PASS=os.environ.get("M26_SMTP_PASS"),
                      SMTP_FROM=os.environ.get("M26_SMTP_FROM"))
    init_db(DB_PATH)

    # ---------- db helpers ----------
    def db():
        if "db" not in g:
            g.db = sqlite3.connect(DB_PATH); g.db.row_factory = sqlite3.Row
        return g.db
    app.db = db
    app.q = lambda sql, a=(): db().execute(sql, a).fetchall()
    app.q1 = lambda sql, a=(): db().execute(sql, a).fetchone()
    def ex(sql, a=()):
        cur = db().execute(sql, a); db().commit(); return cur.lastrowid
    app.ex = ex
    @app.teardown_appcontext
    def close(_):
        d = g.pop("db", None)
        if d: d.close()

    def settings():
        if "settings" not in g:
            g.settings = {r["key"]: r["value"] for r in app.q("SELECT * FROM setting")}
        return g.settings
    app.settings = settings

    # ---------- security ----------
    @app.before_request
    def csrf_check():
        if "_csrf" not in session: session["_csrf"] = secrets.token_hex(16)
        if request.method == "POST" and not secrets.compare_digest(request.form.get("_csrf", ""), session["_csrf"]):
            abort(400, "Invalid or missing form token. Go back, refresh the page and try again.")
    @app.after_request
    def headers(r):
        r.headers["X-Content-Type-Options"] = "nosniff"; r.headers["X-Frame-Options"] = "DENY"
        r.headers["Referrer-Policy"] = "same-origin"
        r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'"
        return r

    # ---------- template helpers ----------
    app.jinja_env.filters.update(rich=rich, rand=rand)
    @app.context_processor
    def ctx():
        return dict(S=settings(), csrf=lambda: __import__("markupsafe").Markup(f'<input type="hidden" name="_csrf" value="{session["_csrf"]}">'),
                    STATUSES=STATUSES, APP_STATUSES=APP_STATUSES, staff=session.get("uid"), now=datetime.now())

    now_s = lambda: datetime.now().strftime("%Y-%m-%d %H:%M")
    def visible_product_sql(alias=""):
        a = alias
        return f"{a}published=1 AND {a}archived=0 AND ({a}publish_at IS NULL OR {a}publish_at='' OR {a}publish_at<=?)"
    def products(extra="", args=()):
        return app.q(f"SELECT * FROM product WHERE {visible_product_sql()} {extra} ORDER BY sort_order,id", (now_s(),) + tuple(args))
    def poll_state(p):
        n = datetime.now().strftime("%Y-%m-%d")
        if p["status"] != "open": return p["status"]
        if p["opens"] and n < p["opens"]: return "upcoming"
        if p["closes"] and n > p["closes"]: return "closed"
        return "open"
    app.jinja_env.globals["poll_state"] = poll_state
    app.visible_product_sql = visible_product_sql

    def seo(title, desc="", noindex=False, canonical=None):
        return dict(title=title, desc=desc, noindex=noindex, canonical=(canonical or settings()["site_url"].rstrip("/") + request.path))

    # ---------- public pages ----------
    @app.route("/")
    def home():
        feats = products("AND featured=1")
        polls = [p for p in app.q("SELECT * FROM poll WHERE status='open' ORDER BY id DESC") if poll_state(p) == "open"]
        sections = [s.strip() for s in settings()["home_sections"].split(",") if s.strip()]
        provs = app.q("SELECT p.name, COUNT(l.id) n FROM province p JOIN location l ON l.province=p.name AND l.published=1 GROUP BY p.name")
        return render_template("home.html", seo=seo(settings()["site_name"], settings()["tagline"]), feats=feats, all_products=products(),
                               polls=polls, sections=sections, provs=provs, n_products=len(products()), n_polls=len(polls))

    @app.route("/<slug>")
    def cms_page(slug):
        p = app.q1("SELECT * FROM page WHERE slug=? AND published=1", (slug,))
        if not p: abort(404)
        faqs = app.q("SELECT * FROM faq WHERE product_id IS NULL AND published=1 ORDER BY sort_order,id") if slug == "how-it-works" else []
        return render_template("page.html", p=p, faqs=faqs, seo=seo(p["title"], p["meta_description"] or "", bool(p["noindex"]), p["canonical"]))

    @app.route("/products")
    def product_list():
        cat, status, prov = (request.args.get(k, "") for k in ("category", "status", "province"))
        extra, args = "", []
        if cat: extra += " AND category=?"; args.append(cat)
        if status: extra += " AND status=?"; args.append(status)
        if prov: extra += " AND id IN (SELECT product_id FROM location WHERE province=? AND published=1)"; args.append(prov)
        cats = sorted({p["category"] for p in products() if p["category"]})
        return render_template("products.html", items=products(extra, args), cats=cats, provinces=app.q("SELECT name FROM province ORDER BY sort_order"),
                               f=dict(category=cat, status=status, province=prov), seo=seo("Products", "M26 Stockvel products and proposed contribution structures."))

    @app.route("/products/<slug>")
    def product_detail(slug):
        p = app.q1("SELECT * FROM product WHERE slug=? AND archived=0", (slug,))
        preview = bool(p and session.get("uid") and request.args.get("preview"))
        if not p or (not preview and not app.q1(f"SELECT 1 FROM product WHERE id=? AND {visible_product_sql()}", (p["id"], now_s()))): abort(404)
        docs = app.q("SELECT * FROM product_doc WHERE product_id=? AND published=1 AND is_current=1 AND access='public' ORDER BY pub_date DESC", (p["id"],))
        faqs = app.q("SELECT * FROM faq WHERE product_id=? AND published=1 ORDER BY sort_order,id", (p["id"],))
        locs = app.q("SELECT * FROM location WHERE product_id=? AND published=1 ORDER BY province,town", (p["id"],))
        related = [r for r in products("AND id!=?", (p["id"],)) if r["slug"] in (p["related"] or "").replace(" ", "").split(",")]
        return render_template("product.html", p=p, docs=docs, faqs=faqs, locs=locs, related=related, preview=preview,
                               seo=seo(p["name"], p["meta_description"] or p["summary"] or "", preview))

    @app.route("/locations")
    def locations():
        rows = app.q("""SELECT l.*, p.name product_name, p.slug product_slug FROM location l LEFT JOIN product p ON p.id=l.product_id
                        WHERE l.published=1 ORDER BY l.province,l.sort_order,l.town""")
        grouped = {}
        for r in rows: grouped.setdefault(r["province"], []).append(r)
        return render_template("locations.html", grouped=grouped, seo=seo("Locations", "Provinces and towns where M26 groups are proposed."))

    @app.route("/downloads")
    def downloads():
        cat = request.args.get("category", "")
        sql = "SELECT d.*, p.name product_name FROM product_doc d LEFT JOIN product p ON p.id=d.product_id WHERE d.published=1 AND d.is_current=1 AND d.access='public'"
        args = []
        if cat: sql += " AND d.category=?"; args.append(cat)
        docs = app.q(sql + " ORDER BY d.pub_date DESC, d.id DESC", args)
        cats = [r[0] for r in app.q("SELECT DISTINCT category FROM product_doc WHERE published=1 AND is_current=1 AND access='public'")]
        return render_template("downloads.html", docs=docs, cats=cats, cat=cat, seo=seo("Downloads", "Public notices and documents."))

    @app.route("/files/<int:doc_id>")
    def file_download(doc_id):
        d = app.q1("SELECT * FROM product_doc WHERE id=?", (doc_id,))
        if not d: abort(404)
        public_ok = d["published"] and d["is_current"] and d["access"] == "public"
        if not public_ok and not session.get("uid"):
            abort(403 if d["access"] == "member" else 404)
        return send_from_directory(UPLOADS, d["stored_name"], as_attachment=True, download_name=d["filename"])

    @app.route("/updates")
    def updates():
        rows = app.q("SELECT * FROM news WHERE status='published' AND (publish_at IS NULL OR publish_at='' OR publish_at<=?) ORDER BY COALESCE(NULLIF(publish_at,''),created) DESC", (now_s(),))
        return render_template("updates.html", items=rows, seo=seo("Updates", "Announcements and progress updates."))

    @app.route("/updates/<slug>")
    def update_detail(slug):
        n = app.q1("SELECT * FROM news WHERE slug=? AND status='published' AND (publish_at IS NULL OR publish_at='' OR publish_at<=?)", (slug, now_s()))
        if not n: abort(404)
        return render_template("update.html", n=n, seo=seo(n["title"]))

    @app.route("/contact", methods=["GET", "POST"])
    def contact():
        if request.method == "POST":
            f = request.form
            if f.get("website"): return redirect(url_for("contact"))        # honeypot
            if limited("contact:" + request.remote_addr, 5): flash("Too many messages. Please try again later.", "err")
            elif not f.get("name", "").strip() or not EMAIL_RE.match(f.get("email", "")) or not f.get("message", "").strip():
                flash("Please fill in your name, a valid email and a message.", "err")
            else:
                ex("INSERT INTO enquiry(name,email,message) VALUES(?,?,?)", (f["name"].strip()[:100], f["email"].strip()[:150], f["message"].strip()[:3000]))
                flash("Thank you. Your message has been received.", "ok"); return redirect(url_for("contact"))
        return render_template("contact.html", seo=seo("Contact", "Contact M26."))

    @app.route("/login")
    def member_login():
        return render_template("login.html", seo=seo("Login", noindex=True))

    # ---------- applications ----------
    @app.route("/apply", methods=["GET", "POST"])
    def apply():
        prods = products()
        provs = [r["name"] for r in app.q("SELECT name FROM province ORDER BY sort_order")]
        open_prods = [p for p in prods if p["status"] in ("accepting applications", "forming", "planning")]
        form = request.form if request.method == "POST" else {"product": request.args.get("product", "")}
        if request.method == "POST":
            f, errs = request.form, []
            if f.get("website"): return redirect(url_for("apply"))
            if limited("apply:" + request.remote_addr, 6, 3600): errs.append("Too many submissions from this device. Please try again later.")
            name, email, phone = f.get("full_name", "").strip(), f.get("email", "").strip(), f.get("phone", "").strip()
            if len(name) < 3: errs.append("Please enter your full name.")
            if not EMAIL_RE.match(email): errs.append("Please enter a valid email address.")
            if not PHONE_RE.match(phone): errs.append("Please enter a valid cell phone number.")
            if f.get("province") not in provs: errs.append("Please choose your province.")
            if not f.get("town", "").strip(): errs.append("Please enter your town.")
            prod = next((p for p in prods if str(p["id"]) == f.get("product")), None)
            if not prod: errs.append("Please choose a product.")
            for d, label in (("d1", "the declaration that this is an expression of interest only"), ("d2", "the declaration that no money is being collected"),
                             ("d3", "the declaration that your details are correct"), ("consent", "your consent under the privacy notice")):
                if not f.get(d): errs.append(f"Please tick {label}.")
            if errs:
                for e in errs: flash(e, "err")
            else:
                ref = "M26-%s-%s" % (datetime.now().year, "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(6)))
                aid = ex("""INSERT INTO application(ref,full_name,email,phone,province,town,product_id,preferred_location,message,consent_version,consent_at,declarations)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                         (ref, name[:120], email[:150], phone, f["province"], f["town"].strip()[:100], prod["id"], f.get("preferred_location", "").strip()[:150],
                          f.get("message", "").strip()[:1000], CONSENT_VERSION, now_s(), "d1,d2,d3"))
                ex("INSERT INTO application_history(application_id,kind,status,note,by_user) VALUES(?,?,?,?,?)", (aid, "status", "New", "Submitted online", "applicant"))
                send_mail(db(), app.config, email, f"M26 application received – {ref}",
                          f"Hello {name},\n\nThank you for registering your interest in the {prod['name']}.\nYour reference number is {ref}.\n\n"
                          "This is an expression of interest only. It is not membership, and no money is being collected. "
                          "We will contact you when your application is reviewed.\n\nM26 Stockvels")
                return render_template("apply_done.html", ref=ref, seo=seo("Application received", noindex=True))
        return render_template("apply.html", prods=open_prods or prods, provs=provs, form=form, seo=seo("Apply / Register interest", "Register interest in an M26 group."))

    @app.route("/apply/status", methods=["GET", "POST"])
    def apply_status():
        a, hist = None, []
        if request.method == "POST":
            if limited("status:" + request.remote_addr, 10):
                flash("Too many lookups. Please try again later.", "err")
            else:
                a = app.q1("SELECT * FROM application WHERE ref=? AND lower(email)=?", (request.form.get("ref", "").strip().upper(), request.form.get("email", "").strip().lower()))
                if not a: flash("No application found with those details.", "err")
        return render_template("apply_status.html", a=a, seo=seo("Check application status", noindex=True))

    # ---------- polls ----------
    def tally(pid):
        rows = app.q("""SELECT o.id, o.label, COUNT(v.id) votes FROM poll_option o LEFT JOIN poll_vote v ON v.option_id=o.id AND v.confirmed=1
                        WHERE o.poll_id=? AND o.approved=1 GROUP BY o.id ORDER BY votes DESC, o.sort_order, o.label""", (pid,))
        total = sum(r["votes"] for r in rows)
        return rows, total
    app.tally = tally

    def captcha():
        a, b = secrets.randbelow(9) + 1, secrets.randbelow(9) + 1
        session["captcha"] = a + b; return f"{a} + {b}"

    @app.route("/polls")
    def polls():
        allp = app.q("SELECT * FROM poll WHERE status IN ('open','closed') ORDER BY id DESC")
        return render_template("polls.html", polls=[(p, poll_state(p)) for p in allp], seo=seo("Polls", "Indicative community location polls."))

    @app.route("/polls/<int:pid>")
    def poll_detail(pid):
        p = app.q1("SELECT * FROM poll WHERE id=? AND status IN ('open','closed')", (pid,))
        if not p: abort(404)
        state = poll_state(p)
        opts = app.q("SELECT * FROM poll_option WHERE poll_id=? AND approved=1 ORDER BY sort_order,label", (pid,))
        show = p["results_mode"] == "live" or (p["results_mode"] == "final" and state == "closed")
        res, total = tally(pid) if show else ([], 0)
        return render_template("poll.html", p=p, state=state, opts=opts, res=res, total=total, show=show, q=captcha(), seo=seo(p["title"], p["description"] or ""))

    def poll_guard(pid):
        p = app.q1("SELECT * FROM poll WHERE id=?", (pid,))
        if not p or poll_state(p) != "open": abort(404)
        f = request.form
        if f.get("website"): abort(400)
        if limited("poll:" + request.remote_addr, 8, 3600):
            flash("Too many attempts from this device. Please try later.", "err"); return p, False
        if str(session.pop("captcha", "")) != f.get("captcha", "").strip():
            flash("The answer to the check question was wrong.", "err"); return p, False
        if not EMAIL_RE.match(f.get("email", "").strip()):
            flash("Please enter a valid email address.", "err"); return p, False
        return p, True

    @app.route("/polls/<int:pid>/vote", methods=["POST"])
    def poll_vote(pid):
        p, ok = poll_guard(pid)
        if ok:
            opt = app.q1("SELECT * FROM poll_option WHERE id=? AND poll_id=? AND approved=1", (request.form.get("option", 0), pid))
            email = request.form["email"].strip()
            h = voter_hash(app.config["SECRET_KEY"], pid, email)
            old = app.q1("SELECT * FROM poll_vote WHERE poll_id=? AND voter_hash=?", (pid, h))
            if not opt: flash("Please choose an option.", "err")
            elif old and old["confirmed"]: flash("A vote has already been confirmed for this email address in this poll.", "err")
            else:
                tok = secrets.token_urlsafe(24)
                if old: ex("UPDATE poll_vote SET option_id=?, token=? WHERE id=?", (opt["id"], tok, old["id"]))
                else: ex("INSERT INTO poll_vote(poll_id,option_id,voter_hash,token) VALUES(?,?,?,?)", (pid, opt["id"], h, tok))
                link = settings()["site_url"].rstrip("/") + url_for("poll_confirm", token=tok)
                send_mail(db(), app.config, email, "Confirm your M26 poll vote",
                          f"Please confirm your vote in '{p['title']}' by opening this link:\n{link}\n\nPolls are indicative only. If you did not request this, ignore this email.")
                flash("Almost done: we sent a confirmation link to your email. Your vote counts once you open it.", "ok")
        return redirect(url_for("poll_detail", pid=pid))

    @app.route("/polls/confirm/<token>")
    def poll_confirm(token):
        v = app.q1("SELECT v.*, p.title FROM poll_vote v JOIN poll p ON p.id=v.poll_id WHERE v.token=?", (token,))
        if not v: abort(404)
        ex("UPDATE poll_vote SET confirmed=1, token=NULL WHERE id=?", (v["id"],))
        flash("Thank you, your vote has been confirmed.", "ok")
        return redirect(url_for("poll_detail", pid=v["poll_id"]))

    @app.route("/polls/<int:pid>/nominate", methods=["POST"])
    def poll_nominate(pid):
        p, ok = poll_guard(pid)
        label = request.form.get("label", "").strip()[:80]
        if ok and p["kind"] != "nomination": abort(404)
        if ok and len(label) < 2: flash("Please enter a town name.", "err")
        elif ok and app.q1("SELECT 1 FROM poll_option WHERE poll_id=? AND lower(label)=lower(?)", (pid, label)):
            flash("That town has already been nominated.", "err")
        elif ok:
            ex("INSERT INTO poll_option(poll_id,label,approved,nominated_by_hash) VALUES(?,?,0,?)",
               (pid, label, voter_hash(app.config["SECRET_KEY"], pid, request.form["email"])))
            flash("Thank you. Your nomination will appear once a moderator has approved it.", "ok")
        return redirect(url_for("poll_detail", pid=pid))

    # ---------- seo ----------
    @app.route("/robots.txt")
    def robots():
        return Response(f"User-agent: *\nDisallow: /admin/\nDisallow: /apply/status\nSitemap: {settings()['site_url'].rstrip('/')}/sitemap.xml\n", mimetype="text/plain")

    @app.route("/sitemap.xml")
    def sitemap():
        base = settings()["site_url"].rstrip("/")
        urls = ["/", "/products", "/locations", "/polls", "/apply", "/downloads", "/updates", "/contact"]
        urls += ["/" + p["slug"] for p in app.q("SELECT slug FROM page WHERE published=1 AND noindex=0")]
        urls += ["/products/" + p["slug"] for p in products()]
        xml = "".join(f"<url><loc>{base}{u}</loc></url>" for u in urls)
        return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{xml}</urlset>', mimetype="application/xml")

    @app.errorhandler(404)
    def nf(e): return render_template("404.html", seo=seo("Page not found", noindex=True)), 404
    @app.errorhandler(403)
    def forb(e): return render_template("404.html", seo=seo("Not available", noindex=True), forbidden=True), 403
    @app.errorhandler(400)
    def bad(e): return render_template("404.html", seo=seo("Problem", noindex=True), msg=getattr(e, "description", "")), 400

    from admin import bp
    app.register_blueprint(bp)
    return app


if __name__ == "__main__":
    create_app().run(debug=os.environ.get("M26_DEBUG", "0") == "1")
