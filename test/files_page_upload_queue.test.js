// Runs the upload queue snippet that ships in FilesPage.html: a state for each file (waiting, sending,
// saved, failed with a reason) and a time limit for each file. Run: node --test test/files_page_upload_queue.test.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const page = fs.readFileSync(path.join(__dirname, '..', 'src/network/html/FilesPage.html'), 'utf8');

function load(extra = {}) {
  const match = page.match(/\/\/ <upload-queue>([\s\S]*?)\/\/ <\/upload-queue>/);
  assert.ok(match, 'upload-queue markers not found in FilesPage.html');
  const timers = [];
  const context = vm.createContext({
    setTimeout: (fn, ms) => { timers.push({ fn, ms, cleared: false }); return timers.length - 1; },
    clearTimeout: (id) => { if (timers[id]) timers[id].cleared = true; },
    ...extra,
  });
  vm.runInContext(match[1], context);
  return { context, timers };
}

test('a file gets time for the first bytes plus its size at the slowest rate we accept', () => {
  const { context } = load();
  const base = vm.runInContext('UPLOAD_BASE_TIMEOUT_MS', context);
  const rate = vm.runInContext('UPLOAD_MIN_BYTES_PER_SECOND', context);
  assert.strictEqual(vm.runInContext('uploadTimeoutMs(0)', context), base);
  assert.strictEqual(vm.runInContext(`uploadTimeoutMs(${rate * 10})`, context), base + 10000);
  assert.strictEqual(vm.runInContext(`uploadTimeoutMs(${rate * 10 + 1})`, context), base + 11000);
});

test('a bigger file never gets less time', () => {
  const { context } = load();
  let last = 0;
  for (const size of [0, 1, 1000, 1e6, 5e6, 5e7]) {
    const ms = vm.runInContext(`uploadTimeoutMs(${size})`, context);
    assert.ok(ms >= last);
    last = ms;
  }
});

test('an upload that finishes in time is left alone and its timer is cleared', async () => {
  const { context, timers } = load();
  context.abortCalls = 0;
  const result = await vm.runInContext('withUploadTimeout(Promise.resolve("ok"), 1000, () => { abortCalls++; })', context);
  assert.strictEqual(result, 'ok');
  assert.strictEqual(context.abortCalls, 0);
  assert.ok(timers.every((t) => t.cleared), 'the timer must not outlive the upload');
});

test('an upload that fails keeps its own error and clears the timer', async () => {
  const { context, timers } = load();
  await assert.rejects(
    vm.runInContext('withUploadTimeout(Promise.reject(new Error("disk full")), 1000, () => {})', context),
    /disk full/
  );
  assert.ok(timers.every((t) => t.cleared));
});

test('an upload that is too slow is aborted and reported as a timeout', async () => {
  const { context, timers } = load();
  context.abortCalls = 0;
  const pending = vm.runInContext('withUploadTimeout(new Promise(() => {}), 1234, () => { abortCalls++; })', context);
  assert.strictEqual(timers[0].ms, 1234);
  timers[0].fn();  // the time is up
  await assert.rejects(pending, /Upload timeout/);
  assert.strictEqual(context.abortCalls, 1);
});

test('every file starts as waiting', () => {
  const { context } = load();
  const lines = vm.runInContext('new UploadQueue(["a.epub", "b.txt"]).lines()', context);
  assert.deepStrictEqual(Array.from(lines), ['a.epub: waiting', 'b.txt: waiting']);
});

test('a file moves from sending to saved or failed with its reason', () => {
  const { context } = load();
  const lines = vm.runInContext(`
    const q = new UploadQueue(["a.epub", "b.txt", "c.txt"]);
    q.start(0); q.saved(0);
    q.start(1); q.failed(1, "Upload timeout");
    q.start(2);
    q.lines();
  `, context);
  assert.deepStrictEqual(Array.from(lines), ['a.epub: saved', 'b.txt: failed (Upload timeout)', 'c.txt: sending']);
});

test('after a network error every file that has not finished fails with the same reason', () => {
  const { context } = load();
  const lines = vm.runInContext(`
    const q = new UploadQueue(["a", "b", "c", "d"]);
    q.start(0); q.saved(0);
    q.start(1); q.failed(1, "Network error");
    q.failRemaining(2, "Network error - upload interrupted");
    q.lines();
  `, context);
  assert.deepStrictEqual(Array.from(lines), [
    'a: saved', 'b: failed (Network error)',
    'c: failed (Network error - upload interrupted)', 'd: failed (Network error - upload interrupted)',
  ]);
});

test('counts add up', () => {
  const { context } = load();
  const counts = vm.runInContext(`
    const q = new UploadQueue(["a", "b", "c"]);
    q.start(0); q.saved(0); q.start(1); q.failed(1, "x");
    JSON.stringify(q.counts());
  `, context);
  assert.deepStrictEqual(JSON.parse(counts), { waiting: 1, sending: 0, saved: 1, failed: 1 });
});

test('a state cannot go backwards: a saved file stays saved', () => {
  const { context } = load();
  const lines = vm.runInContext('const q = new UploadQueue(["a"]); q.start(0); q.saved(0); q.failed(0, "late"); q.start(0); q.lines();', context);
  assert.deepStrictEqual(Array.from(lines), ['a: saved']);
});

test('the list is drawn with text, never as markup', () => {
  const { context } = load();
  const created = [];
  const list = { children: [], replaceChildren(...nodes) { this.children = nodes; } };
  context.document = { createElement: (tag) => { const el = { tag, textContent: '' }; created.push(el); return el; } };
  vm.runInContext('renderUploadQueue(list, new UploadQueue(["<img src=x onerror=alert(1)>.epub"]))', Object.assign(context, { list }));
  assert.strictEqual(list.children.length, 1);
  assert.strictEqual(list.children[0].textContent, '<img src=x onerror=alert(1)>.epub: waiting');
  assert.ok(!('innerHTML' in list.children[0]));
});

test('FilesPage uses the snippet for every upload', () => {
  assert.match(page, /new UploadQueue\(files\.map/);
  assert.match(page, /withUploadTimeout\(uploadFileWebSocket\(/);
  assert.match(page, /withUploadTimeout\(uploadFileHTTP\(/);
  assert.match(page, /id="uploadQueueList"/);
});

test('the snippet has no template literal inside a template literal (the page minifier cannot read that)', () => {
  const match = page.match(/\/\/ <upload-queue>([\s\S]*?)\/\/ <\/upload-queue>/);
  assert.doesNotMatch(match[1], /\$\{[^}]*`/);
});
