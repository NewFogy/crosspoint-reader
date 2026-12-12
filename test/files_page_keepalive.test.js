// Runs the keepalive snippet that ships in FilesPage.html against fake timers and a
// fake fetch. Run: node --test test/files_page_keepalive.test.js
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.join(__dirname, '..');
const page = fs.readFileSync(path.join(root, 'src/network/html/FilesPage.html'), 'utf8');
const syncSession = fs.readFileSync(path.join(root, 'src/network/SyncSession.h'), 'utf8');

function snippet() {
  const match = page.match(/\/\/ <keepalive>([\s\S]*?)\/\/ <\/keepalive>/);
  assert.ok(match, 'keepalive markers not found in FilesPage.html');
  return match[1];
}

function idleLimitMs() {
  const match = syncSession.match(/#define CROSSPOINT_SYNC_IDLE_MS \(([0-9UL *]+)\)/);
  assert.ok(match, 'default idle limit not found in SyncSession.h');
  return match[1].replace(/UL/g, '').split('*').reduce((total, n) => total * Number(n.trim()), 1);
}

function load({ fetchImpl } = {}) {
  const calls = [];
  const timers = [];
  const context = vm.createContext({
    fetch: fetchImpl || ((url, options) => { calls.push({ url, options }); return Promise.resolve({}); }),
    setInterval: (fn, ms) => { timers.push({ fn, ms }); return timers.length; },
  });
  vm.runInContext('let isUploadInProgress = false;', context);
  vm.runInContext(snippet(), context);
  return { context, calls, timers, setBusy: (busy) => vm.runInContext(`isUploadInProgress = ${busy};`, context) };
}

test('the idle limit parses to five minutes', () => {
  assert.strictEqual(idleLimitMs(), 5 * 60 * 1000);
});

test('registers exactly one timer', () => {
  assert.strictEqual(load().timers.length, 1);
});

test('pings often enough to stay well inside the idle limit', () => {
  const { timers } = load();
  assert.ok(timers[0].ms <= idleLimitMs() / 4, `interval ${timers[0].ms} ms is too long for a ${idleLimitMs()} ms limit`);
  assert.ok(timers[0].ms >= 5000, 'interval is too short and would load the device');
});

test('sends nothing while no upload is running', () => {
  const { timers, calls } = load();
  timers[0].fn();
  timers[0].fn();
  assert.strictEqual(calls.length, 0);
});

test('pings the status endpoint while an upload is running', () => {
  const { timers, calls, setBusy } = load();
  setBusy(true);
  timers[0].fn();
  assert.strictEqual(calls.length, 1);
  assert.strictEqual(calls[0].url, '/api/status');
  assert.strictEqual(calls[0].options.cache, 'no-store');
});

test('stops pinging when the upload ends', () => {
  const { timers, calls, setBusy } = load();
  setBusy(true);
  timers[0].fn();
  setBusy(false);
  timers[0].fn();
  assert.strictEqual(calls.length, 1);
});

test('a failed ping does not raise an unhandled rejection', async () => {
  const { timers, setBusy } = load({ fetchImpl: () => Promise.reject(new Error('offline')) });
  setBusy(true);
  let unhandled = null;
  const onUnhandled = (reason) => { unhandled = reason; };
  process.once('unhandledRejection', onUnhandled);
  timers[0].fn();
  await new Promise((resolve) => setImmediate(resolve));
  process.removeListener('unhandledRejection', onUnhandled);
  assert.strictEqual(unhandled, null);
});

test('the page has no other timer that would keep an idle tab talking to the device', () => {
  const intervals = page.match(/setInterval\(/g) || [];
  assert.strictEqual(intervals.length, 1, 'a second setInterval needs a look: it could keep the radio on');
});
