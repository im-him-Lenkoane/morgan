import base64, hmac, hashlib, html, re, secrets, smtplib, struct, time
from email.message import EmailMessage
from collections import defaultdict
from markupsafe import Markup, escape

_hits = defaultdict(list)

def limited(key, n, window=600):
    now = time.time()
    _hits[key] = [t for t in _hits[key] if now - t < window]
    if len(_hits[key]) >= n:
        return True
    _hits[key].append(now)
    return False

def rich(text):
    """Escape everything, then allow only: blank-line paragraphs, '## ' headings, '- ' bullets."""
    out, items = [], []
    def flush():
        if items:
            out.append("<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"); items.clear()
    for block in (text or "").replace("\r", "").split("\n"):
        line = block.strip()
        if line.startswith("- "):
            items.append(escape(line[2:])); continue
        flush()
        if line.startswith("## "):
            out.append(f"<h3>{escape(line[3:])}</h3>")
        elif line:
            out.append(f"<p>{escape(line)}</p>")
    flush()
    return Markup("".join(out))

def rand(n):
    return "" if n in (None, "") else "R{:,}".format(int(n))

def totp(secret, t=None, step=30):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    h = hmac.new(key, struct.pack(">Q", int((t or time.time()) // step)), "sha1").digest()
    o = h[-1] & 15
    return str((struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 10**6).zfill(6)

def verify_totp(secret, code):
    code = (code or "").strip().replace(" ", "")
    return any(hmac.compare_digest(totp(secret, time.time() + d * 30), code) for d in (-1, 0, 1))

def new_totp_secret():
    return base64.b32encode(secrets.token_bytes(10)).decode()

def voter_hash(key, poll_id, email):
    return hmac.new(key.encode(), f"{poll_id}|{email.strip().lower()}".encode(), hashlib.sha256).hexdigest()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9 ()-]{9,18}$")

def send_mail(db, cfg, to, subject, body):
    """Sends via SMTP when configured; otherwise stores in the outbox table (visible in admin) for local testing."""
    host = cfg.get("SMTP_HOST")
    if not host:
        db.execute("INSERT INTO outbox(to_addr,subject,body) VALUES(?,?,?)", (to, subject, body)); db.commit(); return
    m = EmailMessage(); m["From"] = cfg.get("SMTP_FROM", "no-reply@localhost"); m["To"] = to; m["Subject"] = subject; m.set_content(body)
    try:
        with smtplib.SMTP(host, int(cfg.get("SMTP_PORT", 587)), timeout=15) as s:
            s.starttls()
            if cfg.get("SMTP_USER"): s.login(cfg["SMTP_USER"], cfg.get("SMTP_PASS", ""))
            s.send_message(m)
    except Exception as e:  # never break a user request because mail failed
        db.execute("INSERT INTO outbox(to_addr,subject,body) VALUES(?,?,?)", (to, "[SEND FAILED] " + subject, body + "\n\n" + str(e))); db.commit()
