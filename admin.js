const root = document.getElementById('root');
const KINDS = { portfolio: 'Portfolio', project: 'Projects', service: 'Services', staff: 'Staff', career: 'Careers', page: 'Page text', faq: 'FAQs', enquiries: 'Enquiries' };
const TYPES = { 'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp' };
const button = (text, onclick, cls = 'btn') => el('button', { type: 'button', className: cls, onclick }, text);
const show = (...kids) => root.replaceChildren(el('main', {}, el('section', {}, kids)));
const removeImage = url => url && url.includes('/images/') && db.storage.from('images').remove([url.split('/images/')[1]]);

function login(message = '') {
  const email = el('input', { type: 'email', required: true, autocomplete: 'username' });
  const pass = el('input', { type: 'password', required: true, autocomplete: 'current-password' });
  const form = el('form', {}, el('label', {}, 'Email', email), el('label', {}, 'Password', pass), el('button', { className: 'btn' }, 'Log in'));
  form.onsubmit = async e => {
    e.preventDefault();
    const { error } = await db.auth.signInWithPassword({ email: email.value, password: pass.value });
    error ? login('Email or password is incorrect.') : start();
  };
  show(el('h1', {}, 'Admin'), el('p', {}, message), form);
}

async function list(kind) {
  const enq = kind === 'enquiries';
  let q = db.from(enq ? 'enquiries' : 'items').select('*');
  q = enq ? q.order('created_at', { ascending: false }) : q.eq('kind', kind).order('sort');
  const { data, error } = await q;
  const del = async row => {
    if (!confirm('Delete this entry?')) return;
    const res = await db.from(enq ? 'enquiries' : 'items').delete().eq('id', row.id);
    if (res.error) return alert(res.error.message);
    await removeImage(row.image_url);
    list(kind);
  };
  show(el('h1', {}, KINDS[kind]),
    el('div', {}, Object.entries(KINDS).map(([k, t]) => button(t, () => list(k), 'btn alt')), button('Log out', async () => { await db.auth.signOut(); login(); }, 'btn alt')),
    !enq && kind !== 'page' && button('Add new', () => edit(kind)),
    error && el('p', {}, error.message),
    (data || []).map(r => el('article', {}, el('h2', {}, enq ? r.name : r.title), enq ? [el('p', {}, r.contact), el('p', { className: 'body' }, r.message)] : el('p', {}, r.published ? 'Published' : 'Hidden'),
      !enq && button('Edit', () => edit(kind, r)), kind !== 'page' && button('Delete', () => del(r), 'btn alt'))));
}

function edit(kind, row = {}) {
  const input = (label, name, max, tag = 'input', extra = {}) => el('label', {}, label, el(tag, { name, maxLength: max, value: row[name] ?? '', ...extra }));
  const file = el('input', { type: 'file', accept: Object.keys(TYPES).join(',') });
  const published = el('input', { type: 'checkbox', checked: row.published ?? true });
  const save = el('button', { className: 'btn' }, 'Save');
  const form = el('form', {},
    input(kind === 'staff' ? 'Name' : 'Title', 'title', 150, 'input', { required: true }),
    input(kind === 'staff' ? 'Role' : 'Category', 'category', 100),
    input('Short summary', 'summary', 300), input('Full text', 'body', 10000, 'textarea'),
    input('Visit website link (https://)', 'visit_url', 300, 'input', { type: 'url', pattern: 'https://.*' }),
    input('Display order', 'sort', 6, 'input', { type: 'number' }),
    el('label', {}, 'Picture (JPG, PNG or WebP, under 5 MB)', file),
    el('label', { className: 'check' }, published, 'Published'), save, button('Cancel', () => list(kind), 'btn alt'));
  form.onsubmit = async e => {
    e.preventDefault();
    const rec = Object.fromEntries(['title', 'category', 'summary', 'body', 'visit_url'].map(k => [k, form.elements[k].value.trim()]));
    Object.assign(rec, { kind, sort: Number(form.elements.sort.value) || 0, published: published.checked });
    const f = file.files[0];
    if (f && (!TYPES[f.type] || f.size > 5 * 1024 * 1024)) return alert('Choose a JPG, PNG or WebP under 5 MB.');
    save.disabled = true;
    if (f) {
      const path = crypto.randomUUID() + '.' + TYPES[f.type];
      const up = await db.storage.from('images').upload(path, f, { contentType: f.type });
      if (up.error) { save.disabled = false; return alert(up.error.message); }
      rec.image_url = db.storage.from('images').getPublicUrl(path).data.publicUrl;
    }
    const res = row.id ? await db.from('items').update(rec).eq('id', row.id) : await db.from('items').insert(rec);
    if (res.error) { save.disabled = false; return alert(res.error.message); }
    if (f) await removeImage(row.image_url);
    list(kind);
  };
  show(el('h1', {}, (row.id ? 'Edit ' : 'Add to ') + KINDS[kind]), form);
}

async function start() {
  const { data: { session } } = await db.auth.getSession();
  if (!session) return login();
  const { data: ok, error } = await db.rpc('is_admin');
  if (!ok) {
    await db.auth.signOut();
    return login(`Not admin. Email: ${session.user.email}. ID: ${session.user.id}. Project: ${SUPABASE_URL}. Error: ${error ? error.message : 'none'}`);
  }
  list('portfolio');
}
start();
