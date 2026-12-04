'use strict';

/* ===== نصوص الواجهة ===== */
const I18N = {
  ar: {
    heading: 'مكتبة البرومبتات', subtitle: 'ابحث، انسخ، وشارك', search: 'ابحث في العنوان والنص والوسوم والأداة…',
    all: 'الكل', allTools: 'كل الأدوات', newest: 'الأحدث', alpha: 'أبجدي', reset: 'مسح الفلاتر',
    copy: 'نسخ', copied: '✓ تم النسخ', share: 'مشاركة', linkCopied: '✓ تم نسخ الرابط', failed: 'تعذّر النسخ',
    more: 'عرض المزيد', less: 'عرض أقل', count: (n, t) => `${n} من ${t} نتيجة`,
    none: 'لا توجد نتائج. جرّب كلمة أخرى أو امسح الفلاتر.', loading: 'جارٍ التحميل…',
    error: 'تعذّر تحميل البيانات. للمعاينة المحلية شغّل: make serve', other: 'English',
    tool: 'الأداة', sort: 'الترتيب',
  },
  en: {
    heading: 'Prompt Library', subtitle: 'Search, copy and share', search: 'Search title, prompt, tags and tool…',
    all: 'All', allTools: 'All tools', newest: 'Newest', alpha: 'A–Z', reset: 'Clear filters',
    copy: 'Copy', copied: '✓ Copied', share: 'Share', linkCopied: '✓ Link copied', failed: 'Copy failed',
    more: 'Show more', less: 'Show less', count: (n, t) => `${n} of ${t} results`,
    none: 'No results. Try another term or clear the filters.', loading: 'Loading…',
    error: 'Could not load data. For local preview run: make serve', other: 'العربية',
    tool: 'Tool', sort: 'Sort',
  },
};

/* ===== الحالة ===== */
const DEFAULTS = { q: '', cat: '', sub: '', tool: '', sort: 'new', id: '' };
let state = { ...DEFAULTS };
let prompts = [];
let categories = [];
let lang = loadLang();
let loadStatus = 'loading';

const $ = (id) => document.getElementById(id);
const t = (key) => I18N[lang][key];

function loadLang() {
  try {
    const saved = localStorage.getItem('lang');
    if (saved === 'ar' || saved === 'en') return saved;
  } catch { /* التخزين غير متاح */ }
  return navigator.language.startsWith('ar') ? 'ar' : 'en';
}

/* ===== URL hash ===== */
function readHash() {
  const params = new URLSearchParams(location.hash.slice(1));
  state = { ...DEFAULTS };
  for (const key of Object.keys(DEFAULTS)) {
    if (params.has(key)) state[key] = params.get(key);
  }
}

function writeHash() {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(state)) {
    if (value && value !== DEFAULTS[key]) params.set(key, value);
  }
  const hash = params.toString();
  // replaceState لا يملأ سجل المتصفح ولا يطلق hashchange
  history.replaceState(null, '', hash ? `#${hash}` : location.pathname + location.search);
}

// أي تغيير في الفلاتر يلغي وضع "برومبت واحد"
function update(changes) {
  Object.assign(state, { id: '' }, changes);
  writeHash();
  render();
}

/* ===== أدوات مساعدة ===== */
// توحيد النص للبحث: حالة الأحرف والتشكيل وأشكال الألف والياء والتاء المربوطة
function normalize(text) {
  return String(text || '').toLowerCase()
    .replace(/[ً-ٰٟـ]/g, '')
    .replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه');
}

// اتجاه النص حسب اللغة الغالبة فيه
function direction(text) {
  const arabic = (text.match(/[؀-ۿݐ-ݿ]/g) || []).length;
  const latin = (text.match(/[A-Za-z]/g) || []).length;
  return arabic > latin ? 'rtl' : 'ltr';
}

// إنشاء عنصر. نستخدم textContent فقط لمنع حقن HTML
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

const catName = (item) => (lang === 'en' && item.name_en) || item.name;

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // بديل للمتصفحات القديمة أو السياق غير الآمن
    const area = el('textarea');
    area.value = text;
    document.body.append(area);
    area.select();
    const ok = document.execCommand('copy');
    area.remove();
    return ok;
  }
}

async function copyWithFeedback(button, text, doneKey) {
  const original = button.dataset.label;
  const ok = await copyText(text);
  button.textContent = t(ok ? doneKey : 'failed');
  button.classList.toggle('done', ok);
  clearTimeout(button.timer);
  button.timer = setTimeout(() => {
    button.textContent = original;
    button.classList.remove('done');
  }, 1600);
}

/* ===== العرض ===== */
function filtered() {
  if (state.id) return prompts.filter((p) => p.id === state.id);
  const words = normalize(state.q).split(/\s+/).filter(Boolean);
  const result = prompts.filter((p) => {
    if (state.cat && p.category !== state.cat) return false;
    if (state.sub && p.subcategory !== state.sub) return false;
    if (state.tool && p.tool !== state.tool) return false;
    const haystack = normalize([p.title, p.prompt, p.tool, ...(p.tags || [])].join(' '));
    return words.every((w) => haystack.includes(w));
  });
  return result.sort(state.sort === 'az'
    ? (a, b) => a.title.localeCompare(b.title, lang)
    : (a, b) => b.created.localeCompare(a.created));
}

function chip(label, active, onClick) {
  const button = el('button', 'chip', label);
  button.type = 'button';
  button.setAttribute('aria-pressed', String(active));
  button.addEventListener('click', onClick);
  return button;
}

function renderFilters() {
  $('categories').replaceChildren(
    chip(t('all'), !state.cat, () => update({ cat: '', sub: '' })),
    ...categories.map((c) => chip(catName(c), state.cat === c.id, () => update({ cat: c.id, sub: '' }))),
  );

  const subs = categories.find((c) => c.id === state.cat)?.subcategories || [];
  $('subcategories').hidden = subs.length === 0;
  $('subcategories').replaceChildren(
    chip(t('all'), !state.sub, () => update({ sub: '' })),
    ...subs.map((s) => chip(catName(s), state.sub === s.id, () => update({ sub: s.id }))),
  );

  const tools = [...new Set(prompts.map((p) => p.tool).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  $('tool').replaceChildren(new Option(t('allTools'), ''), ...tools.map((name) => new Option(name, name)));
  $('tool').value = state.tool;
  $('sort').replaceChildren(new Option(t('newest'), 'new'), new Option(t('alpha'), 'az'));
  $('sort').value = state.sort;
  if ($('search').value !== state.q) $('search').value = state.q;
}

function card(p) {
  const article = el('article', state.id === p.id ? 'card highlight' : 'card');
  const dir = direction(p.prompt);

  const title = el('h2', '', p.title);
  title.dir = 'auto';

  const category = categories.find((c) => c.id === p.category);
  const sub = category?.subcategories.find((s) => s.id === p.subcategory);
  const path = [category && catName(category), sub && catName(sub)].filter(Boolean).join(' > ');
  const meta = el('p', 'muted', [path, p.tool].filter(Boolean).join(' · '));

  const tags = el('div', 'tags');
  for (const tag of p.tags || []) {
    const item = el('span', 'tag', `#${tag}`);
    item.dir = 'auto';
    tags.append(item);
  }

  const body = el('pre', 'prompt', p.prompt);
  body.dir = dir;
  article.append(title, meta, tags, body);

  // "عرض المزيد" للنصوص الطويلة فقط
  const isLong = p.prompt.length > 220 || p.prompt.split('\n').length > 5;
  if (isLong && state.id !== p.id) {
    body.classList.add('clamped');
    const toggle = el('button', 'link', t('more'));
    toggle.type = 'button';
    toggle.setAttribute('aria-expanded', 'false');
    toggle.addEventListener('click', () => {
      const closed = body.classList.toggle('clamped');
      toggle.textContent = t(closed ? 'more' : 'less');
      toggle.setAttribute('aria-expanded', String(!closed));
    });
    article.append(toggle);
  }

  if (p.notes) {
    const notes = el('p', 'muted notes', p.notes);
    notes.dir = 'auto';
    article.append(notes);
  }

  const actions = el('div', 'actions');
  const buttons = [
    ['copy', 'btn primary', 'copied', () => p.prompt],
    ['share', 'btn', 'linkCopied', () => `${location.href.split('#')[0]}#id=${encodeURIComponent(p.id)}`],
  ];
  for (const [key, className, doneKey, getText] of buttons) {
    const button = el('button', className, t(key));
    button.type = 'button';
    button.dataset.label = t(key);
    button.addEventListener('click', () => copyWithFeedback(button, getText(), doneKey));
    actions.append(button);
  }
  article.append(actions);
  return article;
}

function render() {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
  document.querySelectorAll('[data-i18n]').forEach((node) => { node.textContent = t(node.dataset.i18n); });
  $('lang').textContent = t('other');
  $('search').placeholder = t('search');
  $('search').setAttribute('aria-label', t('search'));
  $('tool').setAttribute('aria-label', t('tool'));
  $('sort').setAttribute('aria-label', t('sort'));

  renderFilters();

  const items = loadStatus === 'ready' ? filtered() : [];
  $('list').replaceChildren(...items.map(card));
  $('count').textContent = loadStatus === 'ready' ? t('count')(items.length, prompts.length) : '';
  $('status').hidden = items.length > 0;
  $('status').textContent = t(loadStatus === 'ready' ? 'none' : loadStatus);
}

/* ===== البداية ===== */
async function loadJson(url) {
  const response = await fetch(url, { cache: 'no-cache' });
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response.json();
}

function bindEvents() {
  $('search').addEventListener('input', (e) => update({ q: e.target.value }));
  $('tool').addEventListener('change', (e) => update({ tool: e.target.value }));
  $('sort').addEventListener('change', (e) => update({ sort: e.target.value }));
  $('reset').addEventListener('click', () => update({ ...DEFAULTS }));
  $('lang').addEventListener('click', () => {
    lang = lang === 'ar' ? 'en' : 'ar';
    try { localStorage.setItem('lang', lang); } catch { /* تجاهل */ }
    render();
  });
  window.addEventListener('hashchange', () => { readHash(); render(); });
}

async function init() {
  readHash();
  bindEvents();
  render();
  try {
    [categories, prompts] = await Promise.all([loadJson('data/categories.json'), loadJson('data/prompts.json')]);
    loadStatus = 'ready';
  } catch (error) {
    console.error(error);
    loadStatus = 'error';
  }
  render();
}

init();
