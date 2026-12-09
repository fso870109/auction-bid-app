/* Shared auction progress for 拍賣標貨助手.
   Every phone (any room, or no room) shares only the "現在拍到幾號" anchor per
   auction day + 場次 + 台. Lots, 標到/流標, 優先, 備註 and item lists stay in the room. */
'use strict';

const GP_ID_RE = { fruit: /^f[1-9]$/, morning: /^m[1-9]$/, afternoon: /^a[1-9]$/ };
const GP_SAME_AT_MS = 5000;
/* v132: while a 台 this phone set is counting, re-send it about every 2 minutes. The
   server stores it again only if it lost or differs from it; otherwise nothing is broadcast. */
const GP_RESEND_MS = 2 * 60 * 1000;
let gpOwn = {};      // key -> edit time, when the current anchor was set on this phone
let gpResentAt = {}; // key -> last re-send time

let gpWs = null;
let gpStatus = 'off'; // off | connecting | online | offline
let gpSubDay = '';
let gpKnown = {};
let gpApplying = false;
let gpRetry = null;
let gpBooted = false;
let gpLastRemoteAt = 0;
let gpTick = 0;
let gpFlushTimer = null;

function gpNow() {
  try { if (typeof nowDate === 'function') return nowDate().getTime(); } catch { /* ignore */ }
  return Date.now();
}

function globalProgressOn() {
  return !!state && state.globalProgress !== false;
}

function gpReady() {
  return !!state && globalProgressOn() && !(typeof isSetupNeeded === 'function' && isSetupNeeded());
}

function gpEnsureId() {
  if (state.gpId && /^[A-Za-z0-9]{8,32}$/.test(state.gpId)) return state.gpId;
  state.gpId = (Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2) + 'xxxxxxxx').replace(/[^a-z0-9]/g, '').slice(0, 16);
  return state.gpId;
}

function gpKey(day, half, mid) {
  return day + '|' + half + '|' + mid;
}

function gpSharable(half, mid) {
  return !!(GP_ID_RE[half] && GP_ID_RE[half].test(String(mid || '')));
}

function gpAnchorOf(half, mid) {
  const a = state.progressAnchors && state.progressAnchors[half] && state.progressAnchors[half][mid];
  if (!a || typeof a !== 'object') return null;
  const at = Number(a.at);
  if (!Number.isFinite(at)) return null;
  const cleared = !!a.cleared || a.number == null || a.number === '';
  const n = cleared ? null : Number(a.number);
  if (!cleared && !Number.isFinite(n)) return null;
  const out = { number: cleared ? null : Math.round(n), cleared, paused: !!a.paused, ended: !!a.ended, at, seeded: !!a.seeded };
  /* v132: the speed this 台 counts at (received or this phone's 設定), so receivers keep pace. */
  if (!cleared && typeof lotsPerMin === 'function' && typeof cleanAnchorRate === 'function') {
    const r = cleanAnchorRate(lotsPerMin(mid, half));
    if (r) out.rate = r;
    /* v160: 'a' = measured from typed numbers, 'm' = set by hand (only when that is where the speed came from). */
    if (r && (a.rs === 'a' || a.rs === 'm') && cleanAnchorRate(a.rate) === r
        && !(typeof isStaleProgressAt === 'function' && isStaleProgressAt(at, state.day))) out.rs = a.rs;
  }
  return out;
}

function gpSig(a) {
  return a ? JSON.stringify([a.number, a.cleared, a.paused, a.ended, a.at, a.rate || 0, a.rs || '']) : '';
}

function gpEquivalent(a, b) {
  if (!a || !b) return false;
  return a.number === b.number && !!a.cleared === !!b.cleared && !!a.paused === !!b.paused
    && !!a.ended === !!b.ended && (a.rate || 0) === (b.rate || 0) && (a.rs || '') === (b.rs || '')
    && Math.abs(Number(a.at) - Number(b.at)) < GP_SAME_AT_MS;
}

function gpEachLocal(fn) {
  for (const half of HALVES) {
    for (const m of (state.machines && state.machines[half]) || []) {
      if (gpSharable(half, m.id)) fn(half, m.id);
    }
  }
}

function gpPendingMap() {
  if (!state.gpPending || typeof state.gpPending !== 'object' || Array.isArray(state.gpPending)) state.gpPending = {};
  return state.gpPending;
}

function gpPersist() {
  if (window.__wipingPhone) return;
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch { /* ignore */ }
}

function gpSeedKnown() {
  gpKnown = {};
  const day = state.day;
  gpEachLocal((half, mid) => { gpKnown[gpKey(day, half, mid)] = gpSig(gpAnchorOf(half, mid)); });
}

/* Called from saveState(): queue any progress anchor that changed locally. */
function onGlobalProgressSaved() {
  if (gpApplying || !gpBooted || !state) return;
  if (!globalProgressOn()) return;
  const day = state.day;
  const pending = gpPendingMap();
  let added = false;
  gpEachLocal((half, mid) => {
    const key = gpKey(day, half, mid);
    const raw = state.progressAnchors && state.progressAnchors[half] && state.progressAnchors[half][mid];
    /* Local opening-number prefills stay on this phone until someone really sets a number. */
    if (raw && raw.seeded && !raw.cleared) return;
    const a = gpAnchorOf(half, mid);
    if (a && typeof isStaleProgressAt === 'function' && isStaleProgressAt(a.at, day)) return;
    const sig = gpSig(a);
    if (sig === (gpKnown[key] || '')) return;
    gpKnown[key] = sig;
    if (!a) return;
    pending[key] = { day, half, mid, anchor: a, ts: gpNow() };
    gpOwn[key] = pending[key].ts; // the edit time; a re-send must never look newer than it was
    gpResentAt[key] = Date.now();
    added = true;
  });
  // Drop pending items from older days.
  for (const k of Object.keys(pending)) {
    if (!pending[k] || pending[k].day !== day) { delete pending[k]; added = true; }
  }
  if (added) {
    gpPersist();
    clearTimeout(gpFlushTimer);
    gpFlushTimer = setTimeout(gpFlush, 350);
  }
}

/* v158: the server only takes progress from an approved phone of a sync room; it is read by everyone. */
function gpCreds() {
  if (!state || !state.syncRoom || state.syncPending || !state.syncDeviceToken) return null;
  if (typeof isSyncSecret === 'function' && !isSyncSecret(state.syncRoom)) return null;
  return { code: state.syncRoom, deviceId: state.syncDeviceId, token: state.syncDeviceToken };
}
function gpCanPost() { return !!gpCreds(); }

function gpSend(msg) {
  if (msg && msg.type === 'gp-set') {
    const c = gpCreds();
    if (!c) return false;
    Object.assign(msg, c);
  }
  if (!gpWs || gpWs.readyState !== 1) return false;
  try { gpWs.send(JSON.stringify(msg)); return true; } catch { return false; }
}

function gpFlush() {
  if (!gpWs || gpWs.readyState !== 1 || gpSubDay !== state.day) {
    gpConnect();
    return;
  }
  const pending = gpPendingMap();
  const keys = Object.keys(pending);
  if (!keys.length) return;
  if (!gpCanPost()) return; // kept until this phone is in a sync room
  for (const k of keys) {
    const p = pending[k];
    if (!p || p.day !== state.day) { delete pending[k]; continue; }
    const ok = gpSend({
      type: 'gp-set',
      gpId: gpEnsureId(),
      day: p.day,
      half: p.half,
      mid: p.mid,
      anchor: p.anchor,
      ts: p.ts,
      clientNow: gpNow()
    });
    if (ok) delete pending[k];
  }
  gpPersist();
}

function gpApplyEntry(half, mid, entry, serverNow) {
  if (!entry || !gpSharable(half, mid)) return false;
  const machines = (state.machines && state.machines[half]) || [];
  if (!machines.some((m) => m.id === mid)) return false;
  const day = state.day;
  const key = gpKey(day, half, mid);
  const skew = Number(serverNow) - gpNow();
  const localAt = Number(entry.at) - (Number.isFinite(skew) ? skew : 0);
  const remote = {
    number: entry.cleared ? null : Number(entry.number),
    cleared: !!entry.cleared,
    paused: !!entry.paused,
    ended: !!entry.ended,
    at: Math.round(localAt)
  };
  /* v132: sender's speed; old app versions send none, then this phone's own 設定 speed is used. */
  const rRate = typeof cleanAnchorRate === 'function' ? cleanAnchorRate(entry.rate) : null;
  if (rRate && !remote.cleared) {
    remote.rate = rRate;
    if (entry.rs === 'a' || entry.rs === 'm') remote.rs = entry.rs; // v160
  }
  if (typeof isStaleProgressAt === 'function' && isStaleProgressAt(remote.at, day)) return false;
  if (state.gpIgnoreBefore && Number(remote.at) < Number(state.gpIgnoreBefore)
      && Number(entry.ts || remote.at) < Number(state.gpIgnoreBefore)) {
    return false;
  }
  const rawLocal = state.progressAnchors && state.progressAnchors[half] && state.progressAnchors[half][mid];
  const localSeeded = !!(rawLocal && rawLocal.seeded && !rawLocal.cleared);
  const localUnstarted = localSeeded || !rawLocal || rawLocal.number == null || rawLocal.cleared;
  const pend = gpPendingMap()[key];
  if (pend && !localSeeded) {
    const remoteTs = Number(entry.ts) - (Number.isFinite(skew) ? skew : 0);
    if (Number(pend.ts) > remoteTs) return false; // my unsent edit is newer
    delete gpPendingMap()[key];
  } else if (pend && localSeeded) {
    delete gpPendingMap()[key];
  }
  const local = gpAnchorOf(half, mid);
  /* Compare with the speed this phone would count at after taking the remote entry. */
  const remoteCmp = Object.assign({}, remote);
  if (!remoteCmp.rate && local && local.rate && typeof settingLotsPerMin === 'function') {
    const own = cleanAnchorRate(settingLotsPerMin(mid, half));
    if (own) remoteCmp.rate = own;
  }
  if (!remoteCmp.rate) delete remoteCmp.rs;
  if (!localSeeded && gpEquivalent(local, remoteCmp)) {
    gpKnown[key] = gpSig(local);
    return false;
  }
  if (!state.progressAnchors) state.progressAnchors = {};
  if (!state.progressAnchors[half]) state.progressAnchors[half] = {};
  if (!state.currentNumbers[half]) state.currentNumbers[half] = {};
  /* v132 (Frank 12/01): everyone shares one number. A counting number from another
     phone counts here too, at the sender's speed; a stopped one stays stopped. With
     自動前跳 off this phone still shows it standing still (currentOf checks that). */
  void localUnstarted;
  state.progressAnchors[half][mid] = {
    number: remote.number,
    at: remote.at,
    paused: !!remote.paused,
    ended: remote.ended,
    cleared: remote.cleared
  };
  if (remote.rate) {
    state.progressAnchors[half][mid].rate = remote.rate;
    if (remote.rs) state.progressAnchors[half][mid].rs = remote.rs;
  }
  delete gpOwn[key];
  state.currentNumbers[half][mid] = remote.cleared ? null : remote.number;
  gpKnown[key] = gpSig(gpAnchorOf(half, mid));
  return true;
}

function gpAfterRemote(changed) {
  if (!changed) return;
  gpLastRemoteAt = Date.now();
  gpApplying = true;
  try { if (typeof saveState === 'function') saveState(); } finally { gpApplying = false; }
  try { if (typeof checkAlerts === 'function') checkAlerts(); } catch { /* ignore */ }
  try { if (typeof syncProgressTimer === 'function') syncProgressTimer(); } catch { /* ignore */ }
  if (typeof render === 'function') render();
}

function gpSetStatus(s) {
  if (gpStatus === s) return;
  gpStatus = s;
  const el = document.getElementById('gp-status');
  if (el) el.textContent = gpStatusLabel();
}

function gpStatusLabel() {
  if (!globalProgressOn()) return '已關閉，只用自己這支手機的進度';
  if (gpStatus === 'online' && !gpCanPost()) return '已連線，看得到大家的進度；加入同步房間後才會分享自己的進度';
  if (gpStatus === 'online') return '已連線，大家看到同一個進度';
  if (gpStatus === 'connecting') return '連線中…';
  return '目前離線，先記在這支手機，連上後會補送';
}

function gpConnect() {
  if (!gpReady()) return;
  if (typeof navigator !== 'undefined' && navigator.onLine === false) { gpSetStatus('offline'); return; }
  if (gpWs && (gpWs.readyState === 0 || gpWs.readyState === 1)) {
    if (gpWs.readyState === 1 && gpSubDay !== state.day) gpSubscribe();
    return;
  }
  let ws;
  try {
    ws = new WebSocket(syncWsUrl());
  } catch {
    gpSetStatus('offline');
    gpScheduleRetry();
    return;
  }
  gpWs = ws;
  gpSubDay = '';
  gpSetStatus('connecting');
  ws.onopen = () => {
    if (gpWs !== ws) return;
    gpSubscribe();
  };
  ws.onmessage = (ev) => {
    if (gpWs !== ws) return;
    let msg;
    try { msg = JSON.parse(ev.data); } catch { return; }
    if (!msg || !state) return;
    if (msg.type === 'gp-snap') {
      if (msg.day !== state.day) { gpSubscribe(); return; }
      gpSubDay = msg.day;
      gpBackoffN = 0;
      gpSetStatus('online');
      let changed = false;
      for (const e of msg.entries || []) {
        if (e && gpApplyEntry(e.half, e.mid, e.entry, msg.serverNow)) changed = true;
      }
      gpAfterRemote(changed);
      gpFlush();
    } else if (msg.type === 'gp') {
      if (msg.day !== state.day) return;
      gpAfterRemote(gpApplyEntry(msg.half, msg.mid, msg.entry, msg.serverNow));
    } else if (msg.type === 'gp-error') {
      if (msg.entry && msg.day === state.day) {
        gpAfterRemote(gpApplyEntry(msg.half, msg.mid, msg.entry, msg.serverNow));
      }
      if (msg.error === 'rate' && typeof toast === 'function') toast('進度更新太頻繁，請稍等一下');
    }
  };
  ws.onclose = () => {
    if (gpWs === ws) gpWs = null;
    gpSubDay = '';
    if (!gpReady()) { gpSetStatus('off'); return; }
    gpSetStatus('offline');
    gpScheduleRetry();
  };
  ws.onerror = () => { try { ws.close(); } catch { /* ignore */ } };
}

/* v132: re-send (unchanged) the 台 this phone set while they count, every ~2 min.
   Same number/time/speed, so the server ignores it unless it lost it; no new broadcasts. */
function gpResendRunning() {
  if (!gpWs || gpWs.readyState !== 1 || gpSubDay !== state.day) return;
  const day = state.day;
  const now = Date.now();
  gpEachLocal((half, mid) => {
    const key = gpKey(day, half, mid);
    if (!gpOwn[key]) return;
    if (now - (gpResentAt[key] || 0) < GP_RESEND_MS) return;
    if (typeof isAutoRunning === 'function' && !isAutoRunning(mid, half)) return;
    const a = gpAnchorOf(half, mid);
    if (!a || a.cleared || a.paused) return;
    gpResentAt[key] = now;
    gpSend({ type: 'gp-set', gpId: gpEnsureId(), day, half, mid, anchor: a, ts: gpOwn[key], clientNow: gpNow(), resend: 1 });
  });
}

function gpSubscribe() {
  if (!state) return;
  if (gpSubDay && gpSubDay !== state.day) gpSeedKnown();
  gpSend({ type: 'gp-sub', day: state.day, gpId: gpEnsureId() });
}

let gpBackoffN = 0;
function gpScheduleRetry(ms) {
  clearTimeout(gpRetry);
  // v158: 3 s, 6 s, 12 s … up to 30 s, with a random part (reset when connected).
  const base = ms || Math.min(30000, 3000 * Math.pow(2, gpBackoffN));
  gpBackoffN = Math.min(gpBackoffN + 1, 6);
  gpRetry = setTimeout(() => { gpRetry = null; gpConnect(); }, Math.round(base * (0.7 + Math.random() * 0.6)));
}

function gpDisconnect() {
  clearTimeout(gpRetry);
  gpRetry = null;
  const ws = gpWs;
  gpWs = null;
  gpSubDay = '';
  if (ws) {
    try { ws.onclose = null; ws.onmessage = null; ws.onerror = null; ws.close(); } catch { /* ignore */ }
  }
  gpSetStatus('off');
}

function setGlobalProgressOn(on) {
  state.globalProgress = !!on;
  if (on) {
    gpSeedKnown();
    gpConnect();
  } else {
    gpDisconnect();
  }
}

function onAuctionDayChanged() {
  if (!state) return;
  const pending = gpPendingMap();
  for (const k of Object.keys(pending)) delete pending[k];
  gpSeedKnown();
  gpSubDay = '';
  if (gpReady()) gpSubscribe();
}

function initGlobalProgress() {
  if (!state) return;
  gpEnsureId();
  gpSeedKnown();
  gpBooted = true;
  window.addEventListener('online', () => gpConnect());
  window.addEventListener('offline', () => gpSetStatus('offline'));
  document.addEventListener('visibilitychange', () => { if (!document.hidden) gpConnect(); });
  setInterval(() => {
    if (!gpReady()) return;
    if (document.hidden && gpWs && gpWs.readyState === 1) return; // v114: quiet in the background; visibilitychange reconnects

    if (gpWs && gpWs.readyState === 1) {
      if (gpSubDay !== state.day) gpSubscribe();
      else if (Object.keys(gpPendingMap()).length) gpFlush();
      gpTick = (gpTick + 1) % 8;
      if (!gpTick) gpSend({ type: 'gp-ping' });
      gpResendRunning();
      return;
    }
    if (!gpRetry) gpConnect(); // v158: a retry is already waiting (backoff)
  }, 3000);
  gpConnect();
}

if (typeof window !== 'undefined') {
  window.__gp = {
    status: () => gpStatus,
    day: () => gpSubDay,
    pending: () => Object.assign({}, gpPendingMap()),
    own: () => Object.assign({}, gpOwn),
    resendNow: () => { gpResentAt = {}; gpResendRunning(); }
  };
}
