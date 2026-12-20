/* Two-person realtime sync client for 拍賣標貨助手 */
'use strict';

const SYNC_URL = (function () {
  try {
    const host = location.hostname;
    if (host === '127.0.0.1' || host === 'localhost') return 'http://127.0.0.1:8787';
  } catch { /* ignore */ }
  return 'https://auction-bid-sync.onrender.com';
})();

let syncWs = null;
let syncStatus = 'off'; // off | connecting | online | offline | syncing | pending
let syncTimer = null;
let syncPingTimer = null;
let syncNeedJoin = false;
let syncSeq = 0;          // v112: id of the ops batch waiting for its ack
let syncSentSeq = 0;
let syncLastRemoteAt = 0; // last time another phone's change reached this phone
let syncServerVersion = '';
let syncReconciledAt = 0;
let syncApplying = false;
let syncSentCount = 0;
let syncConnecting = false;
let lastShared = null;
let remoteFlash = {};
let pendingJoinCode = '';
let lastSyncError = '';
let shownJoinRequestId = '';
/* v146: why this phone is not in sync, in plain words, for 設定 → 同步檢查. */
let syncLastProblem = '';   // last thing that went wrong (kept until the phone is back in sync)
let syncLastProblemAt = 0;
function noteSyncProblem(text) {
  syncLastProblem = text;
  syncLastProblemAt = Date.now();
}
/* v107 liveness: a phone that slept or switched Wi-Fi/4G can keep a socket that
   still says OPEN but never delivers anything. Track the last frame we got and
   probe/replace silent sockets, so the other phone's entries keep arriving. */
let syncLastRxAt = 0;       // last frame from the server on the current socket
let syncLastOkAt = 0;       // last time we were confirmed in sync (hello / ack / ops / pong)
let syncProbeTimer = null;
let syncHiddenAt = 0;
let syncTickTimer = null;
/* v176 (Frank 12/20, fix 2): ping every 15 s instead of 5 s to save battery / radio wake-ups.
   Still under SYNC_SILENT_MS (20 s): one missed pong reconnects on the next 3 s check, as before
   a dead socket was caught within ~20 s. 20 s would race the silent check. */
const SYNC_PING_MS = 15000;
const SYNC_SILENT_MS = 20000;
const SYNC_PROBE_MS = 2000;
const SYNC_CHUNK_OPS = 120;
const SYNC_CHUNK_BYTES = 180 * 1024;

function syncBase() {
  return SYNC_URL.replace(/\/$/, '');
}
function syncWsUrl() {
  return syncBase().replace(/^http/, 'ws') + '/ws';
}

function isSyncSecret(code) {
  return /^[A-Za-z0-9_-]{22,64}$/.test(String(code || ''));
}
function isLegacyRoom(code) {
  return /^\d{6}$/.test(String(code || ''));
}
function normalizeInvite(raw) {
  let s = String(raw || '').trim();
  try {
    if (/^https?:\/\//i.test(s) || /[?&]room=/.test(s) || /#join=/.test(s)) {
      const u = new URL(s, location.origin || 'https://auction-bid-app.onrender.com');
      // v159: new invites carry the secret after # (never sent to any server); old ?room= links still work.
      const h = new URLSearchParams(String(u.hash || '').replace(/^#/, ''));
      if (h.get('join')) s = h.get('join');
      else if (u.searchParams.get('room')) s = u.searchParams.get('room');
    }
  } catch { /* ignore */ }
  return s.replace(/\s+/g, '');
}

const SYNC_NAME_MAX = 20;

function normalizeSyncName(raw) {
  let s = String(raw == null ? '' : raw).replace(/[\u0000-\u001F\u007F]/g, '').trim().replace(/\s+/g, ' ');
  if ([...s].length > SYNC_NAME_MAX) s = [...s].slice(0, SYNC_NAME_MAX).join('').trim();
  return s;
}

function currentSyncName() {
  return normalizeSyncName(state && state.syncDisplayName);
}

function devicePublicName(d) {
  const n = normalizeSyncName(d && d.name);
  if (n) return d && d.isMe ? n + '（這支手機）' : n;
  return d && d.isMe ? '這支手機' : '另一支手機';
}

function openSyncNamePrompt(opts) {
  opts = opts || {};
  modal = {
    type: 'sync-name',
    reason: opts.reason || 'join',
    pendingCode: opts.code || '',
    value: currentSyncName() || '',
    canSkip: opts.reason === 'existing',
    title: opts.reason === 'create' ? '建立房間前，請先留下你的名稱' : (opts.reason === 'existing' ? '請先設定你的名稱' : '加入前請輸入你的名稱'),
    body: opts.reason === 'existing'
      ? '這樣房間裡的人才能認出是誰。名稱只在同一個房間裡顯示。'
      : '請輸入你自己的名稱，讓對方知道是誰加入。最多 20 個字。'
  };
  if (typeof render === 'function') render();
  requestAnimationFrame(() => {
    const el = document.getElementById('sync-name-input');
    if (el) {
      try { el.focus(); if (el.value) el.select(); } catch { /* ignore */ }
    }
  });
}

function renderSyncNameModal() {
  if (!modal || modal.type !== 'sync-name') return '';
  const skip = modal.canSkip
    ? `<button type="button" class="btn" data-act="sync-name-skip">稍後</button>`
    : `<button type="button" class="btn" data-act="sync-name-cancel">取消</button>`;
  const okLabel = modal.reason === 'create' ? '建立房間' : (modal.reason === 'existing' ? '儲存名稱' : '加入');
  return `<div class="overlay center">
    <div class="sheet sync-name-sheet" data-stop="1">
      <h3>${escapeHtml(modal.title || '請輸入你的名稱')}</h3>
      <p>${escapeHtml(modal.body || '')}</p>
      <label class="sync-name-label" for="sync-name-input">我的名稱</label>
      <input id="sync-name-input" class="sync-name-input" maxlength="20" autocomplete="name" enterkeyhint="done" value="${escapeHtml(modal.value || '')}" data-act="sync-name-input" placeholder="例如：小美" />
      <div class="sheet-actions">
        ${skip}
        <button type="button" class="btn primary" data-act="sync-name-ok">${okLabel}</button>
      </div>
    </div>
  </div>`;
}

function maybePromptMissingName() {
  if (!state || !state.syncRoom || isLegacyRoom(state.syncRoom) || state.syncPending) return;
  if (currentSyncName()) return;
  if (state.syncNamePrompted) return;
  if (modal) return;
  state.syncNamePrompted = true;
  persistSyncState();
  openSyncNamePrompt({ reason: 'existing' });
}

async function saveSyncDisplayName(raw, opts) {
  opts = opts || {};
  const name = normalizeSyncName(raw);
  if (!name) {
    toast('請先輸入你的名稱');
    return false;
  }
  state.syncDisplayName = name;
  state.syncNamePrompted = true;
  persistSyncState();
  if (state.syncRoom && isSyncSecret(state.syncRoom) && state.syncDeviceToken && !opts.skipServer) {
    try {
      const res = await fetch(syncBase() + '/api/rooms/profile', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          code: state.syncRoom,
          deviceId: state.syncDeviceId,
          deviceToken: state.syncDeviceToken,
          name
        }),
        signal: AbortSignal.timeout(15000)
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) applyMembership(data);
    } catch { /* keep local name even if the server is waking */ }
  }
  return true;
}

function submitSyncNamePrompt() {
  if (!modal || modal.type !== 'sync-name') return;
  const el = document.getElementById('sync-name-input');
  const raw = el ? el.value : modal.value;
  const name = normalizeSyncName(raw);
  if (!name) {
    toast('請先輸入你的名稱');
    return;
  }
  const reason = modal.reason;
  const code = modal.pendingCode;
  modal = null;
  saveSyncDisplayName(name, { skipServer: reason === 'join' || reason === 'create' }).then((ok) => {
    if (!ok) return;
    if (reason === 'create') createSyncRoom();
    else if (reason === 'join') joinSyncRoom(code || pendingJoinCode, { hasName: true });
    else {
      toast('已儲存名稱 ' + name);
      if (typeof render === 'function') render();
    }
  });
}

function ensurePeerId() {
  if (!state) return 'x';
  if (state.peerId && String(state.peerId).length >= 6) return state.peerId;
  state.peerId = Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
  return state.peerId;
}

function ensureDeviceId() {
  if (!state) return 'x';
  if (state.syncDeviceId && /^[A-Za-z0-9_-]{8,64}$/.test(state.syncDeviceId)) return state.syncDeviceId;
  const seed = (ensurePeerId() + Math.random().toString(36).slice(2, 10)).replace(/[^A-Za-z0-9_-]/g, '');
  state.syncDeviceId = (seed + 'xxxxxxxx').slice(0, 16);
  return state.syncDeviceId;
}

/* v107: what this phone had already shared (or queued) when the App opened.
   Without it the first save after a reload re-sent every row and stamped every
   setting as brand new, which could overwrite the other phone's newer values. */
function captureSyncBaseline() {
  if (!state || !state.syncRoom || typeof BidSyncCore === 'undefined') return;
  try { lastShared = sharedSlice(); } catch { lastShared = null; }
  syncLastOkAt = Number(state.syncLastOkAt) || 0;
}

function sharedSlice() {
  return {
    lots: (state.lots || []).map((l) => Object.assign({}, l)),
    planItems: (state.planItems || []).map((p) => Object.assign({}, p)),
    kv: BidSyncCore.kvFromState(state)
  };
}

function currentStatus() {
  if (!state || !state.syncRoom) return 'off';
  if (isLegacyRoom(state.syncRoom)) return 'offline';
  if (state.syncPending) return 'pending';
  if (!navigator.onLine) return 'offline';
  if (syncStatus === 'connecting') return 'connecting';
  // v136: never say 已同步 on a socket that is closed or has gone silent.
  if (!syncSocketAlive() || syncSocketStale()) return 'offline';
  if ((state.syncQueue || []).length) return 'syncing';
  return syncStatus;
}

function syncAgoText() {
  if (!syncLastOkAt) return '';
  const sec = Math.max(0, Math.round((Date.now() - syncLastOkAt) / 1000));
  if (sec < 10) return '剛剛';
  if (sec < 60) return sec + ' 秒前';
  const min = Math.floor(sec / 60);
  if (min < 60) return min + ' 分前';
  try {
    const d = new Date(syncLastOkAt);
    return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
  } catch { return ''; }
}

/* v114: browser network errors are English ("Failed to fetch", "Load failed").
   Say in plain Chinese what is going on. */
function friendlySyncError(err, fallback) {
  const msg = String((err && err.message) || '');
  const name = String((err && err.name) || '');
  if (typeof navigator !== 'undefined' && navigator.onLine === false) return '沒有網路，請確認有訊號再試';
  if (name === 'TimeoutError' || name === 'AbortError' || /timeout|timed out|aborted/i.test(msg)) {
    return '同步伺服器沒回應（可能在睡覺，約 1 分鐘會醒），請等一下再按一次';
  }
  if (/failed to fetch|load failed|networkerror|network request failed|network error|fetch/i.test(msg)) {
    return '連不上同步伺服器（可能在睡覺，約 1 分鐘會醒），請等一下再按一次';
  }
  if (msg && /[\u4e00-\u9fff]/.test(msg)) return msg;
  return fallback;
}

function syncShortLabel() {
  const s = currentStatus();
  if (s === 'online') return '同步';
  if (s === 'connecting' || s === 'syncing') return '連線';
  if (s === 'pending') return '等待';
  if (s === 'off') return '';
  return '離線';
}

function syncDetailLabel() {
  const base = syncStatusLabel();
  const ago = syncAgoText();
  return ago ? base + '・最後同步 ' + ago : base;
}

function syncStatusLabel() {
  const s = currentStatus();
  if (s === 'online') return '已同步';
  if (s === 'connecting') return '連線中';
  if (s === 'syncing') return '同步中';
  if (s === 'pending') return '等待核准';
  if (s === 'offline') return '離線';
  if (s === 'off') return '';
  return '離線';
}

let syncPillCompact = false;

/* Show the word next to the dot only when the 場次 switch still fits. */
function fitSyncPill(el) {
  if (!el || el.hidden) return;
  const hs = document.querySelector('.header .half-switch');
  if (!hs) return;
  const clips = () => [...hs.querySelectorAll('button')].some((b) => b.scrollWidth > b.clientWidth + 0.5);
  el.classList.remove('compact');
  let compact = clips();
  if (compact) el.classList.add('compact');
  syncPillCompact = compact;
}

/* v176 (fix 2): the 3 s tick repainted the sync dot and re-measured the 場次 switch
   (fitSyncPill) every time even when nothing changed. Remember what was painted and skip
   all DOM writes / layout reads while it is the same. A new pill element (header re-rendered),
   a changed status / text / detail, or another viewport width still repaints. */
let syncDotPainted = null;
let syncDotPaints = 0;
let syncDotSkips = 0;
function syncDotSame(a, b) {
  if (!a || !b) return false;
  for (const k in b) if (a[k] !== b[k]) return false;
  return true;
}
function paintSyncDot(el) {
  if (!el) return;
  const label = syncDetailLabel();
  const det = document.getElementById('sync-detail-status');
  const key = {
    el, det,
    status: currentStatus(),
    label,
    short: syncShortLabel(),
    hidden: !state.syncRoom,
    w: window.innerWidth,
    h: window.innerHeight,
    compact: syncPillCompact,
    kids: !!(el.querySelector('i') && el.querySelector('b')),
  };
  if (syncDotSame(syncDotPainted, key)) { syncDotSkips++; return; }
  if (!det && syncDotPainted && syncDotPainted.el === el) {
    // Only the 「最後同步 N 秒前」 wording changed and 設定 is closed (nothing visible
    // changes): no DOM writes at all and no fitSyncPill layout measurement. The
    // accessible label catches up on the next real repaint.
    const vis = Object.assign({}, key, { label: syncDotPainted.label });
    if (syncDotSame(syncDotPainted, vis)) {
      syncDotSkips++;
      return;
    }
  }
  el.className = 'sync-dot ' + currentStatus() + (syncPillCompact ? ' compact' : '');
  el.hidden = !state.syncRoom;
  el.setAttribute('aria-label', label);
  el.title = label;
  let i = el.querySelector('i');
  let b = el.querySelector('b');
  if (!i || !b) { el.innerHTML = '<i></i><b></b>'; b = el.querySelector('b'); }
  const t = syncShortLabel();
  if (b.textContent !== t) b.textContent = t;
  fitSyncPill(el);
  if (det) {
    det.className = 'sync-pill ' + currentStatus();
    det.textContent = label;
  }
  key.compact = syncPillCompact;
  key.kids = !!(el.querySelector('i') && el.querySelector('b'));
  syncDotPainted = key;
  syncDotPaints++;
}

function setSyncStatus(s) {
  if (syncStatus !== s) syncStatus = s;
  paintSyncDot(document.getElementById('sync-pill'));
}

function markSyncOk() {
  syncLastOkAt = Date.now();
  try { state.syncLastOkAt = syncLastOkAt; } catch { /* ignore */ }
}

/* Lamport-style clock: never stamp a local edit older than anything we have
   already seen from the room, so a phone whose clock runs a few minutes slow
   still wins with its newer edit instead of being silently ignored. */
function syncNow() {
  const seen = Number(state && state.syncClockSeen) || 0;
  return Math.max(Date.now(), seen + 1);
}

function noteSeenTs(ts) {
  const n = Number(ts) || 0;
  if (!state || !n || n > Date.now() + 7 * 24 * 3600 * 1000) return;
  if (n > (Number(state.syncClockSeen) || 0)) state.syncClockSeen = n;
}

function noteSeenOps(ops) {
  for (const op of ops || []) {
    if (!op) continue;
    noteSeenTs(op.ts);
    if (op.payload) {
      noteSeenTs(op.payload.updatedAt);
      const ft = op.payload.fieldTs;
      if (ft && typeof ft === 'object') for (const k of Object.keys(ft)) noteSeenTs(ft[k]);
    }
  }
}

function noteSeenSnapshot(snap) {
  if (!snap) return;
  noteSeenTs(snap.rev);
  for (const l of Object.values(snap.lots || {})) noteSeenTs(l && l.updatedAt);
  for (const p of Object.values(snap.planItems || {})) noteSeenTs(p && p.updatedAt);
  for (const e of Object.values(snap.kv || {})) noteSeenTs(e && e.ts);
}

function syncKvTsFromSnap(kv) {
  if (!kv || !state) return;
  if (!state.syncKvTs || typeof state.syncKvTs !== 'object') state.syncKvTs = {};
  for (const key of Object.keys(kv)) {
    const t = Number(kv[key] && kv[key].ts) || 0;
    if (t > (Number(state.syncKvTs[key]) || 0)) state.syncKvTs[key] = t;
  }
}

/* Merge queued ops so a long offline stretch doesn't grow into a message the
   server refuses: keep only the newest upsert per row and newest kv per key. */
function compactSyncQueue(q) {
  if (!Array.isArray(q) || q.length < 2) return q || [];
  const lastIdx = {};
  q.forEach((op, i) => {
    if (!op) return;
    let k = '';
    if (op.kind === 'kv') k = 'kv:' + op.key;
    else if (op.kind === 'lot-upsert' || op.kind === 'lot-delete') k = 'lot:' + (op.id || (op.payload && op.payload.id));
    else if (op.kind === 'plan-upsert' || op.kind === 'plan-delete') k = 'plan:' + (op.id || (op.payload && op.payload.id));
    if (k) lastIdx[k] = i;
  });
  return q.filter((op, i) => {
    if (!op) return false;
    let k = '';
    if (op.kind === 'kv') k = 'kv:' + op.key;
    else if (op.kind === 'lot-upsert' || op.kind === 'lot-delete') k = 'lot:' + (op.id || (op.payload && op.payload.id));
    else if (op.kind === 'plan-upsert' || op.kind === 'plan-delete') k = 'plan:' + (op.id || (op.payload && op.payload.id));
    // A kv blob is a whole value, so the last one is enough. Row upserts carry
    // the full row with per-field stamps, so the last one also covers earlier ones.
    return !k || lastIdx[k] === i;
  });
}

function utf8Len(str) {
  // v112: count real bytes (a Chinese character is 3 bytes on the wire), so a batch
  // never goes over the server's frame limit.
  try { return new Blob([str]).size; } catch { return str.length * 3; }
}

/* v113: which kind of phone this is, shown next to its version in 同步檢查. */
function syncPlatform() {
  try {
    const ua = navigator.userAgent || '';
    const iPadOS = /Macintosh/.test(ua) && navigator.maxTouchPoints > 1;
    let os = /iPhone|iPod/.test(ua) ? 'iPhone' : (/iPad/.test(ua) || iPadOS) ? 'iPad' : /Android/.test(ua) ? 'Android' : /Windows|Macintosh|Linux/.test(ua) ? '電腦' : '其他';
    const m = /OS (\d+)[_.](\d+)/.exec(ua);
    if ((os === 'iPhone' || os === 'iPad') && m) os += ' iOS ' + m[1] + '.' + m[2];
    const a = /Android (\d+)/.exec(ua);
    if (os === 'Android' && a) os += ' ' + a[1];
    const standalone = (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) || navigator.standalone === true;
    return os + (standalone ? ' · 主畫面App' : ' · 瀏覽器');
  } catch { return ''; }
}

function syncAppVersion() {
  return typeof APP_VERSION === 'string' ? APP_VERSION : '';
}

function nextSyncChunk(q) {
  const out = [];
  let bytes = 0;
  for (const op of q) {
    const n = utf8Len(JSON.stringify(op));
    if (out.length && (out.length >= SYNC_CHUNK_OPS || bytes + n > SYNC_CHUNK_BYTES)) break;
    out.push(op);
    bytes += n;
  }
  return out;
}

function syncSocketAlive() {
  return !!(syncWs && syncWs.readyState === 1 && syncWs._authed);
}

/* v136: an iPhone home-screen app can keep a socket that looks open (readyState 1) after
   being locked; it is only trusted if the server spoke on it recently. While visible the
   ping/pong runs every 5 s, so a healthy socket is never stale. */
/* v176: was 9000 with a 5 s ping. With a 15 s ping a healthy socket can be up to ~15 s
   without a frame, so 「verified」 must cover one ping + margin, else coming back to the App
   would replace a healthy socket. Kept below SYNC_SILENT_MS (20 s). */
const SYNC_VERIFIED_MS = 18000;
const SYNC_STALE_MS = SYNC_SILENT_MS + 5000;
const SYNC_RECONNECT_MIN_MS = 2500;
let syncLastFreshAt = 0;
function syncSocketVerified() {
  return syncSocketAlive() && Date.now() - (syncWs._lastRx || 0) < SYNC_VERIFIED_MS;
}
function syncSocketStale() {
  return !!(syncWs && syncWs._authed && Date.now() - (syncWs._lastRx || syncWs._openedAt || 0) > SYNC_STALE_MS);
}

function forceReconnect(why) {
  closeSyncSocket();
  if (!state || !state.syncRoom || isLegacyRoom(state.syncRoom)) return;
  setSyncStatus('connecting');
  connectSync();
}

/* Ask the server for a pong; if nothing comes back quickly the socket is dead. */
function probeSync(timeoutMs) {
  if (syncProbeTimer && syncWs && syncWs._probeWs === syncWs) return; // one probe at a time
  clearTimeout(syncProbeTimer);
  syncProbeTimer = null;
  if (!state || !state.syncRoom || isLegacyRoom(state.syncRoom) || !state.syncDeviceToken) return;
  if (!navigator.onLine) { setSyncStatus('offline'); return; }
  if (!syncSocketAlive()) { connectSync(); return; }
  const ws = syncWs;
  const sentAt = Date.now();
  try {
    ws.send(JSON.stringify({ type: 'ping', deviceId: state.syncDeviceId, token: state.syncDeviceToken }));
  } catch {
    forceReconnect('send');
    return;
  }
  ws._probeWs = ws;
  syncProbeTimer = setTimeout(() => {
    syncProbeTimer = null;
    ws._probeWs = null;
    if (syncWs !== ws) return;
    if ((ws._lastRx || 0) < sentAt) forceReconnect('probe');
  }, timeoutMs || SYNC_PROBE_MS);
}

/* Coming back from the background / screen-off / network change. */
function onSyncResume() {
  if (!state || !state.syncRoom || isLegacyRoom(state.syncRoom) || !state.syncDeviceToken) return;
  const away = syncHiddenAt ? Date.now() - syncHiddenAt : 0;
  syncHiddenAt = 0;
  /* v136: visible / pageshow / focus / online / resume all land here, often together.
     A socket the server spoke on a moment ago is kept (no flicker). Anything else gets a
     fresh socket right away instead of waiting on a probe of a possibly frozen one, but at
     most once per SYNC_RECONNECT_MIN_MS so the burst of events does not start a storm. */
  const fresh = syncWs && Date.now() - (syncWs._openedAt || 0) < SYNC_RECONNECT_MIN_MS;
  if (fresh) return;
  if (!syncSocketVerified()) {
    if (Date.now() - syncLastFreshAt < SYNC_RECONNECT_MIN_MS) return;
    syncLastFreshAt = Date.now();
    forceReconnect('resume');
    return;
  }
  if (!syncSocketAlive()) {
    if (syncWs && syncWs.readyState === 1 && Date.now() - (syncWs._openedAt || 0) > 3000) closeSyncSocket();
    connectSync();
    return;
  }
  // Away long enough for the network to have dropped us: start a fresh socket.
  // The hello snapshot brings in everything the other phone entered meanwhile.
  if (away > 15000) { forceReconnect('resume'); return; }
  probeSync(SYNC_PROBE_MS);
}

function writeStampsToState(next) {
  const nextLots = BidSyncCore.lotsToMap(next.lots);
  for (const lot of state.lots || []) {
    const n = nextLots[lot.id];
    if (!n) continue;
    if (n.fieldTs) lot.fieldTs = n.fieldTs;
    if (n.updatedAt) lot.updatedAt = n.updatedAt;
    if (n.updatedBy) lot.updatedBy = n.updatedBy;
  }
  const nextPlans = BidSyncCore.plansToMap(next.planItems);
  for (const p of state.planItems || []) {
    const n = nextPlans[p.id];
    if (!n) continue;
    if (n.fieldTs) p.fieldTs = n.fieldTs;
    if (n.updatedAt) p.updatedAt = n.updatedAt;
    if (n.updatedBy) p.updatedBy = n.updatedBy;
  }
}

function persistSyncState() {
  if (typeof writeStateSoon === 'function') writeStateSoon();
  else if (!window.__wipingPhone) { try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch { /* ignore */ } }
}

function applyMembership(data) {
  if (!data) return;
  if (data.code) state.syncRoom = data.code;
  if (data.label) state.syncLabel = data.label;
  if (data.deviceId) state.syncDeviceId = data.deviceId;
  if (data.deviceToken) state.syncDeviceToken = data.deviceToken;
  if (data.restoreToken) state.syncRestoreToken = data.restoreToken;
  if (data.role) state.syncRole = data.role;
  if (data.status === 'pending') state.syncPending = true;
  else if (data.status === 'approved' || data.role) state.syncPending = false;
  if (Array.isArray(data.devices)) state.syncDevices = data.devices;
  if (Array.isArray(data.pending)) state.syncJoinRequests = data.pending;
}

function clearMembership() {
  state.syncRoom = '';
  state.syncLabel = '';
  state.syncDeviceToken = '';
  state.syncRestoreToken = '';
  state.syncRole = '';
  state.syncPending = false;
  state.syncDevices = [];
  state.syncJoinRequests = [];
  state.syncQueue = [];
  lastShared = null;
  syncSentCount = 0;
  shownJoinRequestId = '';
}

/* v109: diffState compares every field of every lot with JSON.stringify, which on
   a day with thousands of saved lots cost ~25 ms (phone speed) on every tap. Lots
   and plan rows that did not change at all are taken out of both sides first
   (a === b is checked before the old JSON compare), so the result is the same
   op list, found by looking at only the few rows that did change. */
function sameFieldValues(a, b, fields) {
  for (const f of fields) {
    const x = a[f];
    const y = b[f];
    if (x === y) continue;
    if (JSON.stringify(x) !== JSON.stringify(y)) return false;
  }
  return true;
}
function slimList(prevList, nextList, fields) {
  const byId = new Map();
  for (const it of prevList || []) {
    if (it && it.id) byId.set(it.id, it);
  }
  const same = new Set();
  const nextOut = [];
  for (const it of nextList || []) {
    if (!it || !it.id) { nextOut.push(it); continue; }
    const a = byId.get(it.id);
    if (a && sameFieldValues(a, it, fields)) same.add(it.id);
    else nextOut.push(it);
  }
  const prevOut = (prevList || []).filter((it) => !(it && it.id && same.has(it.id)));
  return { prev: prevOut, next: nextOut };
}
function slimForDiff(prev, next) {
  if (!BidSyncCore.LOT_FIELDS || !BidSyncCore.PLAN_FIELDS) return { prev, next };
  const lots = slimList(prev.lots, next.lots, BidSyncCore.LOT_FIELDS);
  const plans = slimList(prev.planItems, next.planItems, BidSyncCore.PLAN_FIELDS);
  return {
    prev: Object.assign({}, prev, { lots: lots.prev, planItems: plans.prev }),
    next: Object.assign({}, next, { lots: lots.next, planItems: plans.next })
  };
}

function onLocalStateSaved() {
  if (syncApplying || !state || !state.syncRoom || state.syncPending) return;
  if (isLegacyRoom(state.syncRoom)) return;
  if (typeof BidSyncCore === 'undefined') return;
  const now = syncNow();
  if (!state.syncKvTs) state.syncKvTs = {};
  const prev = lastShared || { lots: [], planItems: [], kv: {} };
  const next = sharedSlice();
  for (const key of Object.keys(next.kv)) {
    if (JSON.stringify(prev.kv ? prev.kv[key] : undefined) !== JSON.stringify(next.kv[key])) {
      state.syncKvTs[key] = now;
    }
  }
  next.kv = BidSyncCore.kvFromState(state);
  const slim = slimForDiff(prev, next);
  const ops = BidSyncCore.diffState(slim.prev, slim.next, ensurePeerId(), now);
  writeStampsToState(next);
  if (!state.syncTombstones || typeof state.syncTombstones !== 'object') {
    state.syncTombstones = { lots: {}, plan: {} };
  }
  if (!state.syncTombstones.lots || typeof state.syncTombstones.lots !== 'object') state.syncTombstones.lots = {};
  if (!state.syncTombstones.plan || typeof state.syncTombstones.plan !== 'object') state.syncTombstones.plan = {};
  for (const op of ops) {
    if (op && op.kind === 'lot-delete' && op.id) state.syncTombstones.lots[op.id] = op.ts;
    if (op && op.kind === 'plan-delete' && op.id) state.syncTombstones.plan[op.id] = op.ts;
  }
  lastShared = sharedSlice();
  if (!ops.length) return;
  if (!Array.isArray(state.syncQueue)) state.syncQueue = [];
  state.syncQueue.push.apply(state.syncQueue, ops);
  noteSeenTs(now);
  if (!syncSentCount) state.syncQueue = compactSyncQueue(state.syncQueue);
  persistSyncState();
  flushSync();
}

function flushSync() {
  if (!state || !state.syncRoom || state.syncPending) return;
  if (isLegacyRoom(state.syncRoom) || !state.syncDeviceToken) return;
  if (!navigator.onLine) { setSyncStatus('offline'); return; }
  if (!syncWs || syncWs.readyState !== 1 || !syncWs._authed) {
    connectSync();
    return;
  }
  if (!syncSentCount) state.syncQueue = compactSyncQueue(state.syncQueue || []);
  const q = state.syncQueue || [];
  if (!q.length) { setSyncStatus('online'); return; }
  if (syncSentCount) {
    // An ack that never comes means the socket is dead; don't wait forever.
    if (syncWs._sentAt && Date.now() - syncWs._sentAt > 6000) forceReconnect('ack');
    return;
  }
  setSyncStatus('syncing');
  const chunk = nextSyncChunk(q);
  syncSentCount = chunk.length;
  syncSentSeq = ++syncSeq;
  syncWs._sentAt = Date.now();
  try {
    syncWs.send(JSON.stringify({
      type: 'ops',
      ops: chunk,
      seq: syncSentSeq,
      appVersion: syncAppVersion(),
      deviceId: state.syncDeviceId,
      token: state.syncDeviceToken
    }));
  } catch {
    syncSentCount = 0;
    syncSentSeq = 0;
    setSyncStatus('offline');
  }
}

function applySnapshot(snap, flash) {
  if (!snap || typeof BidSyncCore === 'undefined') return;
  syncApplying = true;
  try {
    const slice = BidSyncCore.stateSliceFromSnapshot(snap);
    state.lots = slice.lots;
    state.planItems = slice.planItems;
    if (slice.tombstones) state.syncTombstones = slice.tombstones;
    BidSyncCore.applyKvToState(state, snap.kv || {});
    if (typeof ensureAutoAnchors === "function") ensureAutoAnchors();
    if (flash && flash.length) {
      const now = Date.now();
      for (const id of flash) remoteFlash[id] = now + 2200;
    }
    lastShared = sharedSlice();
    persistSyncState();
  } finally {
    syncApplying = false;
  }
  if (typeof render === 'function') render();
}

/* v114: a teammate typing fast sends a batch every ~100 ms. Applying and repainting
   each one kept this phone busy ~74% of the time (taps felt slow during a burst).
   Collect what arrives in 150 ms and apply it in one go, one repaint. */
const REMOTE_BATCH_MS = 150;
let remoteBuf = null;
let remoteBufTimer = 0;
function queueRemoteOps(ops, flashes, from) {
  if (!ops || !ops.length) return;
  if (!remoteBuf) remoteBuf = { ops: [], flashes: [], from: '' };
  for (const op of ops) remoteBuf.ops.push(op);
  const foreign = from && from !== ensureDeviceId() && from !== ensurePeerId();
  if (foreign) {
    remoteBuf.from = from;
    if (Array.isArray(flashes)) for (const id of flashes) remoteBuf.flashes.push(id);
  }
  if (!remoteBufTimer) remoteBufTimer = setTimeout(flushRemoteOps, REMOTE_BATCH_MS);
}
function flushRemoteOps() {
  if (remoteBufTimer) { clearTimeout(remoteBufTimer); remoteBufTimer = 0; }
  const buf = remoteBuf;
  remoteBuf = null;
  if (!buf || !buf.ops.length) return;
  applyRemoteOps(buf.ops, buf.flashes.length ? buf.flashes : null, buf.from);
}

function applyRemoteOps(ops, flashes, from) {
  if (!ops || !ops.length || typeof BidSyncCore === 'undefined') return;
  syncApplying = true;
  let prevIdsForToast = null;
  let prevPlansForToast = null;
  try {
    noteSeenOps(ops);
    prevIdsForToast = new Set((state.lots || []).map((l) => l && l.id));
    prevPlansForToast = planToastMap(state.planItems);
    const snap = BidSyncCore.snapshotFromState(state);
    const result = BidSyncCore.applyOps(snap, ops);
    // Nothing in the batch changed our data (an echo or an old op): no need to
    // rebuild the lot list or repaint the screen.
    if (!result.applied) return;
    syncKvTsFromSnap(snap.kv);
    state.lots = BidSyncCore.mapToLots(snap.lots);
    state.planItems = BidSyncCore.mapToPlans(snap.planItems);
    state.syncTombstones = snap.tombstones;
    BidSyncCore.applyKvToState(state, snap.kv);
    if (typeof ensureAutoAnchors === "function") ensureAutoAnchors();
    const ids = (flashes && flashes.length) ? flashes : result.flashes;
    if (from && from !== ensureDeviceId() && from !== ensurePeerId() && ids && ids.length) {
      const now = Date.now();
      for (const id of ids) remoteFlash[id] = now + 2200;
    }
    lastShared = sharedSlice();
    persistSyncState();
  } finally {
    syncApplying = false;
  }
  if (typeof applyPlanProgressFromLots === 'function') {
    const ev = applyPlanProgressFromLots();
    if (ev && ev.length) {
      persistSyncState();
      if (typeof onLocalStateSaved === 'function') onLocalStateSaved();
      const msg = ev.map(formatPlanEvent).filter(Boolean)[0];
      if (msg && typeof toast === 'function') toast(msg);
    }
  }
  if (from && from !== ensureDeviceId() && from !== ensurePeerId() && prevIdsForToast) noteRemoteElsewhere(prevIdsForToast);
  if (from && from !== ensureDeviceId() && from !== ensurePeerId() && prevPlansForToast) notePlanChanges(prevPlansForToast, from);
  if (typeof render === 'function') render();
}

/* v136: tell this phone when a teammate adds / changes / deletes a 備註 row (live ops only;
   the hello snapshot / reconnect catch-up never toasts). A burst becomes one toast. */
const PLAN_TOAST_MS = 900;
let planToastBuf = null;
let planToastTimer = 0;
function planToastMap(list) {
  const m = new Map();
  for (const p of list || []) {
    if (p && p.id) m.set(p.id, { text: p.text, qty: typeof planQtyOf === 'function' ? planQtyOf(p) : (Number(p.qty) || 1), purpose: p.purpose || '', forDay: p.forDay || '' });
  }
  return m;
}
function syncNameOf(deviceId) {
  const d = (state.syncDevices || []).find((x) => x && x.deviceId === deviceId);
  const n = d ? normalizeSyncName(d.name) : '';
  return n || '隊友';
}
function notePlanChanges(prev, from) {
  const next = planToastMap(state.planItems);
  const ev = [];
  for (const [id, b] of next) {
    const a = prev.get(id);
    if (!a) ev.push({ k: 'add', p: b });
    else if (a.text !== b.text || a.qty !== b.qty || a.purpose !== b.purpose || a.forDay !== b.forDay) ev.push({ k: 'edit', p: b });
  }
  for (const [id, a] of prev) if (!next.has(id)) ev.push({ k: 'del', p: a });
  if (!ev.length) return;
  if (planToastBuf && planToastBuf.from !== from) flushPlanToast();
  if (!planToastBuf) planToastBuf = { from, ev: [] };
  planToastBuf.ev.push.apply(planToastBuf.ev, ev);
  clearTimeout(planToastTimer);
  planToastTimer = setTimeout(flushPlanToast, PLAN_TOAST_MS);
}
function planToastText(buf) {
  const who = syncNameOf(buf.from);
  const ev = buf.ev;
  if (ev.length === 1) {
    const e = ev[0];
    const label = e.p.text + (e.k === 'del' ? '' : ' ' + e.p.qty);
    if (e.k === 'add') return who + ' 新增備註：' + label;
    if (e.k === 'edit') return who + ' 改了備註：' + label;
    return who + ' 刪除備註：' + label;
  }
  const n = { add: 0, edit: 0, del: 0 };
  for (const e of ev) n[e.k] += 1;
  const parts = [];
  if (n.add) parts.push('新增 ' + n.add + ' 筆');
  if (n.edit) parts.push('改了 ' + n.edit + ' 筆');
  if (n.del) parts.push('刪除 ' + n.del + ' 筆');
  return who + ' 更新備註：' + parts.join('、');
}
function flushPlanToast() {
  clearTimeout(planToastTimer);
  planToastTimer = 0;
  const buf = planToastBuf;
  planToastBuf = null;
  if (!buf || !buf.ev.length || typeof toast !== 'function') return;
  toast(planToastText(buf));
}

/* v112: a teammate's new lot in another 場次 (or another day) is not on this screen;
   say so instead of letting it look like nothing came in. */
let elsewhereToastAt = 0;
function noteRemoteElsewhere(prevIds) {
  if (typeof toast !== 'function' || typeof halfLabel !== 'function') return;
  const fresh = (state.lots || []).filter((l) => l && !prevIds.has(l.id));
  if (!fresh.length) return;
  const otherHalf = {};
  let otherDay = '';
  for (const l of fresh) {
    if (l.day && l.day !== state.day) { otherDay = l.day; continue; }
    if (l.half && l.half !== state.currentHalf) otherHalf[l.half] = (otherHalf[l.half] || 0) + 1;
  }
  const now = Date.now();
  if (now - elsewhereToastAt < 4000) return;
  const halves = Object.keys(otherHalf);
  if (halves.length) {
    elsewhereToastAt = now;
    toast('隊友在' + halves.map((h) => halfLabel(h) + ' 抄了 ' + otherHalf[h] + ' 筆').join('、') + '（切到該場次看）');
  } else if (otherDay) {
    elsewhereToastAt = now;
    toast('隊友抄的是 ' + otherDay + ' 的號，和這支日期不同');
  }
}

function mergeSnapshotOnHello(incoming) {
  if (!incoming || typeof BidSyncCore === 'undefined') return;
  syncApplying = true;
  try {
    noteSeenSnapshot(incoming);
    const localSnap = BidSyncCore.snapshotFromState(state);
    const remoteOps = BidSyncCore.snapshotToOps(incoming);
    const { flashes } = BidSyncCore.applyOps(localSnap, remoteOps);
    if (state.syncQueue && state.syncQueue.length) {
      BidSyncCore.applyOps(localSnap, state.syncQueue);
    }
    syncKvTsFromSnap(localSnap.kv);
    state.lots = BidSyncCore.mapToLots(localSnap.lots);
    state.planItems = BidSyncCore.mapToPlans(localSnap.planItems);
    state.syncTombstones = localSnap.tombstones;
    BidSyncCore.applyKvToState(state, localSnap.kv);
    if (typeof ensureAutoAnchors === "function") ensureAutoAnchors();
    lastShared = sharedSlice();
    persistSyncState();
    if (flashes && flashes.length) {
      const now = Date.now();
      for (const id of flashes) remoteFlash[id] = now + 2200;
    }
  } finally {
    syncApplying = false;
  }
  if (typeof applyPlanProgressFromLots === 'function') {
    const ev = applyPlanProgressFromLots();
    if (ev && ev.length) {
      persistSyncState();
      if (typeof onLocalStateSaved === 'function') onLocalStateSaved();
    }
  }
  if (typeof render === 'function') render();
}

/* v112: after logging in, send the server everything this phone has that the
   server is missing or has older. Before v110 the big join upload did this on every
   connect; v110 dropped that upload, so a lot that once missed its live send stayed
   on one phone forever (各自抄各自的). Merging is per field by time, so this is safe
   to repeat. */
function syncRecordDiffers(a, b, fields) {
  if (!a || !b) return true;
  for (const f of fields) {
    const x = a[f];
    const y = b[f];
    if (x === y) continue;
    if ((x == null || x === '') && (y == null || y === '')) continue;
    if (JSON.stringify(x) !== JSON.stringify(y)) return true;
    if (JSON.stringify((a.fieldTs || {})[f]) !== JSON.stringify((b.fieldTs || {})[f])) return true;
  }
  return false;
}
function reconcileWithServer(incoming) {
  if (!incoming || typeof BidSyncCore === 'undefined' || !state || !state.syncRoom) return 0;
  const local = stampedSnapshot();
  const peer = ensurePeerId();
  const now = Date.now();
  const ops = [];
  const inLots = incoming.lots || {};
  const inPlans = incoming.planItems || {};
  const inTomb = incoming.tombstones || {};
  const inKv = incoming.kv || {};
  for (const [id, lot] of Object.entries(local.lots || {})) {
    if (!syncRecordDiffers(inLots[id], lot, BidSyncCore.LOT_FIELDS)) continue;
    ops.push({ kind: 'lot-upsert', ts: Number(lot.updatedAt) || now, peer: lot.updatedBy || peer, payload: lot });
  }
  for (const [id, item] of Object.entries(local.planItems || {})) {
    if (!syncRecordDiffers(inPlans[id], item, BidSyncCore.PLAN_FIELDS)) continue;
    ops.push({ kind: 'plan-upsert', ts: Number(item.updatedAt) || now, peer: item.updatedBy || peer, payload: item });
  }
  const lt = local.tombstones || {};
  for (const [id, ts] of Object.entries(lt.lots || {})) {
    if (inLots[id] && !(inTomb.lots || {})[id]) ops.push({ kind: 'lot-delete', ts: Number(ts) || now, peer, id });
  }
  for (const [id, ts] of Object.entries(lt.plan || {})) {
    if (inPlans[id] && !(inTomb.plan || {})[id]) ops.push({ kind: 'plan-delete', ts: Number(ts) || now, peer, id });
  }
  for (const [key, e] of Object.entries(local.kv || {})) {
    const r = inKv[key];
    if (!e) continue;
    if (!r || (Number(e.ts) || 0) > (Number(r.ts) || 0)) {
      ops.push({ kind: 'kv', ts: Number(e.ts) || now, peer: e.peer || peer, key, value: e.v });
    }
  }
  syncReconciledAt = now;
  if (!ops.length) return 0;
  if (!Array.isArray(state.syncQueue)) state.syncQueue = [];
  state.syncQueue.push.apply(state.syncQueue, ops);
  if (!syncSentCount) state.syncQueue = compactSyncQueue(state.syncQueue);
  persistSyncState();
  return ops.length;
}

async function ensureRoomOnServer() {
  if (!state || !state.syncRoom || isLegacyRoom(state.syncRoom)) return false;
  if (!state.syncDeviceId || !state.syncDeviceToken) return false;
  try {
    const res = await fetch(syncBase() + '/api/rooms/join', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        code: state.syncRoom,
        deviceId: state.syncDeviceId,
        deviceToken: state.syncDeviceToken,
        // v145: the ticket lets the server take this phone back (or rebuild the room)
        // after its record was wiped; label/name rebuild the room as it was.
        restoreToken: state.syncRestoreToken || undefined,
        label: state.syncLabel || undefined,
        name: currentSyncName() || undefined,
        appVersion: syncAppVersion(),
        snapshot: stampedSnapshot()
      }),
      signal: AbortSignal.timeout(8000)
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      applyMembership(data);
      persistSyncState();
      syncNeedJoin = false;
      if (data.status === 'pending') noteSyncProblem('等待房間建立者在他的手機上按「允許」');
      return true;
    }
    if (res.status === 429) {
      lastSyncError = data.error || '請稍後再試';
      noteSyncProblem('伺服器暫時擋住這支手機（試太多次），稍後會自動再試');
      return false;
    }
    noteSyncProblem('伺服器不讓這支手機回到房間（' + res.status + '）');
    // v145: any phone with a ticket may restore (was owner only: a wiped room stayed dead while the owner's phone was off).
    if (state.syncRestoreToken) {
      const cr = await fetch(syncBase() + '/api/rooms/restore', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          code: state.syncRoom,
          deviceId: state.syncDeviceId,
          deviceToken: state.syncDeviceToken,
          restoreToken: state.syncRestoreToken,
          label: state.syncLabel,
          name: currentSyncName() || undefined,
          snapshot: stampedSnapshot()
        }),
        signal: AbortSignal.timeout(8000)
      });
      const rd = await cr.json().catch(() => ({}));
      if (cr.ok) {
        applyMembership(rd);
        persistSyncState();
        syncNeedJoin = false;
        return true;
      }
    }
    return false;
  } catch (err) {
    noteSyncProblem(navigator.onLine === false ? '手機沒有網路' : '連不到同步伺服器（可能正在醒來，約 1 分鐘）');
    return false;
  }
}

function stampedSnapshot() {
  const snap = BidSyncCore.snapshotFromState(state);
  const now = Date.now();
  const peer = ensurePeerId();
  for (const lot of Object.values(snap.lots)) {
    if (!lot.updatedAt) BidSyncCore.stamp(lot, BidSyncCore.LOT_FIELDS, now, peer);
  }
  for (const p of Object.values(snap.planItems)) {
    if (!p.updatedAt) BidSyncCore.stamp(p, BidSyncCore.PLAN_FIELDS, now, peer);
  }
  for (const key of Object.keys(snap.kv)) {
    if (!snap.kv[key].ts) {
      snap.kv[key].ts = now;
      snap.kv[key].peer = peer;
    }
  }
  return snap;
}

function startSyncPing(ws) {
  clearInterval(syncPingTimer);
  syncPingTimer = setInterval(() => {
    if (!ws || ws.readyState !== 1) return;
    if (syncWs !== ws || !ws._authed) return;
    if (document.hidden) return;
    probeSync(SYNC_PROBE_MS + 1500);
  }, SYNC_PING_MS);
}

function connectSync() {
  if (!state || !state.syncRoom) return;
  if (isLegacyRoom(state.syncRoom)) { setSyncStatus('offline'); return; }
  if (!state.syncDeviceToken) return;
  if (!navigator.onLine) { setSyncStatus('offline'); return; }
  if (syncWs && syncWs.readyState === 1 && !syncWs._authed && Date.now() - (syncWs._openedAt || 0) > 5000) {
    // Opened but the server never answered our login: that socket is dead.
    closeSyncSocket();
  }
  if (syncWs && syncWs.readyState === 1) return;
  if (syncWs && syncWs.readyState === 0) {
    if (!syncWs._openedAt) syncWs._openedAt = Date.now();
    if (Date.now() - syncWs._openedAt < 4000) return;
    try { syncWs.close(); } catch { /* ignore */ }
    syncWs = null;
  }
  if (syncConnecting) return;
  setSyncStatus(state.syncPending ? 'pending' : 'connecting');
  /* v110: a phone that has already been in this room just logs in on the socket.
     The big "join" upload (the whole snapshot) is only needed when the server does
     not know this device (login refused) or the phone never connected; doing it on
     every connect made the dot sit on yellow while a large upload crawled or stalled. */
  if (state.syncLastOkAt && !syncNeedJoin && !state.syncPending) {
    openSyncSocket();
    return;
  }
  syncConnecting = true;
  ensureRoomOnServer().catch(() => false).finally(() => {
    syncConnecting = false;
    if (!state || !state.syncRoom || isLegacyRoom(state.syncRoom)) return;
    if (!navigator.onLine) { setSyncStatus('offline'); return; }
    if (syncWs && syncWs.readyState === 1) return;
    openSyncSocket();
  });
}

function openSyncSocket() {
  let ws;
  try {
    ws = new WebSocket(syncWsUrl());
  } catch (err) {
    setSyncStatus('offline');
    scheduleReconnect();
    return;
  }
  syncWs = ws;
  ws._openedAt = Date.now();
  ws._authed = false;
  syncSentCount = 0;
  syncSentSeq = 0;
  ws.onopen = () => {
    if (syncWs !== ws) return;
    startSyncPing(ws);
    try {
      ws.send(JSON.stringify({
        type: 'auth',
        code: state.syncRoom,
        deviceId: state.syncDeviceId,
        token: state.syncDeviceToken,
        appVersion: syncAppVersion(),
        platform: syncPlatform(),
        name: currentSyncName(),
        restoreToken: state.syncRestoreToken || undefined // v145: owner takes the room back after a rebuild
      }));
    } catch { /* ignore */ }
  };
  ws.onmessage = (ev) => {
    let msg;
    try { msg = JSON.parse(ev.data); } catch { return; }
    if (!msg) return;
    ws._lastRx = Date.now();
    if (syncWs === ws) syncLastRxAt = ws._lastRx;
    if (ws._probeWs === ws && syncProbeTimer) {
      // Any frame proves the socket is alive; the probe is answered.
      clearTimeout(syncProbeTimer);
      syncProbeTimer = null;
      ws._probeWs = null;
    }
    if (ws._authed && (msg.type === 'pong' || msg.type === 'ops' || msg.type === 'ack')) {
      markSyncOk();
      if (msg.type === 'pong') paintSyncDot(document.getElementById('sync-pill'));
    }
    if (msg.type === 'hello') {
      if (msg.status === 'pending') {
        noteSyncProblem('等待房間建立者在他的手機上按「允許」');
        state.syncPending = true;
        if (msg.label) state.syncLabel = msg.label;
        persistSyncState();
        setSyncStatus('pending');
        if (typeof render === 'function') render();
        return;
      }
      ws._authed = true;
      state.syncPending = false;
      lastSyncError = ''; // v145: a stale 無法加入 stayed in 設定 after the phone was back in sync
      syncLastProblem = '';
      syncBackoffN = 0; // v158: a good login resets the reconnect wait
      applyMembership({
        code: isSyncSecret(msg.code) ? msg.code : undefined, // v158: room moved to a new secret while this phone was away
        label: msg.label,
        role: msg.role,
        restoreToken: msg.restoreToken,
        status: 'approved',
        devices: msg.devices,
        pending: msg.pending
      });
      markSyncOk();
      persistSyncState();
      syncServerVersion = msg.serverVersion || '';
      maybeWarnOldPeer();
      if (msg.snapshot) {
        flushRemoteOps();
        mergeSnapshotOnHello(msg.snapshot);
        reconcileWithServer(msg.snapshot);
      } else if (typeof render === 'function') render();
      if (msg.pending && msg.pending.length && state.syncRole === 'owner') {
        maybePromptJoin(msg.pending[0]);
      }
      setSyncStatus((state.syncQueue || []).length ? 'syncing' : 'online');
      flushSync();
    } else if (msg.type === 'approved') {
      ws._authed = true;
      state.syncPending = false;
      lastSyncError = '';
      applyMembership({ code: isSyncSecret(msg.code) ? msg.code : undefined, label: msg.label, status: 'approved', role: msg.role || 'member', devices: msg.devices, restoreToken: msg.restoreToken });
      markSyncOk();
      persistSyncState();
      if (msg.snapshot) {
        flushRemoteOps();
        mergeSnapshotOnHello(msg.snapshot);
        reconcileWithServer(msg.snapshot);
      }
      toast('已加入房間' + (state.syncLabel ? ' ' + state.syncLabel : ''));
      setSyncStatus((state.syncQueue || []).length ? 'syncing' : 'online');
      flushSync();
    } else if (msg.type === 'ops') {
      if (msg.from && msg.from !== state.syncDeviceId) syncLastRemoteAt = Date.now();
      queueRemoteOps(msg.ops, msg.flashes, msg.from);
    } else if (msg.type === 'ack') {
      /* v112: only drop the batch this ack is for. The old code dropped the whole
         queue when an extra ack came in (e.g. a batch sent twice on login), so lots
         typed in that moment never reached the other phone. */
      if (msg.seq != null && msg.seq !== syncSentSeq) return;
      if (!syncSentCount) return;
      const sent = syncSentCount;
      if (Array.isArray(state.syncQueue) && sent) {
        state.syncQueue = state.syncQueue.slice(sent);
        persistSyncState();
      }
      syncSentCount = 0;
      syncSentSeq = 0;
      if ((state.syncQueue || []).length) flushSync();
      else setSyncStatus('online');
    } else if (msg.type === 'room-moved') {
      /* v158: a phone was removed, so the room got a new secret (the old invite no longer works). */
      if (isSyncSecret(msg.code)) {
        state.syncRoom = msg.code;
        if (msg.restoreToken) state.syncRestoreToken = msg.restoreToken;
        if (msg.label) state.syncLabel = msg.label;
        persistSyncState();
        toast('房間換了新的邀請碼（移除手機後自動更換）');
        if (typeof render === 'function') render();
      }
    } else if (msg.type === 'busy') {
      /* v158: the server asked this phone to slow down; nothing was saved, so send it again later. */
      if (msg.seq != null && msg.seq !== syncSentSeq) return;
      syncSentCount = 0;
      syncSentSeq = 0;
      const wait = Math.max(1000, Number(msg.retryMs) || 3000);
      setTimeout(flushSync, wait + Math.round(Math.random() * 1000));
    } else if (msg.type === 'room-full') {
      if (!syncRoomFullToasted) {
        syncRoomFullToasted = true;
        toast('同步房間的資料太多，新的抄號先只存在這支手機');
      }
    } else if (msg.type === 'join-request') {
      if (!Array.isArray(state.syncJoinRequests)) state.syncJoinRequests = [];
      if (msg.request && !state.syncJoinRequests.some((r) => r.requestId === msg.request.requestId)) {
        state.syncJoinRequests.push(msg.request);
        persistSyncState();
      }
      maybePromptJoin(msg.request);
      if (typeof render === 'function') render();
    } else if (msg.type === 'devices') {
      if (Array.isArray(msg.devices)) {
        state.syncDevices = msg.devices;
        maybeWarnOldPeer();
      }
      if (Array.isArray(msg.pending)) state.syncJoinRequests = msg.pending;
      persistSyncState();
      if (typeof render === 'function') render();
    } else if (msg.type === 'rejected' || msg.type === 'kicked' || msg.type === 'left') {
      ws._gone = true;
      const reason = msg.type === 'rejected' ? '加入申請未通過' : (msg.type === 'kicked' ? '已從房間移除' : '已離開房間');
      closeSyncSocket();
      clearMembership();
      syncStatus = 'off';
      syncApplying = true;
      try { saveState(); } finally { syncApplying = false; }
      toast(reason + '。這個手機的資料還在。');
      if (typeof render === 'function') render();
    } else if (msg.type === 'error') {
      lastSyncError = msg.error || '同步失敗';
      /* v146: the login was refused. Act on this message, not on the close code that
         follows it: in the field that close came late, the socket had already been
         replaced and its handler unhooked, so the phone never re-joined (looped on
         login → refused, 12/4 03:00–03:30). */
      if (!ws._authed && syncWs === ws) {
        const locked = /稍後/.test(lastSyncError);
        if (!locked) {
          syncNeedJoin = true;
          noteSyncProblem('伺服器不認得這支手機的登入，正在重新加入房間');
        } else {
          noteSyncProblem('伺服器暫時擋住這支手機（試太多次），稍後會自動再試');
        }
        closeSyncSocket();
        scheduleReconnect(locked ? 8000 : 800);
      }
    }
  };
  ws.onclose = (ev) => {
    if (syncWs !== ws) return; // an old socket closing must not touch the new one
    syncWs = null;
    syncSentCount = 0;
    syncSentSeq = 0;
    clearInterval(syncPingTimer);
    if (ws._gone) return;
    if (state && state.syncRoom && !isLegacyRoom(state.syncRoom)) {
      setSyncStatus(state.syncPending ? 'pending' : 'offline');
      if (ev && (ev.code === 4403 || ev.code === 4404)) {
        syncNeedJoin = true; // server does not know us / room gone: join again
        noteSyncProblem('伺服器不認得這支手機的登入，正在重新加入房間');
      } else if (ev && ev.code !== 4408 && !ws._authed) {
        noteSyncProblem(navigator.onLine === false ? '手機沒有網路' : '連不到同步伺服器（可能正在醒來，約 1 分鐘）');
      } else if (ev && ev.code !== 4408) {
        noteSyncProblem('連線中斷，正在重新連線');
      }
      if (ev && ev.code === 4408) {
        lastSyncError = '請稍後再試';
        noteSyncProblem('伺服器暫時擋住這支手機（試太多次），稍後會自動再試');
        scheduleReconnect(8000);
      } else {
        scheduleReconnect();
      }
    }
  };
  ws.onerror = () => {
    try { ws.close(); } catch { /* ignore */ }
  };
}

function closeSyncSocket() {
  clearInterval(syncPingTimer);
  clearTimeout(syncProbeTimer);
  syncProbeTimer = null;
  clearTimeout(syncTimer);
  syncTimer = null;
  syncSentCount = 0;
  syncSentSeq = 0;
  const ws = syncWs;
  syncWs = null;
  if (ws) {
    try { ws.onclose = null; ws.onerror = null; ws.onmessage = null; } catch { /* ignore */ }
    try { if (ws.readyState === 0 || ws.readyState === 1) ws.close(); } catch { /* ignore */ }
  }
  // v136: onclose was just unhooked, so say it here; a reconnect right after sets 連線中.
  if (state && state.syncRoom && !isLegacyRoom(state.syncRoom) && syncStatus !== 'off') {
    setSyncStatus(state.syncPending ? 'pending' : 'offline');
  }
}

/* v158: wait longer after each failed try (2 s, 4 s, 8 s … up to 30 s), with a random part so
   phones do not all knock at the same moment when the server wakes up. A good login resets it. */
let syncBackoffN = 0;
let syncRoomFullToasted = false;
function backoffDelay(n, base, max) {
  const d = Math.min(max, base * Math.pow(2, Math.max(0, n)));
  return Math.round(d * (0.7 + Math.random() * 0.6));
}
function scheduleReconnect(ms) {
  clearTimeout(syncTimer);
  if (!state || !state.syncRoom || isLegacyRoom(state.syncRoom)) return;
  const wait = ms ? Math.round(ms * (0.8 + Math.random() * 0.4)) : backoffDelay(syncBackoffN, 2000, 30000);
  if (!ms) syncBackoffN = Math.min(syncBackoffN + 1, 8);
  syncTimer = setTimeout(() => { syncTimer = null; connectSync(); }, wait);
}

function maybePromptJoin(request) {
  if (!request || !request.requestId) return;
  if (state.syncRole !== 'owner') return;
  if (shownJoinRequestId === request.requestId) return;
  if (modal && modal.type && modal.type !== 'confirm') {
    toast('有人要加入房間，請到設定處理');
    return;
  }
  if (modal && modal.type === 'confirm' && modal._syncRequestId) return;
  shownJoinRequestId = request.requestId;
  modal = {
    type: 'confirm',
    title: request.name ? (normalizeSyncName(request.name) + ' 想加入房間？') : '有人要加入房間？',
    body: (request.name ? (normalizeSyncName(request.name) + ' 想加入你的房間') : '另一支裝置想加入你的房間') + (state.syncLabel ? '（' + state.syncLabel + '）' : '') + '。允許後就可以一起看、一起改抄號和備註。',
    ok: '允許加入',
    cancel: '拒絕',
    _syncRequestId: request.requestId,
    onOk: () => {
      modal = null;
      approveJoin(request.requestId, true);
    },
    onCancel: () => {
      modal = null;
      approveJoin(request.requestId, false);
    }
  };
  if (typeof render === 'function') render();
}

async function approveJoin(requestId, accept) {
  lastSyncError = '';
  try {
    const res = await fetch(syncBase() + '/api/rooms/approve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        code: state.syncRoom,
        deviceId: state.syncDeviceId,
        deviceToken: state.syncDeviceToken,
        requestId,
        accept: !!accept
      }),
      signal: AbortSignal.timeout(15000)
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || '處理失敗');
    applyMembership(data);
    persistSyncState();
    toast(accept ? '已允許加入' : '已拒絕加入');
    render();
  } catch (err) {
    lastSyncError = friendlySyncError(err, '處理失敗');
    toast(lastSyncError);
    render();
  }
}

async function kickDevice(targetDeviceId) {
  lastSyncError = '';
  try {
    const res = await fetch(syncBase() + '/api/rooms/kick', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        code: state.syncRoom,
        deviceId: state.syncDeviceId,
        deviceToken: state.syncDeviceToken,
        targetDeviceId
      }),
      signal: AbortSignal.timeout(15000)
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || '無法移除');
    applyMembership(data);
    persistSyncState();
    toast('已移除那支手機');
    render();
  } catch (err) {
    lastSyncError = friendlySyncError(err, '無法移除');
    toast(lastSyncError);
    render();
  }
}

async function createSyncRoom() {
  lastSyncError = '';
  if (!currentSyncName()) {
    openSyncNamePrompt({ reason: 'create' });
    return;
  }
  try {
    const res = await fetch(syncBase() + '/api/rooms', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ snapshot: stampedSnapshot(), deviceId: ensureDeviceId(), name: currentSyncName() })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.code) throw new Error(data.error || '建立房間失敗');
    applyMembership(data);
    state.syncQueue = [];
    lastShared = sharedSlice();
    syncApplying = true;
    try { saveState(); } finally { syncApplying = false; }
    connectSync();
    toast('已建立房間' + (data.label ? ' ' + data.label : '') + '，請把邀請給另一支手機');
    render();
  } catch (err) {
    lastSyncError = friendlySyncError(err, '建立房間失敗');
    toast(lastSyncError + (/伺服器|網路/.test(lastSyncError) ? '' : '。若第一次連線，伺服器可能要醒一下再試。'));
    render();
  }
}

async function joinSyncRoom(code, opts) {
  lastSyncError = '';
  opts = opts || {};
  code = normalizeInvite(code);
  if (isLegacyRoom(code)) {
    lastSyncError = '舊的 6 位數房號已無法加入，請請對方更新邀請。';
    toast(lastSyncError);
    render();
    return;
  }
  if (!isSyncSecret(code)) {
    toast('請貼上完整邀請碼或邀請連結');
    return;
  }
  if (!opts.hasName && !currentSyncName()) {
    pendingJoinCode = code;
    openSyncNamePrompt({ reason: 'join', code });
    return;
  }
  try {
    const res = await fetch(syncBase() + '/api/rooms/join', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        code,
        deviceId: ensureDeviceId(),
        snapshot: stampedSnapshot(),
        name: currentSyncName()
      }),
      signal: AbortSignal.timeout(8000)
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 429) throw new Error(data.error || '請稍後再試');
    if (!res.ok) throw new Error(data.error || '無法加入這個房間');
    applyMembership(data);
    if (data.status === 'pending') {
      lastShared = sharedSlice();
      syncApplying = true;
      try { saveState(); } finally { syncApplying = false; }
      connectSync();
      toast('已送出加入申請，等待對方核准');
      render();
      return;
    }
    if (data.snapshot) mergeSnapshotOnHello(data.snapshot);
    lastShared = sharedSlice();
    state.syncQueue = [];
    syncApplying = true;
    try { saveState(); } finally { syncApplying = false; }
    connectSync();
    toast('已加入房間' + (data.label ? ' ' + data.label : ''));
    render();
  } catch (err) {
    lastSyncError = friendlySyncError(err, '加入失敗');
    toast(lastSyncError + (/無法加入|請稍後|伺服器|網路/.test(lastSyncError) ? '' : '。若第一次連線，伺服器可能要醒一下再試。'));
    render();
  }
}

/* v159: leaving and removing a phone ask first, in the same large-text dialog as 清除資料. */
function askLeaveSyncRoom() {
  if (typeof render !== 'function') { leaveSyncRoom(); return; }
  const label = state.syncLabel ? '「' + state.syncLabel + '」' : '這個房間';
  modal = {
    type: 'confirm',
    big: true,
    danger: true,
    title: '離開同步房間？',
    body: '這支手機會離開' + label + '，之後不再和其他手機同步。手機上的抄號會留著。要再回來，需要新的邀請，並等建立者按「允許」。',
    cancel: '不要離開',
    ok: '離開房間',
    onOk: () => { modal = null; leaveSyncRoom(); }
  };
  render();
}
function askKickDevice(targetDeviceId) {
  if (typeof render !== 'function') { kickDevice(targetDeviceId); return; }
  const d = (state.syncDevices || []).find((x) => x.deviceId === targetDeviceId);
  const nm = d && normalizeSyncName(d.name) ? '「' + normalizeSyncName(d.name) + '」' : '這支手機';
  modal = {
    type: 'confirm',
    big: true,
    danger: true,
    title: '移除' + nm + '？',
    body: nm + '會被移出房間，不能再同步。房間的邀請會自動換新，其他手機會自動收到，不用重新加入。',
    cancel: '不要移除',
    ok: '移除',
    onOk: () => { modal = null; kickDevice(targetDeviceId); }
  };
  render();
}

function leaveSyncRoom() {
  const code = state.syncRoom;
  const label = state.syncLabel;
  const payload = {
    code,
    deviceId: state.syncDeviceId,
    deviceToken: state.syncDeviceToken
  };
  closeSyncSocket();
  if (isSyncSecret(code) && payload.deviceToken) {
    fetch(syncBase() + '/api/rooms/leave', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }).catch(() => {});
  }
  clearMembership();
  syncStatus = 'off';
  syncApplying = true;
  try { saveState(); } finally { syncApplying = false; }
  toast(code ? ('已離開房間' + (label ? ' ' + label : '') + '，這個手機的資料還在') : '已離開');
  render();
}

/* v159: the invite (QR, code, link) is shown only when asked for, and folds away again when the
   App goes to the background or 設定 is closed. */
let syncInviteShown = false;
function hideSyncInvite() {
  if (!syncInviteShown) return;
  syncInviteShown = false;
  if (typeof render === 'function') render();
}

function roomShareUrl() {
  if (!state || !state.syncRoom || isLegacyRoom(state.syncRoom)) return '';
  const base = (location.origin || 'https://auction-bid-app.onrender.com') + (location.pathname || '/');
  return base.replace(/\/?$/, '/') + '#join=' + encodeURIComponent(state.syncRoom);
}

function copyRoomLink() {
  const url = roomShareUrl();
  if (!url) return;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(url).then(() => toast('已複製邀請連結')).catch(() => toast(url));
  } else toast(url);
}

function copyRoomCode() {
  if (!state.syncRoom || isLegacyRoom(state.syncRoom)) return;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(state.syncRoom).then(() => toast('已複製邀請碼')).catch(() => toast(state.syncRoom));
  } else toast(state.syncRoom);
}

function paintSyncQr() {
  const el = document.getElementById('sync-qr');
  if (!el) return;
  const url = roomShareUrl();
  if (!url || typeof qrcode !== 'function') {
    el.hidden = true;
    el.innerHTML = '';
    return;
  }
  try {
    const qr = qrcode(0, 'M');
    qr.addData(url);
    qr.make();
    el.innerHTML = qr.createSvgTag(5, 2);
    el.hidden = false;
    const svg = el.querySelector('svg');
    if (svg) {
      svg.setAttribute('width', '196');
      svg.setAttribute('height', '196');
    }
  } catch {
    el.hidden = true;
    el.innerHTML = '';
  }
}

/* v137: join a room by scanning the other phone's invite QR with the rear camera.
   BarcodeDetector when the phone has it (Android Chrome), otherwise the bundled jsQR
   (iPhone). The camera is only on while this full-screen view is open. */
const QR_SCAN_ICON = '<svg class="qr-scan-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V5a1 1 0 0 1 1-1h4M15 4h4a1 1 0 0 1 1 1v4M20 15v4a1 1 0 0 1-1 1h-4M9 20H5a1 1 0 0 1-1-1v-4M7 12h10" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const QR_SCAN_EVERY_MS = 160;
let qrScan = null;

function loadJsQr() {
  if (typeof window.jsQR === 'function') return Promise.resolve(window.jsQR);
  return new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = 'jsqr.js';
    s.onload = () => (typeof window.jsQR === 'function' ? resolve(window.jsQR) : reject(new Error('jsqr')));
    s.onerror = () => reject(new Error('jsqr'));
    document.head.appendChild(s);
  });
}

async function makeQrReader(noNative) {
  try {
    if (!noNative && typeof window.BarcodeDetector === 'function') {
      const formats = window.BarcodeDetector.getSupportedFormats ? await window.BarcodeDetector.getSupportedFormats() : ['qr_code'];
      if (formats && formats.indexOf('qr_code') >= 0) {
        const det = new window.BarcodeDetector({ formats: ['qr_code'] });
        return { kind: 'native', read: async (video) => {
          const r = await det.detect(video);
          return r && r[0] ? String(r[0].rawValue || '') : '';
        } };
      }
    }
  } catch { /* fall back to jsQR */ }
  const jsQR = await loadJsQr();
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  return { kind: 'jsqr', read: async (video) => {
    const vw = video.videoWidth;
    const vh = video.videoHeight;
    if (!vw || !vh) return '';
    const scale = Math.min(1, 800 / Math.max(vw, vh));
    const w = Math.round(vw * scale);
    const h = Math.round(vh * scale);
    if (canvas.width !== w) canvas.width = w;
    if (canvas.height !== h) canvas.height = h;
    ctx.drawImage(video, 0, 0, w, h);
    const img = ctx.getImageData(0, 0, w, h);
    const r = jsQR(img.data, w, h, { inversionAttempts: 'attemptBoth' });
    return r ? String(r.data || '') : '';
  } };
}

function qrCameraErrorText(err) {
  const name = err && err.name;
  if (name === 'NotAllowedError' || name === 'SecurityError' || name === 'PermissionDeniedError') {
    return '相機沒有被允許。請到手機的「設定」允許這個 App 使用相機，再按「再試一次」。\n也可以按「關閉」，改用貼上邀請連結。';
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError' || name === 'OverconstrainedError') {
    return '找不到相機。請按「關閉」，改用貼上邀請連結。';
  }
  if (name === 'NotReadableError' || name === 'TrackStartError' || name === 'AbortError') {
    return '相機正在被別的 App 使用。請關掉其他用相機的 App，再按「再試一次」。';
  }
  return '相機打不開。請按「關閉」，改用貼上邀請連結。';
}

function qrScanMessage(text, kind) {
  if (!qrScan) return;
  const el = qrScan.root.querySelector('.qr-scan-msg');
  if (el) {
    el.textContent = text;
    el.className = 'qr-scan-msg' + (kind ? ' ' + kind : '');
  }
  const retry = qrScan.root.querySelector('[data-qr="retry"]');
  if (retry) retry.hidden = kind !== 'error';
  qrScan.root.classList.toggle('failed', kind === 'error');
}

function stopQrCamera() {
  if (!qrScan) return;
  clearTimeout(qrScan.timer);
  qrScan.timer = 0;
  if (qrScan.stream) {
    try { qrScan.stream.getTracks().forEach((t) => t.stop()); } catch { /* ignore */ }
  }
  qrScan.stream = null;
  if (qrScan.video) {
    try { qrScan.video.pause(); } catch { /* ignore */ }
    qrScan.video.srcObject = null;
  }
}

function closeQrScanner() {
  if (!qrScan) return;
  stopQrCamera();
  qrScan.closed = true;
  if (qrScan.root && qrScan.root.parentNode) qrScan.root.parentNode.removeChild(qrScan.root);
  qrScan = null;
}

function openQrScanner() {
  if (qrScan) return;
  const root = document.createElement('div');
  root.className = 'qr-scan';
  root.id = 'qr-scan';
  root.setAttribute('role', 'dialog');
  root.setAttribute('aria-modal', 'true');
  root.setAttribute('aria-label', '掃描邀請 QR 碼');
  root.innerHTML = `
    <div class="qr-scan-title">掃描邀請 QR 碼</div>
    <div class="qr-scan-view"><video class="qr-scan-video" playsinline webkit-playsinline muted autoplay></video><div class="qr-scan-frame"></div></div>
    <p class="qr-scan-msg">正在打開相機…</p>
    <div class="qr-scan-actions">
      <button type="button" class="btn primary qr-scan-retry" data-qr="retry" hidden>再試一次</button>
      <button type="button" class="btn qr-scan-close" data-qr="close">關閉</button>
    </div>`;
  const video = root.querySelector('video');
  video.muted = true;
  video.setAttribute('playsinline', '');
  root.addEventListener('click', (ev) => {
    const b = ev.target && ev.target.closest && ev.target.closest('[data-qr]');
    ev.stopPropagation();
    if (!b) return;
    if (b.getAttribute('data-qr') === 'close') closeQrScanner();
    else if (b.getAttribute('data-qr') === 'retry') startQrCamera();
  });
  document.body.appendChild(root);
  qrScan = { root, video, stream: null, timer: 0, reader: null, closed: false, run: 0, lastBadAt: 0 };
  startQrCamera();
}

async function startQrCamera() {
  const scan = qrScan;
  if (!scan) return;
  stopQrCamera();
  const run = ++scan.run;
  const live = () => qrScan === scan && !scan.closed && scan.run === run;
  qrScanMessage('正在打開相機…');
  if (!window.isSecureContext && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') {
    qrScanMessage('這個網址不能開相機。請按「關閉」，改用貼上邀請連結。', 'error');
    return;
  }
  if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== 'function') {
    qrScanMessage('這個瀏覽器不能開相機。請按「關閉」，改用貼上邀請連結。', 'error');
    return;
  }
  let stream = null;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 720 } }
    });
  } catch (err) {
    if (err && err.name === 'OverconstrainedError') {
      try { stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: true }); } catch (err2) { err = err2; }
    }
    if (!stream) {
      if (live()) qrScanMessage(qrCameraErrorText(err), 'error');
      return;
    }
  }
  if (!live()) { try { stream.getTracks().forEach((t) => t.stop()); } catch { /* ignore */ } return; }
  scan.stream = stream;
  scan.video.srcObject = stream;
  try { await scan.video.play(); } catch { /* autoplay with muted+playsinline normally works */ }
  if (!live()) return;
  if (!scan.reader) {
    try { scan.reader = await makeQrReader(); } catch {
      if (live()) qrScanMessage('這支手機讀不了 QR 碼。請按「關閉」，改用貼上邀請連結。', 'error');
      return;
    }
  }
  if (!live()) return;
  qrScanMessage('把另一支手機「設定 → 團隊同步」裡的 QR 碼放進框內');
  const tick = async () => {
    if (!live()) return;
    if (document.hidden || !document.getElementById('sync-settings') || (state && state.syncRoom)) {
      closeQrScanner();
      return;
    }
    let value = '';
    if (scan.video.readyState >= 2) {
      try { value = await scan.reader.read(scan.video); } catch {
        // A native detector that throws (some Android builds) hands over to jsQR.
        if (scan.reader.kind === 'native') { try { scan.reader = await makeQrReader(true); } catch { /* ignore */ } }
      }
    }
    if (!live()) return;
    if (value && onQrScanned(value)) return;
    scan.timer = setTimeout(tick, QR_SCAN_EVERY_MS);
  };
  scan.timer = setTimeout(tick, 60);
}

function onQrScanned(raw) {
  const code = normalizeInvite(raw);
  if (isSyncSecret(code)) {
    closeQrScanner();
    pendingJoinCode = code;
    const input = document.getElementById('sync-join-code');
    if (input) input.value = code;
    if (navigator.vibrate) { try { navigator.vibrate(60); } catch { /* ignore */ } }
    toast('已讀到邀請，正在加入…');
    joinSyncRoom(code);
    return true;
  }
  if (!qrScan) return true;
  const now = Date.now();
  if (now - qrScan.lastBadAt > 1500) {
    qrScan.lastBadAt = now;
    qrScanMessage(isLegacyRoom(code)
      ? '這是舊的 6 位數房號，已不能加入。請對方按「更新邀請」再給你掃。'
      : '這不是房間的邀請 QR 碼。請掃另一支手機「設定 → 團隊同步」裡的 QR 碼。', 'warn');
  }
  return false;
}

function renderSyncSettings() {
  const joined = !!(state && state.syncRoom);
  if (!joined) {
    return `<div class="setting-block" id="sync-settings">
      <h2>團隊同步</h2>
      <p class="empty-hint" style="text-align:left;padding:0 0 8px;line-height:1.45">兩支手機看同一份抄號、標到和備註，不用再口頭對。建立房間後，用「複製邀請連結」或畫面中的 QR 碼分享給另一支手機。加入時要先輸入自己的名稱。沒加入房間時，這個手機還是只存在自己這裡、離線也能用。</p>
      <label class="sync-name-label" for="sync-settings-name">我的名稱</label>
      <input id="sync-settings-name" class="sync-name-input" maxlength="20" autocomplete="name" value="${escapeHtml(currentSyncName())}" data-act="sync-name-input" placeholder="例如：小美" />
      <button type="button" class="btn primary" style="width:100%;margin:10px 0 8px" data-act="sync-create">建立房間</button>
      <button type="button" class="btn qr-scan-btn" data-act="sync-scan" aria-label="掃描 QR 碼加入房間">${QR_SCAN_ICON}掃描 QR 碼</button>
      <textarea id="sync-join-code" class="sync-join-input" rows="2" placeholder="貼上邀請碼或邀請連結" data-act="sync-join-input">${escapeHtml(pendingJoinCode)}</textarea>
      <button type="button" class="btn" style="width:100%;margin-top:8px" data-act="sync-join">加入</button>
      ${lastSyncError ? `<p class="empty-hint" style="text-align:left;color:#ff8a8a">${escapeHtml(lastSyncError)}</p>` : ''}
    </div>`;
  }
  if (isLegacyRoom(state.syncRoom)) {
    return `<div class="setting-block" id="sync-settings">
      <h2>團隊同步</h2>
      <p class="empty-hint" style="text-align:left;padding:0 0 8px;line-height:1.45;color:#f0c35a">舊的 6 位數房號已無法讓新手機加入。請由其中一支手機點「更新邀請」，再把新的連結或 QR 碼傳給另一支手機。</p>
      <div class="sync-code-box">
        <div class="sync-code-label">舊房號</div>
        <div class="sync-code">${escapeHtml(state.syncRoom)}</div>
      </div>
      <button type="button" class="btn primary" style="width:100%;margin-top:10px" data-act="sync-upgrade">更新邀請</button>
      <button type="button" class="btn danger" style="width:100%;margin-top:8px" data-act="sync-leave">離開舊房間</button>
      ${lastSyncError ? `<p class="empty-hint" style="text-align:left;color:#ff8a8a">${escapeHtml(lastSyncError)}</p>` : ''}
    </div>`;
  }
  if (state.syncPending) {
    return `<div class="setting-block" id="sync-settings">
      <h2>團隊同步</h2>
      <p class="empty-hint" style="text-align:left;padding:0 0 8px;line-height:1.45">已送出加入申請，等待房間建立者在他的手機上允許。</p>
      <div class="sync-code-box">
        <div class="sync-code-label">房間</div>
        <div class="sync-code">${escapeHtml(state.syncLabel || '……')}</div>
        <div class="sync-pill pending" style="position:static;margin:8px auto 0">${escapeHtml(syncStatusLabel())}</div>
      </div>
      ${renderSyncDiag()}
      <button type="button" class="btn danger" style="width:100%;margin-top:8px" data-act="sync-leave">取消申請</button>
      ${lastSyncError ? `<p class="empty-hint" style="text-align:left;color:#ff8a8a">${escapeHtml(lastSyncError)}</p>` : ''}
    </div>`;
  }
  const devices = (state.syncDevices || []).map((d) => {
    const name = devicePublicName(d);
    const role = d.role === 'owner' ? ' · 建立者' : '';
    const me = d.isMe || d.deviceId === state.syncDeviceId;
    const kick = state.syncRole === 'owner' && !me
      ? `<button type="button" class="btn danger sync-kick-btn" data-act="sync-kick" data-v="${escapeHtml(d.deviceId)}">移除</button>`
      : '';
    const online = me ? syncSocketAlive() : !!d.online;
    const ver = (me ? syncAppVersion() : (d.appVersion || '')) + ((me ? syncPlatform() : (d.platform || '')) ? '・' + (me ? syncPlatform() : d.platform) : '');
    const old = !me && peerVersionTooOld(d);
    const seen = !online && d.lastSeen ? '，最後上線 ' + syncClock(d.lastSeen) : '';
    return `<div class="sync-device${old ? ' old' : ''}"><span class="sync-dev-main"><span><i class="sync-dev-dot ${online ? 'on' : 'off'}"></i>${escapeHtml(name + role + (me && !/這支/.test(name) ? '（這支）' : ''))}</span><small>${escapeHtml((online ? '在線' : '離線') + ' · ' + (ver || '版本不明') + seen)}${old ? '<b>　版本太舊，請重開</b>' : ''}</small></span>${kick}</div>`;
  }).join('');
  const pending = (state.syncJoinRequests || []).map((r) => {
    /* v136: same name as a member that is offline = often the same phone opened from a new
       home-screen icon or from Safari (its storage is separate). Only a hint: approval stays
       manual and nothing is replaced. */
    const rn = normalizeSyncName(r.name);
    const twin = rn && (state.syncDevices || []).find((d) => !(d.isMe || d.deviceId === state.syncDeviceId)
      && !d.online && normalizeSyncName(d.name) === rn);
    const hint = twin
      ? `<small class="sync-pending-hint">已有一支離線的「${escapeHtml(rn)}」。可能是同一支手機換了主畫面圖示或改用 Safari 開（資料是分開的）。按「允許」會多一支，不會取代舊的；舊的不用了可在上面按「移除」。</small>`
      : '';
    return `<div class="sync-pending">
      <span>${escapeHtml(rn ? rn + ' 想加入' : '有裝置想加入')}</span>
      <button type="button" class="btn primary" data-act="sync-approve" data-v="${escapeHtml(r.requestId)}">允許</button>
      <button type="button" class="btn danger" data-act="sync-reject" data-v="${escapeHtml(r.requestId)}">拒絕</button>
      ${hint}
    </div>`;
  }).join('');
  return `<div class="setting-block" id="sync-settings">
    <h2>團隊同步</h2>
    <p class="empty-hint" style="text-align:left;padding:0 0 8px;line-height:1.45">房間裡每支手機抄的號、標到和備註，大家都看得到、都能改。離線先記在手機，連上再同步。承銷人代號只留在自己手機；每支新手機都要先經建立者按「允許」。</p>
    <label class="sync-name-label" for="sync-settings-name">我的名稱</label>
    <div class="sync-name-row">
      <input id="sync-settings-name" class="sync-name-input" maxlength="20" autocomplete="name" value="${escapeHtml(currentSyncName())}" data-act="sync-name-input" placeholder="例如：小美" />
      <button type="button" class="btn primary sync-name-save" data-act="sync-name-save">儲存</button>
    </div>
    <div class="sync-code-box">
      <div class="sync-code-label">房間</div>
      <div class="sync-code">${escapeHtml(state.syncLabel || '')}</div>
      ${syncInviteShown ? '<div class="sync-qr" id="sync-qr" aria-label="邀請 QR 碼"></div>' : ''}
      <div class="sync-pill ${currentStatus()}" id="sync-detail-status" style="position:static;margin:8px auto 0">${escapeHtml(syncDetailLabel())}</div>
    </div>
    ${syncInviteShown ? `<p class="empty-hint" style="text-align:left;padding:10px 0 0;line-height:1.45">另一支手機掃描上面的 QR 碼，或打開邀請連結，就會送出加入申請，要等建立者按「允許」。邀請不要給旁人看或拍到。</p>
    <div class="row-2" style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px">
      <button type="button" class="btn primary" data-act="sync-copy-link">複製邀請連結</button>
      <button type="button" class="btn" data-act="sync-copy-code">複製邀請碼</button>
    </div>
    <p class="sync-secret">${escapeHtml(state.syncRoom)}</p>
    <p class="empty-hint" style="text-align:left;padding:4px 0 0;line-height:1.45;word-break:break-all">${escapeHtml(roomShareUrl())}</p>
    <button type="button" class="btn" style="width:100%;margin-top:10px" data-act="sync-invite-hide">收起邀請</button>` : `<button type="button" class="btn primary sync-invite-show" style="width:100%;margin-top:12px" data-act="sync-invite-show">顯示邀請（QR 碼與連結）</button>
    <p class="empty-hint" style="text-align:left;padding:6px 0 0;line-height:1.45">要讓新手機加入時才打開，用完會自動收起。</p>`}
    <h3 class="sync-sub">已加入的手機</h3>
    <div class="sync-devices">${devices || '<div class="sync-device">這支手機 · 建立者</div>'}</div>
    ${renderSyncDiag()}
    ${pending}
    ${lastSyncError ? `<p class="empty-hint" style="text-align:left;color:#ff8a8a">${escapeHtml(lastSyncError)}</p>` : ''}
    <button type="button" class="btn danger" style="width:100%;margin-top:8px" data-act="sync-leave">離開房間</button>
  </div>`;
}

let oldPeerWarnedAt = 0;
function maybeWarnOldPeer() {
  const old = syncPeersTooOld();
  if (!old.length || Date.now() - oldPeerWarnedAt < 60000) return;
  oldPeerWarnedAt = Date.now();
  if (typeof toast === 'function') toast('對方版本太舊，請重開（' + old.map(devicePublicName).join('、') + '）');
}

function syncClock(ts) {
  if (!ts) return '—';
  const d = new Date(ts);
  const pad = (n) => String(n).padStart(2, '0');
  const today = new Date();
  const sameDay = d.toDateString() === today.toDateString();
  return (sameDay ? '' : (d.getMonth() + 1) + '/' + d.getDate() + ' ') + pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
}

function versionNum(v) {
  const m = /^v(\d+)/.exec(String(v || ''));
  return m ? Number(m[1]) : 0;
}

// A teammate's phone that is online but runs a version older than v112 (or one that
// does not tell its version at all, i.e. v111 and older).
function peerVersionTooOld(d) {
  if (!d || d.isMe || d.deviceId === state.syncDeviceId || !d.online) return false;
  return versionNum(d.appVersion) < 112;
}

function syncPeersTooOld() {
  return (state && Array.isArray(state.syncDevices) ? state.syncDevices : []).filter(peerVersionTooOld);
}

/* v112: 設定→同步 diagnostic, so it is plain whether both phones really share one room. */
function renderSyncDiag() {
  const room = String(state.syncRoom || '');
  const shortCode = room ? room.slice(0, 4) + '…' + room.slice(-4) : '—';
  const peers = (state.syncDevices || []).filter((d) => !(d.isMe || d.deviceId === state.syncDeviceId));
  const onlinePeers = peers.filter((d) => d.online).length;
  const q = (state.syncQueue || []).length;
  const rows = [
    ['房間', (state.syncLabel || '') + '（' + shortCode + '）'],
    ['連線', syncSocketAlive() ? '已連上' : '未連上'],
    ['原因', syncReasonText() + (syncLastProblem && syncLastProblemAt && !(syncSocketAlive() && currentStatus() !== 'offline') ? '（' + syncClock(syncLastProblemAt) + '）' : '')],
    ['這支手機代號', String(state.syncDeviceId || '—').slice(0, 4)],
    ['隊友在線', peers.length ? onlinePeers + ' / ' + peers.length + ' 支' : '還沒有隊友加入'],
    ['最後收到隊友資料', syncLastRemoteAt ? syncClock(syncLastRemoteAt) : '這次開啟後還沒有'],
    ['最後和伺服器通訊', syncLastRxAt ? syncClock(syncLastRxAt) : '—'],
    ['待送出', q ? q + ' 筆' : '沒有'],
    ['這支版本', syncAppVersion() + (syncServerVersion ? '（伺服器 ' + syncServerVersion + '）' : '')]
  ];
  const old = syncPeersTooOld();
  const warn = old.length
    ? `<p class="sync-warn">${escapeHtml(old.map(devicePublicName).join('、'))} 的版本太舊。請在那支手機打開「設定」按「檢查更新」；iPhone 若還是舊版，刪掉主畫面圖示，用 Safari 打開連結重新加入主畫面。</p>`
    : '';
  return `<h3 class="sync-sub">同步檢查</h3>
    <div class="sync-diag">${rows.map(([k, v]) => `<div><span>${escapeHtml(k)}</span><b>${escapeHtml(v)}</b></div>`).join('')}</div>${warn}
    <button type="button" class="btn primary" style="width:100%;margin-top:8px" data-act="sync-retry">立即重新連線</button>`;
}

/* v146: 設定 → 同步檢查「立即重新連線」: drop the socket and log in again from the start
   (the same full re-join the app does when the server no longer knows this phone). */
function retrySyncNow() {
  if (!state || !state.syncRoom) return;
  lastSyncError = '';
  syncNeedJoin = true;
  syncConnecting = false;
  closeSyncSocket();
  clearTimeout(syncTimer);
  syncBackoffN = 0;
  setSyncStatus(state.syncPending ? 'pending' : 'connecting');
  toast('重新連線中…');
  connectSync();
  if (typeof render === 'function') render();
}

function syncReasonText() {
  if (!navigator.onLine) return '手機沒有網路';
  if (state.syncPending) return '等待房間建立者在他的手機上按「允許」';
  if (syncSocketAlive() && currentStatus() !== 'offline') return '正常';
  return syncLastProblem || lastSyncError || (syncConnecting ? '正在連線' : '正在連線（若一直如此，按下面「立即重新連線」）');
}

function renderSyncPill() {
  if (!state || !state.syncRoom) return '';
  const label = syncDetailLabel();
  try { requestAnimationFrame(() => paintSyncDot(document.getElementById('sync-pill'))); } catch { /* ignore */ }
  return `<button type="button" class="sync-dot ${currentStatus()}${syncPillCompact ? ' compact' : ''}" id="sync-pill" data-act="settings" aria-label="${escapeHtml(label)}" title="${escapeHtml(label)}"><i></i><b>${escapeHtml(syncShortLabel())}</b></button>`;
}

function lotHasRemoteFlash(id) {
  return !!(remoteFlash[id] && remoteFlash[id] > Date.now());
}

/* v159: read an invite from #join= (new links) or ?room= (old links), then take it out of the
   address bar (history, screenshots, shared tabs). */
function takeInviteFromUrl() {
  const params = new URLSearchParams(location.search || '');
  const hashParams = new URLSearchParams(String(location.hash || '').replace(/^#/, ''));
  const q = normalizeInvite(hashParams.get('join') || params.get('room') || '');
  if (hashParams.get('join') || params.get('room')) {
    try {
      params.delete('room');
      const rest = params.toString();
      history.replaceState(history.state, '', location.pathname + (rest ? '?' + rest : ''));
    } catch { /* ignore */ }
  }
  return q;
}

function initSync() {
  if (!state) return;
  const before = state.peerId + '|' + (state.syncDeviceId || '');
  ensurePeerId();
  ensureDeviceId();
  if (!Array.isArray(state.syncQueue)) state.syncQueue = [];
  if (!Array.isArray(state.syncDevices)) state.syncDevices = [];
  if (!Array.isArray(state.syncJoinRequests)) state.syncJoinRequests = [];
  if (state.peerId + '|' + state.syncDeviceId !== before) persistSyncState();
  window.addEventListener('online', () => {
    if (!state.syncRoom) return;
    if (syncSocketVerified()) return; // v136: healthy socket, nothing to do
    // v136: a socket opened a moment ago (e.g. by the visible/focus that came with this
    // 'online') is given its chance instead of being replaced straight away.
    if (syncWs && Date.now() - (syncWs._openedAt || 0) < SYNC_RECONNECT_MIN_MS) return;
    if (Date.now() - syncLastFreshAt < SYNC_RECONNECT_MIN_MS) return;
    closeSyncSocket();
    syncLastFreshAt = Date.now();
    connectSync();
  });
  window.addEventListener('offline', () => {
    if (!state.syncRoom) return;
    setSyncStatus('offline');
    closeSyncSocket();
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) closeQrScanner(); });
  window.addEventListener('pagehide', () => closeQrScanner());
  document.addEventListener('visibilitychange', () => {
    if (!state.syncRoom) return;
    if (document.hidden) { if (!syncHiddenAt) syncHiddenAt = Date.now(); return; }
    onSyncResume();
  });
  window.addEventListener('resize', () => paintSyncDot(document.getElementById('sync-pill')));
  window.addEventListener('pageshow', () => { if (state.syncRoom) onSyncResume(); });
  window.addEventListener('focus', () => { if (state.syncRoom && !document.hidden) onSyncResume(); });
  window.addEventListener('pagehide', () => { if (!syncHiddenAt) syncHiddenAt = Date.now(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) hideSyncInvite(); });
  // v136: Page Lifecycle (Chrome/Android freezes background tabs and PWAs).
  document.addEventListener('freeze', () => { if (!syncHiddenAt) syncHiddenAt = Date.now(); });
  document.addEventListener('resume', () => { if (state.syncRoom) onSyncResume(); });
  const q = takeInviteFromUrl();
  // v159: a link opened while the App is already open only changes the # part (no reload).
  window.addEventListener('hashchange', () => {
    const again = takeInviteFromUrl();
    if (isSyncSecret(again) && again !== state.syncRoom && (!state.syncRoom || isLegacyRoom(state.syncRoom))) {
      pendingJoinCode = again;
      openSyncNamePrompt({ reason: 'join', code: again });
    }
  });
  if (isLegacyRoom(q)) {
    lastSyncError = '舊的 6 位數房號已無法加入，請請對方更新邀請。';
    if (isSyncSecret(state.syncRoom)) connectSync();
  } else if (isSyncSecret(q) && state.syncRoom !== q) {
    pendingJoinCode = q;
    if (!state.syncRoom || isLegacyRoom(state.syncRoom)) {
      openSyncNamePrompt({ reason: 'join', code: q });
    }
  } else if (isSyncSecret(state.syncRoom)) {
    connectSync();
    maybePromptMissingName();
  }
  setInterval(() => {
    if (document.hidden) return; // v114: no repaint work in the background
    const now = Date.now();
    let expired = false;
    for (const id of Object.keys(remoteFlash)) {
      if (remoteFlash[id] <= now) { delete remoteFlash[id]; expired = true; }
    }
    if (expired && typeof render === 'function') render();
  }, 800);
  setInterval(() => {
    if (!state || !state.syncRoom || isLegacyRoom(state.syncRoom) || !state.syncDeviceToken) return;
    if (!navigator.onLine) return;
    if (syncWs && syncWs.readyState === 0) return;
    paintSyncDot(document.getElementById('sync-pill'));
    if (syncWs && syncWs.readyState === 1 && syncWs._authed) {
      // Timers barely run while the screen is off; a long gap means we slept.
      const gap = syncTickTimer ? Date.now() - syncTickTimer : 0;
      syncTickTimer = Date.now();
      if (gap > 15000) { forceReconnect('slept'); return; }
      if (document.hidden) return;
      if (Date.now() - (syncWs._lastRx || syncWs._openedAt || 0) > SYNC_SILENT_MS) { forceReconnect('silent'); return; }
      if ((state.syncQueue || []).length) flushSync();
      return;
    }
    syncTickTimer = Date.now();
    if (syncWs && syncWs.readyState === 1 && !syncWs._authed && syncWs._openedAt && Date.now() - syncWs._openedAt > 8000) {
      closeSyncSocket();
    }
    if (syncTimer) return; // v158: a reconnect is already waiting (backoff)
    connectSync();
  }, 3000);
}

function handleSyncAction(act, v, ev) {
  if (act === 'sync-create' || act === 'sync-upgrade') { createSyncRoom(); return true; }
  if (act === 'sync-join') {
    const input = document.getElementById('sync-join-code');
    joinSyncRoom((input && input.value) || pendingJoinCode);
    return true;
  }
  if (act === 'sync-scan') { openQrScanner(); return true; }
  if (act === 'sync-name-ok') { submitSyncNamePrompt(); return true; }
  if (act === 'sync-name-cancel') {
    modal = null;
    if (typeof render === 'function') render();
    return true;
  }
  if (act === 'sync-name-skip') {
    if (modal && modal.type === 'sync-name') {
      state.syncNamePrompted = true;
      persistSyncState();
    }
    modal = null;
    if (typeof render === 'function') render();
    return true;
  }
  if (act === 'sync-name-save') {
    const input = document.getElementById('sync-settings-name') || document.getElementById('sync-name-input');
    saveSyncDisplayName(input && input.value).then((ok) => {
      if (ok) {
        toast('已儲存名稱 ' + currentSyncName());
        if (typeof render === 'function') render();
      }
    });
    return true;
  }
  if (act === 'sync-retry') { retrySyncNow(); return true; }
  if (act === 'sync-leave') { askLeaveSyncRoom(); return true; }
  if (act === 'sync-invite-show') { syncInviteShown = true; if (typeof render === 'function') render(); return true; }
  if (act === 'sync-invite-hide') { hideSyncInvite(); return true; }
  if (act === 'sync-copy-code') { copyRoomCode(); return true; }
  if (act === 'sync-copy-link') { copyRoomLink(); return true; }
  if (act === 'sync-approve') { approveJoin(v, true); return true; }
  if (act === 'sync-reject') { approveJoin(v, false); return true; }
  if (act === 'sync-kick') { askKickDevice(v); return true; }
  return false;
}

function handleSyncInput(el, act) {
  if (act === 'sync-join-input' || el.id === 'sync-join-code') {
    pendingJoinCode = String(el.value || '').trim();
    return true;
  }
  if (act === 'sync-name-input' || el.id === 'sync-name-input' || el.id === 'sync-settings-name') {
    const val = el.value;
    if (modal && modal.type === 'sync-name') modal.value = val;
    state.syncDisplayName = normalizeSyncName(val);
    return true;
  }
  return false;
}
