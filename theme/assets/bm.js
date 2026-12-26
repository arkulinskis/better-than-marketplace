/* bm.js: the browser engines for moving out (window.BM), reached from Python (Pages/Sweep, Pages/Poster, btm.py).
   - BM.sweep(el, onChange): a film or photos of a room -> the things in it, each cropped, for the person to say yes or no.
     Everything happens on this device: the film is read here, the detector runs here (bm-eye-worker.js), and only the
     cropped pictures of things the person said yes to are ever uploaded.
   - BM.qr(text): a QR code as an SVG string (bm-qr.js, qrcode-generator by Kazuhiko Arase, MIT, loaded when needed).
   - BM.tz(): the browser's time zone.  BM.day(iso, opts): "Sat 3 Jan" in the browser's language. */
(function () {
  'use strict';
  var BM = window.BM = window.BM || {};
  var here = (document.currentScript && document.currentScript.src || '').replace(/bm\.js.*$/, '');
  function asset(name) { return new URL(name, here || document.baseURI).href; }

  BM.tz = function () { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { return ''; } };
  BM.day = function (iso, long) {   // a calendar day (YYYY-MM-DD), so read it as local noon: no time zone can shift it
    var d = new Date(String(iso).slice(0, 10) + 'T12:00:00');
    return isNaN(d) ? '' : d.toLocaleDateString([], long ? { weekday: 'long', day: 'numeric', month: 'long' } : { weekday: 'short', day: 'numeric', month: 'short' });
  };
  BM.when = function (iso, minutes) {
    var d = new Date(iso), t = { hour: 'numeric', minute: '2-digit' };
    return d.toLocaleDateString([], { weekday: 'short', day: 'numeric', month: 'short' }) + ', ' + d.toLocaleTimeString([], t);
  };

  function script(name) {
    return new Promise(function (ok, no) {
      var s = document.createElement('script');
      s.src = asset(name); s.onload = ok; s.onerror = function () { no(new Error('That part didn\'t load.')); };
      document.head.appendChild(s);
    });
  }
  BM.qr = function (text) {
    return (window.qrcode ? Promise.resolve() : script('bm-qr.js')).then(function () {
      var q = window.qrcode(0, 'M');
      q.addData(text); q.make();
      var n = q.getModuleCount(), d = '';
      for (var y = 0; y < n; y++) for (var x = 0; x < n; x++) if (q.isDark(y, x)) d += 'M' + (x + 3) + ' ' + (y + 3) + 'h1v1h-1z';
      return '<svg class="bm-qr" viewBox="0 0 ' + (n + 6) + ' ' + (n + 6) + '" role="img" aria-label="QR code" shape-rendering="crispEdges">' +
        '<rect width="100%" height="100%" fill="#fff"/><path d="' + d + '" fill="#000"/></svg>';
    });
  };

  /* ------------------------------------------------------------------ what the detector's classes are called here
     Only things people sell when they move. [name, name for several (or 0 = always one by one), how sure it must be]. */
  var THINGS = {
    2: ['Sneakers', 0, .55], 3: ['Chair', 'chairs', .5], 7: ['Lamp', 'lamps', .5], 10: ['Desk', 0, .45], 13: ['Cabinet or shelf', 0, .5], 14: ['Bag', 'bags', .6],
    16: ['Plates', 'plates', .6], 18: ['Helmet', 0, .55], 19: ['Books', 'books', .5], 21: ['Storage box', 'storage boxes', .55], 25: ['Bench', 0, .5],
    26: ['House plant', 'house plants', .5], 29: ['Cushion', 'cushions', .55], 30: ['Boots', 0, .6], 31: ['Vase', 'vases', .5], 36: ['Wine glasses', 'wine glasses', .6],
    38: ['TV or monitor', 0, .5], 39: ['Backpack', 'backpacks', .5], 42: ['Speaker', 'speakers', .5], 45: ['Bin', 0, .6], 47: ['Bike', 'bikes', .45],
    48: ['Stool', 'stools', .5], 51: ['Sofa', 0, .45], 53: ['Basket', 'baskets', .55], 54: ['Drum', 'drums', .55], 60: ['Guitar', 'guitars', .45], 61: ['Rug', 0, .5],
    64: ['Camera', 0, .55], 71: ['Soft toy', 'soft toys', .5], 74: ['Laptop', 0, .55], 76: ['Bed', 0, .45], 78: ['Tent', 0, .55], 80: ['Mirror', 0, .5],
    84: ['Air conditioner', 0, .5], 95: ['Clock', 0, .55], 96: ['Pot', 'pots', .6], 99: ['Dining table', 0, .5], 107: ['Keyboard', 0, .6], 111: ['Fan', 0, .5],
    119: ['Soccer ball', 0, .6], 121: ['Suitcase', 'suitcases', .5], 122: ['Bedside table', 'bedside tables', .5], 123: ['Teapot', 0, .55], 126: ['Headphones', 0, .55],
    130: ['Scooter', 0, .5], 131: ['Stroller', 0, .5], 134: ['Fridge', 0, .5], 135: ['Oven', 0, .5], 143: ['Piano', 0, .45], 146: ['Skateboard', 0, .5],
    147: ['Surfboard', 0, .5], 149: ['Skates or ski boots', 0, .55], 164: ['Microwave', 0, .5], 168: ['Coffee table', 0, .5], 169: ['Side table', 'side tables', .5],
    173: ['Ladder', 0, .5], 174: ['Snowboard', 0, .5], 184: ['Tricycle', 0, .5], 185: ['Violin', 0, .5], 205: ['Tennis racket', 0, .55], 210: ['Kettle', 0, .5],
    214: ['Coffee machine', 0, .5], 219: ['Projector', 0, .55], 221: ['Washer or dryer', 0, .5], 223: ['Printer', 0, .5], 236: ['Blender', 0, .5], 278: ['Toaster', 0, .5],
    303: ['Globe', 0, .55], 311: ['Dishwasher', 0, .5], 315: ['Rice cooker', 0, .5], 323: ['Dumbbells', 'dumbbells', .5], 328: ['Drill', 0, .55], 332: ['Treadmill', 0, .45],
    329: ['Hair dryer', 0, .55], 335: ['Board game', 'board games', .55]
  };
  /* Things that say something about somebody: covered in a picture of something else, and pointed out. */
  var PRIVATE = { 1: 'a person', 17: 'a picture on the wall', 38: 'a screen', 74: 'a screen', 62: 'a phone', 244: 'a screen', 282: 'papers', 206: 'papers' };
  var WORN = { 2: 1, 14: 1, 30: 1, 39: 1 };   // shoes and bags
  var MAX_FRAMES = 12, SIDE = 640, KEEP = 1600;

  /* ------------------------------------------------------------------ the detector, one per visit */
  var eye = { worker: null, ready: null, waiting: {}, n: 0 };
  var TOTAL = 10900000;   // bytes, for the progress bar
  function wake(onProgress) {
    if (eye.ready) return eye.ready;
    eye.ready = new Promise(function (ok, no) {
      if (!window.Worker || !window.WebAssembly || !window.DecompressionStream || !window.TransformStream) { no(new Error('old browser')); return; }
      var w = eye.worker = new Worker(asset('bm-eye-worker.js'));
      w.onmessage = function (e) {
        var m = e.data;
        if (m.type === 'progress') { onProgress && onProgress(Math.min(1, m.done / TOTAL)); return; }
        if (m.type === 'ready') { ok(); return; }
        var wait = eye.waiting[m.id];
        if (m.type === 'found' && wait) { delete eye.waiting[m.id]; wait.ok(m.list); }
        if (m.type === 'error') { if (wait) { delete eye.waiting[m.id]; wait.no(new Error(m.message)); } else no(new Error(m.message)); }
      };
      w.onerror = function (e) { no(new Error(e.message || 'the detector stopped')); };
      w.postMessage({ type: 'load', files: { ort: asset('bm-ort.min.js'), wasm: asset('bm-ort.wasm.gz'), model: asset('bm-eye.onnx.gz') } });
    });
    eye.ready.catch(sleep);
    return eye.ready;
  }
  function sleep() { if (eye.worker) eye.worker.terminate(); eye.worker = null; eye.ready = null; eye.waiting = {}; }
  function look(canvas) {
    var c = document.createElement('canvas'); c.width = c.height = SIDE;
    var g = c.getContext('2d', { willReadFrequently: true });
    g.drawImage(canvas, 0, 0, SIDE, SIDE);
    var d = g.getImageData(0, 0, SIDE, SIDE).data, n = SIDE * SIDE, px = new Float32Array(3 * n);
    for (var i = 0; i < n; i++) { px[i] = d[i * 4] / 255; px[n + i] = d[i * 4 + 1] / 255; px[2 * n + i] = d[i * 4 + 2] / 255; }
    return new Promise(function (ok, no) {
      var id = ++eye.n;
      eye.waiting[id] = { ok: ok, no: no };
      eye.worker.postMessage({ type: 'look', id: id, pixels: px }, [px.buffer]);
    }).then(function (list) {
      return list.map(function (r) {
        var w = Math.min(1, r[4]), h = Math.min(1, r[5]), x = Math.max(0, r[2] - w / 2), y = Math.max(0, r[3] - h / 2);
        return { cls: r[0], score: r[1], box: [x, y, Math.min(w, 1 - x), Math.min(h, 1 - y)] };
      });
    });
  }

  /* ------------------------------------------------------------------ geometry on normalised boxes [x, y, w, h] */
  function inter(a, b) {
    var w = Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0]), h = Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]);
    return w > 0 && h > 0 ? w * h : 0;
  }
  function area(a) { return a[2] * a[3]; }
  function iou(a, b) { var i = inter(a, b); return i / (area(a) + area(b) - i || 1); }
  function join(a, b) {
    var x = Math.min(a[0], b[0]), y = Math.min(a[1], b[1]);
    return [x, y, Math.max(a[0] + a[2], b[0] + b[2]) - x, Math.max(a[1] + a[3], b[1] + b[3]) - y];
  }
  function pad(b, p) {
    var x = Math.max(0, b[0] - b[2] * p), y = Math.max(0, b[1] - b[3] * p);
    return [x, y, Math.min(1, b[0] + b[2] * (1 + p)) - x, Math.min(1, b[1] + b[3] * (1 + p)) - y];
  }

  /* One picture's detections -> the things worth a draft: no doubles, small same things together ("4 chairs"). */
  BM.things = function (raw) {
    var kept = [];
    raw.forEach(function (d) {
      var t = THINGS[d.cls];
      if (!t || d.score < t[2] || area(d.box) < .0025) return;
      if (d.cls === 29 && raw.some(function (o) { return (o.cls === 51 || o.cls === 76) && o.score > .45 && inter(o.box, d.box) > .5 * area(d.box); })) return;  // cushions go with the sofa
      if (WORN[d.cls] && raw.some(function (o) { return o.cls === 1 && o.score > .4 && inter(o.box, d.box) > .4 * area(d.box); })) return;  // somebody is wearing it
      if (kept.some(function (k) { return iou(k.box, d.box) > .6 || (k.cls === d.cls && inter(k.box, d.box) > .8 * Math.min(area(d.box), area(k.box))); })) return;
      kept.push({ cls: d.cls, score: d.score, box: d.box.slice(), count: 1 });
    });
    var walls = kept.filter(function (k) { return k.cls === 13; }).length > 3;   // a fitted kitchen: one draft to say no to, not eight
    var out = [], groups = {};
    kept.forEach(function (k) {
      var t = THINGS[k.cls];
      var many = t[1] || (k.cls === 13 && walls);
      if (many && groups[k.cls]) { var g = groups[k.cls]; g.box = join(g.box, k.box); g.count++; g.score = Math.max(g.score, k.score); return; }
      if (many) groups[k.cls] = k;
      out.push(k);
    });
    out.forEach(function (k) {
      var t = THINGS[k.cls];
      k.name = k.count > 1 ? (k.cls === 13 ? k.count + ' cabinets' : k.cls === 19 || k.cls === 16 || k.cls === 36 ? t[0] : k.count + ' ' + t[1]) : t[0];
    });
    return out;
  };

  /* ------------------------------------------------------------------ pictures and films -> canvases */
  function shot(src, w, h) {
    var s = Math.min(1, KEEP / Math.max(w, h)), c = document.createElement('canvas');
    c.width = Math.max(1, Math.round(w * s)); c.height = Math.max(1, Math.round(h * s));
    var g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(src, 0, 0, c.width, c.height);
    return c;
  }
  function fromPhoto(file) {
    return new Promise(function (ok, no) {
      var url = URL.createObjectURL(file), img = new Image();
      img.onload = function () { try { ok(shot(img, img.naturalWidth, img.naturalHeight)); } catch (e) { no(e); } URL.revokeObjectURL(url); };
      img.onerror = function () { URL.revokeObjectURL(url); no(new Error('One picture couldn\'t be read. Try a JPEG or PNG.')); };
      img.src = url;
    });
  }
  function tiny(c) {   // 48x48 grey: sharpness and "is this still the same view"
    var t = document.createElement('canvas'); t.width = t.height = 48;
    var g = t.getContext('2d', { willReadFrequently: true }); g.drawImage(c, 0, 0, 48, 48);
    var d = g.getImageData(0, 0, 48, 48).data, out = new Float32Array(48 * 48), sharp = 0;
    for (var i = 0; i < out.length; i++) out[i] = (d[i * 4] + d[i * 4 + 1] + d[i * 4 + 2]) / 3;
    for (i = 0; i < out.length - 49; i++) sharp += Math.abs(out[i] - out[i + 1]) + Math.abs(out[i] - out[i + 48]);
    return { px: out, sharp: sharp / out.length };
  }
  function apart(a, b) { var s = 0; for (var i = 0; i < a.px.length; i++) s += Math.abs(a.px[i] - b.px[i]); return s / a.px.length; }
  function fromFilm(file, say) {
    return new Promise(function (ok, no) {
      var v = document.createElement('video'), url = URL.createObjectURL(file), late = null;
      v.muted = true; v.playsInline = true; v.preload = 'auto';
      function end(err, out) { clearTimeout(late); v.removeAttribute('src'); v.load(); URL.revokeObjectURL(url); err ? no(err) : ok(out); }
      function stuck() { end(new Error('This film couldn\'t be read here. Pick a few photos of the room instead.')); }
      late = setTimeout(stuck, 15000);
      v.onerror = stuck;
      v.onloadeddata = function () {
        var length = Math.min(90, isFinite(v.duration) ? v.duration : 30), n = Math.max(1, Math.min(48, Math.floor(length / .5))), shots = [], i = 0;
        v.onseeked = function () {
          clearTimeout(late); late = setTimeout(stuck, 15000);
          var c = shot(v, v.videoWidth, v.videoHeight); c.__t = tiny(c); shots.push(c);
          i++; say && say(i / n);
          if (i < n) { v.currentTime = length * (i + .5) / n; return; }
          // the sharpest picture of every stretch of the film, without views that hardly changed
          var want = Math.min(MAX_FRAMES, Math.max(1, Math.ceil(length / 2))), out = [];
          for (var k = 0; k < want; k++) {
            var part = shots.slice(Math.floor(k * n / want), Math.max(Math.floor(k * n / want) + 1, Math.floor((k + 1) * n / want)));
            var best = part.sort(function (a, b) { return b.__t.sharp - a.__t.sharp; })[0];
            if (best && !out.some(function (o) { return apart(o.__t, best.__t) < 6; })) out.push(best);
          }
          end(null, out);
        };
        v.currentTime = Math.min(length / 2, length * .5 / n);
      };
      v.src = url; v.load();
    });
  }

  /* ------------------------------------------------------------------ the sweep */
  function look8(canvas, box) {   // an 8x8 colour thumbnail of a thing, to know it again in the next picture
    var c = document.createElement('canvas'); c.width = c.height = 8;
    var g = c.getContext('2d', { willReadFrequently: true });
    g.drawImage(canvas, box[0] * canvas.width, box[1] * canvas.height, Math.max(1, box[2] * canvas.width), Math.max(1, box[3] * canvas.height), 0, 0, 8, 8);
    return g.getImageData(0, 0, 8, 8).data;
  }
  function unlike(a, b) { var s = 0, n = 0; for (var i = 0; i < a.length; i++) if (i % 4 !== 3) { s += Math.abs(a[i] - b[i]); n++; } return s / n; }

  BM.sweep = function (el, onChange) {
    var frames = [], things = [], seq = 0, at = 0, edit = null, gone = false;
    var ui = document.createElement('div'); ui.className = 'bm-view';
    ui.innerHTML = '<div class="bm-stage"><canvas aria-hidden="true"></canvas><div class="bm-hots"></div></div>' +
      '<div class="bm-croptools" hidden><span>Drag the corners around the thing.</span><button type="button" class="ui-btn sm primary" data-a="ok">Use this</button>' +
      '<button type="button" class="ui-btn sm ghost" data-a="no">Cancel</button></div>' +
      '<div class="bm-strip" role="group" aria-label="Pictures of the room"></div>';
    el.appendChild(ui);
    var stage = ui.querySelector('.bm-stage'), cv = ui.querySelector('canvas'), hots = ui.querySelector('.bm-hots'), tools = ui.querySelector('.bm-croptools'), strip = ui.querySelector('.bm-strip');

    function thing(id) { return things.filter(function (t) { return t.id === id; })[0]; }
    /* What in this crop is somebody's business, apart from the thing itself. */
    function secrets(t) {
      var b = pad(t.box, .06);
      return (frames[t.frame].raw || []).filter(function (d) {
        return PRIVATE[d.cls] && d.score > .35 && iou(d.box, t.box) < .55 && inter(d.box, b) > .015 * area(b) && inter(d.box, b) > .1 * area(d.box);
      });
    }
    function picture(t, side) {
      var f = frames[t.frame].canvas, b = pad(t.box, .06), sw = b[2] * f.width, sh = b[3] * f.height, s = Math.min(side / Math.max(sw, sh), 2);
      var c = document.createElement('canvas'); c.width = Math.max(1, Math.round(sw * s)); c.height = Math.max(1, Math.round(sh * s));
      var g = c.getContext('2d'); g.imageSmoothingQuality = 'high';
      g.drawImage(f, b[0] * f.width, b[1] * f.height, sw, sh, 0, 0, c.width, c.height);
      if (t.cover) secrets(t).forEach(function (d) {   // big squares: nothing can be read or recognised
        var x = (d.box[0] - b[0]) / b[2] * c.width, y = (d.box[1] - b[1]) / b[3] * c.height, w = d.box[2] / b[2] * c.width, h = d.box[3] / b[3] * c.height;
        var k = document.createElement('canvas'), kw = 5, kh = Math.max(1, Math.round(5 * h / Math.max(1, w)));
        k.width = kw; k.height = Math.min(14, kh);
        k.getContext('2d').drawImage(c, Math.max(0, x), Math.max(0, y), Math.max(1, Math.min(w, c.width - Math.max(0, x))), Math.max(1, Math.min(h, c.height - Math.max(0, y))), 0, 0, k.width, k.height);
        g.imageSmoothingEnabled = false; g.drawImage(k, x, y, w, h); g.imageSmoothingEnabled = true;
      });
      return c;
    }
    function dict(t) {
      var seen = {};
      secrets(t).forEach(function (d) { seen[PRIVATE[d.cls]] = 1; });
      if (PRIVATE[t.cls] && t.cls !== 1) seen['the screen itself'] = 1;
      return { id: t.id, name: t.name, count: t.count, score: Math.round(t.score * 100), by: t.by, warn: Object.keys(seen), cover: t.cover, src: picture(t, 260).toDataURL('image/jpeg', .72) };
    }

    function show(i) {
      if (!frames.length || gone) return;
      at = Math.max(0, Math.min(frames.length - 1, i));
      var f = frames[at].canvas, s = Math.min(1, 1100 / f.width);
      cv.width = Math.round(f.width * s); cv.height = Math.round(f.height * s);
      cv.getContext('2d').drawImage(f, 0, 0, cv.width, cv.height);
      stage.style.aspectRatio = f.width + ' / ' + f.height;
      stage.style.setProperty('--ar', f.width / f.height);
      hots.innerHTML = '';
      things.forEach(function (t) {
        if (t.frame !== at) return;
        var b = document.createElement('button');
        b.type = 'button'; b.className = 'bm-hot' + (t.yes ? ' yes' : ''); place(b, t.box); b.dataset.id = t.id;
        var tag = document.createElement('span'); tag.textContent = t.name || 'New thing'; b.appendChild(tag);
        b.setAttribute('aria-label', 'Go to ' + (t.name || 'the new thing'));
        hots.appendChild(b);
      });
      strip.hidden = frames.length < 2;
      Array.prototype.forEach.call(strip.children, function (c, k) { c.classList.toggle('on', k === at); c.setAttribute('aria-pressed', k === at ? 'true' : 'false'); });
    }
    function place(node, b) { node.style.left = b[0] * 100 + '%'; node.style.top = b[1] * 100 + '%'; node.style.width = b[2] * 100 + '%'; node.style.height = b[3] * 100 + '%'; }
    function drawStrip() {
      strip.innerHTML = '';
      frames.forEach(function (f, i) {
        var b = document.createElement('button'), c = document.createElement('canvas');
        c.height = 60; c.width = Math.round(60 * f.canvas.width / f.canvas.height); c.getContext('2d').drawImage(f.canvas, 0, 0, c.width, c.height);
        b.type = 'button'; b.setAttribute('aria-label', 'Picture ' + (i + 1)); b.appendChild(c);
        b.addEventListener('click', function () { crop(null); show(i); });
        strip.appendChild(b);
      });
    }

    /* cropping by hand: a box with four corners; arrows move it, Shift + arrows resize it */
    function crop(box, id) {
      var old = stage.querySelector('.bm-crop'); if (old) old.remove();
      edit = box ? { box: box, id: id || 0 } : null;
      tools.hidden = !box; hots.hidden = !!box;
      if (!box) return;
      var c = document.createElement('div'); c.className = 'bm-crop'; c.tabIndex = 0; c.setAttribute('role', 'group');
      c.setAttribute('aria-label', 'Frame around the thing. Arrow keys move it, Shift and arrow keys change its size, Enter uses it.');
      ['nw', 'ne', 'sw', 'se'].forEach(function (k) { var h = document.createElement('i'); h.className = k; h.dataset.k = k; c.appendChild(h); });
      place(c, box); stage.appendChild(c);
      c.addEventListener('pointerdown', function (e) {
        e.preventDefault(); c.focus({ preventScroll: true });
        var k = e.target.dataset.k || '', r = stage.getBoundingClientRect(), x0 = e.clientX, y0 = e.clientY, b = edit.box.slice();
        c.setPointerCapture(e.pointerId);
        function move(ev) {
          var dx = (ev.clientX - x0) / r.width, dy = (ev.clientY - y0) / r.height, n = b.slice();
          if (!k) { n[0] = b[0] + dx; n[1] = b[1] + dy; }
          if (/w/.test(k)) { n[0] = Math.min(b[0] + dx, b[0] + b[2] - .03); n[2] = b[0] + b[2] - n[0]; }
          if (/e/.test(k)) n[2] = Math.max(.03, b[2] + dx);
          if (/n/.test(k)) { n[1] = Math.min(b[1] + dy, b[1] + b[3] - .03); n[3] = b[1] + b[3] - n[1]; }
          if (/s/.test(k)) n[3] = Math.max(.03, b[3] + dy);
          set(n);
        }
        function up() { c.removeEventListener('pointermove', move); c.removeEventListener('pointerup', up); c.removeEventListener('pointercancel', up); }
        c.addEventListener('pointermove', move); c.addEventListener('pointerup', up); c.addEventListener('pointercancel', up);
      });
      function set(n) {
        n[2] = Math.min(1, n[2]); n[3] = Math.min(1, n[3]);
        n[0] = Math.max(0, Math.min(1 - n[2], n[0])); n[1] = Math.max(0, Math.min(1 - n[3], n[1]));
        edit.box = n; place(c, n);
      }
      c.addEventListener('keydown', function (e) {
        var d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], b = edit.box.slice();
        if (e.key === 'Enter') { e.preventDefault(); use(); return; }
        if (e.key === 'Escape') { crop(null); show(at); return; }
        if (!d) return;
        e.preventDefault();
        if (e.shiftKey) { b[2] = Math.max(.03, b[2] + d[0] * .02); b[3] = Math.max(.03, b[3] + d[1] * .02); } else { b[0] += d[0] * .02; b[1] += d[1] * .02; }
        set(b);
      });
      c.focus({ preventScroll: true });
    }
    function use() {
      if (!edit) return;
      var t = edit.id ? thing(edit.id) : null, isNew = !t;
      if (isNew) { t = { id: 't' + (++seq), frame: at, cls: edit.cls || 0, name: edit.name || '', count: 1, score: 1, by: 'you', cover: true }; things.push(t); }
      t.box = edit.box.slice(); t.frame = at;
      crop(null); show(at);
      onChange && onChange(isNew ? 'added' : 'changed', t.id);
    }
    tools.addEventListener('click', function (e) {
      var a = e.target.closest('[data-a]'); if (!a) return;
      if (a.dataset.a === 'ok') use(); else { crop(null); show(at); }
    });
    stage.addEventListener('click', function (e) {
      if (edit || !frames.length) return;
      var hot = e.target.closest('.bm-hot');
      if (hot) { onChange && onChange('picked', hot.dataset.id); return; }
      var r = stage.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
      byHand(x, y);
    });
    /* Tap a thing: its outline if the detector saw something there, however unsure; else a frame to drag. */
    function byHand(x, y) {
      var hit = (frames[at].raw || []).filter(function (d) {
        return d.cls !== 1 && area(d.box) < .6 && x > d.box[0] && y > d.box[1] && x < d.box[0] + d.box[2] && y < d.box[1] + d.box[3];
      }).sort(function (a, b) { return area(a.box) - area(b.box); })[0];
      var f = frames[at].canvas, w = .32, h = Math.min(.6, w * f.width / f.height);
      crop(hit ? hit.box.slice() : [Math.max(0, Math.min(1 - w, x - w / 2)), Math.max(0, Math.min(1 - h, y - h / 2)), w, h]);
      if (hit && THINGS[hit.cls]) { edit.name = THINGS[hit.cls][0]; edit.cls = hit.cls; }
    }

    function merge(found, i, film) {
      found.forEach(function (k) {
        k.sig = look8(frames[i].canvas, k.box);
        // the next picture of a film mostly shows the same things again from another side: one draft, unless this picture has two of them
        var same = things.filter(function (t) { return t.by === 'eye' && t.cls === k.cls && t.last !== i; }).map(function (t) { return [unlike(t.sig, k.sig), t]; })
          .filter(function (m) { return m[0] < (film && i - m[1].last <= 2 ? 62 : 22); }).sort(function (a, b) { return a[0] - b[0]; }).map(function (m) { return m[1]; })[0];
        var full = k.box[0] > .01 && k.box[1] > .01 && k.box[0] + k.box[2] < .99 && k.box[1] + k.box[3] < .99;   // not cut off at the edge
        var worth = k.score * Math.sqrt(area(k.box)) * (full ? 1.6 : 1) * Math.sqrt(k.count);
        if (same) {
          same.last = i;
          if (worth > same.worth) { same.box = k.box; same.frame = i; same.score = k.score; same.worth = worth; same.count = k.count; same.name = k.name; same.sig = k.sig; }
          return;
        }
        things.push({ id: 't' + (++seq), frame: i, last: i, cls: k.cls, name: k.name, count: k.count, score: k.score, box: k.box, by: 'eye', cover: true, sig: k.sig, worth: worth });
      });
    }

    return {
      /* files: one film, or photos. say(text, part 0..1). Resolves JSON {things, frames, eye}. */
      open: function (files, say) {
        files = Array.prototype.slice.call(files);
        var film = files.filter(function (f) { return /^video\//.test(f.type); })[0], note = '';
        say = say || function () {};
        say(film ? 'Reading your film…' : 'Reading your photos…', .02);
        var get = film ? fromFilm(film, function (p) { say('Reading your film…', .02 + p * .18); }) :
          files.slice(0, MAX_FRAMES).reduce(function (p, f) { return p.then(function (all) { return fromPhoto(f).then(function (c) { all.push(c); return all; }); }); }, Promise.resolve([]));
        return get.then(function (list) {
          if (gone) return;
          var first = frames.length;
          list.forEach(function (c) { frames.push({ canvas: c, raw: null }); });
          drawStrip(); show(first);
          return wake(function (p) { say('Getting ready (once, about 11 MB)…', .2 + p * .3); }).then(function () {
            var todo = list.map(function (_, k) { return first + k; });
            return todo.reduce(function (p, i, k) {
              return p.then(function () {
                if (gone) return;
                say('Looking around… picture ' + (k + 1) + ' of ' + todo.length, .5 + .5 * k / todo.length);
                return look(frames[i].canvas).then(function (raw) { frames[i].raw = raw; merge(BM.things(raw), i, !!film); show(i); });
              });
            }, Promise.resolve());
          }).then(function () { return true; }, function (e) { console.warn('room sweep: by hand (' + e.message + ')'); return false; });
        }).then(function (eyeOk) {
          say('', 1); show(0);
          return JSON.stringify({ things: things.map(dict), frames: frames.length, eye: !!eyeOk, note: note });
        });
      },
      one: function (id) { var t = thing(id); return t ? JSON.stringify(dict(t)) : ''; },
      upload: function (id) { var t = thing(id); return { full: picture(t, KEEP).toDataURL('image/jpeg', .84), thumb: picture(t, 560).toDataURL('image/jpeg', .76) }; },
      name: function (id, name) { var t = thing(id); if (t) { t.name = name; var h = hots.querySelector('[data-id="' + id + '"] span'); if (h) h.textContent = name || 'New thing'; } },
      yes: function (id, on) { var t = thing(id); if (t) { t.yes = !!on; var h = hots.querySelector('[data-id="' + id + '"]'); if (h) h.classList.toggle('yes', !!on); } },
      cover: function (id, on) { var t = thing(id); if (t) t.cover = !!on; return this.one(id); },
      edit: function (id) { var t = thing(id); if (!t) return; crop(null); show(t.frame); crop(t.box.slice(), id); stage.scrollIntoView({ block: 'center' }); },
      add: function () { byHand(.5, .55); stage.scrollIntoView({ block: 'center' }); },
      remove: function (id) { things = things.filter(function (t) { return t.id !== id; }); show(at); },
      show: function (id) { var t = thing(id); if (t && !edit) show(t.frame); },
      raw: function () { return frames.map(function (f) { return f.raw; }); },
      close: function () { gone = true; frames = []; things = []; ui.remove(); sleep(); }
    };
  };
})();
