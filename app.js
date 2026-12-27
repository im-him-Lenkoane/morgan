const page = document.body.dataset.page;
const LISTS = { portfolio: ['portfolio', 'Portfolio'], projects: ['project', 'Projects'], services: ['service', 'Our services'], staff: ['staff', 'Meet the staff'], careers: ['career', 'Careers'] };
let items = [];
const link = (href, text, cls = '') => el('a', { href, className: cls }, text);
const div = (className, ...kids) => el('div', { className }, kids);
const of = kind => items.filter(i => i.kind === kind);
const text = slug => items.find(i => i.kind === 'page' && i.slug === slug) || { title: '', body: '' };
const pic = i => el('img', { src: safeUrl(i.image_url) || 'placeholder.svg', alt: safeUrl(i.image_url) ? i.title : '' });
const section = (label, title, ...kids) => el('section', {}, div('label', el('span', {}, '// ' + label)), el('h2', {}, title), kids);
const url = i => 'item?id=' + i.id;
const card = (i, n) => el('article', { className: 'card' }, div('media', pic(i), el('span', { className: 'badge' }, String(n + 1).padStart(2, '0'))), el('h3', {}, i.title), el('p', {}, i.summary || i.category), link(url(i), 'Explore', 'more'));
const work = i => el('a', { href: url(i), className: 'work' }, pic(i), el('span', { className: 'badge' }, i.category || 'Morgan26'), div('caption', el('h3', {}, i.title), el('p', {}, i.summary)));
const grid = (list, fn = card) => div('grid', list.map(fn));
const hero = (i, small, ...actions) => div('hero' + (small ? ' small' : ''), pic(i), div('shade', el('span', { className: 'pill' }, i.category || 'Morgan26 (Pty) Ltd'), el('h1', {}, i.title), el('p', {}, i.kind === 'page' ? i.body : i.summary), actions));
const cta = () => div('cta', el('span', { className: 'pill' }, 'Ready to talk?'), el('h2', {}, 'Let’s build a place to live'), el('p', {}, 'Ask us about our developments, management services or student accommodation.'), link('contact', 'Send an enquiry', 'btn light'), link('services', 'View our services', 'btn ghost'));
const faqs = () => of('faq').length && section('Questions', 'What people ask us', of('faq').map(f => el('details', {}, el('summary', {}, f.title), el('p', { className: 'body' }, f.body))));

function menu() {
  const group = (file, label, kind) => {
    const sub = div('sub', link(file, 'All ' + label.toLowerCase()), of(kind).map(i => link(url(i), i.title)));
    sub.hidden = true;
    const b = el('button', { type: 'button', className: 'plus', ariaLabel: 'Show ' + label }, '+');
    b.onclick = () => { sub.hidden = !sub.hidden; b.textContent = sub.hidden ? '+' : '\u2212'; };
    return [div('row', el('span', {}, label), b), sub];
  };
  const close = el('button', { type: 'button', className: 'close', ariaLabel: 'Close menu' }, '\u00d7');
  const nav = el('nav', { hidden: true }, div('row title', close, el('strong', {}, 'EXPLORE')),
    group('portfolio', 'Portfolio', 'portfolio'), group('projects', 'Projects', 'project'), group('services', 'Services', 'service'),
    div('sub', el('strong', {}, 'MORE FROM M26'), [['/', 'Home'], ['about', 'About'], ['staff', 'Meet the staff'], ['careers', 'Careers'], ['contact', 'Contact us']].map(([h, t]) => link(h, t))),
    div('navfoot', link('contact', 'Send an enquiry', 'btn')));
  close.onclick = () => { nav.hidden = true; };
  return nav;
}

function contactForm() {
  const field = (label, name, max, extra = {}, tag = 'input') => el('label', {}, label, el(tag, { name, maxLength: max, required: true, ...extra }));
  const service = el('select', { name: 'service' }, ['General enquiry', ...of('service').map(s => s.title)].map(t => el('option', {}, t)));
  const trap = el('input', { name: 'website', className: 'trap', tabIndex: -1, autocomplete: 'off' });
  const status = el('p', { role: 'status' });
  const send = el('button', { className: 'btn wide' }, 'Send your enquiry');
  const form = el('form', { className: 'panel' }, el('h2', {}, 'Tell us what you need'),
    field('Full name', 'name', 100), field('Email address', 'email', 90, { type: 'email' }), field('Phone number', 'phone', 30, { type: 'tel', required: false }),
    el('label', {}, 'Service you are interested in', service), field('Location', 'location', 100, { required: false }), field('Details', 'message', 1700, {}, 'textarea'), trap,
    el('label', { className: 'check' }, el('input', { type: 'checkbox', required: true }), 'I agree that Morgan26 may use these details to reply to me.'), send, status);
  form.onsubmit = async e => {
    e.preventDefault();
    if (trap.value) return;
    send.disabled = true;
    const f = new FormData(form);
    const { error } = await db.from('enquiries').insert({ name: f.get('name'), contact: [f.get('email'), f.get('phone')].filter(Boolean).join(' / '), message: `Service: ${f.get('service')}\nLocation: ${f.get('location') || '-'}\n\n${f.get('message')}`, consent: true });
    status.textContent = error ? 'Your enquiry was not sent. Please try again.' : 'Your enquiry was sent.';
    send.disabled = false;
    if (!error) form.reset();
  };
  return el('section', {}, form);
}

function content() {
  if (page === 'home') {
    const stats = [[of('portfolio').length, 'Developments'], [of('service').length, 'Services'], [of('project').length, 'Programmes']];
    return [hero(text('home'), false, link('services', 'Explore our services', 'btn light'), link('contact', 'Send an enquiry', 'btn ghost'), div('chips', ['Planning', 'Building', 'Managing'].map(t => el('span', {}, t)))),
      section('Who we are', 'From bare ground to a managed home', el('p', { className: 'body' }, text('about').body), link('about', 'Discover Morgan26', 'btn'), div('stats', stats.map(([n, t]) => div('stat', el('b', {}, String(n)), el('span', {}, t))))),
      section('What we do', 'Development and management under one roof', grid(of('service').slice(0, 3)), link('services', 'All services', 'btn')),
      section('Portfolio', 'Our developments', grid(of('portfolio').slice(0, 3), work), link('portfolio', 'View portfolio', 'btn')),
      cta()];
  }
  if (LISTS[page]) {
    const [kind, title] = LISTS[page], list = of(kind);
    return [el('section', { className: 'head' }, div('label', el('span', {}, '// Morgan26')), el('h1', {}, title),
      !list.length && el('p', {}, kind === 'career' ? 'No vacancies are open at the moment.' : 'Nothing has been added yet.'),
      grid(list, kind === 'portfolio' || kind === 'project' ? work : card)), cta()];
  }
  if (page === 'item') {
    const i = items.find(x => x.id === new URLSearchParams(location.search).get('id') && x.kind !== 'page' && x.kind !== 'faq');
    if (!i) return section('Sorry', 'This page is no longer available', link('/', 'Go home', 'btn'));
    document.title = i.title + ' | Morgan26';
    const more = of(i.kind).filter(x => x !== i).slice(0, 3);
    return [hero(i, true), section('Overview', 'About ' + i.title, el('p', { className: 'body' }, i.body || i.summary),
      div('dark', el('h3', {}, i.kind === 'career' ? 'Interested in this role?' : 'Want to know more?'),
        safeUrl(i.visit_url) && el('a', { href: i.visit_url, className: 'btn light', rel: 'noopener' }, 'Visit ' + i.title),
        link('contact', i.kind === 'career' ? 'Apply or ask' : 'Enquire', 'btn ghost'))),
      more.length && section('Explore more', 'You may also like', grid(more)), cta()];
  }
  const t = text(page);
  if (page === 'contact') return [el('section', { className: 'head' }, el('h1', {}, t.title), div('panel body', t.body)), contactForm(), faqs()];
  return [el('section', { className: 'head' }, el('h1', {}, t.title), safeUrl(t.image_url) && div('media', pic(t)), el('p', { className: 'body' }, t.body)), page === 'about' && cta()];
}

(async () => {
  let cached, error;
  try { cached = JSON.parse(sessionStorage.getItem('m26')); } catch {}
  if (cached && Date.now() - cached.at < 60000) items = cached.items;
  else {
    const res = await db.from('items').select('id,kind,slug,title,category,summary,body,image_url,visit_url').eq('published', true).order('sort').order('title').limit(500);
    error = res.error;
    items = res.data || (cached ? cached.items : []);
    if (res.data) try { sessionStorage.setItem('m26', JSON.stringify({ at: Date.now(), items })); } catch {}
    if (cached) error = null;
  }
  const nav = menu();
  const burger = el('button', { type: 'button', className: 'burger', ariaLabel: 'Open menu' }, '\u2630');
  burger.onclick = () => { nav.hidden = false; };
  const links = list => div('col', list.map(([h, t]) => link(h, t)));
  document.getElementById('root').replaceChildren(
    el('header', {}, el('a', { href: '/' }, el('img', { src: 'logo.png', alt: 'Morgan26 (Pty) Ltd' })), burger), nav,
    el('main', {}, error ? section('Error', 'The site could not load', el('p', {}, 'Please try again later.')) : content()),
    el('footer', {}, el('h2', {}, 'Building places. Looking after them.'),
      div('cols', links([['/', 'Home'], ['about', 'About'], ['portfolio', 'Portfolio'], ['projects', 'Projects'], ['careers', 'Careers'], ['contact', 'Contact']]), links(of('service').slice(0, 6).map(s => [url(s), s.title]))),
      el('p', { className: 'body' }, text('contact').body), el('p', {}, 'Morgan26 (Pty) Ltd. Registration number:2026/853606/07'),
      link('terms', 'Terms of use'), ' · ', link('privacy', 'Privacy notice'), div('mark', 'MORGAN26')));
})();
