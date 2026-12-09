'use strict';

const http = require('http');
const crypto = require('crypto');
const { WebSocketServer } = require('ws');
const path = require('path');
const { applyOps, emptySnapshot, snapshotToOps, normalizeSnapshotMaps, isMapKey } = require(path.join(__dirname, '..', 'sync-core.js'));

const PORT = Number(process.env.PORT) || 8787;
const REDIS_URL = process.env.REDIS_URL || process.env.KEY_VALUE_URL || '';
const IS_RENDER = !!process.env.RENDER;
const ALLOW_ORIGINS = (process.env.CORS_ORIGINS || 'https://auction-bid-app.onrender.com')
  .split(',')
  .map((s) => s.trim())
  .filter(Boolean);
const ROOM_TTL_SEC = 60 * 60 * 24 * 30;
// A phone re-creating its room sends the whole snapshot (hundreds of lots with per-field stamps
// run past 256 KB), so the JSON endpoints take up to 1.5 MB. Socket messages stay small.
const BODY_LIMIT = 1536 * 1024;
const WS_MSG_LIMIT = 1536 * 1024; // v112: same as BODY_LIMIT; a too-big frame used to close the socket and jam the phone's queue
const MAX_OPS = 200;
// v158: a few limits can be lowered on a LOCAL test server only (never on Render).
function localKnob(name, def) {
  if (IS_RENDER) return def;
  const n = Number(process.env[name]);
  return Number.isFinite(n) && n > 0 ? n : def;
}
const MAX_DEVICES = localKnob('MAX_DEVICES', 12); // v112: a team room (was 2: a third phone or a re-installed phone could never be approved)
const MAX_PENDING = 5;
/* v158 (Frank 12/08 security fixes): every new phone needs the owner's 允許 (was: the first two
   joined on the invite alone). Only a local test server may opt back in (old regression suites). */
const AUTO_APPROVE_DEVICES = IS_RENDER ? 0 : Math.max(0, Number(process.env.AUTO_APPROVE_DEVICES) || 0);
/* v158 limits: room creation, ops traffic, room count / size, client clocks. */
const CREATE_PER_IP_HOUR = 6;
const CREATE_GLOBAL_HOUR = 40;
const MAX_ROOMS_MEM = 200;          // rooms held in memory at once
const MAX_KV_KEYS = localKnob('MAX_KV_KEYS', 300);            // refuse NEW rooms when the store holds this many keys
const KV_SOFT_BYTES = 18 * 1024 * 1024; // free Key Value is 25 MB (allkeys-lru: a full store evicts real rooms)
const ROOM_MAX_BYTES = localKnob('ROOM_MAX_BYTES', 4 * 1024 * 1024); // a full room keeps updates/deletes but takes no new records
const OPS_MSG_BURST = 30;
const OPS_MSG_PER_SEC = 5;
const OPS_COUNT_BURST = 4000;
const OPS_COUNT_PER_SEC = 200;
const HTTP_PER_IP_MIN = 90;
const MAX_SKEW_MS = 10 * 60 * 1000; // a record stamped later than server time + 10 min is set to server time
const PENDING_TTL_MS = 10 * 60 * 1000;
const JOIN_ERROR = '無法加入這個房間';
const RETRY_ERROR = '請稍後再試';
const OP_KINDS = new Set(['lot-upsert', 'lot-delete', 'plan-upsert', 'plan-delete', 'kv']);
const LABEL_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';

const PEPPER = process.env.SYNC_SECRET || crypto.randomBytes(32).toString('hex');
if (!process.env.SYNC_SECRET) {
  console.log('SYNC_SECRET not set; using a process-local key (restore tickets will not survive restarts)');
}

const SERVER_VERSION = 'v160';
const OUTAGE_FROM = Date.parse('2026-12-03T16:55:00Z'); // 12/4 00:55 Taipei: free Key Value restarted (rooms wiped)
const OUTAGE_TO = Date.parse('2026-12-03T19:03:00Z');   // 12/4 03:03 Taipei: v145 server live
const rooms = new Map();
/* v158: kicking a phone moves the room to a new secret; old secret -> new secret (also kept in the store). */
const movedCodes = new Map();
let redis = null;

/* ---------- Global auction progress (shared by every room) ----------
   Only lot numbers per market day + 場次 + 台. No names, lots, notes, or
   room data. Last write wins by the anchor time (converted to server time). */
const GP_TTL_SEC = 60 * 60 * 24 * 2;
const GP_HALVES = { fruit: 'f', morning: 'm', afternoon: 'a' };
const GP_MAX_AGE_MS = 12 * 60 * 60 * 1000;
const GP_DEV_PER_MIN = 40;
const GP_IP_PER_MIN = 120;
const gpDays = new Map(); // day -> Map(key -> entry)
const gpClients = new Set();
const gpBuckets = new Map();

function taipeiDayStr(ms) {
  const d = new Date((ms || Date.now()) + 8 * 3600 * 1000);
  return d.toISOString().slice(0, 10);
}

function gpDayOk(day) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(day || ''))) return false;
  const now = Date.now();
  const allowed = [taipeiDayStr(now - 86400000), taipeiDayStr(now), taipeiDayStr(now + 86400000)];
  return allowed.includes(day);
}

function gpKeyOk(half, mid) {
  const p = GP_HALVES[half];
  return !!p && typeof mid === 'string' && new RegExp('^' + p + '[1-9]$').test(mid);
}

function gpRateOk(ip, dev) {
  const now = Date.now();
  const hit = (key, limit) => {
    let rec = gpBuckets.get(key);
    if (!rec || now - rec.start > 60000) rec = { start: now, n: 0 };
    rec.n += 1;
    gpBuckets.set(key, rec);
    return rec.n <= limit;
  };
  const a = hit('ip:' + ip, GP_IP_PER_MIN);
  const b = hit('dev:' + String(dev || '').slice(0, 64), GP_DEV_PER_MIN);
  return a && b;
}

setInterval(() => {
  const now = Date.now();
  for (const [k, rec] of gpBuckets) if (now - rec.start > 120000) gpBuckets.delete(k);
  for (const day of gpDays.keys()) if (!gpDayOk(day)) gpDays.delete(day);
}, 60000);

async function gpLoadDay(day) {
  if (gpDays.has(day)) return gpDays.get(day);
  const map = new Map();
  if (redis) {
    try {
      const raw = await redis.hGetAll('gp:' + day);
      for (const [k, v] of Object.entries(raw || {})) {
        try { map.set(k, JSON.parse(v)); } catch { /* ignore */ }
      }
    } catch (err) {
      console.error('redis gp get', err.message);
    }
  }
  if (!gpDays.has(day)) gpDays.set(day, map);
  return gpDays.get(day);
}

async function gpPersist(day, key, entry) {
  if (!redis) return;
  try {
    await redis.hSet('gp:' + day, key, JSON.stringify(entry));
    await redis.expire('gp:' + day, GP_TTL_SEC);
  } catch (err) {
    console.error('redis gp set', err.message);
  }
}

function gpEntries(map) {
  const out = [];
  for (const [key, e] of map) {
    const [half, mid] = key.split('|');
    out.push({ half, mid, entry: e });
  }
  return out;
}

/* Validate and normalize one update. Returns entry or an error string. */
function gpNormalize(msg) {
  const a = msg && msg.anchor;
  if (!a || typeof a !== 'object') return 'bad';
  const now = Date.now();
  const clientNow = Number(msg.clientNow);
  const at = Number(a.at);
  if (!Number.isFinite(at) || !Number.isFinite(clientNow)) return 'bad';
  let skew = now - clientNow;
  if (!Number.isFinite(skew)) skew = 0;
  let atS = Math.round(at + skew);
  if (atS > now) atS = now;
  if (atS < now - GP_MAX_AGE_MS) return 'stale';
  const cleared = !!a.cleared || a.number == null || a.number === '';
  let number = null;
  if (!cleared) {
    number = Number(a.number);
    if (!Number.isInteger(number) || number < 1 || number > 9999) return 'bad';
  }
  // Edit time decides who wins (last write wins). Clamp to server now.
  let tsS = Number.isFinite(Number(msg.ts)) ? Math.round(Number(msg.ts) + skew) : now;
  if (tsS > now) tsS = now;
  if (tsS < now - GP_MAX_AGE_MS) return 'stale';
  const out = {
    number,
    cleared,
    paused: !!a.paused,
    ended: !!a.ended,
    at: atS,
    ts: tsS
  };
  // v132: optional counting speed (號/分) of the sender. Old apps send none and ignore it.
  const rate = Number(a.rate);
  if (!cleared && Number.isFinite(rate) && rate >= 0.5 && rate <= 30) {
    out.rate = Math.round(rate * 10) / 10;
    // v160: where the speed came from: 'a' measured from typed numbers, 'm' set by hand.
    if (a.rs === 'a' || a.rs === 'm') out.rs = a.rs;
  }
  return out;
}

/* Same content (auto-advance anchor within a few seconds): ignore, avoids echo loops. */
function gpSame(a, b) {
  return !!a && !!b && a.number === b.number && !!a.cleared === !!b.cleared
    && !!a.paused === !!b.paused && !!a.ended === !!b.ended && (a.rate || 0) === (b.rate || 0) && (a.rs || '') === (b.rs || '')
    && Math.abs(Number(a.at) - Number(b.at)) < 5000;
}

function gpBroadcast(day, msg) {
  const data = JSON.stringify(msg);
  for (const c of gpClients) {
    if (c.readyState === 1 && c.gpDay === day) {
      try { c.send(data); } catch { /* ignore */ }
    }
  }
}

async function gpAuthOk(ws, msg) {
  const now = Date.now();
  if (ws.gpAuthUntil && ws.gpAuthUntil > now) return true;
  const code = String(msg.code || '');
  const dev = msg.deviceId;
  const tok = msg.token;
  if (!isSecret(code) || !goodDeviceId(dev) || typeof tok !== 'string' || !tok) return false;
  const room = await loadRoom(code);
  if (!room || room.legacy) return false;
  const rec = room.devices[dev];
  if (!rec || !rec.approved || rec.revoked || !tokenOk(rec, tok)) return false;
  ws.gpAuthUntil = now + 60000;
  return true;
}

async function gpHandle(ws, ip, msg) {
  if (!ws.originOk) { send(ws, { type: 'gp-error', error: 'origin' }); return; }
  if (msg.type === 'gp-sub') {
    const day = String(msg.day || '');
    if (!gpDayOk(day)) { send(ws, { type: 'gp-error', error: 'day' }); return; }
    ws.gpDay = day;
    ws.gpId = String(msg.gpId || '').slice(0, 64);
    gpClients.add(ws);
    const map = await gpLoadDay(day);
    send(ws, { type: 'gp-snap', day, entries: gpEntries(map), serverNow: Date.now() });
    return;
  }
  if (msg.type === 'gp-set') {
    const day = String(msg.day || '');
    const half = String(msg.half || '');
    const mid = String(msg.mid || '');
    if (!gpDayOk(day) || !gpKeyOk(half, mid)) { send(ws, { type: 'gp-error', error: 'key' }); return; }
    if (!gpRateOk(ip, msg.gpId || ws.gpId)) { send(ws, { type: 'gp-error', error: 'rate' }); return; }
    // v158: only an approved phone of a sync room may post progress (anyone may still read it).
    if (!(await gpAuthOk(ws, msg))) { send(ws, { type: 'gp-error', error: 'auth', day, half, mid }); return; }
    const entry = gpNormalize(msg);
    const key = half + '|' + mid;
    const map = await gpLoadDay(day);
    const cur = map.get(key);
    if (typeof entry === 'string') {
      send(ws, { type: 'gp-error', error: entry, day, half, mid, entry: cur || null, serverNow: Date.now() });
      return;
    }
    if (cur && (gpSame(cur, entry) || Number(cur.ts) > entry.ts)) {
      // Older or duplicate: tell the sender what is current so it converges.
      send(ws, { type: 'gp', day, half, mid, entry: cur || null, serverNow: Date.now() });
      return;
    }
    map.set(key, entry);
    await gpPersist(day, key, entry);
    gpBroadcast(day, { type: 'gp', day, half, mid, entry, serverNow: Date.now() });
  }
}

function originAllowed(origin) {
  if (!origin) return false;
  if (ALLOW_ORIGINS.includes(origin)) return true;
  if (!IS_RENDER && /^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(origin)) return true;
  return false;
}

function cors(req, res) {
  const origin = req.headers.origin || '';
  if (originAllowed(origin)) {
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Vary', 'Origin');
  }
  res.setHeader('Access-Control-Allow-Methods', 'GET,POST,OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
}

function json(res, code, body) {
  const data = JSON.stringify(body);
  res.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8', 'Content-Length': Buffer.byteLength(data) });
  res.end(data);
}

function newSecret() {
  return crypto.randomBytes(16).toString('base64url');
}
function newToken() {
  return crypto.randomBytes(24).toString('base64url');
}
function newId() {
  return crypto.randomBytes(12).toString('base64url');
}
function newLabel() {
  let s = '';
  for (let i = 0; i < 4; i++) s += LABEL_ALPHABET[crypto.randomInt(0, LABEL_ALPHABET.length)];
  return s;
}
function isLegacyCode(code) {
  return /^\d{6}$/.test(String(code || ''));
}
function isSecret(code) {
  return /^[A-Za-z0-9_-]{22,64}$/.test(String(code || ''));
}
function hashToken(token) {
  return crypto.createHash('sha256').update(PEPPER + ':' + String(token || '')).digest('hex');
}
function tokenOk(record, token) {
  if (!record || !record.tokenHash || !token) return false;
  try {
    const a = Buffer.from(record.tokenHash, 'hex');
    const b = Buffer.from(hashToken(token), 'hex');
    return a.length === b.length && crypto.timingSafeEqual(a, b);
  } catch {
    return false;
  }
}
function restoreTicket(code, deviceId, role) {
  return crypto.createHmac('sha256', PEPPER).update('v1:' + code + ':' + deviceId + ':' + role).digest('base64url');
}
function restoreTicketOk(code, deviceId, role, ticket) {
  if (!ticket) return false;
  const expect = restoreTicket(code, deviceId, role);
  try {
    const a = Buffer.from(expect);
    const b = Buffer.from(String(ticket));
    return a.length === b.length && crypto.timingSafeEqual(a, b);
  } catch {
    return false;
  }
}

/* v146: one short line per login / join / restore outcome, so a phone that cannot
   connect can be found in the Render log. Never logs secrets: the room is a 6-char
   hash of its code, the phone the first 4 chars of its id. */
function roomTag(code) {
  return code ? crypto.createHash('sha256').update('tag:' + code).digest('hex').slice(0, 6) : '-';
}
function uaTag(ua) {
  ua = String(ua || '');
  const os = /iPhone|iPad/.test(ua) ? 'ios' : (/Android/.test(ua) ? 'android' : (/Windows|Macintosh|Linux/.test(ua) ? 'desktop' : 'other'));
  return os + (/; wv\)/.test(ua) ? '-wv' : '');
}
function slog(kind, code, deviceId, outcome, extra) {
  try {
    const e = extra || {};
    console.log('[' + kind + '] room=' + roomTag(code) + ' dev=' + String(deviceId || '-').slice(0, 4) + ' ' + outcome +
      (e.v ? ' v=' + String(e.v).slice(0, 8) : '') + (e.ua ? ' ua=' + e.ua : '') + (e.n != null ? ' n=' + e.n : ''));
  } catch { /* ignore */ }
}

/* v145: a restore ticket (owner or member) proves this phone was in the room. */
function ticketRole(code, deviceId, ticket) {
  if (!ticket || !deviceId) return '';
  if (restoreTicketOk(code, deviceId, 'owner', ticket)) return 'owner';
  if (restoreTicketOk(code, deviceId, 'member', ticket)) return 'member';
  return '';
}
/* Ticket for this phone's role. A stand-in owner (room rebuilt by a member) only gets a
   member ticket, so it can never out-rank the real owner after another wipe. */
function ticketFor(room, code, deviceId) {
  code = (room && room.secret) || code;
  const real = deviceId === room.ownerDeviceId && !room.provisionalOwner;
  return restoreTicket(code, deviceId, real ? 'owner' : 'member');
}
function goodDeviceId(id) {
  return typeof id === 'string' && /^[A-Za-z0-9_-]{8,64}$/.test(id);
}
/* v145: the room record is gone (Render free Key Value has no persistence; a restart
   empties it) but the phones still hold the room secret and all their data. The
   secret is the invite itself, so a phone presenting it rebuilds the room from its
   own copy; the other phones merge theirs in as they reconnect. A phone with an owner
   ticket is owner; otherwise the first phone holds the room until the owner returns. */
function rebuildRoom(code, body, role) {
  const room = emptyRoom(code, (body && typeof body.label === 'string' && body.label.slice(0, 16)) || newLabel(), '');
  room.rebuiltAt = Date.now();
  if (body && body.snapshot) room.snap = adoptSnapshot(body.snapshot);
  rooms.set(code, room);
  console.log('room rebuilt from a phone room=' + roomTag(code) + ' ' + (role || 'no-ticket'));
  return room;
}
/* Put a phone back in as approved, keeping the token it already has. */
function readmitDevice(room, deviceId, body, role) {
  const tok = (body && typeof body.deviceToken === 'string' && body.deviceToken.length >= 16) ? body.deviceToken : newToken();
  const prev = room.devices[deviceId] || {};
  room.devices[deviceId] = {
    tokenHash: hashToken(tok),
    approved: true,
    revoked: false,
    joinedAt: prev.joinedAt || Date.now(),
    name: sanitizeName((body && body.name) || prev.name)
  };
  for (const id of Object.keys(room.pending || {})) {
    if (room.pending[id].deviceId === deviceId) delete room.pending[id];
  }
  if (role === 'owner' && (!room.ownerDeviceId || room.provisionalOwner || room.ownerDeviceId === deviceId)) {
    room.ownerDeviceId = deviceId;
    room.provisionalOwner = false;
  } else if (!room.ownerDeviceId) {
    room.ownerDeviceId = deviceId;
    room.provisionalOwner = true;
  }
  return tok;
}

/* v158: on Render the leftmost X-Forwarded-For is whatever the client sent (Render only appends),
   so per-phone/IP limits used it to be dodged. Render is fronted by Cloudflare, which sets
   CF-Connecting-IP to the real client and refuses a client-supplied one. Local test servers
   keep reading X-Forwarded-For so tests can act as different phones. */
function clientIp(req) {
  if (IS_RENDER) {
    const cf = String(req.headers['cf-connecting-ip'] || '').trim();
    if (cf) return cf;
    const xff = String(req.headers['x-forwarded-for'] || '').split(',').map((v) => v.trim()).filter(Boolean);
    if (xff.length) return xff[xff.length - 1];
    return String(req.socket.remoteAddress || '');
  }
  return String(req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0].trim();
}

const failBuckets = new Map();
function bucketKey(ip, deviceId) {
  return 'ip:' + ip + (deviceId ? '|dev:' + String(deviceId).slice(0, 64) : '');
}
function lockedUntil(key) {
  const rec = failBuckets.get(key);
  if (!rec || !rec.lockedUntil) return 0;
  return rec.lockedUntil > Date.now() ? rec.lockedUntil : 0;
}
function isLocked(ip, deviceId) {
  return lockedUntil(bucketKey(ip, deviceId)) > 0 || lockedUntil(bucketKey(ip, '')) > 0;
}
function recordFail(ip, deviceId, deviceOnly) {
  /* v145: a phone whose room vanished (free Key Value restart wiped it) retried and
     locked the whole IP, so every phone on the same market Wi-Fi / 4G NAT - the owner
     too - got 請稍後再試 and nobody could bring the room back. Failures on a
     well-formed room secret now count only against that one phone. */
  const keys = (deviceOnly && deviceId ? [bucketKey(ip, deviceId)] : [bucketKey(ip, ''), bucketKey(ip, deviceId)])
    .filter((v, i, a) => a.indexOf(v) === i);
  const now = Date.now();
  let wait = 0;
  for (const key of keys) {
    let rec = failBuckets.get(key);
    if (!rec || now - rec.windowStart > 15 * 60 * 1000) rec = { n: 0, lockedUntil: 0, windowStart: now };
    rec.n += 1;
    if (rec.n >= 5) {
      const exp = Math.min(15 * 60 * 1000, 15000 * Math.pow(2, Math.min(rec.n - 5, 6)));
      rec.lockedUntil = now + exp;
    }
    failBuckets.set(key, rec);
    if (rec.lockedUntil > wait) wait = rec.lockedUntil;
  }
  return wait;
}
function recordSuccess(ip, deviceId) {
  failBuckets.delete(bucketKey(ip, deviceId));
}

function emptyRoom(secret, label, ownerDeviceId) {
  return {
    secret,
    label: label || newLabel(),
    createdAt: Date.now(),
    ownerDeviceId: ownerDeviceId || '',
    devices: {},
    pending: {},
    snap: emptySnapshot(),
    clients: new Set(),
    touched: Date.now()
  };
}

function sanitizeName(raw) {
  let s = String(raw == null ? '' : raw).replace(/[\u0000-\u001F\u007F]/g, '').trim().replace(/\s+/g, ' ');
  if ([...s].length > 20) s = [...s].slice(0, 20).join('').trim();
  return s;
}

function approvedCount(room) {
  return Object.values(room.devices || {}).filter((d) => d && d.approved && !d.revoked).length;
}

function publicDevices(room, me) {
  return Object.entries(room.devices || {})
    .filter(([, d]) => d && d.approved && !d.revoked)
    .map(([id, d]) => ({
      deviceId: id,
      name: sanitizeName(d && d.name),
      role: id === room.ownerDeviceId ? 'owner' : 'member',
      isMe: id === me,
      joinedAt: d.joinedAt || 0,
      lastSeen: d.lastSeen || 0,
      appVersion: typeof d.appVersion === 'string' ? d.appVersion.slice(0, 16) : '',
      platform: typeof d.platform === 'string' ? d.platform.slice(0, 40) : '',
      online: deviceOnline(room, id)
    }));
}

function deviceOnline(room, id) {
  for (const ws of room.clients || []) {
    if (ws.deviceId === id && ws.readyState === 1 && ws.authed) return true;
  }
  return false;
}

function publicPending(room) {
  prunePending(room);
  return Object.entries(room.pending || {}).map(([id, p]) => ({
    requestId: id,
    deviceId: p.deviceId,
    name: sanitizeName((room.devices[p.deviceId] && room.devices[p.deviceId].name) || p.name),
    createdAt: p.createdAt
  }));
}

function prunePending(room) {
  const now = Date.now();
  for (const [id, p] of Object.entries(room.pending || {})) {
    if (!p || now - (p.createdAt || 0) > PENDING_TTL_MS) delete room.pending[id];
  }
}

function getCached(code) {
  const r = rooms.get(code);
  if (r) r.touched = Date.now();
  return r || null;
}

const roomLoads = new Map();
async function movedTarget(code) {
  if (movedCodes.has(code)) return movedCodes.get(code);
  if (!redis) return '';
  try {
    const to = await redis.get('moved:' + code);
    if (to && isSecret(to)) { movedCodes.set(code, to); return to; }
  } catch (err) { console.error('redis get moved', err.message); }
  return '';
}

/* v158: a room whose secret was rotated (a phone was kicked) is still found by its old secret, so
   an approved phone that was offline at that moment gets the new secret on its next login. */
async function loadRoom(code) {
  let c = code;
  for (let hop = 0; hop < 6 && c; hop++) {
    const r = await loadRoomExact(c);
    if (r) return r;
    c = await movedTarget(c);
  }
  return null;
}

async function loadRoomExact(code) {
  if (rooms.has(code)) return getCached(code);
  // v112: two phones reconnecting at the same moment (server restart / wake-up) each
  // read Redis and each made their own room object; the second replaced the first in
  // the map, so the first phone sat in an orphan room and never got the other's ops.
  if (roomLoads.has(code)) return roomLoads.get(code);
  const p = loadRoomFromStore(code).finally(() => roomLoads.delete(code));
  roomLoads.set(code, p);
  return p;
}

async function loadRoomFromStore(code) {
  if (redis) {
    try {
      const raw = await redis.get('room:' + code);
      if (raw) {
        const data = JSON.parse(raw);
        let room;
        if (data && data.snap) {
          room = emptyRoom(code, data.label, data.ownerDeviceId);
          room.createdAt = data.createdAt || room.createdAt;
          room.devices = data.devices || {};
          room.pending = data.pending || {};
          room.provisionalOwner = !!data.provisionalOwner;
          room.rebuiltAt = data.rebuiltAt || 0;
          // v146: rooms recreated by the old owner-only restore during the 12/4 01:00–03:03
          // (Taipei) outage were not marked; treat them as rebuilt so the other phones get back in.
          if (!room.rebuiltAt && room.createdAt >= OUTAGE_FROM && room.createdAt <= OUTAGE_TO) room.rebuiltAt = room.createdAt;
          room.snap = normalizeSnapshotMaps(data.snap); // v159
          clampSnapshot(room.snap);
          room.bytes = raw.length;
        } else if (data && data.lots) {
          // Legacy snapshot-only record (old 6-digit rooms)
          room = emptyRoom(code, data.label || '舊房', '');
          room.legacy = true;
          room.snap = normalizeSnapshotMaps(data); // v159
        } else {
          return null;
        }
        if (rooms.has(code)) return getCached(code);
        rooms.set(code, room);
        return room;
      }
    } catch (err) {
      console.error('redis get', err.message);
    }
  }
  return null;
}

const TOMBSTONE_MAX_AGE_MS = 4 * 24 * 60 * 60 * 1000;
function pruneTombstones(r) {
  const tomb = r && r.snap && r.snap.tombstones;
  if (!tomb) return;
  const cut = Date.now() - TOMBSTONE_MAX_AGE_MS;
  for (const k of ['lots', 'plan']) {
    const m = tomb[k];
    if (!m || typeof m !== 'object') continue;
    for (const id of Object.keys(m)) {
      const ts = Number(m[id]);
      if (Number.isFinite(ts) && ts < cut) delete m[id];
    }
  }
}

async function persistRoom(code) {
  let r = rooms.get(code);
  if (!r && movedCodes.has(code)) r = rooms.get(movedCodes.get(code));
  if (!r) return;
  code = r.secret;
  if (!redis) { r.bytes = JSON.stringify(r.snap || {}).length; return; }
  pruneTombstones(r);
  try {
    const payload = JSON.stringify({
      label: r.label,
      createdAt: r.createdAt,
      ownerDeviceId: r.ownerDeviceId,
      devices: r.devices,
      pending: r.pending,
      provisionalOwner: !!r.provisionalOwner,
      rebuiltAt: r.rebuiltAt || 0,
      snap: r.snap
    });
    r.bytes = payload.length;
    await redis.set('room:' + code, payload, { EX: ROOM_TTL_SEC });
  } catch (err) {
    console.error('redis set', err.message);
  }
}

function adoptSnapshot(raw) {
  const base = emptySnapshot();
  if (!raw || typeof raw !== 'object') return base;
  normalizeSnapshotMaps(raw); // v159: prototype-less maps, prototype-name keys dropped
  if (raw.lots && typeof raw.lots === 'object') base.lots = raw.lots;
  if (raw.planItems && typeof raw.planItems === 'object') base.planItems = raw.planItems;
  if (raw.kv && typeof raw.kv === 'object') base.kv = raw.kv;
  if (raw.tombstones && typeof raw.tombstones === 'object') {
    base.tombstones = {
      lots: raw.tombstones.lots && typeof raw.tombstones.lots === 'object' ? raw.tombstones.lots : {},
      plan: raw.tombstones.plan && typeof raw.tombstones.plan === 'object' ? raw.tombstones.plan : {}
    };
  }
  base.rev = Number(raw.rev) || 0;
  clampSnapshot(base);
  return base;
}

/* ---------- v158: client clocks ----------
   Conflicts are settled by the phones' own clocks (newest stamp wins). A phone whose clock runs
   far ahead (or a bad client) could stamp a record years ahead and win every later edit, or leave
   a deletion that blocks that lot for ever. Stamps later than server time + 10 min are set to now. */
function clampTsValue(v, max, now) {
  if (v == null || typeof v === 'object') return v;
  const n = Number(v);
  return Number.isFinite(n) && n > max ? now : v;
}
function clampClocks(obj, max, now, depth) {
  if (!obj || typeof obj !== 'object' || depth > 8) return 0;
  let n = 0;
  if (Array.isArray(obj)) {
    for (const x of obj) n += clampClocks(x, max, now, depth + 1);
    return n;
  }
  for (const k of Object.keys(obj)) {
    const v = obj[k];
    if ((k === 'ts' || k === 'updatedAt') && (v == null || typeof v !== 'object')) {
      const c = clampTsValue(v, max, now);
      if (c !== v) { obj[k] = c; n++; }
    } else if (k === 'fieldTs' && v && typeof v === 'object') {
      for (const f of Object.keys(v)) {
        const c = clampTsValue(v[f], max, now);
        if (c !== v[f]) { v[f] = c; n++; }
      }
    } else if (v && typeof v === 'object') {
      n += clampClocks(v, max, now, depth + 1);
    }
  }
  return n;
}
function clampOps(ops) {
  const now = Date.now();
  const max = now + MAX_SKEW_MS;
  let n = 0;
  for (const op of ops || []) {
    if (!op || typeof op !== 'object') continue;
    const c = clampTsValue(op.ts, max, now);
    if (c !== op.ts) { op.ts = c; n++; }
    if (op.payload && typeof op.payload === 'object') n += clampClocks(op.payload, max, now, 0);
    if (op.value && typeof op.value === 'object') n += clampClocks(op.value, max, now, 0);
  }
  return n;
}
function clampSnapshot(snap) {
  if (!snap || typeof snap !== 'object') return 0;
  const now = Date.now();
  const max = now + MAX_SKEW_MS;
  let n = 0;
  for (const k of ['lots', 'planItems', 'kv']) {
    if (snap[k] && typeof snap[k] === 'object') n += clampClocks(snap[k], max, now, 0);
  }
  const tomb = snap.tombstones;
  if (tomb && typeof tomb === 'object') {
    for (const k of ['lots', 'plan']) {
      const m = tomb[k];
      if (!m || typeof m !== 'object') continue;
      for (const id of Object.keys(m)) {
        const c = clampTsValue(m[id], max, now);
        if (c !== m[id]) { m[id] = c; n++; }
      }
    }
  }
  const rv = clampTsValue(snap.rev, max, now);
  if (rv !== snap.rev) { snap.rev = rv; n++; }
  return n;
}

/* ---------- v158: room size ----------
   A room over ROOM_MAX_BYTES keeps changes to its existing records (and deletions) but takes no
   new ones, so one room cannot fill the free store (which would push other rooms out). */
function sizeGuard(room, ops) {
  if (!room || (room.bytes || 0) < ROOM_MAX_BYTES) return { ops, dropped: 0 };
  const snap = room.snap || {};
  const keep = ops.filter((op) => {
    if (op.kind === 'lot-delete' || op.kind === 'plan-delete') return true;
    if (op.kind === 'lot-upsert') return !!(op.payload && snap.lots && snap.lots[op.payload.id]);
    if (op.kind === 'plan-upsert') return !!(op.payload && snap.planItems && snap.planItems[op.payload.id]);
    if (op.kind === 'kv') return !!(snap.kv && snap.kv[op.key]);
    return false;
  });
  return { ops: keep, dropped: ops.length - keep.length };
}

/* ---------- v158: rate limits ---------- */
const createBuckets = new Map();
let createGlobal = { n: 0, start: Date.now() };
function createAllowed(ip) {
  const now = Date.now();
  if (now - createGlobal.start > 3600000) createGlobal = { n: 0, start: now };
  let b = createBuckets.get(ip);
  if (!b || now - b.start > 3600000) b = { n: 0, start: now };
  if (b.n >= CREATE_PER_IP_HOUR || createGlobal.n >= CREATE_GLOBAL_HOUR) return false;
  b.n += 1;
  createGlobal.n += 1;
  createBuckets.set(ip, b);
  return true;
}
let capCache = { at: 0, ok: true };
async function capacityOk() {
  if (rooms.size >= MAX_ROOMS_MEM) return false;
  if (!redis) return true;
  const now = Date.now();
  if (IS_RENDER && now - capCache.at < 60000) return capCache.ok;
  let ok = true;
  try {
    const keys = await redis.dbSize();
    const info = await redis.info('memory');
    const m = /used_memory:(\d+)/.exec(String(info || ''));
    const used = m ? Number(m[1]) : 0;
    ok = keys < MAX_KV_KEYS && used < KV_SOFT_BYTES;
  } catch (err) {
    console.error('redis capacity', err.message);
  }
  capCache = { at: now, ok };
  return ok;
}
const httpBuckets = new Map();
function httpRateOk(ip) {
  const now = Date.now();
  let b = httpBuckets.get(ip);
  if (!b || now - b.start > 60000) b = { n: 0, start: now };
  b.n += 1;
  httpBuckets.set(ip, b);
  if (httpBuckets.size > 5000) httpBuckets.clear();
  return b.n <= HTTP_PER_IP_MIN;
}
function opsRateOk(ws, count) {
  const now = Date.now();
  const b = ws.opsBucket || (ws.opsBucket = { m: OPS_MSG_BURST, o: OPS_COUNT_BURST, t: now });
  const dt = Math.max(0, (now - b.t) / 1000);
  b.t = now;
  b.m = Math.min(OPS_MSG_BURST, b.m + dt * OPS_MSG_PER_SEC);
  b.o = Math.min(OPS_COUNT_BURST, b.o + dt * OPS_COUNT_PER_SEC);
  if (b.m < 1 || b.o < count) return false;
  b.m -= 1;
  b.o -= count;
  return true;
}

/* ---------- v158: kick = new room secret ----------
   The secret is the invite. A removed phone still knows it, so the room moves to a new secret
   and every phone still in the room gets it (online now, or on its next login via the old one). */
async function rotateRoomSecret(room) {
  const old = room.secret;
  const next = newSecret();
  room.secret = next;
  rooms.set(next, room);
  rooms.delete(old);
  movedCodes.set(old, next);
  for (const [o, n] of movedCodes) if (n === old) movedCodes.set(o, next);
  await persistRoom(next);
  if (redis) {
    try {
      await redis.set('moved:' + old, next, { EX: ROOM_TTL_SEC });
      await redis.del('room:' + old);
    } catch (err) { console.error('redis rotate', err.message); }
  }
  for (const ws of room.clients) {
    const d = room.devices[ws.deviceId];
    if (!d || d.revoked) continue; // the removed phone never learns the new secret
    ws.roomCode = next;
    // Waiting phones get the new secret only when the owner lets them in (the 'approved' message).
    if (ws.authed && d.approved) send(ws, { type: 'room-moved', code: next, label: room.label, restoreToken: ticketFor(room, next, ws.deviceId) });
  }
  console.log('[rotate] room=' + roomTag(old) + ' -> ' + roomTag(next) + ' n=' + room.clients.size);
  return next;
}

function validOps(ops) {
  if (!Array.isArray(ops) || ops.length > MAX_OPS) return false;
  for (const op of ops) {
    if (!op || typeof op !== 'object' || !OP_KINDS.has(op.kind)) return false;
  }
  return true;
}
// v112: keep the good ops of a batch instead of throwing the whole batch away.
function goodOps(ops) {
  if (!Array.isArray(ops)) return [];
  return ops.slice(0, 2000).filter((op) => op && typeof op === 'object' && OP_KINDS.has(op.kind) && opKeyOk(op));
}
// v159: ids / kv keys must be plain names (see isMapKey in sync-core.js); bad ones are not applied
// and not passed on to the other phones.
/* v159: one room holds at most MAX_ROOM_SOCKETS sync connections (12 phones, with room for
   reconnects that leave an old socket behind). Over that, the oldest connection of the same
   phone goes first (usually a stale one), then the oldest connection in the room. */
const MAX_ROOM_SOCKETS = localKnob('MAX_ROOM_SOCKETS', 36);
function limitRoomSockets(room, incoming) {
  const open = [...room.clients].filter((c) => c !== incoming && c.readyState === 1);
  if (open.length < MAX_ROOM_SOCKETS) return;
  open.sort((a, b) => ((b.deviceId === incoming.deviceId) - (a.deviceId === incoming.deviceId)) || ((a.joinedSockAt || 0) - (b.joinedSockAt || 0)));
  let n = open.length;
  for (const c of open) {
    if (n < MAX_ROOM_SOCKETS) break;
    room.clients.delete(c);
    try { c.close(4000, 'too many connections'); } catch { /* ignore */ }
    n--;
  }
  console.log('[sockets] room=' + roomTag(room.secret) + ' closed ' + (open.length - n) + ' old connection(s)');
}

function opKeyOk(op) {
  if (op.kind === 'kv') return isMapKey(op.key == null ? '' : String(op.key));
  const id = op.id || (op.payload && typeof op.payload === 'object' && op.payload.id);
  return isMapKey(id == null ? '' : String(id));
}

function mergeIncoming(room, body) {
  if (!body) return [];
  const ops = [];
  if (Array.isArray(body.ops)) ops.push(...goodOps(body.ops));
  if (body.snapshot && typeof body.snapshot === 'object') ops.push(...snapshotToOps(body.snapshot).filter(opKeyOk)); // v159
  if (!ops.length) return [];
  clampOps(ops);
  const g = sizeGuard(room, ops);
  if (!g.ops.length) return [];
  const { applied } = applyOps(room.snap, g.ops);
  return applied ? g.ops : [];
}

function broadcast(room, except, msg) {
  const data = JSON.stringify(msg);
  for (const ws of room.clients) {
    if (ws !== except && ws.readyState === 1 && ws.authed) {
      try { ws.send(data); } catch { /* ignore */ }
    }
  }
}

function send(ws, msg) {
  if (!ws || ws.readyState !== 1) return;
  try { ws.send(JSON.stringify(msg)); } catch { /* ignore */ }
}

function kickDeviceSockets(room, deviceId, reason) {
  for (const ws of [...room.clients]) {
    if (ws.deviceId === deviceId) {
      send(ws, { type: reason || 'kicked' });
      try { ws.close(4403, reason || 'kicked'); } catch { /* ignore */ }
    }
  }
}

function membershipPayload(room, deviceId, extra) {
  const rec = room.devices[deviceId];
  const role = deviceId === room.ownerDeviceId ? 'owner' : 'member';
  const out = {
    code: room.secret,
    label: room.label,
    deviceId,
    role,
    status: rec && rec.approved && !rec.revoked ? 'approved' : 'pending',
    devices: publicDevices(room, deviceId)
  };
  if (role === 'owner') out.pending = publicPending(room);
  if (extra) Object.assign(out, extra);
  return out;
}

function registerDevice(room, deviceId, token, asOwner, name) {
  const id = deviceId && /^[A-Za-z0-9_-]{8,64}$/.test(deviceId) ? deviceId : newId();
  const tok = token || newToken();
  room.devices[id] = {
    tokenHash: hashToken(tok),
    approved: true,
    revoked: false,
    joinedAt: Date.now(),
    name: sanitizeName(name)
  };
  if (asOwner || !room.ownerDeviceId) room.ownerDeviceId = id;
  return { deviceId: id, deviceToken: tok, role: id === room.ownerDeviceId ? 'owner' : 'member' };
}

async function readBody(req, limit) {
  limit = limit || BODY_LIMIT;
  const chunks = [];
  let n = 0;
  for await (const c of req) {
    n += c.length;
    if (n > limit) throw new Error('too large');
    chunks.push(c);
  }
  if (!chunks.length) return {};
  return JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}');
}

const server = http.createServer(async (req, res) => {
  cors(req, res);
  if (req.method === 'OPTIONS') { res.writeHead(204); res.end(); return; }
  const url = new URL(req.url, 'http://localhost');
  const ip = clientIp(req);

  try {
    if (req.method === 'POST' && url.pathname.startsWith('/api/') && !httpRateOk(ip)) {
      json(res, 429, { error: RETRY_ERROR });
      return;
    }
    if (req.method === 'GET' && (url.pathname === '/health' || url.pathname === '/api/health')) {
      json(res, 200, { ok: true, redis: !!redis });
      return;
    }
    if (req.method === 'GET' && url.pathname === '/gp') {
      const day = String(url.searchParams.get('day') || taipeiDayStr());
      if (!gpDayOk(day)) { json(res, 400, { error: 'day' }); return; }
      const map = await gpLoadDay(day);
      json(res, 200, { day, entries: gpEntries(map), serverNow: Date.now() });
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/rooms') {
      if (isLocked(ip, '')) { json(res, 429, { error: RETRY_ERROR }); return; }
      if (!(await capacityOk())) { console.log('[create] refused: store full'); json(res, 503, { error: '伺服器空間已滿，請稍後再試' }); return; }
      if (!createAllowed(ip)) { console.log('[create] refused: rate'); json(res, 429, { error: RETRY_ERROR }); return; }
      const body = await readBody(req);
      const secret = newSecret();
      const room = emptyRoom(secret, newLabel(), '');
      if (body && body.snapshot) room.snap = adoptSnapshot(body.snapshot);
      const dev = registerDevice(room, body && body.deviceId, null, true, body && body.name);
      rooms.set(secret, room);
      await persistRoom(secret);
      recordSuccess(ip, dev.deviceId);
      json(res, 200, Object.assign(membershipPayload(room, dev.deviceId, {
        deviceToken: dev.deviceToken,
        restoreToken: restoreTicket(secret, dev.deviceId, 'owner'),
        snapshot: room.snap
      })));
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/rooms/join') {
      const body = await readBody(req);
      const code = String((body && body.code) || '');
      const deviceId = body && body.deviceId;
      const tRole = isSecret(code) ? ticketRole(code, deviceId, body && body.restoreToken) : '';
      const lx = { v: body && body.appVersion, ua: uaTag(req.headers['user-agent']) };
      if (!tRole && isLocked(ip, deviceId)) { slog('join', code, deviceId, 'locked', lx); json(res, 429, { error: RETRY_ERROR }); return; }
      if (!isSecret(code) || isLegacyCode(code)) {
        recordFail(ip, deviceId);
        slog('join', code, deviceId, 'bad-code', lx);
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      let room = await loadRoom(code);
      if (room && room.legacy) {
        recordFail(ip, deviceId, true);
        slog('join', code, deviceId, 'legacy', lx);
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      // v145: room record lost - rebuild it from this phone (it holds the secret and the data).
      // v158: only a phone with this room's restore ticket (it was in the room) may rebuild it.
      if (!room && goodDeviceId(deviceId) && tRole) {
        room = rebuildRoom(code, body, tRole);
        const tok = readmitDevice(room, deviceId, body, tRole);
        await persistRoom(code);
        recordSuccess(ip, deviceId);
        slog('join', code, deviceId, 'rebuilt-room', lx);
        const role = deviceId === room.ownerDeviceId ? 'owner' : 'member';
        json(res, 200, membershipPayload(room, deviceId, {
          deviceToken: tok,
          snapshot: room.snap,
          restoreToken: ticketFor(room, code, deviceId),
          restored: true
        }));
        return;
      }
      if (!room) {
        recordFail(ip, deviceId, true);
        slog('join', code, deviceId, 'no-room', lx);
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      // v145: a phone that was in this room (valid ticket) but is not in the record
      // (record rebuilt by another phone, or approved before tickets were handed out) comes straight back.
      const known = deviceId && room.devices[deviceId];
      /* v158: only the restore ticket brings a phone back without the owner's OK. The v146
         "token lost" and "24 h after a rebuild" ways in needed only the secret and a phone id
         (ids are shown to every member), so a removed phone could take any phone's place.
         A phone the room already has (approved) may come back even when the room is full. */
      const knownOk = !!(known && known.approved && !known.revoked);
      if (tRole && !(known && known.revoked) && !(knownOk && tokenOk(known, body.deviceToken)) && (knownOk || approvedCount(room) < MAX_DEVICES)) {
        const tok = readmitDevice(room, deviceId, body, tRole);
        const merged = mergeIncoming(room, body);
        await persistRoom(code);
        recordSuccess(ip, deviceId);
        if (merged.length) broadcast(room, null, { type: 'ops', ops: merged, from: deviceId });
        broadcast(room, null, { type: 'devices', devices: publicDevices(room, ''), pending: publicPending(room) });
        slog('join', code, deviceId, 'readmit:ticket-' + tRole, lx);
        const role = deviceId === room.ownerDeviceId ? 'owner' : 'member';
        json(res, 200, membershipPayload(room, deviceId, {
          deviceToken: tok,
          snapshot: room.snap,
          restoreToken: ticketFor(room, code, deviceId),
          restored: true
        }));
        return;
      }
      // Rejoin of an approved device
      if (deviceId && room.devices[deviceId] && tokenOk(room.devices[deviceId], body.deviceToken) && room.devices[deviceId].approved && !room.devices[deviceId].revoked) {
        if (body && body.name) {
          room.devices[deviceId].name = sanitizeName(body.name);
        }
        const merged = mergeIncoming(room, body);
        await persistRoom(code);
        if (merged.length) broadcast(room, null, { type: 'ops', ops: merged, from: deviceId });
        recordSuccess(ip, deviceId);
        slog('join', code, deviceId, 'rejoin-ok', lx);
        const role = deviceId === room.ownerDeviceId ? 'owner' : 'member';
        json(res, 200, membershipPayload(room, deviceId, {
          snapshot: room.snap,
          restoreToken: ticketFor(room, code, deviceId)
        }));
        return;
      }
      /* v158: after a phone was removed the room moved to a new secret; the old one is no
         longer an invite. Only phones already approved (above) come back with it. */
      if (code !== room.secret) {
        recordFail(ip, deviceId, true);
        slog('join', code, deviceId, 'old-secret', lx);
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      // Rejoin of a still-pending request
      if (deviceId && room.devices[deviceId] && tokenOk(room.devices[deviceId], body.deviceToken) && !room.devices[deviceId].approved && !room.devices[deviceId].revoked) {
        prunePending(room);
        let reqId = Object.keys(room.pending).find((id) => room.pending[id].deviceId === deviceId);
        if (!reqId && approvedCount(room) < AUTO_APPROVE_DEVICES) {
          // v146: the room has a free place again - let it in (it had been waiting with no request left).
          const tok = readmitDevice(room, deviceId, body, '');
          await persistRoom(code);
          broadcast(room, null, { type: 'devices', devices: publicDevices(room, ''), pending: publicPending(room) });
          slog('join', code, deviceId, 'pending->approved', lx);
          json(res, 200, membershipPayload(room, deviceId, { deviceToken: tok, snapshot: room.snap, restoreToken: ticketFor(room, code, deviceId) }));
          return;
        }
        if (!reqId && Object.keys(room.pending).length < MAX_PENDING) {
          // v146: its request had expired (10 min) and the owner never saw it again; the phone
          // waited for ever. Ask the owner again.
          reqId = newId();
          const nm = sanitizeName((body && body.name) || room.devices[deviceId].name);
          room.pending[reqId] = { deviceId, createdAt: Date.now(), name: nm };
          await persistRoom(code);
          broadcast(room, null, { type: 'join-request', request: { requestId: reqId, deviceId, name: nm, createdAt: Date.now() } });
        }
        slog('join', code, deviceId, 'pending', lx);
        json(res, 200, { status: 'pending', requestId: reqId || '', deviceId, code: room.secret, label: room.label });
        return;
      }
      prunePending(room);
      if (approvedCount(room) < AUTO_APPROVE_DEVICES) {
        const dev = registerDevice(room, deviceId, null, false, body && body.name);
        const merged = mergeIncoming(room, body);
        await persistRoom(code);
        recordSuccess(ip, dev.deviceId);
        slog('join', code, dev.deviceId, 'auto-approved', lx);
        if (merged.length) broadcast(room, null, { type: 'ops', ops: merged, from: dev.deviceId });
        broadcast(room, null, { type: 'devices', devices: publicDevices(room, ''), pending: publicPending(room) });
        json(res, 200, membershipPayload(room, dev.deviceId, {
          deviceToken: dev.deviceToken,
          restoreToken: ticketFor(room, code, dev.deviceId),
          snapshot: room.snap
        }));
        return;
      }
      // Room full: pending approval
      if (Object.keys(room.pending).length >= MAX_PENDING) {
        slog('join', code, deviceId, 'pending-full', lx);
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      /* v158: a request that names a phone the room already has (but without its token or
         ticket) gets an id of its own. Before, it overwrote that phone's record and put the
         real phone back to "waiting". The app keeps whatever deviceId the server returns. */
      const id = goodDeviceId(deviceId) && !room.devices[deviceId] ? deviceId : newId();
      const tok = newToken();
      const requestId = newId();
      const joinName = sanitizeName(body && body.name);
      room.devices[id] = { tokenHash: hashToken(tok), approved: false, revoked: false, joinedAt: Date.now(), name: joinName };
      room.pending[requestId] = { deviceId: id, createdAt: Date.now(), name: joinName };
      await persistRoom(code);
      slog('join', code, id, 'new-request', lx);
      broadcast(room, null, { type: 'join-request', request: { requestId, deviceId: id, name: joinName, createdAt: Date.now() } });
      json(res, 200, { status: 'pending', requestId, deviceId: id, deviceToken: tok, code: room.secret, label: room.label });
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/rooms/restore') {
      const body = await readBody(req);
      const code = String((body && body.code) || '');
      const deviceId = body && body.deviceId;
      // v145: member tickets restore too (before, only the owner could, so a wiped room
      // stayed dead whenever the owner's phone was off); a valid ticket is never locked out.
      const tRole = isSecret(code) ? ticketRole(code, deviceId, body && body.restoreToken) : '';
      if (!tRole && isLocked(ip, deviceId)) { json(res, 429, { error: RETRY_ERROR }); return; }
      if (!isSecret(code) || !deviceId || !tRole) {
        slog('restore', code, deviceId, 'bad-ticket', { ua: uaTag(req.headers['user-agent']) });
        recordFail(ip, deviceId, isSecret(code));
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      let room = await loadRoom(code);
      if (!room) {
        room = rebuildRoom(code, body, tRole);
        const tok = readmitDevice(room, deviceId, body, tRole);
        await persistRoom(code);
        recordSuccess(ip, deviceId);
        const role = deviceId === room.ownerDeviceId ? 'owner' : 'member';
        json(res, 200, membershipPayload(room, deviceId, {
          deviceToken: tok,
          restoreToken: ticketFor(room, code, deviceId),
          snapshot: room.snap,
          restored: true
        }));
        return;
      }
      if (room.legacy) {
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      const rec = room.devices[deviceId];
      if (rec && rec.revoked) {
        recordFail(ip, deviceId, true);
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      let newTok;
      if (!rec || !rec.approved || !tokenOk(rec, body.deviceToken) || (tRole === 'owner' && room.provisionalOwner)) {
        if (!rec && approvedCount(room) >= MAX_DEVICES) { json(res, 403, { error: JOIN_ERROR }); return; }
        newTok = readmitDevice(room, deviceId, body, tRole);
      }
      const merged = mergeIncoming(room, body);
      await persistRoom(code);
      if (merged.length) broadcast(room, null, { type: 'ops', ops: merged, from: deviceId });
      if (newTok) broadcast(room, null, { type: 'devices', devices: publicDevices(room, ''), pending: publicPending(room) });
      recordSuccess(ip, deviceId);
      const rRole = deviceId === room.ownerDeviceId ? 'owner' : 'member';
      json(res, 200, membershipPayload(room, deviceId, Object.assign({
        snapshot: room.snap,
        restoreToken: ticketFor(room, code, deviceId)
      }, newTok ? { deviceToken: newTok, restored: true } : {})));
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/rooms/approve') {
      const body = await readBody(req);
      const code = String((body && body.code) || '');
      const room = isSecret(code) ? await loadRoom(code) : null;
      if (!room || room.legacy) { json(res, 403, { error: JOIN_ERROR }); return; }
      const rec = room.devices[body.deviceId];
      if (!rec || !tokenOk(rec, body.deviceToken) || body.deviceId !== room.ownerDeviceId) {
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      const requestId = body.requestId;
      const pending = room.pending && room.pending[requestId];
      if (!pending) { json(res, 400, { error: '這個申請已經不在了' }); return; }
      const target = pending.deviceId;
      delete room.pending[requestId];
      if (body.accept) {
        if (approvedCount(room) >= MAX_DEVICES) {
          if (room.devices[target]) room.devices[target].revoked = true;
          await persistRoom(code);
          kickDeviceSockets(room, target, 'rejected');
          json(res, 409, { error: '房間已有兩支手機', devices: publicDevices(room, body.deviceId), pending: publicPending(room) });
          return;
        }
        if (room.devices[target]) {
          room.devices[target].approved = true;
          room.devices[target].revoked = false;
        }
        await persistRoom(code);
        for (const ws of room.clients) {
          if (ws.deviceId === target) {
            ws.authed = true;
            send(ws, { type: 'approved', code: room.secret, label: room.label, snapshot: room.snap, devices: publicDevices(room, target), restoreToken: ticketFor(room, code, target) });
          }
        }
        broadcast(room, null, { type: 'devices', devices: publicDevices(room, ''), pending: publicPending(room) });
        json(res, 200, membershipPayload(room, body.deviceId));
        return;
      }
      if (room.devices[target]) room.devices[target].revoked = true;
      await persistRoom(code);
      kickDeviceSockets(room, target, 'rejected');
      json(res, 200, membershipPayload(room, body.deviceId));
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/rooms/kick') {
      const body = await readBody(req);
      const code = String((body && body.code) || '');
      const room = isSecret(code) ? await loadRoom(code) : null;
      if (!room || room.legacy) { json(res, 403, { error: JOIN_ERROR }); return; }
      const rec = room.devices[body.deviceId];
      if (!rec || !tokenOk(rec, body.deviceToken) || body.deviceId !== room.ownerDeviceId) {
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      const target = body.targetDeviceId;
      if (!target || target === body.deviceId) { json(res, 400, { error: '無法移除這支手機' }); return; }
      if (room.devices[target]) room.devices[target].revoked = true;
      for (const [id, p] of Object.entries(room.pending || {})) {
        if (p.deviceId === target) delete room.pending[id];
      }
      kickDeviceSockets(room, target, 'kicked');
      await rotateRoomSecret(room);
      broadcast(room, null, { type: 'devices', devices: publicDevices(room, ''), pending: publicPending(room) });
      json(res, 200, membershipPayload(room, body.deviceId));
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/rooms/profile') {
      const body = await readBody(req);
      const code = String((body && body.code) || '');
      const room = isSecret(code) ? await loadRoom(code) : null;
      if (!room || room.legacy) { json(res, 403, { error: JOIN_ERROR }); return; }
      const rec = room.devices[body.deviceId];
      if (!rec || !tokenOk(rec, body.deviceToken) || rec.revoked) {
        json(res, 403, { error: JOIN_ERROR });
        return;
      }
      rec.name = sanitizeName(body && body.name);
      if (room.pending) {
        for (const p of Object.values(room.pending)) {
          if (p && p.deviceId === body.deviceId) p.name = rec.name;
        }
      }
      await persistRoom(code);
      broadcast(room, null, { type: 'devices', devices: publicDevices(room, ''), pending: publicPending(room) });
      json(res, 200, membershipPayload(room, body.deviceId));
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/rooms/leave') {
      const body = await readBody(req);
      const code = String((body && body.code) || '');
      const room = isSecret(code) ? await loadRoom(code) : null;
      if (!room) { json(res, 200, { ok: true }); return; }
      const rec = room.devices[body.deviceId];
      if (rec && tokenOk(rec, body.deviceToken)) {
        rec.revoked = true;
        rec.approved = false;
        if (room.ownerDeviceId === body.deviceId) {
          const next = Object.entries(room.devices).find(([, d]) => d && d.approved && !d.revoked);
          room.ownerDeviceId = next ? next[0] : '';
        }
        await persistRoom(code);
        kickDeviceSockets(room, body.deviceId, 'left');
        broadcast(room, null, { type: 'devices', devices: publicDevices(room, ''), pending: publicPending(room) });
      }
      json(res, 200, { ok: true });
      return;
    }

    json(res, 404, { error: 'not found' });
  } catch (err) {
    if (err && err.message === 'too large') { json(res, 413, { error: '資料太大' }); return; }
    console.error(err);
    json(res, 400, { error: '請求無效' });
  }
});

const wss = new WebSocketServer({ server, path: '/ws', maxPayload: WS_MSG_LIMIT });

wss.on('connection', (ws, req) => {
  const ip = clientIp(req);
  ws.authed = false;
  ws.isAlive = true;
  ws.roomCode = '';
  ws.deviceId = '';
  ws.originOk = originAllowed(req.headers.origin || '');
  ws.ua = uaTag(req.headers['user-agent']);
  ws.gpDay = '';

  // v159: handleWsMessage is async; catch here so one bad message closes only its own connection.
  ws.on('message', (buf) => handleWsMessage(ws, ip, buf).catch((err) => {
    console.error('[ws] message failed', err && err.message);
    try { ws.close(1011, 'error'); } catch { /* ignore */ }
  }));
  ws.on('error', () => { try { ws.terminate(); } catch { /* ignore */ } });

  ws.on('pong', () => { ws.isAlive = true; });
  ws.on('close', () => {
    gpClients.delete(ws);
    if (ws.roomCode && rooms.has(ws.roomCode)) {
      const r = rooms.get(ws.roomCode);
      r.clients.delete(ws);
      if (ws.authed) broadcast(r, null, { type: 'devices', devices: publicDevices(r, ''), pending: publicPending(r) });
    }
  });
});

async function handleWsMessage(ws, ip, buf) {
    if (buf && buf.length > WS_MSG_LIMIT) { try { ws.close(1009, 'too large'); } catch { /* ignore */ } return; }
    let msg;
    try { msg = JSON.parse(String(buf)); } catch { return; }
    if (!msg || typeof msg !== 'object') return;

    if (msg.type === 'gp-sub' && !ws.gpLogged) {
      ws.gpLogged = true; // v146: shows a phone reached the server at all (every open app subscribes)
      console.log('[open] ua=' + ws.ua + ' origin=' + (ws.originOk ? 'ok' : 'BAD'));
    }
    if (msg.type === 'gp-sub' || msg.type === 'gp-set') {
      try { await gpHandle(ws, ip, msg); } catch (err) { console.error('gp', err && err.message); }
      return;
    }
    if (msg.type === 'gp-ping') { send(ws, { type: 'gp-pong' }); return; }

    if (msg.type === 'auth') {
      const code = String(msg.code || '');
      const deviceId = msg.deviceId;
      const lx = { v: msg.appVersion, ua: ws.ua };
      // v146: only the IP-wide guessing lock (malformed codes) blocks a login. A phone with a real
      // room secret was locked per-phone after 5 refusals and then could not even be rescued.
      if (lockedUntil(bucketKey(ip, '')) > 0) { slog('auth', code, deviceId, 'locked', lx); send(ws, { type: 'error', error: RETRY_ERROR }); ws.close(4408, 'locked'); return; }
      if (!isSecret(code) || isLegacyCode(code)) {
        slog('auth', code, deviceId, 'bad-code', lx);
        recordFail(ip, deviceId);
        send(ws, { type: 'error', error: JOIN_ERROR });
        ws.close(4403, 'auth');
        return;
      }
      let room = await loadRoom(code);
      let rec = room && !room.legacy && deviceId ? room.devices[deviceId] : null;
      /* v146: phones on v144/v145 never got to their HTTP re-join in the field: the server's
         close (4403) reached them late, the app had already replaced the socket and
         unhooked its handler, so it logged in, was refused and logged in again for ever
         (Frank's phone 12/4 03:24). The login itself now does the rescue the re-join would
         have done: rebuild a lost room, or take back a phone the room should know. The
         phone then uploads its own data after the hello (reconcile). */
      if (!(room && room.legacy) && !(rec && rec.approved && !rec.revoked && tokenOk(rec, msg.token))) {
        const tRole = ticketRole(code, deviceId, msg.restoreToken);
        const hasTok = goodDeviceId(deviceId) && typeof msg.token === 'string' && msg.token.length >= 16;
        let how = '';
        // v158: only a phone with this room's restore ticket is rebuilt / taken back here.
        if (tRole && hasTok) {
          if (!room) {
            room = rebuildRoom(code, { name: msg.name }, tRole);
            how = 'rebuilt-room';
          } else if (!(rec && rec.revoked) && ((rec && rec.approved) || approvedCount(room) < MAX_DEVICES)) {
            how = 'ticket-' + tRole;
          }
        }
        if (how) {
          readmitDevice(room, deviceId, { deviceToken: msg.token, name: msg.name }, tRole);
          await persistRoom(room.secret);
          rec = room.devices[deviceId];
          slog('auth', code, deviceId, 'rescued:' + how, lx);
        }
      }
      if (!room || !rec || !tokenOk(rec, msg.token) || rec.revoked) {
        // v145: count against this phone only; it now rejoins over HTTP and rebuilds/readmits.
        slog('auth', code, deviceId, !room ? 'no-room' : (!rec ? 'unknown-phone' : (rec.revoked ? 'removed' : 'token-mismatch')), lx);
        send(ws, { type: 'error', error: JOIN_ERROR });
        ws.close(4403, 'auth'); // 4403 = "join again" for every app version
        return;
      }
      if (room.provisionalOwner && deviceId !== room.ownerDeviceId && ticketRole(code, deviceId, msg.restoreToken) === 'owner') {
        room.ownerDeviceId = deviceId;
        room.provisionalOwner = false;
        await persistRoom(code);
      }
      recordSuccess(ip, deviceId);
      ws.roomCode = room.secret;
      ws.deviceId = deviceId;
      ws.token = msg.token;
      ws.joinedSockAt = Date.now();
      limitRoomSockets(room, ws);
      room.clients.add(ws);
      rec.lastSeen = Date.now();
      if (typeof msg.appVersion === 'string') rec.appVersion = msg.appVersion.slice(0, 16);
      if (typeof msg.platform === 'string') rec.platform = msg.platform.slice(0, 40);
      if (typeof msg.name === 'string' && msg.name.trim()) rec.name = sanitizeName(msg.name);
      if (!rec.approved) {
        slog('auth', code, deviceId, 'pending', lx);
        ws.authed = false;
        ws.pending = true;
        send(ws, { type: 'hello', status: 'pending', label: room.label, deviceId });
        return;
      }
      ws.authed = true;
      slog('auth', code, deviceId, 'ok', Object.assign({ n: room.clients.size }, lx));
      const role = deviceId === room.ownerDeviceId ? 'owner' : 'member';
      broadcast(room, ws, { type: 'devices', devices: publicDevices(room, ''), pending: publicPending(room) });
      send(ws, {
        type: 'hello',
        serverVersion: SERVER_VERSION,
        status: 'approved',
        code: room.secret, // v158: a rotated room tells a phone that logged in with the old secret
        snapshot: room.snap,
        label: room.label,
        role,
        // v145: every phone gets its ticket, so any of them can bring the room back.
        restoreToken: ticketFor(room, code, deviceId),
        devices: publicDevices(room, deviceId),
        pending: role === 'owner' ? publicPending(room) : []
      });
      return;
    }

    if (!ws.roomCode || !ws.deviceId) return;
    const room = getCached(ws.roomCode) || (await loadRoom(ws.roomCode));
    if (!room) { ws.close(4403, 'auth'); return; } // v145: was 4404, which no app version rejoined on
    const rec = room.devices[ws.deviceId];
    const tok = msg.token || ws.token;
    if (!rec || !tokenOk(rec, tok) || rec.revoked) {
      send(ws, { type: 'kicked' });
      ws.close(4403, 'auth');
      return;
    }
    if (!rec.approved) {
      if (msg.type === 'ping') send(ws, { type: 'pong' });
      return;
    }
    if (msg.type === 'ops') {
      let ops = goodOps(msg.ops);
      const count = Array.isArray(msg.ops) ? msg.ops.length : 0;
      // v158: too much traffic from one phone - not applied and not acked; the phone sends it again later.
      if (!opsRateOk(ws, Math.min(count, 2000))) {
        if (!ws.busyLogged || Date.now() - ws.busyLogged > 60000) { ws.busyLogged = Date.now(); slog('ops', ws.roomCode, ws.deviceId, 'busy', { n: count }); }
        send(ws, { type: 'busy', seq: msg.seq, retryMs: 3000 });
        return;
      }
      rec.lastSeen = Date.now();
      if (typeof msg.appVersion === 'string') rec.appVersion = msg.appVersion.slice(0, 16);
      clampOps(ops);
      const g = sizeGuard(room, ops);
      ops = g.ops;
      if (g.dropped) {
        slog('ops', ws.roomCode, ws.deviceId, 'room-full', { n: g.dropped });
        send(ws, { type: 'room-full', dropped: g.dropped });
      }
      const { applied } = ops.length ? applyOps(room.snap, ops) : { applied: 0 };
      if (applied) {
        await persistRoom(ws.roomCode);
        broadcast(room, ws, { type: 'ops', ops, from: ws.deviceId });
      }
      send(ws, { type: 'ack', count, applied, seq: msg.seq });
    } else if (msg.type === 'ping') {
      send(ws, { type: 'pong' });
    }
}

const beat = setInterval(() => {
  for (const ws of wss.clients) {
    if (ws.isAlive === false) {
      try { ws.terminate(); } catch { /* ignore */ }
      continue;
    }
    ws.isAlive = false;
    try { ws.ping(); } catch { /* ignore */ }
  }
}, 30000);
wss.on('close', () => clearInterval(beat));

setInterval(() => {
  if (!redis) return;
  const now = Date.now();
  for (const [code, r] of rooms) {
    if (r.clients.size === 0 && now - r.touched > 10 * 60 * 1000) {
      persistRoom(code).finally(() => {
        const cur = rooms.get(code);
        if (cur && cur.clients.size === 0) rooms.delete(code);
      });
    }
  }
}, 60_000);

async function connectRedis() {
  if (!REDIS_URL) {
    console.log('No REDIS_URL; rooms stay in memory');
    return;
  }
  try {
    const { createClient } = require('redis');
    redis = createClient({ url: REDIS_URL });
    redis.on('error', (err) => console.error('redis', err.message));
    await redis.connect();
    console.log('Redis connected');
  } catch (err) {
    console.error('Redis failed, continuing in memory:', err.message);
    redis = null;
  }
}

connectRedis().then(() => {
  server.listen(PORT, '0.0.0.0', () => {
    console.log('auction-bid-sync listening on', PORT);
  });
});
