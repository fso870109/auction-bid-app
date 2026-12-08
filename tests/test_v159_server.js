// v159 server: special record ids must not crash the sync server; prototype-less maps; WS error isolation;
// per-room connection cap. Local only: own server on 8857, private redis 6390 db 6.
const { execSync } = require('child_process');
const WebSocket = require('/workspace/auction-bid-app/sync-server/node_modules/ws');
const BASE = 'http://127.0.0.1:8857', ORIGIN = 'http://127.0.0.1:8816';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const rid = (p) => p + Math.random().toString(36).slice(2, 12) + 'v9';
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else fail++; console.log((c ? 'PASS ' : 'FAIL ') + m); };
const start = (extra) => execSync('env ' + (extra || '') + ' /workspace/verify-1208/startsrv.sh').toString();
async function post(p, b) { const r = await fetch(BASE + p, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: ORIGIN }, body: JSON.stringify(b) }); let j = {}; try { j = await r.json(); } catch {} j._status = r.status; return j; }
const health = async () => { try { return (await (await fetch(BASE + '/health')).json()).ok === true; } catch { return false; } };
function sock() { const ws = new WebSocket('ws://127.0.0.1:8857/ws', { headers: { Origin: ORIGIN } }); ws.msgs = []; ws.closedCode = null; ws.on('message', (d) => { try { ws.msgs.push(JSON.parse(String(d))); } catch {} }); ws.on('close', (c) => { ws.closedCode = c; }); ws.on('error', () => {}); return new Promise((res) => { ws.once('open', () => res(ws)); ws.once('error', () => res(ws)); }); }
async function authWs(dev) { const ws = await sock(); ws.send(JSON.stringify({ type: 'auth', code: dev.code, deviceId: dev.id, token: dev.token })); const end = Date.now() + 3000; while (Date.now() < end && !ws.msgs.find((m) => m.type === 'hello' || m.type === 'error')) await sleep(30); ws.hello = ws.msgs.find((m) => m.type === 'hello' || m.type === 'error'); return ws; }
async function mkRoom() { const A = { id: rid('a') }; const r = await post('/api/rooms', { deviceId: A.id, name: 'A' }); return Object.assign(A, { code: r.code, token: r.deviceToken }); }
const names = ['constructor', 'toString', 'valueOf', 'hasOwnProperty', '__proto__', 'prototype'];
(async () => {
  start();
  console.log('## 1 special ids over WS (approved phone) + a second approved phone watching');
  {
    const A = await mkRoom();
    const B = { id: rid('b') }; let r = await post('/api/rooms/join', { code: A.code, deviceId: B.id, name: 'B' }); Object.assign(B, { code: A.code, token: r.deviceToken });
    await post('/api/rooms/approve', { code: A.code, deviceId: A.id, deviceToken: A.token, requestId: r.requestId, accept: true });
    const wa = await authWs(A), wb = await authWs(B);
    ok(wa.hello && wa.hello.status === 'approved' && wb.hello && wb.hello.status === 'approved', 'two approved phones connected');
    let seq = 10;
    for (const n of names) for (const kind of ['lot-upsert', 'plan-upsert', 'lot-delete', 'plan-delete']) {
      const op = kind.endsWith('upsert') ? JSON.parse(`{"kind":"${kind}","ts":${Date.now()},"payload":{"id":${JSON.stringify(n)},"updatedAt":${Date.now()},"note":"x","text":"x"}}`) : JSON.parse(`{"kind":"${kind}","ts":${Date.now()},"id":${JSON.stringify(n)}}`);
      wa.send(JSON.stringify({ type: 'ops', seq: ++seq, ops: [op] }));
      await sleep(120);
    }
    for (const n of names) { wa.send(JSON.stringify({ type: 'ops', seq: ++seq, ops: [JSON.parse(`{"kind":"kv","key":${JSON.stringify(n)},"ts":${Date.now()},"value":{"v":{"polluted":1}}}`)] })); await sleep(120); }
    await sleep(500);
    ok(await health(), 'server still up after 30 special-id ops (was: process exit)');
    const relayed = wb.msgs.filter((m) => m.type === 'ops').flatMap((m) => m.ops || []);
    ok(relayed.length === 0, 'none of the special-id ops were passed on to the other phone (' + relayed.length + ')');
    wa.send(JSON.stringify({ type: 'ops', seq: ++seq, ops: [{ kind: 'lot-upsert', ts: Date.now(), payload: { id: 'normal1', note: 'ok', updatedAt: Date.now() } }] }));
    await sleep(500);
    const got = wb.msgs.filter((m) => m.type === 'ops').flatMap((m) => m.ops || []);
    ok(got.some((o) => o.payload && o.payload.id === 'normal1'), 'normal lot still syncs A -> B');
    const stored = JSON.parse(execSync('redis-cli -p 6390 -n 6 get room:' + A.code).toString() || '{}');
    const keys = Object.keys((stored.snap && stored.snap.lots) || {}).concat(Object.keys((stored.snap && stored.snap.kv) || {}));
    ok(!keys.some((k) => names.includes(k)), 'stored room has no prototype-name keys: ' + JSON.stringify(keys));
  }
  console.log('## 1b migration of a stored room that has an own __proto__ key / normal data');
  {
    start();
    const A = await mkRoom();
    const raw = JSON.parse(execSync('redis-cli -p 6390 -n 6 get room:' + A.code).toString());
    raw.snap.lots = JSON.parse('{"L_old":{"id":"L_old","note":"舊資料","updatedAt":5},"__proto__":{"id":"__proto__"}}');
    execSync('redis-cli -p 6390 -n 6 set room:' + A.code + ' ' + JSON.stringify(JSON.stringify(raw)));
    execSync('NOFLUSH=1 /workspace/verify-1208/startsrv.sh'); // restart, keep redis
    // startsrv flushes! so write after restart instead
    execSync('redis-cli -p 6390 -n 6 set room:' + A.code + ' ' + JSON.stringify(JSON.stringify(raw)));
    const wa = await authWs(A);
    const lots = wa.hello && wa.hello.snapshot && wa.hello.snapshot.lots;
    ok(lots && lots.L_old && lots.L_old.note === '舊資料', 'existing stored lot is kept after migration');
    ok(await health(), 'server up after loading a room with an own __proto__ key');
  }
  console.log('## 1c HTTP snapshot carrying constructor');
  {
    const A = await mkRoom();
    const r = await post('/api/rooms/join', { code: A.code, deviceId: A.id, deviceToken: A.token, snapshot: JSON.parse('{"lots":{"constructor":{"id":"constructor","updatedAt":5},"Lx":{"id":"Lx","note":"x","updatedAt":5}},"planItems":{},"kv":{}}') });
    await sleep(300);
    ok(await health(), 'HTTP rejoin with snapshot lots.constructor: server up (status ' + r._status + ')');
    const wa = await authWs(A);
    const lots = wa.hello.snapshot.lots;
    ok(lots && lots.Lx && !Object.prototype.hasOwnProperty.call(lots, 'constructor'), 'good lot kept, constructor dropped');
  }
  console.log('## 7 per-room connection cap');
  {
    start('MAX_ROOM_SOCKETS=6');
    const A = await mkRoom();
    const socks = [];
    for (let i = 0; i < 10; i++) { socks.push(await authWs(A)); await sleep(60); }
    await sleep(800);
    const open = socks.filter((w) => w.readyState === 1).length;
    ok(open <= 6, 'same approved phone opening 10 connections: ' + open + ' kept open (cap 6)');
    ok(socks[socks.length - 1].readyState === 1, 'newest connection stays open');
    const old = socks.slice(0, 4).filter((w) => w.closedCode === 4000).length;
    ok(old >= 3, 'oldest connections closed with 4000 (' + old + ' of first 4)');
    start();
  }
  console.log('\nRESULT', pass, 'passed', fail, 'failed');
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.error('CRASH in test', e); process.exit(2); });
