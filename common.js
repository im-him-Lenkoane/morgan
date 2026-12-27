const db = supabase.createClient(SUPABASE_URL, SUPABASE_KEY);
// Text is only ever added as text nodes, so database content cannot inject HTML.
function el(tag, props = {}, ...kids) {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...kids.flat(Infinity).filter(Boolean));
  return n;
}
const safeUrl = u => /^https:\/\//i.test(u || '') ? u : '';
