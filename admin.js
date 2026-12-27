const root = document.getElementById('root');
document.head.append(el('link', { rel: 'stylesheet', href: 'admin.css' }));
const KINDS = { home: 'Dashboard', portfolio: 'Portfolio', project: 'Projects', service: 'Services', staff: 'Staff', career: 'Careers', page: 'Page text', faq: 'FAQs', enquiries: 'Enquiries' };
const ICONS = { home: 'M3 11l9-8 9 8v10H3z', portfolio: 'M4 21V4h10v17M14 9h6v12M2 21h20', project: 'M3 7h7l2 3h9v10H3z', service: 'M4 7h16M4 12h16M4 17h16', staff: 'M12 12a4 4 0 100-8 4 4 0 000 8zM4 21c1-8 15-8 16 0', career: 'M3 8h18v12H3zM9 8V4h6v4', page: 'M6 3h9l4 4v14H6zM9 12h7M9 16h7', faq: 'M9 9c0-4 7-3 6 1-1 2-3 2-3 5M12 19v1', enquiries: 'M3 6h18v13H3zM3 7l9 7 9-7' };
const TYPES = { 'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp' };
let items = [], enquiries = [], email = '', tab = 'home', me = {}, userId = '', idle;

const div = (className, ...kids) => el('div', { className }, ...kids);
const button = (text, onclick, className = 'b') => el('button', { type: 'button', className, onclick }, text);
const removeImage = url => url && url.includes('/images/') && db.storage.from('images').remove([url.split('/images/')[1]]);
function icon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg'), path = document.createElementNS(ns, 'path');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  path.setAttribute('d', ICONS[name]);
  svg.append(path);
  return svg;
}

function login(message = '') {
  const mail = el('input', { type: 'email', required: true, autocomplete: 'username' });
  const pass = el('input', { type: 'password', required: true, autocomplete: 'current-password' });
  const form = el('form', { className: 'box login' }, el('img', { src: 'logo.png', alt: 'Morgan26' }), el('p', { role: 'status' }, message), el('label', {}, 'Email', mail), el('label', {}, 'Password', pass), el('button', { className: 'b' }, 'Log in'));
  form.onsubmit = async e => {
    e.preventDefault();
    const { error } = await db.auth.signInWithPassword({ email: mail.value, password: pass.value });
    error ? login('Email or password is incorrect.') : start();
  };
  root.replaceChildren(div('adm center', form));
}

async function load() {
  const [a, b] = await Promise.all([
    db.from('items').select('*').order('sort').order('title'),
    db.from('enquiries').select('*').order('created_at', { ascending: false }).limit(500)
  ]);
  if (a.error || b.error) alert((a.error || b.error).message);
  items = a.data || [];
  enquiries = b.data || [];
  render();
}
const rows = kind => kind === 'enquiries' ? enquiries : items.filter(i => i.kind === kind);
const go = kind => { tab = kind; render(); };

function shell(...main) {
  const nav = el('nav', {}, Object.entries(KINDS).map(([k, t]) => el('button', { type: 'button', className: k === tab ? 'on' : '', onclick: () => go(k) }, icon(k), t)));
  const side = el('aside', {}, el('button', { type: 'button', className: 'who', onclick: () => go('profile') }, div('avatar', (me.full_name || email).charAt(0).toUpperCase()), el('strong', {}, me.full_name || 'Add your name'), el('small', {}, me.job_title || email), el('small', {}, 'View profile')), nav,
    div('sidefoot', el('a', { href: '/' }, 'View site'), button('Log out', async () => { await db.auth.signOut(); login(); }, 'link')));
  root.replaceChildren(div('adm', side, el('main', {}, ...main)));
  const on = nav.querySelector('.on');
  if (on) nav.scrollLeft = on.offsetLeft - nav.offsetLeft - 12;
}

async function remove(row) {
  if (!confirm('Delete this entry?')) return;
  const { error } = await db.from(tab === 'enquiries' ? 'enquiries' : 'items').delete().eq('id', row.id);
  if (error) return alert(error.message);
  await removeImage(row.image_url);
  load();
}

function ticket(r) {
  if (tab === 'enquiries') return div('ticket', div('thumb', r.name.charAt(0).toUpperCase()), div('info', el('strong', {}, r.name), el('small', {}, r.contact + ' · ' + new Date(r.created_at).toLocaleDateString('en-ZA')), el('p', {}, r.message)), div('acts', button('Delete', () => remove(r), 'b alt')));
  return div('ticket', safeUrl(r.image_url) ? el('img', { className: 'thumb', src: r.image_url, alt: '' }) : div('thumb', r.title.charAt(0)),
    div('info', el('strong', {}, r.title), el('small', {}, r.category || r.slug || 'No category'), el('span', { className: 'tag' }, r.published ? 'Published' : 'Hidden')),
    div('acts', button('Edit', () => edit(r)), tab !== 'page' && button('Delete', () => remove(r), 'b alt')));
}

function summary() {
  const own = items.filter(i => i.kind !== 'page');
  const stat = (n, label) => div('stat', el('b', {}, String(n)), el('span', {}, label));
  return div('panel', el('h2', {}, 'Site summary'), stat(own.filter(i => i.published).length, 'Published'), stat(own.filter(i => !i.published).length, 'Hidden'), stat(own.filter(i => !i.image_url).length, 'Without a picture'), stat(enquiries.length, 'Enquiries'));
}

function render() {
  if (tab === 'profile') return profile();
  if (tab === 'home') {
    const tiles = div('tiles', ...Object.entries(KINDS).filter(([k]) => k !== 'home').map(([k, t]) => el('button', { type: 'button', className: 'tile', onclick: () => go(k) }, el('b', {}, String(rows(k).length)), t)));
    return shell(el('h1', {}, 'Dashboard'), div('cols', div('', tiles, el('h2', {}, 'Latest enquiries'), enquiries.length ? div('list', ...enquiries.slice(0, 3).map(e => div('ticket', div('thumb', e.name.charAt(0).toUpperCase()), div('info', el('strong', {}, e.name), el('small', {}, e.contact))))) : el('p', {}, 'No enquiries yet.')), summary()));
  }
  const list = div('list'), count = el('h2', {});
  const search = el('input', { type: 'search', placeholder: 'Search', ariaLabel: 'Search' });
  const filter = el('select', { ariaLabel: 'Show' }, ...['All', 'Published', 'Hidden'].map(t => el('option', {}, t)));
  const draw = () => {
    const q = search.value.toLowerCase();
    const found = rows(tab).filter(r => [r.title, r.name, r.category, r.contact, r.message].join(' ').toLowerCase().includes(q) && (tab === 'enquiries' || filter.value === 'All' || r.published === (filter.value === 'Published')));
    count.textContent = `Results (${found.length})`;
    list.replaceChildren(...found.map(ticket));
  };
  search.oninput = filter.onchange = draw;
  shell(el('h1', {}, KINDS[tab]), div('box bar', search, tab !== 'enquiries' && filter, !['page', 'enquiries'].includes(tab) && button('Add new', () => edit())), div('cols', div('', count, list), summary()));
  draw();
}

function profile() {
  const field = (label, props) => { const i = el('input', props); return [el('label', {}, label, i), i]; };
  const [nameRow, name] = field('Full name', { value: me.full_name || '', maxLength: 80, required: true });
  const [titleRow, title] = field('Job title', { value: me.job_title || '', maxLength: 80 });
  const details = el('form', { className: 'box' }, el('p', {}, 'Signed in as ' + email), nameRow, titleRow, el('button', { className: 'b' }, 'Save profile'));
  details.onsubmit = async e => {
    e.preventDefault();
    const rec = { full_name: name.value.trim(), job_title: title.value.trim() };
    const { error } = await db.from('admins').update(rec).eq('user_id', userId);
    if (error) return alert(error.message);
    me = rec;
    render();
  };
  const [oldRow, old] = field('Current password', { type: 'password', required: true, autocomplete: 'current-password' });
  const [newRow, next] = field('New password (at least 12 characters)', { type: 'password', required: true, minLength: 12, autocomplete: 'new-password' });
  const password = el('form', { className: 'box' }, oldRow, newRow, el('button', { className: 'b' }, 'Change password'));
  password.onsubmit = async e => {
    e.preventDefault();
    const check = await db.auth.signInWithPassword({ email, password: old.value });
    if (check.error) return alert('Current password is incorrect.');
    const { error } = await db.auth.updateUser({ password: next.value });
    if (error) return alert(error.message);
    password.reset();
    alert('Password changed.');
  };
  shell(el('h1', {}, 'My profile'), details, el('h2', {}, 'Password'), password);
}

// Shrinks large photos before upload to save storage and visitors' data.
async function shrink(file) {
  const img = await createImageBitmap(file);
  const scale = Math.min(1, 1600 / Math.max(img.width, img.height));
  const canvas = el('canvas', { width: Math.round(img.width * scale), height: Math.round(img.height * scale) });
  canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
  return new Promise(done => canvas.toBlob(done, 'image/webp', 0.82));
}

function edit(row = {}) {
  const input = (label, name, max, tag = 'input', extra = {}) => el('label', {}, label, el(tag, { name, maxLength: max, value: row[name] ?? '', ...extra }));
  const file = el('input', { type: 'file', accept: Object.keys(TYPES).join(',') });
  const published = el('input', { type: 'checkbox', checked: row.published ?? true });
  const save = el('button', { className: 'b' }, 'Save');
  const form = el('form', { className: 'box' },
    input(tab === 'staff' ? 'Name' : tab === 'faq' ? 'Question' : 'Title', 'title', 150, 'input', { required: true }),
    input(tab === 'staff' ? 'Role' : 'Category', 'category', 100),
    input('Short summary', 'summary', 300), input(tab === 'faq' ? 'Answer' : 'Full text', 'body', 10000, 'textarea'),
    input('Visit website link (https://)', 'visit_url', 300, 'input', { type: 'url', pattern: 'https://.*' }),
    input('Display order', 'sort', 6, 'input', { type: 'number' }),
    safeUrl(row.image_url) && el('img', { className: 'preview', src: row.image_url, alt: 'Current picture' }),
    el('label', {}, 'Picture (JPG, PNG or WebP, under 20 MB)', file),
    el('label', { className: 'check' }, published, 'Published'), save, button('Cancel', render, 'b alt'));
  form.onsubmit = async e => {
    e.preventDefault();
    const rec = Object.fromEntries(['title', 'category', 'summary', 'body', 'visit_url'].map(k => [k, form.elements[k].value.trim()]));
    Object.assign(rec, { kind: tab, sort: Number(form.elements.sort.value) || 0, published: published.checked });
    let f = file.files[0];
    if (f && (!TYPES[f.type] || f.size > 20 * 1024 * 1024)) return alert('Choose a JPG, PNG or WebP under 20 MB.');
    save.disabled = true;
    if (f) {
      try { f = await shrink(f); } catch { save.disabled = false; return alert('That picture could not be read.'); }
      if (!f || !TYPES[f.type] || f.size > 5 * 1024 * 1024) { save.disabled = false; return alert('That picture is still too large.'); }
      const path = crypto.randomUUID() + '.' + TYPES[f.type];
      const up = await db.storage.from('images').upload(path, f, { contentType: f.type });
      if (up.error) { save.disabled = false; return alert(up.error.message); }
      rec.image_url = db.storage.from('images').getPublicUrl(path).data.publicUrl;
    }
    const res = row.id ? await db.from('items').update(rec).eq('id', row.id) : await db.from('items').insert(rec);
    if (res.error) { save.disabled = false; return alert(res.error.message); }
    if (f) await removeImage(row.image_url);
    load();
  };
  shell(el('h1', {}, (row.id ? 'Edit ' : 'Add to ') + KINDS[tab]), form);
}

async function start() {
  const { data: { session } } = await db.auth.getSession();
  if (!session) return login();
  const { data: ok } = await db.rpc('is_admin');
  if (!ok) { await db.auth.signOut(); return login('This account is not an admin.'); }
  email = session.user.email;
  userId = session.user.id;
  const mine = await db.from('admins').select('full_name,job_title').eq('user_id', userId).maybeSingle();
  me = mine.data || {};
  // Log out after 30 minutes without activity.
  const reset = () => { clearTimeout(idle); idle = setTimeout(async () => { await db.auth.signOut(); location.reload(); }, 30 * 60 * 1000); };
  ['click', 'keydown', 'touchstart'].forEach(t => addEventListener(t, reset));
  reset();
  load();
}
start();
