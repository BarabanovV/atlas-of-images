'use strict';
const byId = (id) => document.getElementById(id);
const main = byId('main'),
  sheet = byId('sheet'),
  toast = byId('toast');
const paths = {
  desk: 'M3 4H21V17H3ZM12 17V21M8 21H16',
  catalog: 'M3 3H10V10H3ZM14 3H21V10H14ZM3 14H10V21H3ZM14 14H21V21H14Z',
  heart: 'M12 21C9 18 2 14 2 8.5A5.5 5.5 0 0 1 12 5.5A5.5 5.5 0 0 1 22 8.5C22 14 15 18 12 21Z',
  settings:
    'M10 2H14L14.7 4.5L17 5.8L19.6 5L21.6 8.5L19.8 10.4V13.6L21.6 15.5L19.6 19L17 18.2L14.7 19.5L14 22H10L9.3 19.5L7 18.2L4.4 19L2.4 15.5L4.2 13.6V10.4L2.4 8.5L4.4 5L7 5.8L9.3 4.5ZM15.6 12A3.6 3.6 0 1 1 8.4 12A3.6 3.6 0 1 1 15.6 12',
  refresh: 'M20 5V11H14M20 11A8 8 0 1 0 19 16',
  search: 'M18 10.5A7.5 7.5 0 1 1 3 10.5A7.5 7.5 0 1 1 18 10.5M16 16L21 21',
  filter:
    'M3 7H7M11 7H21M3 17H13M17 17H21M11 7A2 2 0 1 0 7 7A2 2 0 1 0 11 7M17 17A2 2 0 1 0 13 17A2 2 0 1 0 17 17',
  size: 'M3 3H8V8H3ZM3 16H8V21H3ZM16 3H21V8H16ZM16 16H21V21H16ZM12 3V8M12 16V21M3 12H8M16 12H21M12 12h.1',
  close: 'M6 6L18 18M6 18L18 6',
  prev: 'M16 5L9 12L16 19',
  next: 'M8 5L15 12L8 19',
  info: 'M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12M12 11V17M12 7V7.5',
  play: 'M7 4L20 12L7 20Z',
  pause: 'M6 5H9V19H6ZM15 5H18V19H15Z',
  arrow: 'M5 12H20M12 5L5 12L12 19',
  out: 'M7 17L19 5M8 5H19V16',
  check: 'M4 13L9 18L20 6',
  plus: 'M4 12H20M12 4V20',
  block: 'M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12M5 5L19 19',
  down: 'M6 9L12 15L18 9',
  previous: 'M5 5V19M19 5L8 12L19 19Z',
  skip: 'M19 5V19M5 5L16 12L5 19Z',
};
const mark = `<div class="brand"><svg aria-hidden="true" viewBox="0 0 32 38">
  <path d="M2 36V16a14 14 0 0 1 28 0v20" fill="none" stroke="currentColor" stroke-width="4"/>
  <circle cx="16" cy="21" r="6.8" fill="#b88952"/></svg><span>Atlas of Images</span></div>`;
const icon = (name) =>
  `<svg aria-hidden="true" fill="${['play', 'pause'].includes(name) ? 'currentColor' : 'none'}" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`;
const esc = (s) => String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('"', '&quot;');
const work = (id) => works.find((w) => w.id === id);
const live = Boolean(window.atlasClient);
const lang = live ? profile.language : new URLSearchParams(location.search).get('lang') || 'en';
let language = locales.includes(lang) ? lang : 'en';
const local = (str) => str.split('|')[locales.indexOf(language)];
const t = (key) => local(labels[key]);
const normalize = (str) => str.toLocaleLowerCase().normalize('NFD').replace(/\p{M}/gu, '');
const imageURL = (item, large = false) => {
  if (live && profile.windows) return `https://atlas.invalid/${large ? 'preview' : 'thumb'}/${item.id}?v=${retryToken}`;
  return live && large ? `atlas://preview/${item.id}?v=${retryToken}` : (window.atlasMedia || {})[item.id] || item.image;
};
function initial() {
  return {
    page: 'catalog',
    origin: 'catalog',
    section: 'all',
    filter: 'all',
    query: '',
    size: 'pair',
    current: works[0].id,
    preview: works[0].id,
    previous: [],
    browsed: new Set(),
    previewBack: [],
    previewForward: [],
    savedScroll: 0,
    selected: null,
    favorites: new Set(['1947.196', 'PIA15658']),
    excluded: new Set(),
    mine: new Set(),
    mode: 'bySection',
    categories: new Set(sections),
    minutes: 5,
    weight: 2,
    active: true,
    appliedStyle: 'glow',
    style: 'glow',
    fail: false,
    deadline: Date.now() + 300000,
    left: 300000,
  };
}
const aliases = {
  'Eadweard J. Muybridge': 'Эдвард Майбридж Мейбридж',
  'Eugène Atget': 'Эжен Атже',
  'Édouard Baldus': 'Эдуар Бальдюс Бальдус',
  'Claude Monet': 'Клод Моне',
  'Vincent van Gogh': 'Винсент Ван Гог Ван-Гог',
  'Pierre-Auguste Renoir': 'Пьер Огюст Ренуар',
  'Albert Bierstadt': 'Альберт Бирштадт',
  'George Inness': 'Джордж Иннесс',
};
let state = { ...initial(), ...(live ? initialProfile() : {}) },
  dismiss,
  lastFocus,
  mode = '',
  layoutWidth = 0;
const pressed = (value) => `aria-pressed="${Boolean(value)}"`;
const button = (action, label, symbol, cls = '', extra = '') =>
  `<button type="button" class="${cls}" data-action="${action}" title="${t(label)}" aria-label="${t(label)}" ${extra}>${symbol ? icon(symbol) : ''}${cls.includes('ico') ? '' : `<span>${t(label)}</span>`}</button>`;
const current = (key) => state.page === key || (state.page === 'detail' && state.origin === key);
const favorite = (id) =>
  button(
    'favorite',
    state.favorites.has(id) ? 'remove' : 'add',
    'heart',
    'love ico',
    `data-id="${id}" ${pressed(state.favorites.has(id))}`,
  );
function badge(id) {
  const hint = state.excluded.has(id) ? 'blocked' : state.current === id ? 'current' : null;
  return hint ? `<span class="badge">${icon(hint === 'blocked' ? 'block' : 'desk')}${t(hint)}</span>` : '';
}
function updateBadges(old, current) {
  for (const id of [old, current]) {
    const media = main.querySelector(`[data-action=detail][data-id="${id}"] .media`);
    if (!media) continue;
    media.querySelector('.badge')?.remove();
    media.insertAdjacentHTML('beforeend', badge(id));
  }
}
function picture(item, showBadge = false) {
  return `<span class="media" style="aspect-ratio:${item.ratio}" data-thumb="${item.id}" aria-busy="true">
    ${showBadge ? badge(item.id) : ''}</span>`;
}

// Keep the backlog in the viewport, before either desktop bridge queues work.
const nearby = new Set();
const delays = new Map();
const retryDelays = [1000, 4000];
const thumbnailLimit = 3; // Match the native image pool.
let inFlight = 0, thumbFrame = 0, wakeUp = 0, requestNumber = 0;
const rows = new IntersectionObserver((entries) => {
  for (const { target, isIntersecting } of entries) {
    if (!target.isConnected) continue;
    if (isIntersecting) nearby.add(target);
    else nearby.delete(target);
    target.classList.toggle('nearby', isIntersecting);
  }
  scheduleThumbnails();
}, { root: main, rootMargin: '260px 0px' });

function resetThumbnails() {
  rows.disconnect();
  nearby.clear();
  clearTimeout(wakeUp);
}

function scheduleThumbnails() {
  if (!thumbFrame && !document.hidden) thumbFrame = requestAnimationFrame(loadThumbnails);
}
document.addEventListener('visibilitychange', scheduleThumbnails);

// A host can ask us to wait longer than the ordinary network retry interval.
function deferThumbnail(id, ms) {
  delays.set(id, performance.now() + ms);
}

function loadThumbnails() {
  thumbFrame = 0;
  clearTimeout(wakeUp);
  if (document.hidden || inFlight >= thumbnailLimit) return;
  const bounds = main.getBoundingClientRect();
  const candidates = [];
  const current = document.querySelector('#player [data-thumb]');
  if (current?.offsetWidth) candidates.push(current);
  const ahead = [];
  for (const row of nearby) {
    const rect = row.getBoundingClientRect();
    const list = rect.bottom > bounds.top && rect.top < bounds.bottom ? candidates : ahead;
    list.push(...row.querySelectorAll('[data-thumb]'));
  }
  let wait = Infinity;
  for (const media of candidates.concat(ahead)) {
    const id = media.dataset.thumb;
    const remaining = Math.max(Number(media.dataset.retryAt || 0), delays.get(id) || 0) - performance.now();
    if (remaining > 0) {
      wait = Math.min(wait, remaining);
      continue;
    }
    delays.delete(id);
    fetchThumbnail(media, id);
    if (inFlight >= thumbnailLimit) return;
  }
  if (wait < Infinity) wakeUp = setTimeout(scheduleThumbnails, Math.ceil(wait));
}

function fetchThumbnail(media, id) {
  delete media.dataset.thumb;
  inFlight++;
  const img = new Image();
  img.alt = '';
  img.decoding = 'async';
  img.onload = img.onerror = (event) => {
    img.onload = img.onerror = null;
    inFlight--;
    scheduleThumbnails();
    if (!media.isConnected) return;
    if (event.type === 'load') {
      media.prepend(img);
      media.removeAttribute('aria-busy');
      return;
    }
    const attempt = Number(media.dataset.attempt || 0);
    if (attempt < retryDelays.length) {
      media.dataset.attempt = attempt + 1;
      media.dataset.retryAt = performance.now() + retryDelays[attempt];
      media.dataset.thumb = id;
      return;
    }
    media.removeAttribute('aria-busy');
    const tile = media.closest('.tile');
    if (tile) {
      tile.insertAdjacentHTML(
        'beforeend',
        button('retryThumb', 'retryThumb', 'refresh', 'retry-thumb', `data-id="${id}"`),
      );
    }
  };
  const url = imageURL(work(id));
  // WebKit can reuse an empty scheme response. Give each new attempt its own URL.
  img.src = live && !url.startsWith('data:') ? url + (url.includes('?') ? '&' : '?') + 'n=' + ++requestNumber : url;
}
function header() {
  document.documentElement.lang = language;
  const tab = (name, svg, style = '') =>
    button(name, name, svg, style, current(name) ? 'aria-current="page"' : '');
  byId('top').innerHTML =
    mark +
    `<nav>${tab('desk', 'desk')}${tab('catalog', 'catalog')}${tab('favorites', 'heart')}</nav>${tab('settings', 'settings', 'right')}`;
}
function allowed(item) {
  return (
    Boolean(item) &&
    !state.excluded.has(item.id) &&
    (live
      ? state.eligible.has(item.id)
      : state.mode === 'mine'
        ? state.mine.has(item.id)
        : state.categories.has(item.section))
  );
}
const pool = () => works.filter(allowed);
function matches() {
  const q = normalize(state.query.trim());
  return works.filter(
    (w) =>
      ((state.page !== 'favorites' && !(state.page === 'detail' && state.origin === 'favorites')) ||
        state.favorites.has(w.id)) &&
      (!live || !topic || w.tags.includes(topic)) &&
      (state.section === 'all' || w.section === state.section) &&
      (state.filter === 'all' || (state.filter === 'active' ? allowed(w) : state[state.filter].has(w.id))) &&
      normalize(local(w.title) + ' ' + w.artist + ' ' + (aliases[w.artist] || '')).includes(q),
  );
}
function catalog() {
  return `<div class="wrap"><div class="line"><h1>${t(state.page)}<span id="count" aria-live="polite"></span></h1>
    <div class="search">${icon('search')}<input id="query" aria-label="${t('search')}" placeholder="${t('search')}" value="${esc(state.query)}" autocomplete="off">
    <kbd id="slash">/</kbd>${button('clear', 'clear', 'close', 'ico')}</div></div>
    <div class="tools"><div class="tabs">${live ? sectionControls() : ['all', ...sections].map((s) => button('section', s, null, 'chip' + (state.section === s ? ' selected' : ''), `data-id="${s}" ${pressed(state.section === s)}`)).join('')}</div>
    <div class="group">${button('filter', state.filter === 'all' ? 'statusFilter' : state.filter, 'filter', state.filter === 'all' ? '' : 'tinted', 'aria-haspopup="dialog"')}
    <span class="sep"></span>${button('size', 'size', 'size', '', 'aria-haspopup="dialog"')}</div></div>
    <div id="grid"></div></div>`;
}
function tile(item, height) {
  const title = local(item.title);
  const byline = [item.artist, item.date, item.license].filter(Boolean).join(' · ');
  const dimensions = height ? ` style="width:${Math.floor(height * item.ratio)}px;--thumb:${height}px"` : '';
  return `<article class="tile"${dimensions}>
    <button class="art-link" data-action="detail" data-id="${item.id}" title="${title}">
      ${picture(item, true)}<span class="legend"><span class="title">${title}</span><span class="by">${byline}</span>
      ${!height && item.caption ? `<span class="story">${local(item.caption)}</span>` : ''}</span>
    </button>${favorite(item.id)}</article>`;
}
function fitStories(grid) {
  const top = grid.getBoundingClientRect().top + main.scrollTop - main.getBoundingClientRect().top;
  grid.style.setProperty('--room', Math.round(main.clientHeight - top) + 'px');
}
function drawGrid() {
  resetThumbnails();
  const items = matches(),
    grid = byId('grid');
  layoutWidth = grid.clientWidth;
  byId('count').textContent = items.length;
  byId('slash').hidden = Boolean(state.query);
  main.querySelector('[data-action=clear]').hidden = !state.query;
  const stories = ['solo', 'pair'].includes(state.size);
  grid.className = stories ? state.size : '';
  if (!items.length) {
    const noFav = state.page === 'favorites' && !works.some((w) => state.favorites.has(w.id));
    const none = state.section !== 'all' && !works.some((w) => w.section === state.section);
    grid.innerHTML = `<div class="empty">${icon(noFav ? 'heart' : 'search')}<h2>${t(noFav ? 'noFav' : none ? 'noSection' : 'empty')}</h2>
      ${noFav ? button('catalog', 'return', null, 'primary') : button('resetFilters', 'resetFilters', null, 'primary')}</div>`;
    return;
  }
  const gap = layoutWidth < 640 ? 14 : 22,
    target = { large: 390, normal: 284, small: 200 }[state.size];
  const cols = stories
    ? (state.size === 'pair' && layoutWidth >= 700 ? 2 : 1)
    : Math.max(1, Math.min(6, Math.round((layoutWidth + gap) / (target + gap))));
  if (stories) fitStories(grid);
  grid.style.setProperty('--gap', gap + 'px');
  let parts = [];
  for (let i = 0; i < items.length; i += cols) {
    const row = items.slice(i, i + cols);
    if (stories) {
      parts.push(`<div class="strip">${row.map((w) => tile(w)).join('')}</div>`);
      continue;
    }
    const total = row.reduce((n, w) => n + w.ratio, 0);
    const height = Math.min(
      (layoutWidth - (row.length - 1) * gap) / total,
      row.length < cols ? target * 0.82 : layoutWidth * 0.98,
    );
    const tiles = row.map((w) => tile(w, height));
    parts.push(`<div class="strip">${tiles.join('')}</div>`);
  }
  grid.innerHTML = parts.join('');
  for (const row of grid.children) rows.observe(row);
}
function player() {
  const item = work(state.current);
  const now = item
    ? `<div class="now"><button data-action="desk" class="current-link" title="${t('returnCurrent')}">${picture(item)}
    <span><small>${t('current')}</small><b>${local(item.title)}</b></span></button>
    ${button('info', 'info', 'info', 'ico', 'aria-keyshortcuts="Control+Shift+I"')}</div>`
    : `<div class="now">${button('catalog', 'chooseFirst', 'catalog')}</div>`;
  byId('player').innerHTML = now +
    `<div class="transport">${button('previous', 'prev', 'previous', 'ico', state.previous.some((id) => id !== state.current && allowed(work(id))) ? '' : 'disabled')}
    ${button('toggle', state.active ? 'pause' : 'play', state.active ? 'pause' : 'play', 'primary ico')}
    ${button('skip', 'changeNow', 'skip', 'change-now', pool().length ? '' : 'disabled')}</div>
    <button class="status" data-action="settings" title="${t('settings')}"><span>
    <span class="timer-name"><i class="dot ${state.active ? '' : 'off'}"></i>${t('rotation')} · ${state.minutes} ${t('minute')}</span>
    <small id="countdown"></small></span>${icon('next')}</button>`;
  scheduleThumbnails();
  clock();
}
function clock() {
  if (!byId('countdown')) return;
  const sec = Math.max(0, Math.ceil((state.deadline - Date.now()) / 1000));
  byId('countdown').textContent = state.active
    ? `${t('in')} ${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`
    : t('paused');
}
function sourceBlock(w) {
  const credit = w.attribution
    ? `<details><summary>${t('attribution')}</summary><textarea readonly rows="6" aria-label="${t('attribution')}">${w.attribution[language]}</textarea></details>`
    : '';
  const links =
    `<a target="_blank" rel="noopener noreferrer" href="${w.source}">${t('source')} ${icon('out')}</a>` +
    (w.terms
      ? `<a target="_blank" rel="noopener noreferrer" href="${w.terms}">${t('terms')} ${icon('out')}</a>`
      : '');
  return `<details class="provenance"><summary>${t('rights')}</summary>
    <p class="credit">${w.credits ? w.credits[language] : w.credit}</p><div class="row">${links}</div>${credit}</details>`;
}
function aboutPanel(close) {
  const repository = 'https://github.com/BarabanovV/atlas-of-images';
  const licenses = window.atlasClient?.photoLicenses;
  return `<div class="line"><h2 id="modal-heading">${t('about')}</h2>${close}</div>
    ${mark}<p class="meta">${live ? esc(window.atlasClient.appVersion || '0.4.1 dev') : '0.4.1 · ' + t('preview')}</p>
    <p class="copy">${t('description')}</p>
    <dl><dt>${t('developer')}</dt><dd>Vladimir Barabanov</dd>
    ${live ? `<dt>${t('catalogVersion')}</dt><dd>${esc(window.atlasClient.version)}</dd>` : ''}
    <dt>${t('softwareLicense')}</dt><dd>MIT</dd></dl>
    ${licenses?.length ? `<details class="provenance photo-licenses"><summary>${t('photoLicenses')}</summary>
      <ul>${licenses.map((name) => `<li>${esc(name)}</li>`).join('')}</ul><p class="credit">${t('photoTerms')}</p></details>` : ''}
    <a target="_blank" rel="noopener noreferrer" href="${repository}">${t('repository')} ${icon('out')}</a>`;
}
function alreadySet() {
  return displayed() === state.current && state.style === state.appliedStyle;
}

function intro(w) {
  return `<p class="meta">${[w.artist, w.date, w.license].filter(Boolean).join(' · ')}</p><p class="copy">${local(w.caption)}</p>${sourceBlock(w)}`;
}
function detail() {
  const single = state.page === 'detail',
    w = work(single ? state.selected : state.preview);
  if (!w) {
    return `<div class="wrap"><h1>${t('desk')}</h1><div class="empty">
      ${icon('desk')}<h2>${t('none')}</h2>${button('settings', 'settings', null, 'primary')}</div></div>`;
  }
  const same = w.id === state.current,
    pending = same && state.appliedStyle !== state.style;
  const canBrowse = single
    ? matches().length > 1
    : works.some((item) => item.id !== w.id && allowed(item));
  const noAction = same && !pending;
  const excluded = state.excluded.has(w.id),
    mine = state.mine.has(w.id);
  return `<div class="wrap"><div class="line">
    ${single ? button('back', state.origin, 'arrow') : `<h1>${t('desk')}</h1>`}
    ${!same && state.current ? button('returnCurrent', 'returnCurrent', 'desk', 'outline') : ''}</div>
    <div class="detail"><div class="art"><div class="wall ${state.style}" style="--surround:url('${imageURL(w)}')">
      <img alt="${local(w.title)}" src="${imageURL(w, true)}" id="large-image">
      ${canBrowse ? button('prevArt', 'prevArt', 'prev', 'art-arrow ico', 'aria-keyshortcuts="ArrowLeft"') + button('nextArt', 'nextArt', 'next', 'art-arrow ico', 'aria-keyshortcuts="ArrowRight"') : ''}</div>
      <div class="preview-hint">${canBrowse ? t(single ? 'browseOnly' : 'browseSelection') : ''}</div></div>
    <section class="caption"><div class="kicker">${t(w.section)}</div><h1 id="work-title" tabindex="-1">${local(w.title)}</h1>
    ${intro(w)}
    <div class="buttons">${
      noAction
        ? `<span class="installed" role="status">${icon('check')}${t('installed')}</span>`
        : button('apply', pending ? 'applyNow' : 'apply', 'desk', 'primary', 'disabled')
    }${favorite(w.id)}</div>
    <div class="row">${button('mine', mine ? 'unselect' : 'include', mine ? 'check' : 'plus', 'extra', pressed(mine))}
    ${button('exclude', excluded ? 'restore' : 'exclude', 'block', 'extra', pressed(excluded))}</div>
    <p id="apply-note" role="status" class="muted">${t('loading')}</p></section></div></div>`;
}
function render(reset = true) {
  header();
  main.innerHTML =
    state.page === 'settings'
      ? settings()
      : ['catalog', 'favorites'].includes(state.page)
        ? catalog()
        : detail();
  if (byId('grid')) drawGrid();
  else resetThumbnails();
  if (reset) main.scrollTop = 0;
  player();
}
function settings() {
  const select = (key, values, selected, format) =>
    `<label class="set">${t(key)}<select id="${key}">${values
      .map((v) => `<option value="${v}" ${selected === v ? 'selected' : ''}>${format(v)}</option>`)
      .join('')}</select></label>`;
  const w = work(state.current) || works[0];
  return `<div class="wrap settings"><h1>${t('settings')}</h1>
    <div class="set"><span>${t('from')}</span><div class="tabs">${['bySection', 'mine']
      .map((k) =>
        button(
          'mode',
          k,
          null,
          'chip' + (state.mode === k ? ' selected' : ''),
          `data-id="${k}" ${pressed(state.mode === k)}`,
        ),
      )
      .join('')}</div></div>
    <div class="set">${
      state.mode === 'bySection'
        ? live
          ? categoryControls()
          : `<div class="control">${sections
              .map(
                (k) =>
                  `<label><input type="checkbox" name="category" value="${k}" ${state.categories.has(k) ? 'checked' : ''}> ${t(k)}</label>`,
              )
              .join('')}</div>`
        : `<p>${t('manualHint')}</p>${button('showMine', 'mine', 'catalog', 'outline')}`
    }
      <small id="eligible">${pool().length ? t('count') + ' · ' + pool().length : t('none')}</small></div>
    ${select('interval', [1, 5, 10, 15, 30, 60], state.minutes, (v) => v + ' ' + t('minute'))}
    ${select('freq', [1, 2, 3, 5], state.weight, (v) => v + '×')}
    <div class="set"><span>${t('surround')}</span><div class="options">${['glow', 'gallery', 'blur']
      .map(
        (k) =>
          `<button class="option" data-action="style" data-id="${k}" ${pressed(state.style === k)}>
       <span class="${k}" style="--surround:url('${imageURL(w)}')"><img src="${imageURL(w)}" alt=""></span>${t(k)}</button>`,
      )
      .join('')}</div>
      <p>${t('explain')}</p></div>
    ${select('lang', locales, language, (v) => ({ en: 'English', ru: 'Русский', es: 'Español', ca: 'Català' })[v])}
    ${live ? shortcutControls() : `<div class="set"><span>${t('info')}</span><kbd>Ctrl + Shift + I</kbd></div>`}
    <div class="set">${button('about', 'about', 'info', 'outline', 'aria-haspopup="dialog"')}</div>
    ${
      live
        ? ''
        : `<div class="set"><small>${t('demo')}</small>${button('reset', 'reset', null, 'outline')}</div>
    <label class="set">${t('fail')}<input id="fail" type="checkbox" ${state.fail ? 'checked' : ''}></label>`
    }</div>`;
}

function message(key, undoId) {
  clearTimeout(dismiss);
  toast.innerHTML = t(key) + (undoId ? button('undo', 'undo', null, '', `data-id="${undoId}"`) : '');
  toast.hidden = false;
  dismiss = setTimeout(() => (toast.hidden = true), undoId ? 6500 : 3000);
}
function showPanel(kind, opener = document.activeElement) {
  if (!sheet.open) {
    lastFocus = opener;
    if (lastFocus === document.body) lastFocus = byId('player').querySelector('[data-action=info]');
  }
  mode = kind;
  const close = button('close', 'close', 'close', 'ico', 'autofocus');
  if (kind === 'about') {
    sheet.className = 'about';
    sheet.innerHTML = aboutPanel(close);
  } else if (live && ['collections', 'topics'].includes(kind)) {
    sheet.className = 'menu refiner';
    sheet.innerHTML = topicsPanel(kind, close);
  } else if (kind === 'info') {
    const w = work(state.current);
    sheet.className = 'reading';
    byId('desktop-preview')?.remove();
    sheet.insertAdjacentHTML(
      'beforebegin',
      `<div id="desktop-preview" class="wall ${state.appliedStyle}" aria-hidden="true"
      style="--surround:url('${imageURL(w)}')"><img src="${imageURL(w)}" alt=""></div>`,
    );
    sheet.innerHTML = `${close}<div class="headnote">${mark}</div>
      <h2 id="modal-heading">${local(w.title)}</h2>${intro(w)}`;
  } else {
    const options = kind === 'size' ? ['solo', 'pair', 'large', 'normal', 'small'] : ['all', 'active', 'mine', 'excluded'];
    sheet.className = 'menu';
    sheet.innerHTML =
      `<div class="line"><h2 id="modal-heading">${t(kind === 'size' ? kind : 'statusFilter')}</h2>${close}</div>` +
      options
        .map((key) =>
          button(
            'pick',
            key === 'all' ? 'anyStatus' : key,
            state[kind] === key ? 'check' : null,
            'pick',
            `data-id="${key}" ${pressed(state[kind] === key)}`,
          ),
        )
        .join('');
  }
  if (!sheet.open) sheet.showModal();
  sheet.scrollTop = 0;
  (sheet.querySelector('[aria-pressed=true]') || sheet.querySelector('[autofocus]')).focus();
}
sheet.addEventListener('close', () => {
  byId('desktop-preview')?.remove();
  if (lastFocus?.dataset.action === 'topics' || lastFocus?.dataset.action === 'collections') {
    main.querySelector(`[data-action="${lastFocus.dataset.action}"]`)?.focus({ preventScroll: true });
  } else if (lastFocus?.isConnected) lastFocus.focus({ preventScroll: true });
  else document.querySelector('#player [data-action=info]').focus({ preventScroll: true });
  mode = '';
});
function shortcut() {
  if (live) {
    send('info');
    return;
  }
  if (sheet.open && mode === 'info') sheet.close();
  else if (!sheet.open) showPanel('info');
}
function redraw(el) {
  const pos = main.scrollTop;
  const selector = el.id
    ? '#' + el.id
    : el.name
      ? `[name="${el.name}"][value="${el.value}"]`
      : `[data-action="${el.dataset.action}"]` + (el.dataset.id ? `[data-id="${el.dataset.id}"]` : '');
  const region = el.closest('main,footer,header') || main;
  render(false);
  main.scrollTop = pos;
  const replacement = region.querySelector(selector);
  (replacement || byId('query') || byId('work-title'))?.focus({ preventScroll: true });
}
function freshInterval() {
  state.left = state.minutes * 60000;
  state.deadline = Date.now() + state.left;
}
function guard() {
  if (!pool().length) {
    state.active = false;
    freshInterval();
    message('none');
  }
}
function displayed() {
  return state.page === 'detail' ? state.selected : state.preview;
}
function apply(id, record = true) {
  if (record && state.current !== id) state.previous.push(state.current);
  if (state.previous.length > 100) state.previous.shift();
  state.current = id;
  state.appliedStyle = state.style;
  freshInterval();
}
function advance(previous = false) {
  let w;
  if (previous) {
    while (state.previous.length && !w) {
      const candidate = work(state.previous.pop());
      if (candidate && allowed(candidate) && candidate.id !== state.current) w = candidate;
    }
  } else {
    const eligible = pool();
    const options = eligible
      .filter((x) => x.id !== state.current || eligible.length === 1)
      .flatMap((x) => Array(state.favorites.has(x.id) ? state.weight : 1).fill(x));
    w = options[Math.floor(Math.random() * options.length)];
  }
  if (!w) {
    guard();
    player();
    return;
  }
  const old = state.current,
    focused = document.activeElement;
  if (state.page === 'desk' && state.preview === old) state.preview = w.id;
  apply(w.id, !previous);
  if (byId('grid')) {
    updateBadges(old, w.id);
  } else if (byId('work-title')) {
    const pos = main.scrollTop;
    if (focused.closest('main') && focused.matches('button,[id]')) redraw(focused);
    else {
      main.innerHTML = detail();
      main.scrollTop = pos;
    }
  }
  const inPlayer = focused.closest('#player');
  player();
  if (inPlayer) inPlayer.querySelector(`[data-action="${focused.dataset.action}"]`)?.focus();
  if (sheet.open && mode === 'info') showPanel('info');
}
function resetFilters() {
  if (live) topic = '';
  state.section = state.filter = 'all';
  state.query = '';
}
// Only the desktop preview is shuffled. Catalog navigation follows the visible grid.
function drawPreview() {
  const options = pool().filter((w) => w.id !== state.current && w.id !== state.preview);
  if (!options.length) return allowed(work(state.current)) ? state.current : null;
  let unseen = options.filter((w) => !state.browsed.has(w.id));
  if (!unseen.length) {
    state.browsed.clear();
    unseen = options;
  }
  const recent = new Set(state.previous);
  const fresh = unseen.filter((w) => !recent.has(w.id));
  const choices = fresh.length ? fresh : unseen;
  return choices[Math.floor(Math.random() * choices.length)].id;
}
function stepPreview(backward) {
  const from = backward ? state.previewBack : state.previewForward;
  const to = backward ? state.previewForward : state.previewBack;
  let next;
  while (from.length) {
    const id = from.pop();
    if (id !== state.preview && allowed(work(id))) {
      next = id;
      break;
    }
  }
  next ??= drawPreview();
  if (!next || next === state.preview) return;
  to.push(state.preview);
  if (to.length > 100) to.shift();
  state.preview = next;
  state.browsed.add(next);
}
function navigate(page) {
  if (page === 'desk') {
    state.previewBack.length = state.previewForward.length = 0;
    state.preview = state.current;
    state.preview ??= drawPreview();
    if (state.preview) state.browsed.add(state.preview);
  }
  if (['catalog', 'favorites'].includes(page)) resetFilters();
  state.page = page;
  render();
  document.querySelector('#top [aria-current]')?.focus({ preventScroll: true });
}
function back() {
  state.page = state.origin;
  render();
  main.scrollTop = state.savedScroll;
  const tile = main.querySelector(`[data-action=detail][data-id="${state.selected}"]`);
  (tile || byId('query')).focus({ preventScroll: true });
  tile?.scrollIntoView({ block: 'nearest' });
}
function changeSet(set, id) {
  if (set.has(id)) set.delete(id);
  else set.add(id);
  return set.has(id);
}
function run(action, id, el) {
  if (['apply', 'retry'].includes(action) && alreadySet()) return;
  if (live && liveAction(action, id)) {
    if (['style', 'mode', 'mine'].includes(action)) redraw(el);
    return;
  }
  switch (action) {
    case 'catalog':
    case 'favorites':
    case 'settings':
    case 'desk':
      navigate(action);
      return;
    case 'returnCurrent':
      navigate('desk');
      return;
    case 'back':
      back();
      return;
    case 'retryThumb': {
      const link = el.closest('.tile').querySelector('.art-link');
      const media = link.querySelector('.media');
      media.dataset.thumb = id;
      delete media.dataset.attempt;
      delete media.dataset.retryAt;
      media.setAttribute('aria-busy', 'true');
      link.focus({ preventScroll: true });
      el.remove();
      scheduleThumbnails();
      return;
    }
    case 'detail':
      state.savedScroll = main.scrollTop;
      state.origin = state.page;
      state.selected = id;
      state.page = 'detail';
      render();
      byId('work-title').focus({ preventScroll: true });
      return;
    case 'prevArt':
    case 'nextArt': {
      if (state.page === 'desk') {
        stepPreview(action === 'prevArt');
        break;
      }
      const data = matches();
      const i = data.findIndex((x) => x.id === displayed());
      if (!data.length) {
        back();
        return;
      }
      const offset = action === 'prevArt' ? -1 : 1;
      state.selected = data[(Math.max(i, -1) + offset + data.length) % data.length].id;
      break;
    }
    case 'about':
    case 'collections':
    case 'topics':
    case 'filter':
    case 'size':
    case 'info':
      showPanel(action, el);
      return;
    case 'close':
      sheet.close();
      return;
    case 'pick':
      state[mode] = id;
      sheet.close();
      if (mode === 'size' && live) send('view', { size: id });
      if (mode === 'filter') {
        const f = main.querySelector('[data-action=filter]');
        f.querySelector('span').textContent = f.title = t(id === 'all' ? 'statusFilter' : id);
        f.setAttribute('aria-label', f.title);
        f.classList.toggle('tinted', id !== 'all');
      }
      main.scrollTop = 0;
      drawGrid();
      return;
    case 'clear':
      state.query = byId('query').value = '';
      drawGrid();
      byId('query').focus();
      return;
    case 'resetFilters':
      resetFilters();
      render();
      byId('query').focus();
      return;
    case 'section':
      state.section = id;
      main.scrollTop = 0;
      break;
    case 'favorite':
      message(changeSet(state.favorites, id) ? 'added' : 'removed');
      break;
    case 'mine':
      changeSet(state.mine, displayed());
      guard();
      break;
    case 'exclude': {
      const added = changeSet(state.excluded, displayed());
      message(added ? 'blocked' : 'restored', added ? displayed() : null);
      guard();
      break;
    }
    case 'undo':
      state.excluded.delete(id);
      message('restored');
      render(false);
      byId('work-title')?.focus({ preventScroll: true });
      return;
    case 'showMine':
      resetFilters();
      state.page = 'catalog';
      state.filter = 'mine';
      render();
      byId('query').focus();
      return;
    case 'mode':
      state.mode = id;
      guard();
      break;
    case 'style':
      state.style = id;
      break;
    case 'toggle':
      if (!state.active && !pool().length) {
        navigate('settings');
        message('none');
        return;
      }
      if (state.active) state.left = Math.max(0, state.deadline - Date.now());
      else state.deadline = Date.now() + state.left;
      state.active = !state.active;
      player();
      byId('player').querySelector('[data-action=toggle]').focus();
      return;
    case 'skip':
    case 'previous':
      advance(action === 'previous');
      return;
    case 'reset':
      state = initial();
      toast.hidden = true;
      navigate('catalog');
      return;
    case 'reload':
      main.innerHTML = detail();
      return;
    case 'apply':
    case 'retry':
      if (!byId('large-image')?.naturalWidth) return;
      if (state.fail) {
        state.fail = false;
        byId('apply-note').innerHTML = t('err') + ' ' + button('retry', 'retry', null, 'outline');
        main.querySelector('[data-action=retry]').focus();
        return;
      }
      apply(displayed());
      state.preview = state.current;
      message('applied');
      render(false);
      byId('work-title').focus({ preventScroll: true });
      return;
    default:
      return;
  }
  redraw(el);
}
sheet.addEventListener('click', (event) => {
  if (event.target !== sheet) return;
  const r = sheet.getBoundingClientRect();
  if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom)
    sheet.close();
});
document.addEventListener('click', (event) => {
  const el = event.target.closest('button[data-action]');
  if (el) run(el.dataset.action, el.dataset.id, el);
});
document.addEventListener('input', (event) => {
  if (event.target.id === 'query') {
    state.query = event.target.value;
    main.scrollTop = 0;
    drawGrid();
  }
});
document.addEventListener('change', (event) => {
  const el = event.target;
  if (live && ['domain', 'topic'].includes(el.name)) {
    updateCategories(el);
    return;
  }
  if (live && el.id === 'startup') {
    send('startup', { enabled: el.checked });
    return;
  }
  if (live && el.id === 'follow') {
    profile.follow = el.checked;
    send('follow', { enabled: el.checked });
    return;
  }
  if (el.name === 'category') {
    changeSet(state.categories, el.value);
    guard();
  } else if (el.id === 'interval') {
    state.minutes = Number(el.value);
    freshInterval();
  } else if (el.id === 'freq') state.weight = Number(el.value);
  else if (el.id === 'lang') language = el.value;
  else if (el.id === 'fail') {
    state.fail = el.checked;
    return;
  } else return;
  if (live) saveProfile();
  redraw(el);
});
document.addEventListener('keydown', (event) => {
  if (event.ctrlKey && event.shiftKey && event.code === 'KeyI') {
    event.preventDefault();
    if (!event.repeat) shortcut();
    return;
  }
  if (sheet.open || event.ctrlKey || event.metaKey || event.altKey) return;
  if (
    ['ArrowLeft', 'ArrowRight'].includes(event.key) &&
    byId('large-image') &&
    !event.target.matches('input,select,textarea,summary')
  ) {
    const next = main.querySelector(
      event.key === 'ArrowRight' ? '[data-action=nextArt]' : '[data-action=prevArt]',
    );
    if (next) {
      event.preventDefault();
      next.click();
    }
    return;
  }
  if (event.key === 'Escape') {
    if (state.page === 'detail') back();
    else if (byId('query') && state.query) run('clear');
  }
  if (event.key === '/' && byId('query') && event.target !== byId('query')) {
    event.preventDefault();
    byId('query').focus();
  }
});
document.addEventListener(
  'load',
  (event) => {
    if (event.target.id === 'large-image' && event.target.isConnected) {
      const apply = main.querySelector('[data-action=apply]');
      if (apply) apply.disabled = live && applying;
      byId('apply-note').textContent = '';
    }
  },
  true,
);
document.addEventListener(
  'error',
  (event) => {
    const img = event.target;
    if (img.id === 'large-image' && img.isConnected) {
      byId('apply-note').innerHTML = t('unavailable') + ' ' + button('reload', 'retry', null, 'outline');
    }
  },
  true,
);
window.addEventListener('resize', () => {
  const grid = byId('grid');
  if (!grid) return;
  if (grid.clientWidth === layoutWidth) {
    if (grid.className) fitStories(grid);
  } else {
    const focus = document.activeElement;
    if (focus.closest('#grid')) redraw(focus);
    else drawGrid();
  }
});
render();
if (live) enableGalleryWheel();
if (live) send('ready');
setInterval(() => {
  if (!live && state.active && Date.now() >= state.deadline) advance();
  else clock();
}, 1000);
