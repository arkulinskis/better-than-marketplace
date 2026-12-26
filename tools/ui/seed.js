/* For screenshots of member pages: signs up a fresh member (a new address each run), sets a selling spot on the map and
   posts three things with drawn photos. Resolves to window.SEED; ND check opens the addresses it returns. */
(async function () {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 30000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(150); }
    throw new Error('timed out waiting for: ' + what);
  }
  const $ = (s) => document.querySelector(s), $$ = (s) => Array.from(document.querySelectorAll(s));
  const shown = (el) => el && el.getClientRects().length > 0;
  function type(input, value) {
    input.focus(); input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true }));
    input.dispatchEvent(new Event('blur', { bubbles: true }));
  }
  const button = (sel, re) => $$(sel + ' button').find((b) => re.test(b.textContent) && shown(b));
  async function visit(hash) {
    if (location.hash !== hash) window.UI_READY = false;
    location.hash = hash;
    await until(() => window.UI_READY && location.hash === hash, hash, 40000);
    await sleep(300);
  }
  function picture(draw, bg) {
    const c = document.createElement('canvas'); c.width = 900; c.height = 1120;
    const g = c.getContext('2d'); g.fillStyle = bg; g.fillRect(0, 0, 900, 1120); g.fillStyle = 'rgba(0,0,0,.12)'; g.fillRect(0, 820, 900, 300);
    draw(g);
    return new Promise((r) => c.toBlob((b) => r(new File([b], 'thing.jpg', { type: 'image/jpeg' })), 'image/jpeg', 0.85));
  }
  const box = (g, col, x, y, w, h) => { g.fillStyle = col; g.strokeStyle = '#1e1a16'; g.lineWidth = 10; g.beginPath(); g.roundRect(x, y, w, h, 26); g.fill(); g.stroke(); };
  const THINGS = [
    ['Blue two-seat sofa', '140', '#f3e3c7', (g) => { box(g, '#3f78b8', 130, 430, 640, 260); box(g, '#5a94d3', 90, 560, 130, 270); box(g, '#5a94d3', 680, 560, 130, 270); box(g, '#77abe2', 215, 610, 235, 170); box(g, '#77abe2', 450, 610, 235, 170); }],
    ['Desk lamp', '15', '#dcebe0', (g) => { box(g, '#1e1a16', 430, 420, 36, 420); box(g, '#ff5a36', 290, 270, 320, 190); box(g, '#1e1a16', 330, 830, 240, 40); }],
    ['Pine bookshelf', '35', '#f6d9cf', (g) => { box(g, '#d59b57', 230, 220, 440, 640); box(g, '#f6e5c8', 265, 260, 370, 160); box(g, '#f6e5c8', 265, 450, 370, 160); box(g, '#f6e5c8', 265, 640, 370, 160); }]
  ];
  try {
    if (!$('.ui-shell.signed-in')) {
      await visit('#auth/signup');
      const i = await until(() => { const a = $$('.au-card input[type=text], .au-card input[type=email], .au-card input[type=password]').filter(shown); return a.length >= 3 && a; }, 'sign-up');
      const email = 'shots' + Date.now() + Math.floor(Math.random() * 1000) + '@example.com', pw = 'Hb-' + Math.random().toString(36).slice(2) + '-Kq7';
      type(i[0], 'Sam Rivera'); type(i[1], email); type(i[2], pw);
      type($$('.au-card input[type=date]').find(shown), '1990-05-17');
      const tick = $('.au-card input[type=checkbox]'); if (tick && !tick.checked) tick.click();
      button('.au-card .anvil-role-btn-block', /Create account/).click();
      await until(() => location.hash === '#browse' && window.UI_READY, 'signed up', 60000);
      window.SEED_LOGIN = { email: email, pw: pw };
    }
    await visit('#sell');
    const setup = button('.sl-step', /Set my spot/);
    if (setup) {
      setup.click();
      const map = await until(() => $('.anvil-modal-content .leaflet-container'), 'the map', 40000);
      await sleep(600);
      const r = map.getBoundingClientRect(), at = { bubbles: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, view: window };
      ['mousedown', 'mouseup', 'click'].forEach((n) => map.dispatchEvent(new MouseEvent(n, at)));
      await sleep(700);
      type($('.bt-spot-label input'), 'Mile End, Montréal');
      button('.anvil-modal-content', /Save my spot/).click();
      await until(() => shown($('.sl-snap')), 'the camera button', 40000);
    }
    const keys = [];
    for (const t of (window.SEED_THINGS === undefined ? THINGS : THINGS.slice(0, window.SEED_THINGS))) {
      await until(() => shown($('.sl-snap')), 'the camera button', 30000);
      const dt = new DataTransfer(); dt.items.add(await picture(t[3], t[2]));
      const inp = $$('input[type=file][multiple]').find((x) => x.closest('.sl-wrap')); inp.files = dt.files;
      inp.dispatchEvent(new Event('change', { bubbles: true }));
      type($('.sl-name input'), t[0]); type($('.sl-money input'), t[1]);
      const post = await until(() => { const b = button('.sl-post', /Post it/); return b && !b.disabled && b; }, 'photo uploaded', 40000);
      post.click();
      const see = await until(() => shown($('.sl-done')) && $('.sl-done a[href^="#item/"]'), 'posted', 40000);
      keys.push(see.getAttribute('href').split('/')[1]);
      button('.sl-done', /Snap the next/).click();
      await sleep(300);
    }
    // a moving sale with those things in it, and pick-up times
    await visit('#move');
    if (shown(button('.bm-form', /Make the page/))) button('.bm-form', /Make the page/).click();
    await until(() => shown($('.bm-movehead')) && $$('.bm-row').filter(shown).length >= 1, 'the moving sale', 30000);
    const sale = $('.bm-links a').getAttribute('href').split('/')[1];
    button('.bm-move', /Add times/).click();
    await until(() => $('.bm-dlg .bm-day'), 'the times dialog', 20000);
    $$('.bm-dlg .bm-day')[1].click();
    type($$('.bm-dlg input[type=text]').find(shown), 'Laurier metro, main entrance');
    button('.bm-dlg', /Add \d+ time/).click();
    await until(() => $$('.bm-slot').filter(shown).length > 1, 'the times', 30000);
    window.SEED = Object.assign(window.SEED || {}, { mine: '#mine', item: '#item/' + keys[0], fit: '#fit/' + keys[0], edit: '#sell/' + keys[0],
      sale: '#sale/' + sale, poster: '#poster/' + sale, keys: keys.join(",") });
    if (window.SEED_MORE) await window.SEED_MORE({ until, visit, type, button, shown, sleep, $, $$ });
    return window.SEED;
  } catch (e) {
    return { error: String(e && e.message || e) + ' @ ' + location.hash };
  }
})();
