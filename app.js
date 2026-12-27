const page = document.body.dataset.page;
const LISTS = { portfolio: ['portfolio', 'Portfolio'], projects: ['project', 'Projects'], services: ['service', 'Our services'], staff: ['staff', 'Meet the staff'], careers: ['career', 'Careers'] };
let items = [];
const link = (href, text, cls = '') => el('a', { href, className: cls }, text);
const of = kind => items.filter(i => i.kind === kind);
const text = slug => items.find(i => i.kind === 'page' && i.slug === slug) || { title: '', body: '' };
const pic = i => safeUrl(i.image_url) && el('img', { src: i.image_url, alt: i.title, loading: 'lazy' });
const card = i => el('article', {}, pic(i), el('h2', {}, i.title), i.category && el('p', { className: 'tag' }, i.category), el('p', {}, i.summary), link('item.html?id=' + i.id, 'View ' + i.title));
const intro = t => el('section', {}, el('h1', {}, t.title), el('p', { className: 'body' }, t.body));

function menu() {
  const group = (file, label, kind) => {
    const sub = el('div', { hidden: true }, link(file, 'All ' + label.toLowerCase()), of(kind).map(i => link('item.html?id=' + i.id, i.title)));
    const b = el('button', { type: 'button', className: 'plus', ariaLabel: 'Show ' + label }, '+');
    b.onclick = () => { sub.hidden = !sub.hidden; b.textContent = sub.hidden ? '+' : '\u2212'; };
    return [el('div', { className: 'row' }, el('span', {}, label), b), sub];
  };
  return el('nav', { hidden: true },
    group('portfolio.html', 'Portfolio', 'portfolio'), group('projects.html', 'Projects', 'project'), group('services.html', 'Services', 'service'),
    el('p', { className: 'tag' }, 'More from M26'),
    [['index.html', 'Home'], ['about.html', 'About'], ['staff.html', 'Meet the staff'], ['careers.html', 'Careers'], ['contact.html', 'Contact us'], ['terms.html', 'Terms of use'], ['privacy.html', 'Privacy notice']].map(([h, t]) => link(h, t)),
    link('contact.html', 'Send an enquiry', 'btn'));
}

function contactForm() {
  const field = (label, name, max, tag = 'input') => el('label', {}, label, el(tag, { name, required: true, maxLength: max }));
  const trap = el('input', { name: 'website', className: 'trap', tabIndex: -1, autocomplete: 'off' });
  const status = el('p', { role: 'status' });
  const send = el('button', { className: 'btn' }, 'Send enquiry');
  const form = el('form', {}, field('Name', 'name', 100), field('Email or phone', 'contact', 150), field('Message', 'message', 2000, 'textarea'), trap,
    el('label', { className: 'check' }, el('input', { type: 'checkbox', required: true }), 'I agree that Morgan26 may use these details to reply to me.'), send, status);
  form.onsubmit = async e => {
    e.preventDefault();
    if (trap.value) return;
    send.disabled = true;
    const f = new FormData(form);
    const { error } = await db.from('enquiries').insert({ name: f.get('name'), contact: f.get('contact'), message: f.get('message'), consent: true });
    status.textContent = error ? 'Your enquiry was not sent. Please try again.' : 'Your enquiry was sent.';
    send.disabled = false;
    if (!error) form.reset();
  };
  return el('section', {}, form);
}

function content() {
  if (page === 'home') return [intro(text('home')), el('section', { className: 'grid' }, [['portfolio.html', 'Portfolio', 'Our residential developments.'], ['services.html', 'Services', 'Development and property management.'], ['projects.html', 'Projects', 'Programmes beyond our main trade.']].map(([h, t, d]) => el('article', {}, el('h2', {}, t), el('p', {}, d), link(h, 'Explore ' + t.toLowerCase())))), el('section', { className: 'band' }, el('h2', {}, 'Careers'), link('careers.html', 'See careers'))];
  if (LISTS[page]) {
    const [kind, title] = LISTS[page], list = of(kind);
    return [el('section', {}, el('h1', {}, title), !list.length && el('p', {}, kind === 'career' ? 'No vacancies are open at the moment.' : 'Nothing has been added yet.')), el('section', { className: 'grid' }, list.map(card))];
  }
  if (page === 'item') {
    const i = items.find(x => x.id === new URLSearchParams(location.search).get('id') && x.kind !== 'page');
    if (!i) return intro({ title: 'Page not found', body: 'This item is no longer available.' });
    document.title = i.title + ' | Morgan26';
    return el('section', {}, el('h1', {}, i.title), i.category && el('p', { className: 'tag' }, i.category), pic(i), el('p', { className: 'body' }, i.body || i.summary),
      safeUrl(i.visit_url) && el('a', { href: i.visit_url, className: 'btn', rel: 'noopener' }, 'Visit ' + i.title),
      link('contact.html', i.kind === 'career' ? 'Apply or ask about this role' : 'Enquire', 'btn alt'));
  }
  return [intro(text(page)), page === 'contact' && contactForm()];
}

(async () => {
  const { data, error } = await db.from('items').select('*').eq('published', true).order('sort').order('title');
  items = data || [];
  const nav = menu();
  const burger = el('button', { type: 'button', className: 'burger', ariaLabel: 'Menu', ariaExpanded: 'false' }, '\u2630');
  burger.onclick = () => { nav.hidden = !nav.hidden; burger.ariaExpanded = String(!nav.hidden); burger.textContent = nav.hidden ? '\u2630' : '\u00d7'; };
  document.getElementById('root').replaceChildren(
    el('header', {}, el('a', { href: 'index.html' }, el('img', { src: 'logo.png', alt: 'Morgan26 (Pty) Ltd' })), burger), nav,
    el('main', {}, error ? el('section', {}, 'The site could not load. Please try again later.') : content()),
    el('footer', {}, el('p', {}, 'Morgan26 (Pty) Ltd. Registration number: [TO ADD]'), link('terms.html', 'Terms of use'), ' ', link('privacy.html', 'Privacy notice')));
})();
