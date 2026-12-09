// v158 security protocol test. Spawns its own servers on 8791 against private redis 6390 db 5.
const { spawn, execSync } = require('child_process');
const path = require('path');
const WebSocket = require('/workspace/auction-bid-app/sync-server/node_modules/ws');
const PORT = 8857, BASE = 'http://127.0.0.1:' + PORT, ORIGIN = 'http://127.0.0.1:8816';
const NEW = '/workspace/auction-bid-app/sync-server/server.js';
const OLD = '/tmp/oldsrv/sync-server/server.js';
let srv = null, failures = 0, passes = 0;
const ok = (c, m) => { if (c) { passes++; console.log('  PASS', m); } else { failures++; console.log('  FAIL', m); } };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const rid = (p) => p + Math.random().toString(36).slice(2, 12) + 'xx';
const flush = () => execSync('redis-cli -p 6390 -n 5 flushdb');
let logBuf = '';
async function start(file, extra) {
  await stop();
  logBuf = '';
  srv = spawn('node', [file], { env: Object.assign({}, process.env, { PORT: String(PORT), REDIS_URL: 'redis://127.0.0.1:6390/5', SYNC_SECRET: 't158-pepper-local', CORS_ORIGINS: ORIGIN, RENDER: '' }, extra || {}) });
  srv.stdout.on('data', (d) => { logBuf += d; }); srv.stderr.on('data', (d) => { logBuf += d; });
  for (let i = 0; i < 50; i++) { try { const r = await fetch(BASE + '/health'); if (r.ok) return; } catch {} await sleep(100); }
  throw new Error('server did not start\n' + logBuf);
}
async function stop() { if (srv) { const s = srv; srv = null; s.kill(); await new Promise((r) => s.once('exit', r)); } }
async function post(p, body, ip) {
  const r = await fetch(BASE + p, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: ORIGIN, 'X-Forwarded-For': ip || '10.1.0.1' }, body: JSON.stringify(body || {}) });
  let j = {}; try { j = await r.json(); } catch {} j._status = r.status; return j;
}
function sock(ip) {
  const ws = new WebSocket('ws://127.0.0.1:' + PORT + '/ws', { headers: { Origin: ORIGIN, 'X-Forwarded-For': ip || '10.1.0.1' } });
  ws.msgs = [];
  ws.on('message', (d) => { try { ws.msgs.push(JSON.parse(String(d))); } catch {} });
  ws.closed = null; ws.on('close', (c) => { ws.closed = c; });
  return new Promise((res, rej) => { ws.once('open', () => res(ws)); ws.once('error', rej); });
}
async function waitMsg(ws, pred, ms) {
  const end = Date.now() + (ms || 3000);
  while (Date.now() < end) { const m = ws.msgs.find(pred); if (m) return m; if (ws.closed && !ws.msgs.find(pred)) await sleep(50); await sleep(30); }
  return null;
}
async function auth(dev, extra) {
  const ws = await sock(dev.ip);
  ws.send(JSON.stringify(Object.assign({ type: 'auth', code: dev.code, deviceId: dev.id, token: dev.token, restoreToken: dev.ticket, appVersion: 'v158', name: dev.name || 'T' }, extra || {})));
  const m = await waitMsg(ws, (x) => x.type === 'hello' || x.type === 'error', 3000);
  ws.first = m; return ws;
}
const lot = (id, extra) => Object.assign({ id, number: '1234', note: 'x', updatedAt: Date.now(), fieldTs: {} }, extra || {});

(async () => {
  // ---------- Migration: room made by the CURRENT production server stays usable ----------
  console.log('M: room from production server (HEAD) survives the v158 server');
  flush();
  await start(OLD, {});
  const A = { id: rid('devA'), ip: '10.1.0.1', name: 'Frank Android' };
  let r = await post('/api/rooms', { deviceId: A.id, name: A.name, snapshot: { lots: {}, planItems: {}, kv: {} } });
  A.code = r.code; A.token = r.deviceToken; A.ticket = r.restoreToken;
  const B = { id: rid('devB'), ip: '10.1.0.2', name: 'Wife iPhone' };
  r = await post('/api/rooms/join', { code: A.code, deviceId: B.id, name: B.name }, B.ip);
  ok(r.status === 'approved' || !!r.deviceToken, 'old server: second phone joined (' + (r.status || r._status) + ')');
  B.code = A.code; B.token = r.deviceToken; B.ticket = r.restoreToken;
  await start(NEW, {});
  let wa = await auth(A), wb = await auth(B);
  ok(wa.first && wa.first.type === 'hello' && wa.first.status === 'approved' && wa.first.role === 'owner' && wa.first.serverVersion === 'v160', 'v158: owner phone still approved as owner, no re-approval');
  ok(wb.first && wb.first.status === 'approved', 'v158: second phone still approved');
  ok(wa.first && wa.first.code === A.code, 'hello carries the (unchanged) room code');
  wb.close();
  const Blost = Object.assign({}, B, { token: 'lostlostlostlost' + rid('t') });
  let wb2 = await auth(Blost);
  ok(wb2.first && wb2.first.status === 'approved', 'phone that lost its token but has its ticket gets back in (WS)');
  wb2.close(); B.token = Blost.token;

  // ---------- 1. recovery needs a ticket ----------
  console.log('1: ticket required');
  const Bsteal = { id: B.id, code: A.code, token: 'attackerattacker' + rid('t'), ip: '10.9.9.9' };
  r = await post('/api/rooms/join', { code: A.code, deviceId: B.id, deviceToken: Bsteal.token, name: 'evil' }, Bsteal.ip);
  ok(r.status !== 'approved' && r.deviceId !== B.id, 'join with someone else\'s phone id and no ticket is not let in (status=' + (r.status || r._status) + ')');
  let wx = await auth(Bsteal, { restoreToken: '' });
  ok(wx.first && wx.first.type === 'error', 'WS login with stolen phone id + made-up token refused');
  wx.close();
  wb = await auth(B);
  ok(wb.first && wb.first.status === 'approved', 'real phone B is NOT knocked back to waiting by the attempt');
  wb.close();
  r = await post('/api/rooms/restore', { code: A.code, deviceId: B.id, restoreToken: 'bogus' }, '10.9.9.8');
  ok(r._status === 403, 'restore with a fake ticket refused');
  const C = { id: rid('devC'), ip: '10.1.0.3', name: 'C' };
  r = await post('/api/rooms/join', { code: A.code, deviceId: C.id, name: 'C' }, C.ip);
  ok(r.status === 'pending' && !r.snapshot, 'third phone waits for the owner (no auto-approve)');
  C.code = A.code; C.token = r.deviceToken; C.req = r.requestId;
  let wc = await auth(C);
  ok(wc.first && wc.first.status === 'pending', 'waiting phone gets pending hello, no data');
  r = await post('/api/rooms/approve', { code: A.code, deviceId: A.id, deviceToken: A.token, requestId: C.req, accept: true });
  const appr = await waitMsg(wc, (x) => x.type === 'approved');
  ok(r._status === 200 && appr && appr.code === A.code && appr.restoreToken, 'owner 允許 → phone gets approved + code + ticket');
  C.ticket = appr && appr.restoreToken;
  ok(!/room=[0-9a-f]{4}/i.test(logBuf) || !logBuf.includes(A.code.slice(0, 6)), 'logs do not contain the room secret prefix');
  ok(!logBuf.includes(A.code.slice(0, 4)), 'logs do not contain even 4 chars of the secret');

  // KV wipe → rebuild with ticket; without ticket refused
  console.log('1b: KV wipe recovery');
  wa.close(); wc.close();
  await stop(); flush(); await start(NEW, {});
  const D = { id: rid('devD'), code: A.code, token: 'dddddddddddddddd' + rid(''), ip: '10.1.0.4' };
  let wd = await auth(D, { restoreToken: '' });
  ok(wd.first && wd.first.type === 'error', 'after wipe: phone without ticket cannot rebuild the room');
  wd.close();
  r = await post('/api/rooms/join', { code: A.code, deviceId: D.id, name: 'D' }, D.ip);
  ok(r._status === 403, 'after wipe: HTTP join without ticket refused (no-room)');
  wb = await auth(B);
  console.log('    (B hello:', wb.first && wb.first.type, wb.first && wb.first.status, wb.first && wb.first.role, wb.first && wb.first.error, ')');
  ok(wb.first && wb.first.status === 'approved', 'after wipe: wife phone (member ticket) rebuilds room (temporary owner until Frank returns)');
  wa = await auth(A);
  ok(wa.first && wa.first.status === 'approved' && wa.first.role === 'owner', 'after wipe: Frank phone (owner ticket) comes back as owner');
  { const wb3 = await auth(B); ok(wb3.first && wb3.first.role === 'member', 'wife phone is member again once Frank is back'); wb3.close(); }
  wc = await auth(C);
  ok(wc.first && wc.first.status === 'approved', 'after wipe: third approved phone with ticket comes back');

  // ---------- 2. kick rotates secret ----------
  console.log('2: kick rotates the secret');
  const oldCode = A.code;
  r = await post('/api/rooms/kick', { code: A.code, deviceId: A.id, deviceToken: A.token, targetDeviceId: C.id });
  const movedA = await waitMsg(wa, (x) => x.type === 'room-moved');
  const movedB = await waitMsg(wb, (x) => x.type === 'room-moved');
  const kickedC = await waitMsg(wc, (x) => x.type === 'kicked' || x.type === 'room-moved', 1500);
  ok(r._status === 200 && r.code && r.code !== oldCode, 'kick response carries the new code');
  ok(movedA && movedA.code === r.code && movedA.restoreToken, 'owner phone told the new code + new ticket');
  ok(movedB && movedB.code === r.code && movedB.restoreToken, 'remaining phone told the new code + new ticket');
  ok(!wc.msgs.some((x) => x.type === 'room-moved') && !JSON.stringify(wc.msgs).includes(r.code), 'kicked phone never sees the new code');
  const NEWCODE = r.code;
  r = await post('/api/rooms/join', { code: oldCode, deviceId: C.id, deviceToken: C.token, restoreToken: C.ticket }, C.ip);
  ok(r._status === 403 && !JSON.stringify(r).includes(NEWCODE), 'kicked phone with old code+token+ticket refused, no leak');
  r = await post('/api/rooms/restore', { code: oldCode, deviceId: C.id, deviceToken: C.token, restoreToken: C.ticket }, C.ip);
  ok(r._status === 403, 'kicked phone restore with old ticket refused');
  wx = await auth(C);
  ok(wx.first && wx.first.type === 'error', 'kicked phone WS login refused'); wx.close();
  const E = { id: rid('devE'), ip: '10.1.0.5' };
  r = await post('/api/rooms/join', { code: oldCode, deviceId: E.id, name: 'E' }, E.ip);
  ok(r._status === 403 && !JSON.stringify(r).includes(NEWCODE), 'old secret is no longer an invite, new code not leaked');
  // offline approved phone (B closes, logs in later with old code)
  wb.close(); await sleep(100);
  wb = await auth(Object.assign({}, B, { code: oldCode }));
  ok(wb.first && wb.first.status === 'approved' && wb.first.code === NEWCODE, 'phone offline during kick logs in with old code → gets new code');
  B.code = NEWCODE; B.ticket = movedB.restoreToken; A.code = NEWCODE; A.ticket = movedA.restoreToken;
  await stop(); await start(NEW, {});
  wx = await auth(Object.assign({}, B, { code: oldCode }));
  ok(wx.first && wx.first.status === 'approved' && wx.first.code === NEWCODE, 'after server restart the old code still forwards (stored marker)');
  wx.close();
  const keys = execSync('redis-cli -p 6390 -n 5 --scan --pattern "room:*"').toString().trim().split('\n').filter(Boolean);
  ok(keys.length === 1 && keys[0] === 'room:' + NEWCODE, 'only the new room key is stored (old one deleted)');
  wa = await auth(A); wb = await auth(B);
  ok(wa.first.status === 'approved' && wb.first.status === 'approved', 'both phones fine on the new code after restart');
  // new ticket works for a wipe after rotation
  wa.close(); wb.close(); await stop(); flush(); await start(NEW, {});
  wb = await auth(Object.assign({}, B, { token: 'newtokennewtoken' + rid('') }));
  ok(wb.first && wb.first.status === 'approved', 'wipe after rotation: phone with new ticket rebuilds');
  wb.close(); B.token = 'x';

  // ---------- 4. timestamps clamped ----------
  console.log('4: timestamp clamp');
  await stop(); flush(); await start(NEW, {});
  const F = { id: rid('devF'), ip: '10.2.0.1' };
  r = await post('/api/rooms', { deviceId: F.id, name: 'F' }, F.ip);
  F.code = r.code; F.token = r.deviceToken; F.ticket = r.restoreToken;
  let wf = await auth(F);
  const future = Date.now() + 365 * 86400000;
  wf.send(JSON.stringify({ type: 'ops', seq: 1, ops: [{ kind: 'lot-upsert', ts: future, peer: F.id, payload: lot('L1', { updatedAt: future, fieldTs: { number: future, note: future } }) }] }));
  await waitMsg(wf, (x) => x.type === 'ack' && x.seq === 1);
  wf.send(JSON.stringify({ type: 'ops', seq: 2, ops: [{ kind: 'lot-delete', ts: future, peer: F.id, id: 'L2' }, { kind: 'lot-upsert', ts: Date.now(), peer: F.id, payload: lot('L3') }] }));
  await waitMsg(wf, (x) => x.type === 'ack' && x.seq === 2);
  wf.close(); await sleep(200);
  let wf2 = await auth(F);
  const snap = wf2.first.snapshot, lim = Date.now() + 11 * 60000;
  const L1 = snap.lots.L1;
  ok(L1 && L1.updatedAt <= lim && Object.values(L1.fieldTs || {}).every((v) => v <= lim), 'future-dated record stored with server time');
  ok((snap.tombstones.lots.L2 || 0) <= lim, 'future-dated tombstone clamped');
  ok((snap.rev || 0) <= lim, 'room rev not pushed into the future');
  // a normal edit right after now wins over the clamped one
  await sleep(20);
  wf2.send(JSON.stringify({ type: 'ops', seq: 3, ops: [{ kind: 'lot-upsert', ts: Date.now() + 1000, peer: F.id, payload: lot('L1', { note: 'later', updatedAt: Date.now() + 1000, fieldTs: { note: Date.now() + 1000 } }) }] }));
  const ack3 = await waitMsg(wf2, (x) => x.type === 'ack' && x.seq === 3);
  ok(ack3 && ack3.applied === 1, 'a normal later edit still wins');
  const raw = execSync('redis-cli -p 6390 -n 5 get room:' + F.code).toString();
  ok(raw.includes('"later"'), 'stored room has the later edit');

  // ---------- 3. rate limits and caps ----------
  console.log('3: limits');
  // ops flood
  let busy = 0;
  for (let i = 0; i < 60; i++) wf2.send(JSON.stringify({ type: 'ops', seq: 100 + i, ops: [{ kind: 'kv', key: 'k' + i, ts: Date.now(), value: { v: i } }] }));
  await sleep(800);
  busy = wf2.msgs.filter((x) => x.type === 'busy').length;
  const acks = wf2.msgs.filter((x) => x.type === 'ack' && x.seq >= 100).length;
  ok(busy > 0 && acks >= 25 && acks + busy === 60, 'ops flood: ~burst applied, rest told busy (acks=' + acks + ' busy=' + busy + ')');
  ok(wf2.msgs.filter((x) => x.type === 'busy').every((x) => x.retryMs > 0), 'busy carries retryMs');
  await sleep(1200);
  wf2.send(JSON.stringify({ type: 'ops', seq: 999, ops: [{ kind: 'kv', key: 'after', ts: Date.now(), value: { v: 1 } }] }));
  ok(!!(await waitMsg(wf2, (x) => x.type === 'ack' && x.seq === 999)), 'after a pause ops are accepted again');
  wf2.close();
  // create limit per IP
  let codes = [];
  for (let i = 0; i < 7; i++) { const x = await post('/api/rooms', { deviceId: rid('devR'), name: 'R' }, '10.3.0.1'); codes.push(x._status); }
  ok(codes.slice(0, 6).every((s) => s === 200) && codes[6] === 429, 'room creation: 6/hour per IP then refused (' + codes.join(',') + ')');
  const other = await post('/api/rooms', { deviceId: rid('devR'), name: 'R' }, '10.3.0.2');
  ok(other._status === 200, 'another IP can still create');
  // HTTP flood per IP
  let st = [];
  for (let i = 0; i < 100; i++) st.push((await post('/api/rooms/join', { code: 'x' }, '10.4.0.1'))._status);
  ok(st.includes(429), 'HTTP API flood from one IP gets 429');
  // store capacity cap
  await stop(); flush(); await start(NEW, { MAX_KV_KEYS: '3' });
  codes = [];
  for (let i = 0; i < 5; i++) codes.push((await post('/api/rooms', { deviceId: rid('devS'), name: 'S' }, '10.5.0.' + i))._status);
  ok(codes.includes(503) && codes[0] === 200, 'room count cap: creation refused when store full (' + codes.join(',') + ')');
  // room size cap
  await stop(); flush(); await start(NEW, { ROOM_MAX_BYTES: '20000' });
  const G = { id: rid('devG'), ip: '10.6.0.1' };
  r = await post('/api/rooms', { deviceId: G.id, name: 'G' }, G.ip);
  G.code = r.code; G.token = r.deviceToken;
  let wg = await auth(G);
  for (let i = 0; i < 6; i++) {
    const ops = []; for (let j = 0; j < 20; j++) ops.push({ kind: 'lot-upsert', ts: Date.now(), peer: G.id, payload: lot('B' + i + '_' + j, { note: 'n'.repeat(200) }) });
    wg.send(JSON.stringify({ type: 'ops', seq: 500 + i, ops }));
    await waitMsg(wg, (x) => x.type === 'ack' && x.seq === 500 + i); await sleep(250);
  }
  const full = wg.msgs.find((x) => x.type === 'room-full');
  ok(!!full && full.dropped > 0, 'room size cap: new records refused when the room is full (dropped=' + (full && full.dropped) + ')');
  wg.send(JSON.stringify({ type: 'ops', seq: 600, ops: [{ kind: 'lot-upsert', ts: Date.now() + 5, peer: G.id, payload: lot('B0_0', { note: 'edited', updatedAt: Date.now() + 5, fieldTs: { note: Date.now() + 5 } }) }, { kind: 'lot-delete', ts: Date.now() + 5, peer: G.id, id: 'B0_1' }] }));
  const a600 = await waitMsg(wg, (x) => x.type === 'ack' && x.seq === 600);
  ok(a600 && a600.applied === 2, 'full room: editing and deleting existing lots still works');
  wg.close();

  // ---------- 6. gp-set auth, full-room rejoin ----------
  console.log('6: gp auth + full room');
  await stop(); flush(); await start(NEW, { MAX_DEVICES: '2' });
  const H = { id: rid('devH'), ip: '10.7.0.1' };
  r = await post('/api/rooms', { deviceId: H.id, name: 'H' }, H.ip);
  H.code = r.code; H.token = r.deviceToken; H.ticket = r.restoreToken;
  const I = { id: rid('devI'), ip: '10.7.0.2' };
  r = await post('/api/rooms/join', { code: H.code, deviceId: I.id, name: 'I' }, I.ip);
  I.code = H.code; I.token = r.deviceToken;
  r = await post('/api/rooms/approve', { code: H.code, deviceId: H.id, deviceToken: H.token, requestId: r.requestId, accept: true });
  let wi = await auth(I); I.ticket = wi.first.restoreToken;
  ok(wi.first.status === 'approved', 'room now full (2 of 2)');
  wi.close();
  const Ilost = Object.assign({}, I, { token: 'iiiiiiiiiiiiiiii' + rid('') });
  r = await post('/api/rooms/join', { code: H.code, deviceId: I.id, deviceToken: Ilost.token, restoreToken: I.ticket, name: 'I' }, I.ip);
  ok(r.status === 'approved' || (r.deviceToken && r._status === 200), 'known approved phone (ticket) rejoins a FULL room over HTTP');
  wi = await auth(Object.assign({}, I, { token: r.deviceToken || Ilost.token }));
  ok(wi.first.status === 'approved', '...and logs in');
  wi.close();
  const J = { id: rid('devJ'), ip: '10.7.0.3' };
  r = await post('/api/rooms/join', { code: H.code, deviceId: J.id, name: 'J' }, J.ip);
  const ap = await post('/api/rooms/approve', { code: H.code, deviceId: H.id, deviceToken: H.token, requestId: r.requestId, accept: true });
  ok(ap._status === 409, 'a NEW phone still cannot be added to a full room');
  // gp
  const day = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Taipei' }).format(new Date());
  const g = await sock('10.8.0.1');
  g.send(JSON.stringify({ type: 'gp-sub', day, gpId: 'gpanon' }));
  await sleep(150);
  const anchor = { number: 123, at: Date.now() };
  g.send(JSON.stringify({ type: 'gp-set', day, half: 'morning', mid: 'm1', gpId: 'gpanon', anchor, ts: Date.now(), clientNow: Date.now() }));
  const ge = await waitMsg(g, (x) => x.type === 'gp-error');
  ok(ge && ge.error === 'auth', 'gp-set without room login refused (auth)');
  ok(!g.msgs.some((x) => x.type === 'gp' && x.entry && x.entry.number === 123), 'nothing published');
  g.send(JSON.stringify({ type: 'gp-set', day, half: 'morning', mid: 'm1', gpId: 'gpanon', anchor, ts: Date.now(), clientNow: Date.now(), code: H.code, deviceId: H.id, token: 'wrongwrongwrong1234' }));
  const ge2 = await waitMsg(g, (x) => x.type === 'gp-error' && x !== ge);
  ok(ge2 && ge2.error === 'auth', 'gp-set with wrong token refused');
  g.send(JSON.stringify({ type: 'gp-set', day, half: 'morning', mid: 'm1', gpId: 'gpanon', anchor, ts: Date.now(), clientNow: Date.now(), code: H.code, deviceId: H.id, token: H.token }));
  const gg = await waitMsg(g, (x) => x.type === 'gp' && x.entry && x.entry.number === 123);
  ok(!!gg, 'gp-set from an approved room phone is published');
  const gr = await (await fetch(BASE + '/gp?day=' + day, { headers: { Origin: ORIGIN } })).text();
  ok(gr.includes('123'), 'GET /gp still readable by anyone');
  g.close();
  await stop();
  console.log('\nRESULT', passes, 'passed', failures, 'failed');
  process.exit(failures ? 1 : 0);
})().catch(async (e) => { console.error('CRASH', e); console.error(logBuf.slice(-3000)); await stop(); process.exit(2); });
