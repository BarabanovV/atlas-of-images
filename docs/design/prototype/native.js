'use strict';
// This module is included only by the desktop client. The host owns the timer,
// profile, image download and final wallpaper commit.
const { works, sections, groups, topics, profile } = window.atlasClient;
let keys = profile.keys;
let topic = '';
let applying = false;
let retryToken = 0;
const send = (action, data = {}) => {
  const channel = profile.windows ? window.chrome.webview : window.webkit.messageHandlers.atlas;
  channel.postMessage(JSON.stringify({ action, ...data }));
};

function initialProfile() {
  const initial = { ...profile, preview: profile.current || works[0].id, deadline: Date.now() + profile.minutes * 60000 };
  for (const key of ['mine', 'excluded', 'favorites', 'eligible']) initial[key] = new Set(profile[key]);
  return initial;
}

function categoryControls() {
  return `<div class="categories">${sections
    .map((section) => {
      const names = groups[section] || [];
      const entire = keys.includes('all') || keys.includes(section);
      const chosen = names.filter((name) =>
        entire
          ? !keys.includes('!' + section + '/' + name)
          : keys.includes(section + '/' + name) || keys.includes(name),
      );
      return `<details data-section="${section}"><summary>
      <input type="checkbox" name="domain" value="${section}" aria-label="${t(section)}"
       ${entire || chosen.length ? 'checked' : ''} ${groups[section] ? '' : 'disabled'}>
      ${t(section)} <small>${names.length ? chosen.length + ' / ' + names.length : groups[section] ? '' : t('noSection')}</small></summary>
      ${[false, true]
        .map((special) => {
          const terms = names.filter((name) => curated(section, name) === special);
          if (!terms.length) return '';
          return `<fieldset><legend>${t(special ? 'thematic' : section === 'painting' ? 'genres' : 'subjects')}</legend><div class="control">
          ${terms
            .map(
              (name) => `<label>
          <input type="checkbox" name="topic" value="${section}/${name}" ${chosen.includes(name) ? 'checked' : ''}>
          ${topics[name][language]}</label>`,
            )
            .join('')}</div></fieldset>`;
        })
        .join('')}</details>`;
    })
    .join('')}</div>`;
}
function updateCategories(input) {
  const [section, name] = input.value.split('/');
  const expanded = [...document.querySelectorAll('details[open]')].map((e) => e.dataset.section);
  if (keys.includes('all')) keys = Object.keys(groups);
  const names = groups[section];
  const whole = keys.includes(section);
  const chosen = names.filter((term) =>
    whole
      ? !keys.includes('!' + section + '/' + term)
      : keys.includes(section + '/' + term) || keys.includes(term),
  );
  keys = keys.filter(
    (k) =>
      k !== section &&
      !k.startsWith('!' + section + '/') &&
      !k.startsWith(section + '/') &&
      !names.includes(k),
  );
  if (!name) {
    if (input.checked) keys.push(section);
  } else {
    const selected = new Set(chosen);
    if (input.checked) selected.add(name);
    else selected.delete(name);
    if (selected.size === names.length) keys.push(section);
    else if (selected.size && whole)
      keys.push(section, ...names.filter((n) => !selected.has(n)).map((n) => '!' + section + '/' + n));
    else keys.push(...[...selected].map((n) => section + '/' + n));
  }
  saveProfile();
  const top = main.scrollTop;
  main.innerHTML = settings();
  for (const key of expanded) main.querySelector(`[data-section="${key}"]`).open = true;
  main.scrollTop = top;
  main.querySelector(`[name="${input.name}"][value="${input.value}"]`)?.focus({ preventScroll: true });
}
const featured = Object.entries(window.atlasClient.collections || {}).flatMap(([domain, terms]) =>
  terms.filter((n) => groups[domain]?.includes(n)).map((name) => ({ domain, name })),
);
const curated = (domain, name) => featured.some((p) => p.domain === domain && p.name === name);
const regularTopics = (domain) => (groups[domain] || []).filter((n) => !curated(domain, n));
function sectionControls() {
  const inCollection = curated(state.section, topic);
  const tabs = ['all', ...sections]
    .map((s) => {
      const active = state.section === s && !inCollection;
      const children = active && regularTopics(s).length;
      const title = active && topic ? `${t(s)} · ${topics[topic][language]}` : t(s);
      const chip = `<button data-action="section" data-id="${s}" class="chip${active ? ' selected' : ''}" ${pressed(active)}>${title}</button>`;
      if (!children) return chip;
      return `<span class="split-chip">${chip}${button('topics', s === 'painting' ? 'genres' : 'subjects', 'down', 'ico', 'aria-haspopup="dialog"')}</span>`;
    })
    .join('');
  if (!featured.length) return tabs;
  const title = inCollection ? topics[topic][language] : t('collections');
  return (
    tabs +
    `<button data-action="collections" class="chip${inCollection ? ' selected' : ''}" aria-haspopup="dialog"
    ${pressed(inCollection)}>${icon('catalog')}${title}${icon('down')}</button>`
  );
}
function topicsPanel(kind, close) {
  const isCollection = kind === 'collections';
  const options = isCollection
    ? featured
    : ['', ...regularTopics(state.section)].map((name) => ({ domain: state.section, name }));
  const entire =
    state.section === 'painting'
      ? 'wholePainting'
      : state.section === 'space'
        ? 'wholeSpace'
        : 'wholeSection';
  const heading = isCollection ? t('thematic') : t(state.section);
  return `<div class="line"><h2 id="modal-heading">${heading}</h2>${close}</div>
    <div class="topic-choices">${options
      .map(({ domain, name }) => {
        const active = state.section === domain && topic === name;
        return `<button class="pick" data-action="pickTopic" data-id="${domain}/${name}" ${pressed(active)}>
         ${name ? topics[name][language] : t(entire)}${active ? icon('check') : ''}</button>`;
      })
      .join('')}</div>`;
}
function shortcutControls() {
  const key = profile.shortcut || 'Ctrl + Shift + I';
  const subtitle = profile.pending ? 'waiting' : profile.shortcut ? 'global' : 'localOnly';
  const controls = profile.windows
    ? `<select id="modifier">${profile.modifiers.map((v) => `<option ${key.startsWith(v + '+') ? 'selected' : ''}>${v}</option>`).join('')}</select>
       <select id="letter">${profile.letters.map((v) => `<option ${key.endsWith('+' + v) ? 'selected' : ''}>${v}</option>`).join('')}</select>${button('bind', 'assign', null, 'outline')}`
    : `<kbd>${esc(key)}</kbd>${profile.shortcut || profile.pending ? '' : button('bind', 'bind', null, 'outline')}`;
  return `<div id="shortcut"><div class="set"><div>${t('info')}<br><small>${t(subtitle)}</small></div>
    <div class="row">${controls}${profile.shortcut ? button('unbind', 'unbind', null, 'outline') : ''}</div></div>
    <label class="set">${t('follow')}<input type="checkbox" id="follow" ${profile.follow ? 'checked' : ''}></label>
    <label class="set">${t('startup')}${profile.startup === null ? t('managed') : `<input type="checkbox" id="startup" ${profile.startup ? 'checked' : ''}>`}</label></div>`;
}

function saveProfile() {
  const { style, minutes, weight, mode, active } = state;
  send('save', { keys, language, style, minutes, weight, mode, active, mine: [...state.mine] });
}
function liveAction(action, id) {
  switch (action) {
    case 'bind':
      send('bind', profile.windows ? {key: byId('modifier').value + '+' + byId('letter').value} : {});
      return true;
    case 'unbind':
      send('unbind');
      return true;
    case 'pickTopic':
      [state.section, topic] = id.split('/');
      sheet.close();
      render();
      return true;
    case 'apply':
    case 'retry':
      if (!applying && byId('large-image')?.naturalWidth) send('apply', { id: displayed() });
      return true;
    case 'skip':
      if (!applying) send('skip');
      return true;
    case 'previous': {
      const previous = state.previous.findLast((i) => i !== state.current && allowed(work(i)));
      if (!applying && previous) send('previous', { id: previous });
      return true;
    }
    case 'toggle':
      if (!state.active && !pool().length) {
        navigate('settings');
        message('none');
      } else send('toggle');
      return true;
    case 'favorite':
      if (state.excluded.has(id) && !state.favorites.has(id)) {
        message('blocked');
        return true;
      }
      send('favorite', { id, enabled: !state.favorites.has(id) });
      return true;
    case 'exclude':
    case 'undo': {
      const target = id || displayed();
      send('exclude', { id: target, enabled: action !== 'undo' && !state.excluded.has(target) });
      return true;
    }
    case 'info':
      send('info');
      return true;
    case 'reset':
      return true;
    case 'mode':
      state.mode = id;
      saveProfile();
      return true;
    case 'mine':
      changeSet(state.mine, displayed());
      saveProfile();
      return true;
    case 'style':
      state.style = id;
      saveProfile();
      return true;
    case 'reload':
      retryToken++;
      break;
    case 'section':
      topic = '';
      break;
  }
  return false;
}
function setBusy(value) {
  applying = value;
  const apply = main.querySelector('[data-action=apply]');
  if (apply) apply.disabled = value || !byId('large-image').naturalWidth;
  if (value) {
    for (const key of ['skip', 'previous'])
      byId('player').querySelector(`[data-action="${key}"]`).disabled = true;
    if (byId('apply-note')) byId('apply-note').textContent = t('loading');
  }
}
function receive(change) {
  const old = state.current;
  const { action, id } = change;
  const pos = main.scrollTop;
  if (action === 'shortcut' || action === 'startup') {
    if (action === 'startup') profile.startup = change.enabled;
    else {
      profile.shortcut = change.trigger;
      profile.pending = change.pending;
    }
    if (state.page === 'settings') {
      const box = byId('shortcut');
      if (box) {
        const temp = document.createElement('div');
        temp.innerHTML = shortcutControls();
        box.replaceWith(temp.firstElementChild);
      }
    }
    return;
  }
  if (action === 'busy') {
    setBusy(true);
    return;
  }
  if (action === 'cancel') setBusy(false);
  if (action === 'error') {
    setBusy(false);
    player();
    if (byId('apply-note') && id === displayed()) {
      byId('apply-note').innerHTML = t('err') + ' ' + button('retry', 'retry', null, 'outline');
    } else message('err');
    if (change.seconds !== undefined) state.deadline = Date.now() + change.seconds * 1000;
    return;
  }
  if (action === 'applied') {
    if (change.previous) {
      const offset = state.previous.lastIndexOf(id);
      if (offset !== -1) state.previous.length = offset;
    } else if (old && old !== id) state.previous.push(old);
    state.previous = state.previous.slice(-100);
    state.current = id;
    state.appliedStyle = change.style;
    if (state.page === 'desk' && state.preview === old) state.preview = id;
    applying = false;
    if (change.manual) message('applied');
  }
  if (action === 'favorite' || action === 'exclude') {
    const set = action === 'favorite' ? state.favorites : state.excluded;
    if (change.enabled) set.add(id);
    else set.delete(id);
    if (action === 'favorite') message(change.enabled ? 'added' : 'removed');
    else message(change.enabled ? 'blocked' : 'restored', change.enabled ? id : null);
  }
  state.active = change.active;
  state.deadline = Date.now() + change.seconds * 1000;
  state.eligible = new Set(change.eligible);
  if (action === 'toggle') {
    player();
    return;
  }
  if (action === 'save' && state.page === 'settings') {
    const eligible = byId('eligible');
    if (eligible) eligible.textContent = pool().length ? t('count') + ' · ' + pool().length : t('none');
    player();
    return;
  }
  if (action === 'applied' && byId('grid')) {
    updateBadges(old, id);
    player();
  } else if (action === 'applied' && state.page === 'detail' && displayed() !== old && displayed() !== id) {
    player();
    setBusy(false);
    if (byId('apply-note')) byId('apply-note').textContent = '';
  } else {
    const focus = document.activeElement;
    if (focus.matches('main button, main input, main select, main [tabindex]')) redraw(focus);
    else render(false);
    main.scrollTop = pos;
  }
  if (applying) setBusy(true);
}

// WebKitGTK can keep scrolling forward after the wheel reverses. Blend overlapping
// notches over a short interval, dropping unfinished movement on a reversal.
function enableGalleryWheel() {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const duration = 250;
  const ticks = [];
  let frame = 0, grid, start, last;

  function stop() {
    cancelAnimationFrame(frame);
    frame = 0;
    ticks.length = 0;
    grid = null;
  }

  // Accelerate for a quarter of the step, cruise, then brake symmetrically.
  function progress(t) {
    if (t < 0.25) return 8 * t * t / 3;
    if (t > 0.75) return 1 - 8 * (1 - t) ** 2 / 3;
    return (4 * t - 0.5) / 3;
  }

  function advance(now) {
    if (reduced.matches || !grid.isConnected || main.scrollTop !== last) return stop();
    while (ticks.length && now - ticks[0].time >= duration) start += ticks.shift().delta;
    let top = start;
    for (const tick of ticks) {
      top += tick.delta * progress(Math.max(0, now - tick.time) / duration);
    }
    main.scrollTop = top;
    last = main.scrollTop;
    if (!ticks.length || Math.abs(last - top) > 1) return stop();
    frame = requestAnimationFrame(advance);
  }

  function wheel(event) {
    const current = byId('grid');
    if (!current || reduced.matches || !event.cancelable || event.defaultPrevented) return stop();
    if (event.ctrlKey || event.shiftKey || event.altKey || event.metaKey || event.deltaX) return stop();
    // WebView2 can scale wheel units with display DPI. WebKitGTK may report 120
    // units for a touchpad too, but the corresponding delta is only 40 CSS pixels.
    const units = Math.abs(event.wheelDeltaY);
    const scaled = profile.windows && Math.abs(units - 120 / devicePixelRatio) < 1;
    const delta = scaled && units !== 120 ? event.deltaY * devicePixelRatio : event.deltaY;
    if (units !== 120 && !scaled) return stop();
    if (event.deltaMode !== WheelEvent.DOM_DELTA_PIXEL || Math.abs(delta) <= 40) return stop();

    event.preventDefault();
    if (frame && (grid !== current || last !== main.scrollTop || ticks[0].delta * delta < 0)) stop();
    if (!frame) {
      grid = current;
      start = last = main.scrollTop;
      frame = requestAnimationFrame(advance);
    }
    ticks.push({ time: performance.now(), delta });
  }

  main.addEventListener('wheel', wheel, { passive: false });
  document.addEventListener('keydown', stop);
  document.addEventListener('pointerdown', stop);
  document.addEventListener('visibilitychange', stop);
}
