/* bm-eye-worker.js: finds things in a photo of a room, on this device. No network after the three files below are loaded
   (from this app only), and no picture ever leaves the worker.
   Model: D-FINE-S trained on Objects365 (Apache License 2.0; ustc-community/dfine_s_obj365, int8 ONNX by onnx-community).
   Engine: ONNX Runtime Web 1.17.3 (MIT License, Microsoft), plain WebAssembly, one thread, no SharedArrayBuffer.
   Messages in:  {type: 'load', base, files: {ort, wasm, model}}   {type: 'look', id, pixels: Float32Array(3*640*640)}
   Messages out: {type: 'progress', done, total}  {type: 'ready'}  {type: 'found', id, list: [[classId, score, cx, cy, w, h]]}
                 {type: 'error', id?, message} */
'use strict';
var session = null;

async function unpack(url, tick) {
  var r = await fetch(url);
  if (!r.ok) throw new Error('download ' + r.status);
  var body = r.body.pipeThrough(new TransformStream({ transform: function (chunk, c) { tick(chunk.byteLength); c.enqueue(chunk); } }));
  var head = null;
  // some servers unpack .gz files on the way: look at the first two bytes instead of trusting the name
  var reader = body.getReader(), first = await reader.read();
  head = first.value || new Uint8Array(0);
  var again = new ReadableStream({
    start: function (c) { if (head.length) c.enqueue(head); },
    pull: async function (c) { var n = await reader.read(); if (n.done) c.close(); else c.enqueue(n.value); }
  });
  if (head[0] === 0x1f && head[1] === 0x8b) again = again.pipeThrough(new DecompressionStream('gzip'));
  return await new Response(again).arrayBuffer();
}

async function load(m) {
  importScripts(m.files.ort);
  var done = 0, tick = function (n) { done += n; postMessage({ type: 'progress', done: done }); };
  var parts = await Promise.all([unpack(m.files.wasm, tick), unpack(m.files.model, tick)]);
  var wasm = URL.createObjectURL(new Blob([parts[0]], { type: 'application/wasm' }));
  ort.env.wasm.numThreads = 1;
  ort.env.wasm.wasmPaths = { 'ort-wasm-simd.wasm': wasm, 'ort-wasm.wasm': wasm };
  session = await ort.InferenceSession.create(parts[1], { executionProviders: ['wasm'], graphOptimizationLevel: 'all' });
  URL.revokeObjectURL(wasm);
  postMessage({ type: 'ready' });
}

async function look(m) {
  var out = await session.run({ pixel_values: new ort.Tensor('float32', m.pixels, [1, 3, 640, 640]) });
  var logits = out.logits, boxes = out.pred_boxes.data, n = logits.dims[1], k = logits.dims[2], d = logits.data, list = [];
  for (var i = 0; i < n; i++) {
    var best = -1e9, cls = 0;
    for (var c = 0; c < k; c++) if (d[i * k + c] > best) { best = d[i * k + c]; cls = c; }
    var p = 1 / (1 + Math.exp(-best));
    if (p >= 0.2) list.push([cls, p, boxes[i * 4], boxes[i * 4 + 1], boxes[i * 4 + 2], boxes[i * 4 + 3]]);
  }
  postMessage({ type: 'found', id: m.id, list: list.sort(function (a, b) { return b[1] - a[1]; }) });
}

onmessage = function (e) {
  var m = e.data;
  (m.type === 'load' ? load(m) : look(m)).catch(function (err) {
    postMessage({ type: 'error', id: m.id, message: String(err && err.message || err) });
  });
};
