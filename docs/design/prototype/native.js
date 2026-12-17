'use strict';
// This module is included only by the desktop client. The host owns the timer,
// profile, image download and final wallpaper commit.
const { works, sections, groups, topics, profile } = window.atlasClient;
let keys = profile.keys;
let topic = '';
let applying = false;
let retryToken = 0;
const send = (action, data = {}) =>
  window.webkit.messageHandlers.atlas.postMessage(JSON.stringify({ action, ...data }));

function initialProfile() {
  const initial = { ...profile, preview: profile.current, deadline: Date.now() + profile.minutes * 60000 };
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
       ${entire || chosen.length ? 'checked' : ''} ${names.length ? '' : 'disabled'}>
      ${t(section)} <small>${names.length ? chosen.length + ' / ' + names.length : t('noSection')}</small></summary>
      <div class="control">${names
        .map(
          (name) => `<label>
        <input type="checkbox" name="topic" value="${section}/${name}" ${chosen.includes(name) ? 'checked' : ''}>
        ${topics[name][language]}</label>`,
        )
        .join('')}</div></details>`;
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
function topicFilter() {
  const names = groups[state.section];
  if (!names?.length) return '';
  return `<select id="topic-filter" aria-label="${t('filter')}"><option value="">${t('all')}</option>
    ${names.map((n) => `<option value="${n}" ${n === topic ? 'selected' : ''}>${topics[n][language]}</option>`).join('')}</select>`;
}
function saveProfile() {
  const { style, minutes, weight, mode, active } = state;
  send('save', { keys, language, style, minutes, weight, mode, active, mine: [...state.mine] });
}
function liveAction(action, id) {
  switch (action) {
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
    } else if (old !== id) state.previous.push(old);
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
    for (const key of [old, id]) {
      const media = main.querySelector(`[data-action="detail"][data-id="${key}"] .media`);
      if (media) media.outerHTML = picture(work(key), true);
    }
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
