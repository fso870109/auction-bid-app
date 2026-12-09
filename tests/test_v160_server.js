// v160 server: 全體進度 keeps the speed mark `rs` ('a' measured / 'm' by hand) only together with a valid rate.
// Local only: own server on 8857, private redis 6390 db 6.
const { execSync } = require('child_process');
const WebSocket = require('/workspace/auction-bid-app/sync-server/node_modules/ws');
const BASE = 'http://127.0.0.1:8857', ORIGIN = 'http://127.0.0.1:8816';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const rid = (p) => p + Math.random().toString(36).slice(2, 12) + 'v0';
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else fail++; console.log((c ? 'PASS ' : 'FAIL ') + m); };
async function post(p, b) { const r = await fetch(BASE + p, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: ORIGIN }, body: JSON.stringify(b) }); let j = {}; try { j = await r.json(); } catch {} return j; }
function sock() { const ws = new WebSocket('ws://127.0.0.1:8857/ws', { headers: { Origin: ORIGIN } }); ws.msgs = []; ws.on('message', (d) => { try { ws.msgs.push(JSON.parse(String(d))); } catch {} }); ws.on('error', () => {}); return new Promise((res) => { ws.once('open', () => res(ws)); }); }
async function waitMsg(ws, f, ms = 2500) { const end = Date.now() + ms; while (Date.now() < end) { const m = ws.msgs.find(f); if (m) return m; await sleep(30); } return null; }
(async () => {
  execSync('/workspace/verify-1208/startsrv.sh');
  const day = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Taipei' }).format(new Date());
  const H = { id: rid('devA') };
  const r = await post('/api/rooms', { deviceId: H.id, name: 'A' }); H.code = r.code; H.token = r.deviceToken;
  const hello = await sock(); hello.send(JSON.stringify({ type: 'auth', code: H.code, deviceId: H.id, token: H.token }));
  const hm = await waitMsg(hello, (m) => m.type === 'hello');
  ok(hm && hm.serverVersion === 'v160', 'server says v160 (' + (hm && hm.serverVersion) + ')');
  hello.close();
  const g = await sock(); const lis = await sock();
  lis.send(JSON.stringify({ type: 'gp-sub', day, gpId: 'listener1234' })); g.send(JSON.stringify({ type: 'gp-sub', day, gpId: 'setter12345' }));
  await sleep(200);
  let at = Date.now();
  const send = (mid, anchor) => g.send(JSON.stringify({ type: 'gp-set', day, half: 'morning', mid, gpId: 'setter12345', anchor, ts: Date.now(), clientNow: Date.now(), code: H.code, deviceId: H.id, token: H.token }));
  const entryOf = (mid) => { const m = lis.msgs.filter((x) => x.type === 'gp' && x.entry && x.mid === mid).pop(); return m && m.entry; };
  send('m1', { number: 1100, at: ++at, rate: 7.5, rs: 'm' });
  await waitMsg(lis, (x) => x.type === 'gp' && x.entry && x.mid === 'm1' && x.entry.number === 1100);
  let e = entryOf('m1'); ok(e && e.rate === 7.5 && e.rs === 'm', 'hand-set 7.5 is kept with its mark: ' + JSON.stringify(e));
  send('m2', { number: 3100, at: ++at, rate: 5, rs: 'a' });
  await waitMsg(lis, (x) => x.type === 'gp' && x.entry && x.mid === 'm2');
  e = entryOf('m2'); ok(e && e.rate === 5 && e.rs === 'a', 'measured speed keeps mark a: ' + JSON.stringify(e));
  send('m3', { number: 3600, at: ++at, rate: 5, rs: 'x' });
  await waitMsg(lis, (x) => x.type === 'gp' && x.entry && x.mid === 'm3');
  e = entryOf('m3'); ok(e && e.rate === 5 && e.rs == null, 'unknown mark dropped, rate kept: ' + JSON.stringify(e));
  send('m1', { number: 1110, at: ++at, rs: 'm' });
  await waitMsg(lis, (x) => x.type === 'gp' && x.entry && x.mid === 'm1' && x.entry.number === 1110);
  e = entryOf('m1'); ok(e && e.rs == null && e.rate == null, 'mark without a rate dropped: ' + JSON.stringify(e));
  send('m2', { number: 3110, at: ++at, rate: 99, rs: 'm' });
  await waitMsg(lis, (x) => x.type === 'gp' && x.entry && x.mid === 'm2' && x.entry.number === 3110);
  e = entryOf('m2'); ok(e && e.rate == null && e.rs == null, 'impossible speed 99 dropped together with its mark: ' + JSON.stringify(e));
  const snap = await (await fetch(BASE + '/gp?day=' + day, { headers: { Origin: ORIGIN } })).text();
  ok(!snap.includes('"rs":"x"'), 'GET /gp never shows a bad mark');
  g.close(); lis.close();
  execSync('pkill -f [v]erify-local-sync; true');
  console.log('\nRESULT', pass, 'passed', fail, 'failed');
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.error('CRASH', e); execSync('pkill -f [v]erify-local-sync; true'); process.exit(2); });
