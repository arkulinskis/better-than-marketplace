/* The 3D rooms of Better Than Marketplace (three.js through nd-stage.js, drawn from code, no model files).
   BMND.room(host, panel)  the landing's furnished room: tap a thing (or its button in `panel`) and it goes to the
                           neighbour at the door; the sum grows, the last thing is free. Works without 3D too.
   BMND.mine(host, things) the same room with somebody's own things: [{title, tag, held}]
   BMND.fit(host)          a box with real sizes through a door, round the stairs or into a car. set({way, size, hole, result})
   Each returns {dispose()}. One thing = one mesh + one outline, so a full room is about 40 draw calls. */
(function () {
  if (window.BMND) return;
  var INK = '#1e1a16';
  function dark() { return document.documentElement.classList.contains('ui-dark'); }

  // ---------------------------------------------------------------- shapes: a thing is a list of parts
  // b(w,h,d, x,y,z, colour, ry, rz) box standing at y; c(radius top, bottom, height, x,y,z, colour, rx, rz); s(radius, x,y,z, colour)
  function b(w, h, d, x, y, z, k, ry, rz) { return { t: 'b', a: [w, h, d], p: [x, y + h / 2, z], k: k, r: [0, ry || 0, rz || 0] }; }
  function c(rt, rb, h, x, y, z, k, rx, rz) { return { t: 'c', a: [rt, rb, h], p: [x, y + h / 2, z], k: k, r: [rx || 0, 0, rz || 0] }; }
  function s(r, x, y, z, k) { return { t: 's', a: [r], p: [x, y, z], k: k, r: [0, 0, 0] }; }
  function ring(r, w, x, y, z, k) { return { t: 'o', a: [r, w], p: [x, y, z], k: k, r: [0, 0, 0] }; }
  var WOOD = '#c98d54', DARKWOOD = '#8a5a34', TOMATO = '#ff5a36', SUN = '#ffc93c', MINT = '#7fd6a0', SKY = '#7db8e8', CREAM = '#fff3dc', STEEL = '#5b6470', PINK = '#f59bb0';
  var MODELS = {
    sofa: [b(1.9, .32, .8, 0, .14, 0, TOMATO), b(1.9, .5, .2, 0, .44, -.32, TOMATO), b(.22, .34, .8, -.86, .44, 0, '#e24a28'), b(.22, .34, .8, .86, .44, 0, '#e24a28'),
      b(.7, .1, .54, -.38, .46, .08, '#ff7a5a'), b(.7, .1, .54, .38, .46, .08, '#ff7a5a'), b(.1, .14, .1, -.8, 0, .3, DARKWOOD), b(.1, .14, .1, .8, 0, .3, DARKWOOD), b(.1, .14, .1, -.8, 0, -.3, DARKWOOD), b(.1, .14, .1, .8, 0, -.3, DARKWOOD)],
    armchair: [b(.85, .3, .75, 0, .14, 0, SUN), b(.85, .55, .18, 0, .44, -.3, SUN), b(.18, .3, .75, -.36, .44, 0, '#eeb21c'), b(.18, .3, .75, .36, .44, 0, '#eeb21c'), b(.7, .14, .6, 0, 0, 0, DARKWOOD)],
    desk: [b(1.3, .08, .65, 0, .7, 0, WOOD), b(.08, .7, .08, -.58, 0, .25, DARKWOOD), b(.08, .7, .08, .58, 0, .25, DARKWOOD), b(.08, .7, .08, -.58, 0, -.25, DARKWOOD), b(.36, .42, .55, .4, .28, 0, '#dba06a'), b(.12, .04, .04, .4, .5, .29, INK)],
    lamp: [c(.18, .2, .05, 0, 0, 0, STEEL), c(.025, .025, 1.25, 0, .05, 0, STEEL), c(.14, .27, .32, 0, 1.22, 0, CREAM)],
    bike: [ring(.31, .035, -.46, .34, 0, STEEL), ring(.31, .035, .46, .34, 0, STEEL), b(.62, .05, .05, -.05, .72, 0, MINT, 0, .06), b(.05, .48, .05, -.2, .3, 0, MINT, 0, .28), b(.6, .05, .05, .12, .46, 0, MINT, 0, .75),
      b(.05, .52, .05, .36, .36, 0, MINT, 0, .3), b(.05, .05, .42, .3, .88, 0, INK), b(.24, .06, .13, -.3, .82, 0, INK), b(.34, .04, .04, -.32, .31, 0, MINT)],
    plant: [c(.19, .14, .28, 0, 0, 0, '#e07a4d'), s(.24, 0, .62, 0, '#4fae6d'), s(.17, -.17, .48, .06, '#62c081'), s(.17, .17, .5, -.04, '#3f9a5c'), s(.14, .03, .86, .03, '#62c081')],
    shelf: [b(.95, 1.7, .32, 0, 0, 0, WOOD), b(.83, .42, .1, 0, .12, .14, '#7a4d2b'), b(.83, .42, .1, 0, .64, .14, '#7a4d2b'), b(.83, .42, .1, 0, 1.16, .14, '#7a4d2b'),
      b(.1, .3, .14, -.32, .12, .17, TOMATO), b(.1, .34, .14, -.2, .12, .17, SKY), b(.1, .28, .14, -.08, .12, .17, SUN), b(.1, .32, .14, .3, .64, .17, MINT), b(.1, .36, .14, .18, .64, .17, PINK), b(.24, .2, .14, -.2, 1.16, .17, CREAM)],
    box: [b(.56, .42, .46, 0, 0, 0, '#d9a56a'), b(.58, .025, .1, 0, .42, 0, '#f2d4a7')],
    boxes: [b(.62, .44, .5, 0, 0, 0, '#d9a56a'), b(.64, .025, .1, 0, .44, 0, '#f2d4a7'), b(.48, .34, .4, .03, .465, .02, '#e3b57f', .3), b(.1, .26, .16, -.1, .8, .02, TOMATO, .3), b(.1, .22, .16, .04, .8, .04, SKY, .3)],
    bed: [b(1.4, .24, 2, 0, .1, 0, WOOD), b(1.3, .2, 1.85, 0, .32, .03, CREAM), b(1.32, .1, 1.15, 0, .47, .4, SKY), b(.5, .12, .32, -.32, .5, -.68, '#ffffff'), b(.5, .12, .32, .32, .5, -.68, '#ffffff'), b(1.4, .7, .1, 0, .1, -.98, DARKWOOD)],
    tv: [b(1.2, .35, .4, 0, 0, 0, WOOD), b(.3, .06, .2, 0, .35, 0, INK), b(1.1, .64, .06, 0, .41, 0, '#2a2f38'), b(1, .54, .02, 0, .46, .04, '#4a6d8f')],
    dresser: [b(1, .95, .5, 0, .08, 0, '#e8e0d2'), b(.88, .24, .04, 0, .16, .25, '#d5cab6'), b(.88, .24, .04, 0, .44, .25, '#d5cab6'), b(.88, .24, .04, 0, .72, .25, '#d5cab6'), b(.12, .04, .04, 0, .27, .28, INK), b(.12, .04, .04, 0, .55, .28, INK), b(.12, .04, .04, 0, .83, .28, INK), b(.9, .08, .4, 0, 0, 0, DARKWOOD)],
    chair: [b(.46, .06, .46, 0, .44, 0, SKY), b(.46, .5, .05, 0, .5, -.2, SKY), b(.05, .44, .05, -.19, 0, .19, DARKWOOD), b(.05, .44, .05, .19, 0, .19, DARKWOOD), b(.05, .44, .05, -.19, 0, -.19, DARKWOOD), b(.05, .44, .05, .19, 0, -.19, DARKWOOD)],
    fridge: [b(.7, 1.7, .65, 0, 0, 0, '#eef2f4'), b(.7, .03, .66, 0, 1.08, .01, STEEL), b(.04, .34, .05, -.26, 1.2, .35, STEEL), b(.04, .34, .05, -.26, .6, .35, STEEL)],
    person: [c(.2, .25, .62, 0, .5, 0, SKY), c(.1, .1, .5, -.11, 0, 0, '#39414f'), c(.1, .1, .5, .11, 0, 0, '#39414f'), s(.21, 0, 1.36, 0, '#e8b48c'), s(.22, 0, 1.43, -.04, '#5a3a26'), c(.06, .06, .5, .3, .62, .08, SKY, -.5, .35), c(.06, .06, .5, -.3, .62, .08, SKY, -.5, -.35)]
  };
  var WORDS = [['armchair', /armchair|fauteuil|recliner/], ['sofa', /sofa|couch|loveseat|divan|futon|sectional/], ['bike', /bike|bicycle|v[eé]lo|scooter/], ['lamp', /lamp|light/], ['plant', /plant|monstera|ficus|cactus|flower/],
    ['shelf', /shel|bookcase|billy|cabinet|wardrobe|closet/], ['boxes', /book|record|dish|plate|toy|game|clothes|kitchen/], ['desk', /desk|table|bureau/], ['bed', /\bbed\b|mattress|crib/], ['tv', /\btv\b|television|monitor|screen/],
    ['dresser', /dresser|drawer|commode|nightstand/], ['chair', /chair|stool|bench/], ['fridge', /fridge|washer|dryer|stove|oven|freezer/]];
  function modelFor(title) { var t = (title || '').toLowerCase(), hit = WORDS.filter(function (w) { return w[1].test(t); })[0]; return hit ? hit[0] : 'box'; }

  // merge the parts into one geometry with vertex colours; grow > 0 = the outline shell
  function merged(T, parts, grow) {
    var pos = [], nor = [], col = [];
    parts.forEach(function (p) {
      var g = grow || 0, a = p.a, geo;
      if (p.t === 'b') geo = new T.BoxGeometry(a[0] + g * 2, a[1] + g * 2, a[2] + g * 2);
      else if (p.t === 'c') geo = new T.CylinderGeometry(a[0] + g, a[1] + g, a[2] + g * 2, 14);
      else if (p.t === 's') geo = new T.IcosahedronGeometry(a[0] + g, 2);
      else geo = new T.TorusGeometry(a[0], a[1] + g, 6, 20);
      if (geo.index) geo = geo.toNonIndexed();
      geo.applyMatrix4(new T.Matrix4().compose(new T.Vector3().fromArray(p.p), new T.Quaternion().setFromEuler(new T.Euler(p.r[0], p.r[1], p.r[2])), new T.Vector3(1, 1, 1)));
      var k = new T.Color(p.k), n = geo.attributes.position.count;
      pos.push.apply(pos, geo.attributes.position.array); nor.push.apply(nor, geo.attributes.normal.array);
      for (var i = 0; i < n; i++) col.push(k.r, k.g, k.b);
      geo.dispose();
    });
    var out = new T.BufferGeometry();
    out.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); out.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); out.setAttribute('color', new T.Float32BufferAttribute(col, 3));
    return out;
  }
  function kit(ctx) {
    var T = ctx.THREE, edge = ctx.color('--c-edge', INK), mat = new T.MeshLambertMaterial({ vertexColors: true }), line = new T.MeshBasicMaterial({ color: edge, side: T.BackSide });
    ctx.renderer.shadowMap.enabled = true; ctx.renderer.shadowMap.type = T.PCFSoftShadowMap;
    ctx.scene.add(new T.HemisphereLight(0xffffff, 0xd8b48a, dark() ? 1.5 : 2.1));
    var sun = new T.DirectionalLight(0xfff2dd, dark() ? 1.5 : 2.2); sun.position.set(3, 7, 6); sun.castShadow = true;
    sun.shadow.mapSize.set(ctx.small ? 512 : 1024, ctx.small ? 512 : 1024); sun.shadow.bias = -.002; sun.shadow.normalBias = .03;
    var cam = sun.shadow.camera; cam.left = -5; cam.right = 5; cam.top = 5; cam.bottom = -5; cam.far = 20; ctx.scene.add(sun);
    return {
      T: T,
      make: function (parts, thick, ground) {
        var g = new T.Group(), m = new T.Mesh(merged(T, parts), mat); m.castShadow = !ground; m.receiveShadow = true; g.add(m);
        if (thick !== 0) g.add(new T.Mesh(merged(T, parts, thick || .022), line));
        return g;
      },
      tag: function (text, look) {
        var cv = document.createElement('canvas'), x = cv.getContext('2d'), f = '800 44px "Bricolage Grotesque", system-ui, sans-serif'; x.font = f;
        var w = Math.ceil(x.measureText(text).width) + 56; cv.width = w; cv.height = 76; x.font = f;
        x.lineWidth = 5; x.strokeStyle = INK; x.fillStyle = look === 'free' ? '#9be7b0' : look === 'held' ? '#fff7ec' : SUN;
        x.beginPath(); if (x.roundRect) x.roundRect(4, 4, w - 8, 68, 16); else x.rect(4, 4, w - 8, 68); x.fill(); x.stroke();
        x.fillStyle = INK; x.textBaseline = 'middle'; x.textAlign = 'center'; x.fillText(text, w / 2, 40);
        var tex = new T.CanvasTexture(cv); tex.colorSpace = T.SRGBColorSpace;
        var sp = new T.Sprite(new T.SpriteMaterial({ map: tex, depthTest: false })); sp.scale.set(w / 76 * .36, .36, 1); sp.renderOrder = 5; return sp;
      }
    };
  }
  function shell(k) {   // floor, two walls with a doorway on the right, a window
    var d = dark(), wall = d ? '#4a3a30' : '#ffdfae', wall2 = d ? '#54433a' : '#ffe9c6', floor = d ? '#6b4e38' : '#e3b27a', out = d ? '#2c3a33' : '#cfe6b4';
    var g = k.make([b(6.4, .12, 4.4, 0, -.12, 0, floor), b(1.9, .1, 2.2, 4.15, -.14, .4, out)], .03, true);
    g.add(k.make([b(6.4, 2.5, .12, 0, 0, -2.2, wall), b(.12, 2.5, 1.5, 3.2, 0, -1.45, wall2), b(.12, 2.5, .8, 3.2, 0, 1.8, wall2), b(.12, .45, 2.1, 3.2, 2.05, .35, wall2)], .03, true));
    g.add(k.make([b(1.5, 1, .06, -1.2, 1.05, -2.12, '#ffffff'), b(.62, .84, .04, -1.56, 1.13, -2.08, d ? '#35506b' : '#a9d8f2'), b(.62, .84, .04, -.84, 1.13, -2.08, d ? '#35506b' : '#a9d8f2')], .02, true));
    var rug = k.make([c(1.15, 1.15, .02, -.4, 0, .35, d ? '#8c4a38' : '#ffb59f'), c(.8, .8, .025, -.4, 0, .35, d ? '#a65a44' : '#ffd0c0')], 0, true); g.add(rug);
    return g;
  }
  function ease(x) { return x < .5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2; }
  // rebuild when light/dark changes, so colours follow the page
  function follow(host, build) {
    if (!host.querySelector('.nd-still')) host.insertAdjacentHTML('afterbegin', '<svg class="nd-still" viewBox="0 0 320 220" aria-hidden="true"><g stroke="#1e1a16" stroke-width="3" stroke-linejoin="round"><path d="M20 20H120V190H20ZM210 20H300V190H210ZM120 20H210V50H120Z" fill="#ffdfae"/><path d="M10 190H310" /><path d="M130 110H200V190H130Z" fill="#d9a56a"/><path d="M130 130H200" /></g></svg>');
    var h = build(), was = dark(), mo = new MutationObserver(function () { if (dark() !== was) { was = dark(); if (h) h.dispose(); h = build(); } });
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    return { now: function () { return h; }, dispose: function () { mo.disconnect(); if (h) h.dispose(); h = null; } };
  }
  function pullback(ctx, base, look) {   // keep the whole room in view on narrow screens
    return function (w, h) {
      var a = w / Math.max(1, h), f = Math.max(1, 1.62 / a); ctx.camera.position.set(look[0] + (base[0] - look[0]) * f, look[1] + (base[1] - look[1]) * f, look[2] + (base[2] - look[2]) * f);
      ctx.camera.lookAt(look[0], look[1], look[2]); };
  }

  // ---------------------------------------------------------------- the landing's room
  var CAST = [['sofa', -.55, -1.45, 0], ['lamp', -2.05, -1.6, 0], ['shelf', 1.35, -1.85, 0], ['desk', -2.3, .35, 1.57], ['plant', 2.5, -1.7, 0], ['armchair', .75, .1, -.7], ['bike', -.5, 1.45, .12], ['boxes', 1.75, 1.3, .35]];
  function room(host, panel) {
    var sold = [], sum = 0, live = null, btns = [].slice.call(panel.querySelectorAll('[data-thing]')), out = panel.querySelector('[data-sum]'), said = panel.querySelector('[data-said]'), again = panel.querySelector('[data-again]');
    function name(x) { return x.getAttribute('data-name'); }
    function sell(id) {
      if (sold.indexOf(id) >= 0) return;
      var x = btns.filter(function (q) { return q.getAttribute('data-thing') === id; })[0]; if (!x) return;
      var last = sold.length === btns.length - 1, price = last ? 0 : +x.getAttribute('data-price');
      sold.push(id); sum += price;
      if (live) live.go(id, last ? 'Free' : '$' + price);
      paint(last ? name(x) + ' goes for free. The room is empty.' : name(x) + ' sold for $' + price + '.');
    }
    function paint(text) {
      var left = btns.length - sold.length;
      btns.forEach(function (x) {
        var gone = sold.indexOf(x.getAttribute('data-thing')) >= 0; x.disabled = gone; x.classList.toggle('gone', gone);
        x.querySelector('b').textContent = left === 1 && !gone ? 'Free' : '$' + x.getAttribute('data-price');
      });
      out.textContent = '$' + sum; said.textContent = text || 'Tap a thing to sell it.'; again.hidden = !sold.length;
    }
    function click(e) { var x = e.target.closest('[data-thing]'); if (x) sell(x.getAttribute('data-thing')); else if (e.target.closest('[data-again]')) { sold = []; sum = 0; paint(); if (live) live.reset(); btns[0].focus(); } }
    panel.addEventListener('click', click); paint();
    var f = window.ND ? follow(host, function () {
      return ND.stage(host, { fov: 32, camera: [3.4, 4.7, 8.6], look: [.75, .75, 0], build: function (ctx) {
        var k = kit(ctx), T = k.T, things = {}, moves = [], hop = 0; ctx.scene.add(shell(k));
        var who = k.make(MODELS.person); who.position.set(4.15, 0, .55); who.rotation.y = -1.3; ctx.scene.add(who);
        CAST.forEach(function (q) {
          var g = k.make(MODELS[q[0]]); g.userData.id = q[0]; g.userData.at = q; g.traverse(function (o) { o.userData.id = q[0]; }); ctx.scene.add(g); things[q[0]] = g; ctx.pickables.push(g); });
        function place(g) { var q = g.userData.at; g.position.set(q[1], 0, q[2]); g.rotation.set(0, q[3], 0); g.scale.setScalar(1); g.visible = sold.indexOf(q[0]) < 0; }
        Object.keys(things).forEach(function (id) { place(things[id]); });
        live = {
          go: function (id, text) {
            var g = things[id]; if (!g) return;
            if (ctx.still) { g.visible = false; if (f) setTimeout(function () { var h = f.now(); if (h) h.redraw(); }, 0); return; }
            var t = k.tag(text, text === 'Free' ? 'free' : ''); ctx.scene.add(t); moves.push({ g: g, tag: t, t: 0, from: g.position.clone(), ry: g.rotation.y }); },
          reset: function () { moves.forEach(function (m) { ctx.scene.remove(m.tag); }); moves = []; Object.keys(things).forEach(function (id) { place(things[id]); }); var h = f && f.now(); if (h) h.redraw(); }
        };
        return {
          resize: pullback(ctx, [3.4, 4.7, 8.6], [.75, .75, 0]),
          pick: function (o) { sell(o.userData.id); },
          frame: function (now, dt) {
            if (ctx.still) return;
            moves = moves.filter(function (m) {
              m.t += dt; var a = Math.min(1, m.t / .35), go = Math.max(0, Math.min(1, (m.t - .55) / 1.05)), e = ease(go), g = m.g;
              // first towards the doorway's line, then straight out to the neighbour
              var x = m.from.x + (3.9 - m.from.x) * e, zk = Math.min(1, e * 1.8); g.position.set(x, Math.abs(Math.sin(e * Math.PI * 3)) * .16 + Math.sin(a * Math.PI) * .25 * (go ? 0 : 1), m.from.z + (.45 - m.from.z) * zk);
              g.rotation.y = m.ry * (1 - e); var small = go > .82 ? 1 - (go - .82) / .18 : 1; g.scale.setScalar(Math.max(.001, small));
              m.tag.position.set(g.position.x, 1.75 * Math.max(.55, small) + .25 + a * .15, g.position.z); m.tag.material.opacity = a;
              if (go >= 1) { g.visible = false; ctx.scene.remove(m.tag); m.tag.material.map.dispose(); m.tag.material.dispose(); hop = .5; return false; }
              return true;
            });
            hop = Math.max(0, hop - dt); who.position.y = Math.abs(Math.sin(hop * Math.PI * 4)) * .22; who.rotation.z = Math.sin(now * 1.6) * .03;
          }
        };
      } });
    }) : null;
    return { dispose: function () { panel.removeEventListener('click', click); if (f) f.dispose(); live = null; } };
  }

  // ---------------------------------------------------------------- my own moving sale
  var SPOTS = [[-1, -1.5, 0], [.9, -1.6, 0], [-2.4, -.2, 1.57], [.8, .2, -.6], [-.7, .3, .2], [2.3, -1.5, -.3], [-1.9, 1.4, .3], [-.2, 1.6, -.1], [1.4, 1.5, .4], [2.4, -.4, -.8], [-2.6, -1.6, .4], [.1, -.7, .1], [-1.3, .9, .7], [2.5, 1.7, .2]];
  function mine(host, things) {
    if (!window.ND) return null;
    var f = follow(host, function () {
      return ND.stage(host, { fov: 32, camera: [3.4, 4.7, 8.6], look: [.75, .8, 0], build: function (ctx) {
        var k = kit(ctx), all = []; ctx.scene.add(shell(k));
        var who = k.make(MODELS.person); who.position.set(4.15, 0, .55); who.rotation.y = -1.3; ctx.scene.add(who);
        // big things first, so they get the places along the wall
        var big = { sofa: 9, bed: 9, shelf: 8, fridge: 8, dresser: 7, tv: 6, desk: 6, armchair: 5, bike: 4 };
        things.map(function (t) { return { m: modelFor(t.title), t: t }; }).sort(function (a, z) { return (big[z.m] || 1) - (big[a.m] || 1); }).slice(0, SPOTS.length).forEach(function (q, i) {
          var g = k.make(MODELS[q.m]), p = SPOTS[i]; g.position.set(p[0], 0, p[1]); g.rotation.y = p[2]; if (q.m === 'bed') g.scale.setScalar(.8); ctx.scene.add(g);
          var tg = k.tag(q.t.tag === 'Make an offer' ? 'Offer' : q.t.tag, q.t.held ? 'held' : q.t.tag === 'Free' ? 'free' : ''), box = new k.T.Box3().setFromObject(g); tg.scale.multiplyScalar(1.05);
          tg.position.set(p[0], box.max.y + .28, p[1]); ctx.scene.add(tg); g.traverse(function (o) { o.userData.i = i; }); ctx.pickables.push(g); all.push({ g: g, tg: tg, y: tg.position.y, hop: 0 });
        });
        return { resize: pullback(ctx, [3.4, 4.7, 8.6], [.75, .8, 0]), pick: function (o) { var a = all[o.userData.i]; if (a) a.hop = .6; },
          frame: function (now, dt) { if (ctx.still) return; who.rotation.z = Math.sin(now * 1.6) * .03; all.forEach(function (a) { a.hop = Math.max(0, a.hop - dt); var y = Math.abs(Math.sin(a.hop / .3 * Math.PI)) * .22; a.g.position.y = y; a.tg.position.y = a.y + y; }); } };
      } });
    });
    return f;
  }

  // ---------------------------------------------------------------- will it fit?
  function fit(host) {
    if (!window.ND) return null;
    var cur = null, paint = null;
    var f = follow(host, function () {
      return ND.stage(host, { fov: 34, camera: [2.7, 2.5, 5], look: [0, .9, 0], build: function (ctx) {
        var k = kit(ctx), T = k.T, world = null, box = null, info = null, t0 = 0;
        function clear() { if (!world) return; ctx.scene.remove(world); world.traverse(function (o) { if (o.geometry) o.geometry.dispose(); }); world = box = null; }
        paint = function () {
          clear(); world = new T.Group(); ctx.scene.add(world); t0 = 0;
          var d = dark(), wall = d ? '#54433a' : '#ffdfae', floor = d ? '#6b4e38' : '#e3b27a', q = cur || { way: 'door', size: [60, 75, 120], hole: { w: 76, h: 200 }, result: null }, r = q.result, m = q.hole || {}, way = q.way;
          var pose = r ? r.pose : null, hue = !r ? '#e8e0d2' : r.answer === 'yes' ? MINT : r.answer === 'tight' ? SUN : TOMATO, parts = [], person = [0, 0], reach;
          if (way === 'stairs') {
            var w = m.w || 90, l = m.l || 95, len = Math.max(260, pose ? pose[2] * 1.7 : 0);
            // seen from above: the passage comes in along x, turns, and leaves along z
            parts = [b(len, 4, w, len / 2, -4, w / 2, floor), b(l, 4, len - w, l / 2, -4, w + (len - w) / 2, floor), b(len + 10, 70, 8, len / 2 - 5, 0, -4, wall), b(8, 70, len + 8, -4, 0, len / 2, wall),
              b(len - l, 40, 6, l + (len - l) / 2, 0, w + 3, wall), b(6, 40, len - w, l + 3, 0, w + (len - w) / 2, wall)];
            reach = len * .82; info = { way: way, len: len };
          } else {
            var ow = m.w || (way === 'car' ? 100 : 76), oh = m.h || (way === 'car' ? 75 : 200), deep = m.d || 90, side = way === 'car' ? 14 : 90, top = way === 'car' ? 14 : 45, base = way === 'car' ? 55 : 0;
            if (way === 'car') {
              var paintc = d ? '#3f6f98' : SKY;   // the back of a car: a shell around the boot
              parts = [b(ow + side * 2, base, deep + 60, 0, 0, -(deep + 60) / 2, paintc), b(side, oh, deep + 6, -(ow + side) / 2, base, -(deep + 6) / 2, paintc), b(side, oh, deep + 6, (ow + side) / 2, base, -(deep + 6) / 2, paintc),
                b(ow + side * 2, 8, deep * .55, 0, base + oh, -deep * .72, paintc), b(ow, oh, 6, 0, base, -deep - 3, '#39414f'), b(ow * .5, 14, 3, 0, 22, 1, CREAM),
                c(26, 26, 16, -(ow / 2 + 6), 10, -deep * .6, '#2a2f38', 0, 1.571), c(26, 26, 16, ow / 2 + 6, 10, -deep * .6, '#2a2f38', 0, 1.571), b(12, 12, 3, -(ow / 2 + 4), 38, 1, TOMATO), b(12, 12, 3, ow / 2 + 4, 38, 1, TOMATO), b(460, 4, 420, 0, -4, 0, d ? '#38332e' : '#d9d0c0')];
              person = [ow / 2 + 62, 40];
            } else {
              parts = [b(side, oh + top, 12, -(ow + side) / 2, 0, 0, wall), b(side, oh + top, 12, (ow + side) / 2, 0, 0, wall), b(ow, top, 12, 0, oh, 0, wall),
                b(6, oh, 16, -(ow / 2 + 3), 0, 0, CREAM), b(6, oh, 16, ow / 2 + 3, 0, 0, CREAM), b(ow + 12, 6, 16, 0, oh, 0, CREAM), b(ow + side * 2 + 30, 4, 330, 0, -4, 10, floor)];
              person = [ow / 2 + 72, 45];
            }
            reach = Math.max(ow + side * 2, oh + 40, 230); info = { way: way, base: base, oh: oh, deep: deep };
          }
          world.add(k.make(parts, 1.6, true));
          if (way !== 'stairs') { var who = k.make(MODELS.person); who.scale.setScalar(170 / 1.65); who.position.set(person[0], 0, person[1]); who.rotation.y = -.7; world.add(who); }
          if (pose) {
            var g = way === 'stairs' ? [pose[2], pose[1], pose[0]] : [pose[0], pose[1], pose[2]];   // stairs: the long side leads
            box = k.make([b(g[0], g[1], g[2], 0, -g[1] / 2, 0, hue)], 1.6); box.userData.g = g; world.add(box);
          }
          var z = 2.55 / reach; world.scale.setScalar(z);
          if (way === 'stairs') { world.position.set(-info.len * z * .42, 0, -info.len * z * .42); ctx.camera.position.set(2.3, 4.6, 3.9); ctx.camera.lookAt(0, .1, 0); }
          else { world.position.set(-.15, 0, 0); ctx.camera.position.set(3.1, 2.7, 5.9); ctx.camera.lookAt(.1, way === 'car' ? .75 : .95, 0); }
          move(ctx.still ? 1.9 : 0); var h = f && f.now(); if (h) h.redraw();
        };
        function move(t) {
          if (!box) return;
          var r = cur.result, g = box.userData.g, no = r.answer === 'no', p = (t % 5) / 5, e;
          if (info.way === 'stairs') {
            var L = g[0], D = g[2], far = info.len - L; e = Math.min(1, p / .8); if (no) e = Math.min(e, .45 + Math.sin(t * 14) * .006);
            var a = Math.max(0, Math.min(1, (e - .3) / .4)), ang = a * Math.PI / 2, inx = Math.max(0, 1 - e / .3) * far, outz = Math.max(0, (e - .7) / .3) * far;
            box.position.set(L * Math.cos(ang) / 2 + D * Math.sin(ang) / 2 + inx, g[1] / 2 + 1, L * Math.sin(ang) / 2 + D * Math.cos(ang) / 2 + outz); box.rotation.y = ang; return;
          }
          var tilt = r.tilt * Math.PI / 180, up = (Math.abs(g[0] * Math.sin(tilt)) + Math.abs(g[1] * Math.cos(tilt))) / 2, start = g[2] / 2 + 60, end = info.way === 'car' ? -g[2] / 2 - 4 : -g[2] / 2 - 60;
          e = ease(Math.min(1, p / .72)); var zpos = start + (end - start) * e; if (no) zpos = Math.max(g[2] / 2 + 8 + Math.abs(Math.sin(t * 5)) * 5 * (e > .4 ? 1 : 0), zpos);
          box.rotation.z = tilt; box.position.set(0, info.base + (no ? up : Math.max(up, Math.min(info.oh / 2, up + 2))) + 1, zpos);
        }
        paint();
        return { frame: function (now, dt) { if (ctx.still) return; t0 += dt; move(t0); } };
      } });
    });
    return { set: function (v) { cur = v && v.result ? v : v ? { way: v.way, size: v.size, hole: v.hole, result: null } : null; if (paint) paint(); }, dispose: function () { paint = null; f.dispose(); } };
  }
  window.BMND = { room: room, mine: mine, fit: fit };
})();
