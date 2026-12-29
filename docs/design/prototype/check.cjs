'use strict';
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

async function review(browser) {
  const page = await browser.newPage({ reducedMotion: 'reduce' });
  page.setDefaultTimeout(4000);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.context().setOffline(true);
  await page.addInitScript(() => {
    const svg =
      '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="70"><rect width="100" height="70"/></svg>';
    window.atlasMedia = new Proxy(
      {},
      { get: () => (window.broken ? 'data:,broken' : 'data:image/svg+xml,' + encodeURIComponent(svg)) },
    );
  });
  const open = (lang) => page.goto(pathToFileURL(join(__dirname, 'index.html')).href + '?lang=' + lang);
  const control = (key, id) =>
    page.locator(`[data-action="${key}"]` + (id ? `[data-id="${id}"]` : '')).first();
  const click = (key, id) => control(key, id).click();
  const text = (selector) => page.locator(selector).textContent();
  const keyboard = (key) => page.keyboard.press(key);
  const checkWidth = async () =>
    assert.deepEqual(
      await page.evaluate(() =>
        [...document.querySelectorAll('body,header,main,footer,dialog[open]')]
          .filter((el) => el.scrollWidth > el.clientWidth + 1)
          .map((el) => el.tagName),
      ),
      [],
    );
  const close = async () => {
    await keyboard('Escape');
    await page.waitForFunction(() => !sheet.open && !byId('desktop-preview'));
  };

  for (const lang of ['en', 'ru', 'es', 'ca']) {
    await open(lang);
    await click('section', 'photography');
    assert.equal(await text('#count'), '4');
    assert.equal(
      await control('section', 'photography').textContent(),
      await page.evaluate(() => t('photography')),
    );
    assert.equal(await page.locator('html').getAttribute('lang'), lang);
    assert.ok(
      await page.evaluate(() =>
        [...Object.values(labels), ...works.flatMap((w) => [w.title, w.caption])].every(
          (v) => v.split('|').length === 4 && v.split('|').every(Boolean),
        ),
      ),
    );
    for (const [width, height] of [
      [1380, 910],
      [720, 420],
      [430, 680],
    ]) {
      await page.setViewportSize({ width, height });
      await click('catalog');
      await checkWidth();
      const columns = width >= 1000 ? 2 : 1;
      await page.waitForFunction((n) => document.querySelectorAll('#grid .strip:first-child .tile').length === n, columns);
      assert.equal(await page.locator('#grid .strip:first-child .story').count(), columns);
      assert.ok(await page.evaluate(() =>
        document.querySelector('#grid .strip:nth-child(2)').getBoundingClientRect().top >= main.getBoundingClientRect().bottom
      ));
      await click('detail', '436535');
      await checkWidth();
      await click('info');
      assert.equal(await page.locator('dialog button:visible,dialog a:visible').count(), 1);
      await checkWidth();
      await close();
      assert.equal(await page.evaluate(() => document.activeElement.dataset.action), 'info');
      await click('settings');
      await checkWidth();
      assert.ok(!(await text('body')).includes('undefined'));
    }
  }
  console.log('Pass: locales, compact and full layouts, reading controls and focus');
  await page.setViewportSize({ width: 980, height: 600 });
  await open('ru');
  await click('desk');
  const currentTitle = await text('#player b');
  assert.equal(await text('.installed'), 'Обои установлены');
  assert.equal(await control('apply').count(), 0);
  assert.ok(await page.locator('.caption .credit').isHidden());
  await page.locator('.caption summary').click();
  assert.ok(await page.locator('.caption .credit').isVisible());
  await page.locator('#work-title').focus();
  await keyboard('ArrowRight');
  assert.equal(await text('#player b'), currentTitle);
  assert.notEqual(await text('#work-title'), currentTitle);
  assert.ok(await control('apply').isVisible());
  await keyboard('ArrowLeft');
  assert.equal(await text('#work-title'), currentTitle);
  assert.equal(await control('apply').count(), 0);
  await click('settings');
  await click('about');
  assert.match(await text('#sheet'), /Vladimir Barabanov/);
  assert.equal(
    await page.locator('#sheet a').getAttribute('href'),
    'https://github.com/BarabanovV/atlas-of-images',
  );
  await close();
  await click('catalog');
  console.log('Pass: installed status, preview arrows, source disclosure and About');
  await keyboard('/');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'query');
  await page.keyboard.type('zzzz');
  assert.equal(await text('#count'), '0');
  await click('resetFilters');
  await page.fill('#query', 'моне');
  assert.equal(await text('#count'), '3');
  await click('detail', '1916.1044');
  await keyboard('Escape');
  assert.equal(await page.inputValue('#query'), 'моне');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.id), '1916.1044');
  await click('clear');
  await click('size');
  await click('pick', 'large');
  await control('detail', 'PIA04921').scrollIntoViewIfNeeded();
  const scroll = await page.evaluate(() => main.scrollTop);
  assert.ok(scroll > 0);
  await click('detail', 'PIA04921');
  await click('back');
  assert.ok(Math.abs((await page.evaluate(() => main.scrollTop)) - scroll) < 2);
  await click('favorite', '436535');
  await click('favorites');
  assert.ok(await control('detail', '436535').isVisible());
  await click('detail', '436535');
  await click('exclude');
  assert.ok(await page.evaluate(() => !allowed(work('436535')) && state.favorites.has('436535')));
  await click('undo');
  assert.ok(await page.evaluate(() => allowed(work('436535'))));
  await click('mine');
  await click('settings');
  await click('mode', 'mine');
  assert.deepEqual(await page.evaluate(() => pool().map((w) => w.id)), ['436535']);
  await click('showMine');
  await click('detail', '436535');
  await click('mine');
  assert.ok(await page.evaluate(() => !state.active && !pool().length));
  await click('toggle');
  assert.ok(await page.locator('#eligible').isVisible());
  await click('mode', 'bySection');
  assert.ok(await page.evaluate(() => !state.active));
  await click('reset');
  console.log('Pass: search, back, scroll, favorites, exclusions and empty manual selection');

  await click('settings');
  await click('style', 'gallery');
  await page.check('#fail');
  await click('desk');
  assert.equal(await control('apply').getAttribute('aria-label'), 'Применить фон');
  await click('catalog');
  await click('detail', '1947.196');
  await keyboard('Control+Shift+i');
  assert.equal(await text('#modal-heading'), await text('#player b'));
  assert.notEqual(await text('#work-title'), await text('#modal-heading'));
  await keyboard('Control+Shift+i');
  await page.waitForFunction(() => !byId('desktop-preview'));
  await click('apply');
  assert.ok(await page.evaluate(() => state.current === '436535' && state.appliedStyle === 'glow'));
  await click('retry');
  assert.ok(
    await page.evaluate(
      () =>
        state.current === '1947.196' &&
        state.appliedStyle === 'gallery' &&
        state.deadline > Date.now() + 290000,
    ),
  );
  await click('info');
  await page.evaluate(() => (state.deadline = 0));
  await page.waitForFunction(() => state.current !== '1947.196');
  assert.equal(await text('#modal-heading'), await text('#player b'));
  assert.notEqual(await text('#modal-heading'), await text('#work-title'));
  await close();
  await click('previous');
  assert.equal(await text('#player b'), await text('#work-title'));
  await click('toggle');
  await click('skip');
  assert.ok(await page.evaluate(() => !state.active && state.current !== state.selected));
  console.log('Pass: applied versus preview, one-shot failure, timer, pause, shortcut and history');

  await open('ru');
  await click('section', 'photography');
  await page.fill('#query', 'мейбридж');
  assert.equal(await text('#count'), '2');
  await click('detail', '1974.47');
  assert.match(await text('.caption .meta'), /Muybridge/);
  assert.match(await text('.caption .credit'), /Cleveland Museum of Art · CC0/);
  assert.equal(
    await page.locator('.caption a').getAttribute('href'),
    'https://www.clevelandart.org/art/1974.47',
  );
  await click('favorite', '1974.47');
  await click('apply');
  await click('info');
  assert.equal(await text('#modal-heading'), await text('#work-title'));
  assert.equal(await text('#sheet .credit'), await text('.caption .credit'));
  assert.equal(await text('#sheet .meta'), await text('.caption .meta'));
  await close();
  await click('settings');
  const category = (name) => page.locator(`[name=category][value="${name}"]`);
  await category('photography').uncheck();
  assert.ok(
    await page.evaluate(
      () => !pool().some((w) => w.section === 'photography') && state.favorites.has('1974.47'),
    ),
  );
  await category('photography').check();
  await category('painting').uncheck();
  await category('space').uncheck();
  await click('skip');
  assert.ok(
    await page.evaluate(() => work(state.current).section === 'photography' && state.current !== '1974.47'),
  );
  await click('catalog');
  await click('section', 'space');
  assert.equal(await text('#count'), '4');
  assert.ok(
    await page.evaluate(() => pool().length === 4 && pool().every((w) => w.section === 'photography')),
  );
  console.log('Pass: photography search, attribution, preferences and independent space section');

  await page.evaluate(() => {
    const example = document.createElement('section');
    example.id = 'sample';
    example.innerHTML = sourceBlock({
      source: 'https://commons.wikimedia.org/wiki/File:Example.jpg',
      terms: 'https://creativecommons.org/licenses/by-sa/4.0/',
      credits: { ru: 'Укажите автора. ShareAlike' },
      attribution: { ru: '© Example\n&lt;/textarea&gt;\nCC BY-SA 4.0' },
    });
    document.body.append(example);
  });
  const field = page.locator('#sample textarea');
  assert.equal(await field.isVisible(), false);
  await page.locator('#sample .provenance > summary').click();
  await page.locator('#sample details details > summary').click();
  assert.equal(await field.inputValue(), '© Example\n</textarea>\nCC BY-SA 4.0');
  assert.ok(await field.evaluate((node) => node.readOnly));
  assert.match(await text('#sample .credit'), /ShareAlike/);
  console.log('Pass: copyable original credit and ShareAlike guidance');

  await open('en');
  await page.evaluate(() => {
    state.previous = ['1974.47'];
    state.categories = new Set(['photography']);
    works.splice(0, works.length, ...works.filter((w) => w.section !== 'photography'));
    guard();
    render();
  });
  assert.ok(
    await page.evaluate(() => !state.active && !pool().length && state.categories.has('photography')),
  );
  assert.ok(await control('previous').isDisabled());
  await click('section', 'photography');
  assert.equal(await text('#count'), '0');
  assert.equal(await text('#grid h2'), 'This section has no works yet');
  await click('resetFilters');
  assert.equal(await text('#count'), '12');
  await click('toggle');
  assert.ok(await page.evaluate(() => !state.active && !pool().length));
  console.log('Pass: missing photographs keep an explicit selection paused');

  await open('es');
  await page.evaluate(() => (window.broken = true));
  await click('detail', '1947.196');
  await control('reload').waitFor();
  assert.ok(await control('apply').isDisabled());
  await page.evaluate(() => (window.broken = false));
  await click('reload');
  await click('apply');
  assert.equal(await text('#player b'), await text('#work-title'));
  assert.deepEqual(errors, []);
  console.log('Pass: unavailable images and recovery');

  await open('ru');
  const firstTile = page.locator('.tile').first();
  const top = await page.evaluate(() => {
    window.broken = true;
    drawGrid();
    return [main.scrollHeight, state.current];
  });
  await page.waitForFunction(() => document.querySelector('.tile .media').dataset.attempt === '1');
  assert.equal(await firstTile.locator('.media').getAttribute('aria-busy'), 'true');
  assert.equal(await page.locator('.retry-thumb').count(), 0);
  assert.equal(await firstTile.locator('.media').evaluate((m) => getComputedStyle(m, '::before').animationName), 'none');
  const retry = firstTile.locator('.retry-thumb');
  await retry.waitFor({ timeout: 9000 });
  assert.equal(await retry.getAttribute('aria-label'), 'Загрузить снова');
  assert.equal(await firstTile.locator('.media').getAttribute('data-attempt'), '2');
  await page.evaluate(() => (window.broken = false));
  await retry.focus();
  await keyboard('Enter');
  await page.waitForFunction(() => document.querySelector('.tile .media img')?.naturalWidth);
  assert.ok(await firstTile.locator('.art-link').evaluate((link) => document.activeElement === link));
  assert.deepEqual(await page.evaluate(() => [main.scrollHeight, state.current]), top);
  assert.equal(await retry.count(), 0);
  assert.equal(await firstTile.locator('.media').getAttribute('aria-busy'), null);
  assert.deepEqual(errors, []);
  console.log('Pass: bounded retries, reduced motion and keyboard recovery without moving the grid');

  // Exercise the same bridge as the source gallery, with no system permissions or network.
  const fixture = await page.evaluate(() => ({
    works: works
      .filter((w) => w.section !== 'photography')
      .map((w, i) => ({
        ...w,
        image: window.atlasMedia[w.id],
        tags: w.section === 'painting' ? (i === 0 ? ['portrait', 'winter'] : ['portrait']) : ['nebula'],
      })),
    sections,
    topics: { portrait: { en: 'Portraits' }, winter: { en: 'Winter' }, nebula: { en: 'Nebulae' } },
    groups: { painting: ['portrait', 'winter'], space: ['nebula'] },
    collections: { painting: ['winter', 'obsolete'] },
    version: 'test',
    profile: {
      language: 'en',
      current: works[0].id,
      keys: ['painting/winter'],
      eligible: [works[0].id],
      follow: true,
    },
  }));
  await page.goto('about:blank');
  const html = readFileSync(join(__dirname, 'index.html'), 'utf8');
  await page.setContent(html.slice(html.indexOf('<body>')));
  await page.evaluate((fixture) => {
    window.atlasClient = fixture;
    window.sent = [];
    window.webkit = {
      messageHandlers: { atlas: { postMessage: (message) => sent.push(JSON.parse(message)) } },
    };
  }, fixture);
  await page.addStyleTag({ path: join(__dirname, 'atlas.css') });
  for (const name of ['labels', 'native', 'atlas'])
    await page.addScriptTag({ path: join(__dirname, name + '.js') });

  await page.evaluate(() => {
    window.notch = (deltaY, options = {}) => {
      const event = new WheelEvent('wheel', { cancelable: true, deltaY, ...options });
      Object.defineProperty(event, 'wheelDeltaY', { value: -120 * Math.sign(deltaY) });
      return !main.dispatchEvent(event);
    };
  });
  assert.equal(await page.evaluate(() => notch(86)), false);
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  assert.deepEqual(await page.evaluate(() => {
    main.scrollTop = 200;
    return [notch(40), notch(86, { ctrlKey: true }), notch(86, { deltaX: 1 }), notch(86), notch(86), notch(-86)];
  }), [false, false, false, true, true, true]);
  await page.waitForFunction(() => main.scrollTop === 114);
  await page.evaluate(() => {
    notch(86);
    main.scrollTop = 0;
  });
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  assert.equal(await page.evaluate(() => main.scrollTop), 0);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  console.log('Pass: immediate wheel reversal, touchpad, modifiers, reduced motion and external scroll');
  await click('section', 'space');
  await click('topics');
  assert.equal(await control('pickTopic', 'space/').innerText(), 'All space images');
  await click('pickTopic', 'space/nebula');
  assert.equal(await control('section', 'space').innerText(), 'Space · Nebulae');
  await click('section', 'painting');
  assert.ok(await page.evaluate(() => !topic && matches().every((w) => w.section === 'painting')));
  await click('topics');
  assert.equal(await control('pickTopic', 'painting/winter').count(), 0);
  await close();
  await click('collections');
  assert.equal(await page.locator('.topic-choices button').count(), 1);
  await click('pickTopic', 'painting/winter');
  assert.equal(await text('#count'), '1');
  assert.deepEqual(await page.evaluate(() => sent), [{ action: 'ready' }]);
  const first = await page.evaluate(() => matches()[0].id);
  await page.fill('#query', await page.evaluate(() => local(matches()[0].title)));
  await click('filter');
  await click('pick', 'active');
  for (const size of ['solo', 'small', 'normal', 'large', 'pair']) {
    await click('size');
    await click('pick', size);
    assert.deepEqual(await page.evaluate(() => sent.at(-1)), { action: 'view', size });
    assert.equal(await text('#count'), '1');
    assert.equal(await page.locator('.art-link').getAttribute('data-id'), first);
    assert.ok(await page.evaluate(() => state.query && state.filter === 'active' && topic === 'winter' && state.section === 'painting'));
    await checkWidth();
  }
  await click('detail', first);
  await keyboard('Escape');
  assert.equal(await page.evaluate(() => document.activeElement.dataset.id), first);
  assert.equal(await text('#count'), '1');
  console.log('Pass: gallery views preserve search, status, collection, selection and keyboard focus');
  await click('settings');
  assert.equal(await page.locator('[data-section=painting] legend').count(), 2);
  assert.ok(await page.isChecked('#follow'));
  await page.uncheck('#follow');
  assert.deepEqual(await page.evaluate(() => sent.at(-1)), { action: 'follow', enabled: false });
  await click('bind');
  assert.deepEqual(await page.evaluate(() => sent.at(-1)), { action: 'bind' });
  await page.evaluate(() => receive({ action: 'shortcut', trigger: 'Ctrl+Shift+I', pending: false }));
  assert.equal(await text('#shortcut kbd'), 'Ctrl+Shift+I');
  assert.equal(await control('bind').count(), 0);
  assert.deepEqual(errors, []);
  console.log('Pass: section refinements, collections, unchanged rotation and native shortcut settings');

  // A single eligible work is already on the desktop.
  await click('desk');
  assert.equal(await control('nextArt').count(), 0);
  const [installed, recent, a, b, blocked] = await page.evaluate(() => {
    const ids = works.slice(0, 5).map((w) => w.id);
    state.current = ids[0];
    state.previous = [ids[1]];
    state.excluded.add(ids[4]);
    state.eligible = new Set(ids);
    window.sent.length = 0;
    navigate('desk');
    return ids;
  });
  const preview = () => page.evaluate(() => state.preview);
  const deadline = await page.evaluate(() => state.deadline);
  await keyboard('ArrowRight');
  const firstPreview = await preview();
  assert.ok([a, b].includes(firstPreview));
  await click('prevArt');
  assert.equal(await preview(), installed);
  await click('nextArt');
  assert.equal(await preview(), firstPreview);
  await click('catalog');
  await click('desk');
  assert.equal(await preview(), installed);
  await click('nextArt');
  assert.equal(await preview(), firstPreview === a ? b : a);
  await click('nextArt');
  assert.equal(await preview(), recent);
  await keyboard('ArrowRight');
  assert.ok([a, b].includes(await preview()));
  assert.deepEqual(await page.evaluate(() => [state.current, state.deadline, state.previous, sent]),
    [installed, deadline, [recent], []]);
  await page.evaluate((id) => {
    state.eligible = new Set([id]);
    navigate('desk');
  }, blocked);
  assert.equal(await control('nextArt').count(), 0);
  assert.deepEqual(errors, []);
  await page.evaluate(() => {
    state.current = null;
    navigate('desk');
  });
  assert.equal(await page.locator('#large-image').count(), 0);
  assert.equal(await page.locator('main [data-action=settings]').count(), 1);
  await page.evaluate(([current, only]) => {
    state.current = current;
    state.eligible = new Set([only]);
    navigate('desk');
  }, [installed, a]);
  assert.equal(await preview(), installed);
  await click('nextArt');
  assert.equal(await preview(), a);
  assert.equal(await control('nextArt').count(), 0);
  await click('returnCurrent');
  assert.equal(await preview(), installed);
  await page.evaluate(([a, b]) => {
    state.current = null;
    state.eligible = new Set([a, b]);
    navigate('desk');
  }, [a, b]);
  const start = await preview();
  assert.ok([a, b].includes(start));
  await click('nextArt');
  assert.equal(await preview(), start === a ? b : a);
  await click('prevArt');
  assert.equal(await preview(), start);
  assert.deepEqual(errors, []);
  await page.evaluate((id) => {
    navigate('catalog');
    receive({ action: 'applied', id, style: state.style, eligible: [...state.eligible],
              active: true, seconds: 60, manual: false, previous: false });
  }, a);
  await click('desk');
  assert.equal(await preview(), a);
  assert.equal(await text('#player b'), await text('#work-title'));
  assert.equal(await control('apply').count(), 0);
  assert.deepEqual(errors, []);
  console.log('Pass: shuffled desktop previews, recent works, tab return, history and exclusions');
}
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined });
  try {
    await review(browser);
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
