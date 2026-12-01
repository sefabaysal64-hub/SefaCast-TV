(() => {
'use strict';
const $ = (s) => document.querySelector(s);
const video = $('#video');
const CATS = ['Tumu', 'Favoriler', 'Ulusal', 'Haber', 'Spor', 'Belgesel', 'Cocuk', 'Muzik', 'Yerel'];
const CAT_COLORS = {'Ulusal':{bg1:'#0C2D48',bg2:'#075985',fg:'#7DD3FC'},'Haber':{bg1:'#45121B',bg2:'#7F1D1D',fg:'#FCA5A5'},'Spor':{bg1:'#063B2C',bg2:'#065F46',fg:'#6EE7B7'},'Belgesel':{bg1:'#422B06',bg2:'#78350F',fg:'#FCD34D'},'Cocuk':{bg1:'#2E1065',bg2:'#581C87',fg:'#D8B4FE'},'Muzik':{bg1:'#500724',bg2:'#831843',fg:'#F9A8D4'},'Yerel':{bg1:'#1E293B',bg2:'#334155',fg:'#CBD5E1'}};
const DEFAULTS = { autoplayLast: false, uiScale: 100, brightness: 100, hwAccel: true, lowSpecMode: false, buffer: 25, channelsUrl: '', volume: 80, muted: false, hideDead: true, autoUpdate: true, lastTvId: '', roomCode: '', dspMode: 'std' };
const SVG = {
  play: '<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor"><polygon points="6,4 20,12 6,20"/></svg>',
  pause: '<svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>',
  cast: '<svg width="15" height="15"><use href="#i-cast"/></svg>',
  starOn: '<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor" stroke="currentColor" stroke-width="1.5"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
  starOff: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
  edit: '<svg width="14" height="14"><use href="#i-edit"/></svg>',
  trash: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6m5 0V4a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v2"/></svg>',
  volOn: '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>',
  volOff: '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>',
  tv: '<svg width="18" height="18"><use href="#i-tv"/></svg>',
};

let api = null, booted = false, proxy = { port: 0, token: '' };
let channels = [], byId = {}, savedTvs = [];
let state = { favorites: [], recent: [], lastChannel: null, dead: [], lastTest: 0, order: {}, settings: { ...DEFAULTS } };
let tab = 'Tumu', query = '', current = null, hls = null, recoverCount = 0, netRecoverCount = 0;
let urlIdx = 0, cycleFails = 0, playedOnUrl = false, isScrubbing = false, sleepEnd = 0, tSleep = null, tCastVol = null;
let isFull = false, isMini = false, isPinned = false, testing = false, updating = false, drag = null;
let castState = { active: false, device: null, paused: false, volume: 50, muted: false };
let tReco = null, tWatch = null, tStall = null, tUi = null, tSave = null;
let audioCtx = null, dsp = null;
const failedLogos = new Set();

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = (s) => String(s).replace(/\u0130|\u0131/g, 'i').replace(/\u015e|\u015f/g, 's').replace(/\u011e|\u011f/g, 'g').replace(/\u00dc|\u00fc/g, 'u').replace(/\u00d6|\u00f6/g, 'o').replace(/\u00c7|\u00e7/g, 'c').toLowerCase();
const mono = (n) => { const w = String(n).replace(/[^a-zA-Z0-9 ]/g, '').split(' ').filter(Boolean); return (w.length > 1 ? w[0][0] + w[1][0] : n.slice(0, 2)).toUpperCase(); };
const isFav = (id) => state.favorites.includes(id), isDeadId = (id) => state.dead.includes(id);
const hideDeadActive = () => state.settings.hideDead && channels.some((c) => !isDeadId(c.id));
const isHidden = (id) => hideDeadActive() && isDeadId(id);
const fmt = (sec) => { sec = Math.max(0, Math.round(sec)); return String(Math.floor(sec / 60)).padStart(2, '0') + ':' + String(sec % 60).padStart(2, '0'); };
const proxied = (u, r, o) => `http://127.0.0.1:${proxy.port}/proxy?k=${proxy.token}&url=${encodeURIComponent(u)}&r=${encodeURIComponent(r || '')}&o=${encodeURIComponent(o || '')}`;

function save() { clearTimeout(tSave); tSave = setTimeout(() => { if (api) api.save_state(state).catch(() => {}); }, 300); }
function flash(el, msg, ms, t) { el.textContent = msg; el.classList.add('show'); clearTimeout(t.t); t.t = setTimeout(() => el.classList.remove('show'), ms); }
const T = { toast: {}, osd: {}, notice: {} }, toast = (m) => flash($('#toast'), m, 3200, T.toast), osd = (m) => flash($('#osd'), m, 2200, T.osd), notice = (m) => flash($('#notice'), m, 4500, T.notice);

/* Web Audio API DSP Ekolayzer (Dolby Sinema / Stadyum / Gece Modu) */
function initDSP() {
  if (dsp) return;
  try {
    const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
    audioCtx = new AC();
    const src = audioCtx.createMediaElementSource(video);
    const low = audioCtx.createBiquadFilter(); low.type = 'lowshelf'; low.frequency.value = 110;
    const mid = audioCtx.createBiquadFilter(); mid.type = 'peaking'; mid.frequency.value = 2200; mid.Q.value = 1.1;
    const high = audioCtx.createBiquadFilter(); high.type = 'highshelf'; high.frequency.value = 7500;
    const comp = audioCtx.createDynamicsCompressor();
    src.connect(low); low.connect(mid); mid.connect(high); high.connect(comp); comp.connect(audioCtx.destination);
    dsp = { low, mid, high, comp };
  } catch (e) { dsp = null; }
}
function applyDSP(mode) {
  state.settings.dspMode = mode; $('#dspSelect').value = mode;
  if (mode !== 'std') initDSP();
  if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});
  if (!dsp) return;
  const presets = {
    std:     { l: 0, m: 0, h: 0, th: -6, r: 1.5, k: 10 },
    dolby:   { l: 5.5, m: 3.5, h: 3, th: -18, r: 3, k: 14 },
    stadium: { l: 3, m: 5, h: 4, th: -14, r: 2.5, k: 12 },
    night:   { l: -2, m: 4, h: 1, th: -32, r: 8, k: 20 },
  };
  const p = presets[mode] || presets.std;
  dsp.low.gain.value = p.l; dsp.mid.gain.value = p.m; dsp.high.gain.value = p.h;
  dsp.comp.threshold.value = p.th; dsp.comp.ratio.value = p.r; dsp.comp.knee.value = p.k;
}

function setChannels(list) {
  channels = list.map((c) => { const sv = state.order[c.id]; const ok = sv && sv.length === c.urls.length && sv.every((u) => c.urls.includes(u)); return { ...c, urls: ok ? sv : c.urls }; });
  byId = Object.fromEntries(channels.map((c) => [c.id, c]));
}
function badgeSVG(c) {
  const pal = CAT_COLORS[c.category] || { bg1: '#1E293B', bg2: '#334155', fg: '#93C5FD' }, t = mono(c.name), gid = 'g_' + c.id.replace(/[^a-zA-Z0-9_]/g, '');
  return `<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="${gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="${pal.bg2}"/><stop offset="100%" stop-color="${pal.bg1}"/></linearGradient></defs><rect width="64" height="64" rx="14" fill="url(#${gid})"/><rect x="1.5" y="1.5" width="61" height="61" rx="12.5" fill="none" stroke="${pal.fg}" stroke-opacity="0.28" stroke-width="1.5"/><text x="32" y="40" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-weight="700" font-size="${t.length > 2 ? 20 : 25}" fill="${pal.fg}">${esc(t)}</text></svg>`;
}
function swapToBadge(img) { const id = img.dataset && img.dataset.id; if (!id) return; failedLogos.add(id); const ch = byId[id]; if (ch && img.parentElement) { img.parentElement.classList.add('badge-only'); img.parentElement.innerHTML = badgeSVG(ch); } }
function logoHTML(c) { return (c.logo && !failedLogos.has(c.id)) ? `<div class="logo"><img src="${esc(c.logo)}" alt="" loading="lazy" referrerpolicy="no-referrer" data-id="${esc(c.id)}"></div>` : `<div class="logo badge-only">${badgeSVG(c)}</div>`; }
document.addEventListener('error', (e) => { if (e.target && e.target.tagName === 'IMG' && e.target.dataset && e.target.dataset.id) swapToBadge(e.target); }, true);
document.addEventListener('load', (e) => { if (e.target && e.target.tagName === 'IMG' && e.target.dataset && e.target.dataset.id && e.target.naturalWidth < 4) swapToBadge(e.target); }, true);

function cardHTML(c) {
  const fav = isFav(c.id), dead = isDeadId(c.id), pillCls = testing ? 'checking' : (dead ? 'dead' : ''), pillText = testing ? 'KONTROL' : (dead ? 'CEVRIMDISI' : 'CANLI');
  return `<div class="card ${dead ? 'is-dead' : ''}" tabindex="0" data-id="${esc(c.id)}">${logoHTML(c)}
    <div class="meta"><div class="name">${esc(c.name)}</div><div class="meta-sub"><span class="cat-tag">${esc(c.category)}</span><span class="live-pill ${pillCls}"><i class="ldot"></i>${pillText}</span></div></div>
    <div class="card-actions"><button class="act-btn play" data-play="${esc(c.id)}" title="Izle">${SVG.play}</button><button class="act-btn cast" data-cast="${esc(c.id)}" title="TV'ye Yansit">${SVG.cast}</button><button class="act-btn star ${fav ? 'on' : ''}" data-star="${esc(c.id)}" title="${fav ? 'Favoriden cikar' : 'Favoriye ekle'}">${fav ? SVG.starOn : SVG.starOff}</button><button class="act-btn edit" data-edit="${esc(c.id)}" title="Duzenle">${SVG.edit}</button></div></div>`;
}

const shown = () => channels.filter((c) => !isHidden(c.id));
function visible() {
  const q = norm(query.trim());
  return shown().filter((c) => (tab !== 'Favoriler' || isFav(c.id)) && (tab === 'Tumu' || tab === 'Favoriler' || c.category === tab) && (!q || norm(c.name).includes(q) || norm(c.category).includes(q))).sort((a, b) => Number(isDeadId(a.id)) - Number(isDeadId(b.id)));
}
function countFor(cat) { const l = shown(); return cat === 'Tumu' ? l.length : (cat === 'Favoriler' ? l.filter((c) => isFav(c.id)).length : l.filter((c) => c.category === cat).length); }
function renderTabs() { $('#tabs').innerHTML = CATS.map((c) => `<button class="tab ${c === tab ? 'active' : ''}" data-tab="${c}">${c}<i>${countFor(c)}</i></button>`).join(''); }
function renderQuick() {
  const box = $('#quick'); if (query.trim() || tab !== 'Tumu') { box.innerHTML = ''; return; }
  const ok = (id) => byId[id] && !isHidden(id), rec = state.recent.filter(ok).map((id) => byId[id]).slice(0, 8), favs = state.favorites.filter(ok).map((id) => byId[id]), pop = shown().filter((c) => ['trt1', 'trthaber', 'atv', 'kanald', 'startv', 'ntv', 'halktv', 'aspor', 'trtspor'].includes(c.id));
  const row = (t, l, e) => `<div class="qrow"><h2>${t}</h2>` + (l.length ? `<div class="qlist">${l.map(cardHTML).join('')}</div>` : `<div class="hint">${e}</div>`) + '</div>';
  let h = '<h1>Hizli baslatma</h1>'; if (rec.length) h += row('Son izlenenler', rec, ''); h += row('Favoriler', favs, 'Henuz favori yok.'); if (pop.length) h += row('Populer yayinlar', pop, ''); box.innerHTML = h;
}
function renderGrid() { const l = visible(); $('#grid').innerHTML = l.length ? l.map(cardHTML).join('') : `<div class="empty">${(!query.trim() && tab === 'Favoriler') ? 'Henuz favori kanal yok.' : 'Gosterilecek kanal bulunamadi.'}</div>`; }
function syncQuickCastBtn() {
  const btn = $('#btnQuickCast'), lbl = $('#quickCastLbl'), lastTv = savedTvs.find((d) => d.id === state.settings.lastTvId) || savedTvs[0];
  if (lastTv && !castState.active) { btn.classList.remove('hidden'); lbl.textContent = `Son TV: ${lastTv.name}`; btn.onclick = () => current && castChannelToDevice(lastTv, current); } else btn.classList.add('hidden');
}
function syncHomeCastBanner() {
  const b = $('#homeCastBanner');
  if (castState.active && castState.device) { b.classList.remove('hidden'); $('#homeCastText').textContent = `${castState.device.name}: ${current ? current.name : ''}`; } else b.classList.add('hidden');
}
function renderAll() { renderTabs(); renderQuick(); renderGrid(); updateDeadInfo(); syncQuickCastBtn(); syncHomeCastBanner(); $('#btnOnlyAlive').classList.toggle('on', !!state.settings.hideDead); }
function setQuery(v) { query = v; $('#search').value = v; $('#btnClear').classList.toggle('hidden', !v); renderQuick(); renderGrid(); }
function toggleFav(id) { const i = state.favorites.indexOf(id); if (i >= 0) state.favorites.splice(i, 1); else state.favorites.push(id); save(); renderAll(); syncPlayerStar(); toast(i >= 0 ? 'Favorilerden cikarildi' : 'Favorilere eklendi'); }

function setBadge(text, cls) { const b = $('#pBadge'); b.textContent = text; b.classList.toggle('live', cls === 'live'); b.classList.toggle('behind', cls === 'behind'); b.classList.toggle('cast', cls === 'cast'); }
const errHidden = () => $('#errBox').classList.contains('hidden');
function setBuffering(on) { $('#spinner').classList.toggle('hidden', !(on && errHidden())); }
function syncPlayerStar() { if (!current) return; const b = $('#btnPStar'), f = isFav(current.id); b.innerHTML = f ? SVG.starOn : SVG.starOff; b.classList.toggle('on', f); }
function syncPlayPauseBtn() { $('#btnPlayPause').innerHTML = video.paused ? SVG.play : SVG.pause; }
function liveEdge() { if (hls && hls.liveSyncPosition) return hls.liveSyncPosition; const s = video.seekable; return s.length ? s.end(s.length - 1) : 0; }
function behindSec() { const s = video.seekable; return s.length ? Math.max(0, liveEdge() - video.currentTime) : 0; }

function updateTimeline() {
  const bar = $('#seekBar'), timeEl = $('#seekTime'), s = video.seekable;
  if (!s.length || (liveEdge() - s.start(0)) < 2) { bar.disabled = true; bar.value = 1000; bar.style.setProperty('--pct', '100%'); timeEl.innerHTML = '<span class="live-dot"></span>CANLI'; return; }
  const start = s.start(0), end = liveEdge(), span = end - start; bar.disabled = false;
  if (!isScrubbing) {
    const ratio = Math.max(0, Math.min(1, (video.currentTime - start) / span));
    bar.value = Math.round(ratio * 1000); bar.style.setProperty('--pct', (ratio * 100).toFixed(2) + '%');
    const b = Math.max(0, end - video.currentTime); timeEl.innerHTML = b > 5 ? `-${fmt(b)}` : '<span class="live-dot"></span>CANLI';
  }
}
function updateBadge() {
  if (!current) return; syncPlayPauseBtn(); updateTimeline();
  if (castState.active) { setBadge(`TV: ${castState.device.name} (PC Sessiz)`, 'cast'); $('#btnLive').classList.add('hidden'); return; }
  if (video.readyState < 2) return;
  const h = video.videoHeight, q = h ? ' | ' + h + 'p' : '', b = behindSec();
  if (video.paused || b > 5) { setBadge(video.paused ? 'DURAKLATILDI' + q : '-' + fmt(b) + q, 'behind'); $('#btnLive').classList.remove('hidden'); }
  else { setBadge('CANLI' + q, 'live'); $('#btnLive').classList.add('hidden'); }
}
function seekBy(sec) { const s = video.seekable; if (!s.length) { osd('Geri sarma kullanilamiyor'); return; } video.currentTime = Math.max(s.start(0), Math.min(video.currentTime + sec, liveEdge())); osd((sec < 0 ? '-' : '+') + Math.abs(sec) + ' sn'); if (video.paused) video.play().catch(() => {}); updateBadge(); }
function goLive() { const e = liveEdge(); if (e) video.currentTime = e; video.play().catch(() => {}); $('#btnLive').classList.add('hidden'); osd('Canli yayina donuldu'); updateBadge(); }
function stopLoad() { clearTimeout(tWatch); clearTimeout(tStall); clearTimeout(tReco); if (hls) { hls.destroy(); hls = null; } video.pause(); video.removeAttribute('src'); video.load(); }
function hideErr() { $('#errBox').classList.add('hidden'); }
function showErr(msg) { setBuffering(false); $('#errMsg').textContent = msg; $('#errBox').classList.remove('hidden'); $('#player').classList.remove('idle'); }
function buildQuality() {
  const sel = $('#quality'); sel.innerHTML = '<option value="-1">Otomatik</option>'; if (!hls) return;
  const seen = new Set();
  hls.levels.map((l, i) => ({ l, i })).sort((a, b) => (b.l.height || 0) - (a.l.height || 0) || b.l.bitrate - a.l.bitrate).forEach(({ l, i }) => {
    const lbl = l.height ? l.height + 'p' : Math.round(l.bitrate / 1000) + ' kbps'; if (seen.has(lbl)) return; seen.add(lbl);
    const o = document.createElement('option'); o.value = String(i); o.textContent = lbl; sel.appendChild(o);
  });
  sel.value = '-1';
}
function onFail() {
  if (!current) return; clearTimeout(tWatch); clearTimeout(tStall);
  if (playedOnUrl) { playedOnUrl = false; reconnectIn(1800); return; }
  if (urlIdx + 1 < current.urls.length) { urlIdx += 1; osd(`Yedek kaynak (${urlIdx + 1}/${current.urls.length})...`); startLoad(); return; }
  urlIdx = 0; cycleFails += 1; if (cycleFails >= 2) showErr('Yayin sunucusuna ulasilamiyor. Yedek adresler deneniyor.'); reconnectIn(3000);
}
function reconnectIn(ms) { stopLoad(); setBadge('YENIDEN BAGLANIYOR', null); setBuffering(true); tReco = setTimeout(startLoad, ms); }

function startLoad() {
  if (!current) return;
  stopLoad(); playedOnUrl = false; recoverCount = 0; netRecoverCount = 0;
  setBadge('BAGLANIYOR', null); setBuffering(true); $('#btnLive').classList.add('hidden'); $('#quality').innerHTML = '<option value="-1">Otomatik</option>';
  const src = proxied(current.urls[urlIdx], current.referer, current.origin), s = state.settings;
  if (window.Hls && Hls.isSupported()) {
    hls = new Hls({
      enableWorker: true, lowLatencyMode: true, backBufferLength: s.lowSpecMode ? 45 : 120,
      maxBufferLength: s.lowSpecMode ? 15 : s.buffer, maxMaxBufferLength: s.lowSpecMode ? 30 : Math.max(90, s.buffer * 2),
      manifestLoadingMaxRetry: 1, manifestLoadingTimeOut: 5000, levelLoadingMaxRetry: 1, levelLoadingTimeOut: 5000, fragLoadingMaxRetry: 8, fragLoadingTimeOut: 8000,
    });
    hls.on(Hls.Events.MANIFEST_PARSED, () => { buildQuality(); applyVolume(); video.play().catch(() => {}); });
    hls.on(Hls.Events.LEVEL_SWITCHED, updateBadge);
    hls.on(Hls.Events.ERROR, (_, d) => {
      if (!d.fatal) return;
      if (d.type === Hls.ErrorTypes.MEDIA_ERROR && recoverCount < 3) { recoverCount += 1; if (recoverCount === 2) hls.swapAudioCodec(); hls.recoverMediaError(); return; }
      if (d.type === Hls.ErrorTypes.NETWORK_ERROR && playedOnUrl && netRecoverCount < 2) { netRecoverCount += 1; hls.startLoad(); return; }
      onFail();
    });
    hls.attachMedia(video); hls.loadSource(src);
  } else if (video.canPlayType('application/vnd.apple.mpegurl')) { video.src = src; applyVolume(); video.play().catch(() => {}); }
  else { showErr('HLS desteklenmiyor.'); return; }
  tWatch = setTimeout(onFail, 5000);
}

async function play(ch) {
  current = ch; urlIdx = 0; cycleFails = 0; state.recent = [ch.id, ...state.recent.filter((x) => x !== ch.id)].slice(0, 8); state.lastChannel = ch.id; save();
  $('#settings').classList.add('hidden'); $('#player').classList.remove('hidden'); $('#pName').textContent = ch.name;
  hideErr(); syncPlayerStar(); syncQuickCastBtn(); osd(ch.name); bumpUi();
  if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});
  if (castState.active && castState.device) {
    if (castState.device.id === 'browser:tv') startBrowserCast();
    else if (castState.device.id && castState.device.id.startsWith('remote:')) startRemoteCast();
    else castChannelToDevice(castState.device, ch);
  }
  applyVolume();
  if (ch.urls.length > 1) {
    setBadge('HIZLI BAGLANTI...', null); setBuffering(true);
    try {
      const best = await api.pick_best_url(ch.urls, ch.referer || '', ch.origin || '');
      if (current && current.id === ch.id && best) { const idx = ch.urls.indexOf(best); if (idx > 0) { ch.urls = [best, ...ch.urls.filter((u) => u !== best)]; urlIdx = 0; } }
    } catch (e) {}
  }
  if (current && current.id === ch.id) startLoad();
}

function zap(dir) { if (!current) return; let l = visible(); if (!l.some((c) => c.id === current.id)) l = shown(); if (l.length) play(l[(l.findIndex((c) => c.id === current.id) + dir + l.length) % l.length]); }
async function goHome() { if (isMini) await toggleMini(); if (isFull) await toggleFull(); if (!castState.active) { stopLoad(); hideErr(); current = null; } $('#player').classList.add('hidden'); renderAll(); }
async function toggleFull() { try { isFull = await api.toggle_fullscreen(); } catch (e) { return; } if (isFull) { isMini = false; $('#player').classList.remove('mini'); $('#btnMini').classList.remove('on'); } }
async function toggleMini() { try { isMini = await api.set_mini(!isMini, isPinned); } catch (e) { return; } isFull = false; $('#player').classList.toggle('mini', isMini); $('#btnMini').classList.toggle('on', isMini); }
async function togglePin() { isPinned = !isPinned; try { await api.set_on_top(isPinned); } catch (e) { isPinned = !isPinned; return; } $('#btnTop').classList.toggle('on', isPinned); toast(isPinned ? 'Pencere her zaman ustte' : 'Sabitleme kapatildi'); }

/* Cift Ekran Sessiz PC Modu: TV bagliyken PC daima sessiz kalir, kontrol TV'ye yonlenir */
function applyVolume() {
  const s = state.settings;
  video.volume = Math.min(1, Math.max(0, s.volume / 100));
  video.muted = castState.active ? true : !!s.muted;
  $('#vol').value = castState.active ? castState.volume : s.volume;
  const mutedIcon = castState.active ? (castState.muted || castState.volume === 0) : (s.muted || s.volume === 0);
  $('#btnMute').innerHTML = mutedIcon ? SVG.volOff : SVG.volOn;
}
function toggleMute() {
  if (castState.active) { toggleCastMute(); osd('TV Sesi: ' + (castState.muted ? 'Kapali' : 'Acik')); return; }
  state.settings.muted = !state.settings.muted; applyVolume(); save(); osd(state.settings.muted ? 'Sessiz' : 'Ses acik');
}
function togglePlayPause() {
  if (castState.active) { toggleCastPause(); return; }
  if (video.paused) video.play().catch(() => {}); else video.pause();
  updateBadge(); bumpUi();
}
function bumpUi() { const p = $('#player'); p.classList.remove('idle'); clearTimeout(tUi); tUi = setTimeout(() => { if (errHidden() && !castState.active && !isScrubbing) p.classList.add('idle'); }, 2500); }

function setSleepTimer(mins) {
  clearInterval(tSleep); if (!mins) { sleepEnd = 0; $('#sleepLeft').classList.add('hidden'); return; }
  sleepEnd = Date.now() + mins * 60000;
  const tick = async () => {
    const rem = Math.max(0, Math.ceil((sleepEnd - Date.now()) / 1000));
    if (rem <= 0) { clearInterval(tSleep); sleepEnd = 0; $('#sleepSelect').value = '0'; $('#sleepLeft').classList.add('hidden'); if (castState.active) await stopCast(false); stopLoad(); current = null; $('#player').classList.add('hidden'); renderAll(); toast('Uyku zamanlayicisi yayini kapatti.'); return; }
    $('#sleepLeft').textContent = fmt(rem); $('#sleepLeft').classList.remove('hidden');
  };
  tick(); tSleep = setInterval(tick, 1000); toast(`Uyku zamanlayicisi: ${mins} dakika`);
}

function switchCastTab(name) {
  document.querySelectorAll('.ctab').forEach((b) => b.classList.toggle('active', b.dataset.ctab === name));
  ['saved', 'auto', 'pair', 'manual', 'browser', 'remote'].forEach((n) => $('#pane' + n[0].toUpperCase() + n.slice(1)).classList.toggle('hidden', n !== name));
  if (name === 'browser') loadBrowserInfo(); if (name === 'remote') loadRemoteInfo(); if (name === 'saved') refreshSavedTvs();
  if (name === 'auto' && !$('#castDevices').children.length) scanCastDevices();
}
function syncCastUI() {
  const on = castState.active;
  $('#player').classList.toggle('casting', on); $('#castBar').classList.toggle('hidden', !on); $('#btnCast').classList.toggle('on', on);
  syncQuickCastBtn(); syncHomeCastBanner(); applyVolume(); updateBadge();
  clearInterval(tCastVol);
  if (on && castState.device) {
    $('#castDevName').textContent = `${castState.device.name} (${castState.device.type})`; $('#castChSub').textContent = current ? `Yayin: ${current.name} - Goruntu PC'de sessiz devam ediyor` : '';
    $('#btnCastPause').textContent = castState.paused ? 'Devam Ettir' : 'Duraklat';
    $('#castVol').value = castState.volume; $('#castVolPct').textContent = castState.volume + '%';
    $('#btnCastMute').innerHTML = (castState.muted || castState.volume === 0) ? SVG.volOff : SVG.volOn;
    tCastVol = setInterval(async () => {
      if (!castState.active) return;
      const r = await api.cast_get_volume().catch(() => null);
      if (r && r.ok && (r.volume !== castState.volume || r.muted !== castState.muted)) {
        castState.volume = r.volume; castState.muted = !!r.muted;
        $('#castVol').value = castState.volume; $('#castVolPct').textContent = castState.volume + '%';
        $('#btnCastMute').innerHTML = (castState.muted || castState.volume === 0) ? SVG.volOff : SVG.volOn; applyVolume();
      }
    }, 2500);
  }
}
async function openCastModal(ch = null) { current = ch || current; if (!current) { toast('Once bir kanal secin.'); return; } $('#castModal').classList.remove('hidden'); $('#netBox').classList.add('hidden'); $('#brandHelpBox').classList.add('hidden'); await refreshSavedTvs(); switchCastTab(savedTvs.length ? 'saved' : 'auto'); }
async function refreshSavedTvs() { try { savedTvs = await api.cast_saved_list(); } catch (e) { return; } renderSavedTvs(savedTvs); syncQuickCastBtn(); }
function renderSavedTvs(list) {
  const el = $('#savedTvList');
  if (!list || !list.length) { el.innerHTML = '<div class="muted" style="padding:1rem 0;text-align:center">Henuz kayitli cihaz yok. Tarama sekmesinden TV bagladiginizda buraya kaydedilir.</div>'; return; }
  el.innerHTML = list.map((d) => `<div class="dev-row"><button class="dev-item" data-saved-id="${esc(d.id)}"><div class="dev-ico">${SVG.tv}</div><div class="dev-meta"><div class="dev-name"><i class="status-dot ${d.online ? 'on' : 'off'}"></i><span>${esc(d.name)}</span></div><div class="dev-sub">${esc(d.manufacturer || 'TV')} | ${esc(d.ip)} | ${d.online ? 'Cevrimici' : 'Cevrimdisi'}</div></div><span class="dev-tag ${d.type === 'DLNA' ? 'dlna' : ''}">${esc(d.type)}</span></button><button class="icon-btn" data-ren-saved="${esc(d.id)}" title="Isim duzenle">${SVG.edit}</button><button class="icon-btn" data-del-saved="${esc(d.id)}" title="Unut">${SVG.trash}</button></div>`).join('');
  el.querySelectorAll('[data-saved-id]').forEach((b) => { const d = list.find((x) => x.id === b.dataset.savedId); b.onclick = () => d && castChannelToDevice(d, current); });
  el.querySelectorAll('[data-ren-saved]').forEach((b) => { b.onclick = async () => { const d = list.find((x) => x.id === b.dataset.renSaved); const nn = window.prompt('Yeni TV adi:', d ? d.name : ''); if (nn && nn.trim()) { const r = await api.cast_rename_paired(b.dataset.renSaved, nn.trim()).catch(() => null); if (r && r.ok) { savedTvs = r.saved; renderSavedTvs(savedTvs); syncQuickCastBtn(); } } }; });
  el.querySelectorAll('[data-del-saved]').forEach((b) => { b.onclick = async () => { const r = await api.cast_remove_paired(b.dataset.delSaved).catch(() => null); if (r && r.ok) { savedTvs = r.saved; renderSavedTvs(savedTvs); syncQuickCastBtn(); } }; });
}
async function scanCastDevices() {
  const el = $('#castDevices'); $('#castScanning').classList.remove('hidden'); el.innerHTML = '';
  let res; try { res = await api.cast_discover(); } catch (e) { res = { devices: [], saved: [] }; }
  $('#castScanning').classList.add('hidden');
  if (res.saved) { savedTvs = res.saved; renderSavedTvs(savedTvs); syncQuickCastBtn(); }
  const devs = res.devices || [];
  if (!devs.length) { el.innerHTML = '<div class="muted" style="padding:.8rem 0;text-align:center">Otomatik taramada TV bulunamadi. TV Marka Yardimi, PIN/Onay veya Manuel IP sekmelerini kullanin.</div>'; return; }
  el.innerHTML = devs.map((d) => `<button class="dev-item" data-dev-id="${esc(d.id)}"><div class="dev-ico">${SVG.tv}</div><div class="dev-meta"><div class="dev-name">${esc(d.name)}</div><div class="dev-sub">${esc(d.manufacturer)} | ${esc(d.model)} | ${esc(d.ip)}</div></div><span class="dev-tag ${d.type === 'DLNA' ? 'dlna' : ''}">${esc(d.type)}</span></button>`).join('');
  el.querySelectorAll('[data-dev-id]').forEach((b) => { const d = devs.find((x) => x.id === b.dataset.devId); b.onclick = () => d && castChannelToDevice(d, current); });
}
async function startPairing(mode) {
  const ip = $('#pairIp').value.trim(), m = $('#pairMsg'); if (!ip) { m.textContent = 'TV IP adresini girin.'; return; }
  $('#pinBox').classList.add('hidden'); m.textContent = 'TV ekraninda onay bekleniyor...';
  const r = await api.cast_pair_start(ip, mode).catch(() => ({ ok: false }));
  if (!r.ok) { m.textContent = r.error || 'Eslestirme basarisiz.'; return; }
  if (r.needsPin) { $('#pinBox').classList.remove('hidden'); m.textContent = r.message; $('#pairPinInput').focus(); return; }
  if (r.paired && r.device) { await refreshSavedTvs(); await castChannelToDevice(r.device, current); }
}
async function submitPairingPin() { const pin = $('#pairPinInput').value.trim(), m = $('#pairMsg'); if (!pin) return; const r = await api.cast_pair_pin(pin).catch(() => ({ ok: false })); if (!r.ok) { m.textContent = r.error || 'PIN hatali.'; return; } $('#pinBox').classList.add('hidden'); await refreshSavedTvs(); await castChannelToDevice(r.device, current); }
async function connectManualIp() { const ip = $('#manualIp').value.trim(); if (!ip) { toast('TV IP girin.'); return; } const r = await api.cast_manual(ip).catch(() => ({ ok: false })); if (!r.ok) { toast(r.error || 'Baglanilamadi.'); return; } await castChannelToDevice(r.device, current); }
async function loadBrowserInfo() { try { const i = await api.cast_browser_info(); $('#tvWebUrl').textContent = i.tvUrl; $('#qrBox').innerHTML = i.qrSvg; } catch (e) {} }
async function startBrowserCast() { if (!current) return; const r = await api.cast_browser_activate({ id: current.id, name: current.name, urls: current.urls, logo: current.logo || '', referer: current.referer || '', origin: current.origin || '' }).catch(() => ({ ok: false })); if (!r.ok) { toast(r.error || 'Baslatilamadi.'); return; } castState = { active: true, device: r.device, paused: false, volume: 80, muted: false }; $('#castModal').classList.add('hidden'); $('#player').classList.remove('hidden'); syncCastUI(); if (!video.getAttribute('src')) startLoad(); toast(`TV tarayicisindan ${r.tvUrl} acin.`); }
async function loadRemoteInfo() { try { const i = await api.cast_remote_info(state.settings.roomCode || ''); state.settings.roomCode = i.room; save(); $('#roomCodeDisplay').textContent = i.room; $('#remoteWebUrl').textContent = i.remoteUrl; $('#remoteQrBox').innerHTML = i.qrSvg; } catch (e) {} }
async function startRemoteCast() { if (!current) return; const r = await api.cast_remote_activate(state.settings.roomCode, { id: current.id, name: current.name, urls: current.urls, logo: current.logo || '', referer: current.referer || '', origin: current.origin || '' }).catch(() => ({ ok: false })); if (!r.ok) { toast(r.error || 'Hata'); return; } castState = { active: true, device: r.device, paused: false, volume: 80, muted: false }; $('#castModal').classList.add('hidden'); $('#player').classList.remove('hidden'); syncCastUI(); if (!video.getAttribute('src')) startLoad(); toast(`Oda ${r.room} aktif.`); }
async function castChannelToDevice(dev, ch) {
  if (!ch) return; toast(`${dev.name} baglaniyor...`);
  const r = await api.cast_play(dev.id, { id: ch.id, name: ch.name, urls: ch.urls, logo: ch.logo || '', referer: ch.referer || '', origin: ch.origin || '' }).catch(() => ({ ok: false }));
  if (!r.ok) { toast(r.error || 'TV yayini baslatilamadi.'); return; }
  state.settings.lastTvId = (r.device || dev).id; save(); await refreshSavedTvs();
  castState = { active: true, device: r.device || dev, paused: false, volume: typeof r.volume === 'number' ? r.volume : 50, muted: !!r.muted };
  $('#castModal').classList.add('hidden'); $('#player').classList.remove('hidden'); syncCastUI();
  if (!video.getAttribute('src')) startLoad();
  toast(`${castState.device.name} ekranina aktarildi (PC sesi kapatildi).`);
}
async function toggleCastPause() { if (!castState.active) return; const r = await api.cast_toggle_pause().catch(() => ({ ok: false })); if (r.ok) { castState.paused = !!r.paused; syncCastUI(); } }
async function setCastVolume(val) { if (!castState.active) return; val = Math.max(0, Math.min(100, parseInt(val, 10) || 0)); castState.volume = val; if (val > 0) castState.muted = false; syncCastUI(); await api.cast_volume(val).catch(() => {}); }
async function toggleCastMute() { if (!castState.active) return; const r = await api.cast_toggle_mute().catch(() => ({ ok: false })); if (r.ok) { castState.muted = !!r.muted; syncCastUI(); } }
async function stopCast(resumeSound = true) {
  try { await api.cast_stop(); } catch (e) {}
  castState = { active: false, device: null, paused: false, volume: 50, muted: false };
  syncCastUI();
  if (resumeSound && current) { if (!video.getAttribute('src')) startLoad(); osd('TV kapatildi, ses PCye dondu'); }
}
async function toggleNetStatus() {
  const b = $('#netBox'); if (!b.classList.contains('hidden')) { b.classList.add('hidden'); return; }
  b.innerHTML = 'Denetleniyor...'; b.classList.remove('hidden');
  const st = await api.network_status().catch(() => null); if (!st) { b.innerHTML = 'Alinamadi.'; return; }
  b.innerHTML = `<div><b>Gercek Yerel IP:</b> ${esc(st.lanIp)} | <b>Port:</b> ${st.port} | <b>Proxy:</b> ${st.reachable ? 'Acik' : 'Kapali'} | <b>Chromecast:</b> ${st.pychromecast ? 'Hazir' : 'Eksik'}</div><div style="margin:.45rem 0"><button id="btnAllowFw" class="btn">Ag Erisim Izni Ver (Windows Firewall)</button></div><code>${esc(st.ruleCmd)}</code>`;
  $('#btnAllowFw').onclick = async () => { const r = await api.allow_firewall().catch(() => ({ ok: false, msg: 'Hata' })); toast(r.msg || 'Tamam'); };
}

function openChannelModal(ch = null) {
  $('#chId').value = ch ? ch.id : ''; $('#chName').value = ch ? ch.name : ''; $('#chCat').value = ch ? ch.category : 'Ulusal';
  $('#chUrls').value = ch ? ch.urls.join('\n') : ''; $('#chLogo').value = ch ? (ch.logo || '') : ''; $('#chRef').value = ch ? (ch.referer || '') : '';
  $('#chModalTitle').textContent = ch ? `Duzenle: ${ch.name}` : 'Yeni Kanal / M3U8 Ekle';
  $('#btnChDelete').classList.toggle('hidden', !(ch && ch.custom)); $('#channelModal').classList.remove('hidden'); $('#chName').focus();
}
async function submitChannelForm(e) {
  e.preventDefault();
  const cid = $('#chId').value.trim(), urls = $('#chUrls').value.split(/\r?\n/).map((u) => u.trim()).filter(Boolean);
  const r = await api.save_channel({ id: cid, name: $('#chName').value.trim(), category: $('#chCat').value, urls, logo: $('#chLogo').value.trim(), referer: $('#chRef').value.trim() }).catch(() => ({ ok: false }));
  if (!r.ok) { toast(r.error || 'Kaydedilemedi.'); return; }
  failedLogos.delete(r.id); delete state.order[r.id]; state.dead = state.dead.filter((x) => x !== r.id); save();
  setChannels(r.channels); renderAll(); $('#channelModal').classList.add('hidden');
  if (current && current.id === r.id && byId[r.id]) play(byId[r.id]); toast('Kanal kaydedildi.');
}
async function deleteCustomChannel() { const r = await api.delete_channel($('#chId').value.trim()).catch(() => ({ ok: false })); if (r.ok) { setChannels(r.channels); renderAll(); $('#channelModal').classList.add('hidden'); toast('Kaldirildi.'); } }

function updateDeadInfo() { $('#deadInfo').textContent = state.lastTest ? `${state.dead.length} kanal yanit vermiyor` : 'Otomatik dogrulanir'; }
async function runTest(silent = false) {
  if (testing) return; testing = true; $('#btnTest').disabled = true; $('#probeBanner').classList.remove('hidden');
  const ok = await api.start_test(channels.map((c) => ({ id: c.id, name: c.name, category: c.category, urls: c.urls, logo: c.logo, referer: c.referer, origin: c.origin })), 2.0, state.settings.lowSpecMode ? 12 : 24).catch(() => false);
  if (!ok) { testing = false; $('#btnTest').disabled = false; $('#probeBanner').classList.add('hidden'); return; }
  const poll = async () => {
    const p = await api.test_progress().catch(() => null);
    if (!p) { testing = false; $('#btnTest').disabled = false; $('#probeBanner').classList.add('hidden'); return; }
    $('#probeBanner').textContent = `Tarama: ${p.done}/${p.total}`; $('#testInfo').textContent = p.running ? `Test ediliyor... ${p.done}/${p.total}` : '';
    if (p.running) { setTimeout(poll, 600); return; }
    state.dead = p.dead; state.lastTest = Date.now(); state.order = { ...state.order, ...p.order };
    setChannels(channels); save(); testing = false; $('#btnTest').disabled = false; $('#probeBanner').classList.add('hidden'); renderAll();
    if (!silent) toast(`Test bitti: ${p.total - p.dead.length} aktif, ${p.dead.length} yanitsiz.`);
  };
  poll();
}
async function syncIptvTr(silent = false) {
  $('#btnSyncIptv').disabled = true; $('#btnTopSync').disabled = true; if (!silent) toast('Turksat guncel listesi cekiliyor...');
  const r = await api.sync_iptv_tr().catch(() => ({ ok: false, error: 'Baglanti hatasi.' }));
  $('#btnSyncIptv').disabled = false; $('#btnTopSync').disabled = false;
  if (!r.ok) { if (!silent) toast(r.error || 'Alinamadi.'); return; }
  state.dead = []; setChannels(r.channels); renderAll();
  if (!silent) notice(`Guncellendi: +${r.added} yeni, ${r.updated} yedek eklendi (${r.count} kanal).`);
  runTest(true);
}
async function checkUpdate(silent) {
  if (updating) return;
  const u = (state.settings.channelsUrl || '').trim(); if (!u) { if (!silent) toast('channels.json adresi girin.'); return; }
  updating = true; const r = await api.update_channels(u).catch(() => ({ ok: false })); updating = false;
  if (r.ok && r.updated) { setChannels(r.channels); renderAll(); notice(`Liste guncellendi (${r.count})`); }
}

function applySettings() {
  const s = state.settings;
  document.body.classList.toggle('low-spec', !!s.lowSpecMode);
  document.documentElement.style.fontSize = (16 * s.uiScale / 100) + 'px';
  $('#dim').style.opacity = String(1 - s.brightness / 100);
  $('#setLow').checked = !!s.lowSpecMode; $('#setHw').checked = !!s.hwAccel; $('#setAuto').checked = !!s.autoplayLast;
  $('#setHide').checked = !!s.hideDead; $('#setUpd').checked = !!s.autoUpdate;
  $('#setBuffer').value = s.buffer; $('#bufVal').textContent = s.buffer;
  $('#setScale').value = s.uiScale; $('#scaleVal').textContent = s.uiScale;
  $('#setBright').value = s.brightness; $('#brightVal').textContent = s.brightness;
  $('#setUrl').value = s.channelsUrl || ''; applyVolume(); applyDSP(s.dspMode || 'std');
}
function bindSettings() {
  const s = () => state.settings;
  $('#btnSettings').onclick = () => $('#settings').classList.toggle('hidden');
  $('#btnPSettings').onclick = () => $('#settings').classList.toggle('hidden');
  $('#btnSClose').onclick = () => $('#settings').classList.add('hidden');
  $('#setLow').onchange = (e) => { s().lowSpecMode = e.target.checked; applySettings(); save(); toast(s().lowSpecMode ? 'Hafif mod aktif' : 'Tam mod aktif'); };
  $('#setHw').onchange = (e) => { s().hwAccel = e.target.checked; save(); toast('Yeniden baslatmada gecerli olur.'); };
  $('#setAuto').onchange = (e) => { s().autoplayLast = e.target.checked; save(); };
  $('#setUpd').onchange = (e) => { s().autoUpdate = e.target.checked; save(); };
  $('#setHide').onchange = (e) => { s().hideDead = e.target.checked; save(); renderAll(); };
  $('#setBuffer').oninput = (e) => { s().buffer = parseInt(e.target.value, 10); $('#bufVal').textContent = s().buffer; if (hls) hls.config.maxBufferLength = s().buffer; save(); };
  $('#setScale').oninput = (e) => { s().uiScale = parseInt(e.target.value, 10); applySettings(); save(); };
  $('#setBright').oninput = (e) => { s().brightness = parseInt(e.target.value, 10); applySettings(); save(); };
  $('#setUrl').onchange = (e) => { s().channelsUrl = e.target.value.trim(); save(); };
  $('#btnUpdate').onclick = () => { s().channelsUrl = $('#setUrl').value.trim(); save(); checkUpdate(false); };
  $('#btnTest').onclick = () => runTest(false);
  $('#btnSyncIptv').onclick = () => syncIptvTr(false); $('#btnTopSync').onclick = () => syncIptvTr(false);
}

function bindPlayer() {
  $('#btnBack').onclick = goHome;
  $('#btnRetry').onclick = () => { cycleFails = 0; urlIdx = 0; startLoad(); };
  $('#btnPStar').onclick = () => current && toggleFav(current.id);
  $('#btnPEdit').onclick = () => current && openChannelModal(current);
  $('#btnPlayPause').onclick = togglePlayPause; $('#btnMute').onclick = toggleMute;
  $('#btnFull').onclick = toggleFull; $('#btnMini').onclick = toggleMini; $('#btnTop').onclick = togglePin;
  $('#btnLive').onclick = goLive; $('#btnSeekLiveBadge').onclick = goLive;
  $('#btnBack30').onclick = () => seekBy(-30); $('#btnBack15').onclick = () => seekBy(-15); $('#btnFwd15').onclick = () => seekBy(15);
  $('#btnCast').onclick = () => openCastModal();
  $('#dspSelect').onchange = (e) => { applyDSP(e.target.value); save(); osd(`Ses Modu: ${$('#dspSelect').options[$('#dspSelect').selectedIndex].text}`); };
  $('#sleepSelect').onchange = (e) => setSleepTimer(parseInt(e.target.value, 10));

  const sb = $('#seekBar'), tip = $('#seekTip');
  sb.addEventListener('mousedown', () => { isScrubbing = true; bumpUi(); });
  sb.addEventListener('mousemove', (e) => {
    const s = video.seekable; if (!s.length || sb.disabled) { tip.classList.add('hidden'); return; }
    const rect = sb.getBoundingClientRect(), ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const start = s.start(0), end = liveEdge(), b = Math.max(0, end - (start + ratio * (end - start)));
    tip.textContent = b > 5 ? `-${fmt(b)}` : 'CANLI'; tip.style.left = (ratio * 100).toFixed(1) + '%'; tip.classList.remove('hidden');
  });
  sb.addEventListener('mouseleave', () => tip.classList.add('hidden'));
  sb.addEventListener('input', (e) => {
    isScrubbing = true; bumpUi();
    const s = video.seekable; if (!s.length) return;
    const start = s.start(0), end = liveEdge(), ratio = parseInt(e.target.value, 10) / 1000;
    sb.style.setProperty('--pct', (ratio * 100).toFixed(2) + '%');
    const b = Math.max(0, end - (start + ratio * (end - start)));
    $('#seekTime').innerHTML = b > 5 ? `-${fmt(b)}` : '<span class="live-dot"></span>CANLI';
  });
  sb.addEventListener('change', (e) => {
    isScrubbing = false; const s = video.seekable; if (!s.length) return;
    const start = s.start(0), end = liveEdge(), ratio = parseInt(e.target.value, 10) / 1000;
    video.currentTime = Math.max(start, Math.min(start + ratio * (end - start), end)); updateBadge(); bumpUi();
  });
  window.addEventListener('mouseup', () => { if (isScrubbing) { isScrubbing = false; bumpUi(); } });

  $('#btnCastPrev').onclick = () => zap(-1); $('#btnCastNext').onclick = () => zap(1);
  $('#btnCastPause').onclick = toggleCastPause; $('#btnCastMute').onclick = toggleCastMute;
  $('#btnCastVolDown').onclick = () => setCastVolume(castState.volume - 5); $('#btnCastVolUp').onclick = () => setCastVolume(castState.volume + 5);
  $('#castVol').oninput = (e) => { const v = parseInt(e.target.value, 10); $('#castVolPct').textContent = v + '%'; };
  $('#castVol').onchange = (e) => setCastVolume(e.target.value);
  $('#btnCastStop').onclick = () => stopCast(true);

  document.querySelectorAll('.ctab').forEach((b) => { b.onclick = () => switchCastTab(b.dataset.ctab); });
  $('#btnCastClose').onclick = () => $('#castModal').classList.add('hidden');
  $('#btnBrandHelp').onclick = () => $('#brandHelpBox').classList.toggle('hidden');
  $('#btnRefreshSaved').onclick = refreshSavedTvs; $('#btnGoScan').onclick = () => switchCastTab('auto'); $('#btnRescan').onclick = scanCastDevices;
  $('#btnManualConnect').onclick = connectManualIp;
  $('#btnPairPrompt').onclick = () => startPairing('prompt'); $('#btnPairPinMode').onclick = () => startPairing('pin'); $('#btnPairPinSubmit').onclick = submitPairingPin;
  $('#btnCopyTvUrl').onclick = async () => { try { await navigator.clipboard.writeText($('#tvWebUrl').textContent.trim()); toast('Kopyalandi.'); } catch (e) {} };
  $('#btnStartBrowserCast').onclick = startBrowserCast;
  $('#btnNewRoomCode').onclick = async () => { state.settings.roomCode = ''; await loadRemoteInfo(); };
  $('#btnCopyRemoteCode').onclick = async () => { try { await navigator.clipboard.writeText(state.settings.roomCode); toast('Oda kodu kopyalandi.'); } catch (e) {} };
  $('#btnStartRemoteCast').onclick = startRemoteCast; $('#btnNetStatus').onclick = toggleNetStatus;
  $('#castModal').addEventListener('click', (e) => { if (e.target.id === 'castModal') $('#castModal').classList.add('hidden'); });

  $('#vol').oninput = (e) => {
    const v = parseInt(e.target.value, 10);
    if (castState.active) { setCastVolume(v); return; }
    state.settings.volume = v; state.settings.muted = false; applyVolume(); save();
  };
  $('#quality').onchange = (e) => { if (hls) hls.currentLevel = parseInt(e.target.value, 10); e.target.blur(); };
  video.addEventListener('playing', () => { clearTimeout(tWatch); clearTimeout(tStall); playedOnUrl = true; cycleFails = 0; hideErr(); setBuffering(false); updateBadge(); bumpUi(); });
  video.addEventListener('pause', updateBadge); video.addEventListener('play', updateBadge);
  video.addEventListener('waiting', () => { setBuffering(true); clearTimeout(tStall); tStall = setTimeout(onFail, 8000); });
  video.addEventListener('canplay', () => { clearTimeout(tWatch); setBuffering(false); });
  video.addEventListener('timeupdate', updateBadge); video.addEventListener('resize', updateBadge);
  video.addEventListener('error', () => { if (current && video.getAttribute('src')) onFail(); });
  video.addEventListener('dblclick', () => { if (isMini) toggleMini(); else toggleFull(); });
  video.addEventListener('mousedown', async (e) => { if (!isMini || e.button !== 0) return; drag = { sx: e.screenX, sy: e.screenY, busy: false }; try { await api.drag_start(); } catch (err) { drag = null; } });
  window.addEventListener('mousemove', (e) => { if (!drag || drag.busy) return; drag.busy = true; const d = drag; api.drag_move(e.screenX - d.sx, e.screenY - d.sy).catch(() => {}).finally(() => { d.busy = false; }); });
  window.addEventListener('mouseup', () => { drag = null; });
  $('#player').addEventListener('mousemove', bumpUi); $('#player').addEventListener('mousedown', bumpUi);
}

function bindHome() {
  $('#home').addEventListener('click', (e) => {
    const p = e.target.closest('[data-play]'); if (p && byId[p.dataset.play]) { play(byId[p.dataset.play]); return; }
    const ca = e.target.closest('[data-cast]'); if (ca && byId[ca.dataset.cast]) { openCastModal(byId[ca.dataset.cast]); return; }
    const ed = e.target.closest('[data-edit]'); if (ed && byId[ed.dataset.edit]) { openChannelModal(byId[ed.dataset.edit]); return; }
    const st = e.target.closest('[data-star]'); if (st) { toggleFav(st.dataset.star); return; }
    const tb = e.target.closest('[data-tab]'); if (tb) { tab = tb.dataset.tab; renderAll(); return; }
    const cd = e.target.closest('.card'); if (cd && byId[cd.dataset.id]) play(byId[cd.dataset.id]);
  });
  $('#btnOnlyAlive').onclick = () => { state.settings.hideDead = !state.settings.hideDead; $('#setHide').checked = state.settings.hideDead; save(); renderAll(); };
  $('#btnHomeRemote').onclick = () => $('#player').classList.remove('hidden');
  $('#btnHomeCastStop').onclick = () => stopCast(true);
  $('#search').addEventListener('input', (e) => setQuery(e.target.value));
  $('#btnClear').onclick = () => { setQuery(''); $('#search').focus(); };
  $('#btnAddChannel').onclick = () => openChannelModal(null);
  $('#btnChClose').onclick = () => $('#channelModal').classList.add('hidden'); $('#btnChCancel').onclick = () => $('#channelModal').classList.add('hidden');
  $('#chForm').addEventListener('submit', submitChannelForm); $('#btnChDelete').onclick = deleteCustomChannel;
  $('#channelModal').addEventListener('click', (e) => { if (e.target.id === 'channelModal') $('#channelModal').classList.add('hidden'); });
}

function bindKeys() {
  document.addEventListener('keydown', async (e) => {
    const tgt = e.target, typing = tgt && tgt.matches && tgt.matches('input[type=text],input[type=search],textarea,select');
    if ((e.ctrlKey || e.metaKey) && e.code === 'KeyF') { e.preventDefault(); if (current) await goHome(); $('#settings').classList.add('hidden'); $('#search').focus(); return; }
    if (e.key === 'Escape') {
      e.preventDefault();
      if (!$('#castModal').classList.contains('hidden')) { $('#castModal').classList.add('hidden'); return; }
      if (!$('#channelModal').classList.contains('hidden')) { $('#channelModal').classList.add('hidden'); return; }
      if (!$('#settings').classList.contains('hidden')) { $('#settings').classList.add('hidden'); return; }
      if (typing) { if (tgt.id === 'search' && tgt.value) setQuery(''); else tgt.blur(); return; }
      if (current) { if (isFull) await toggleFull(); else if (isMini) await toggleMini(); else await goHome(); } else if (query) setQuery('');
      return;
    }
    if (typing) return;
    if (e.key === 'Enter' && tgt.classList && tgt.classList.contains('card') && byId[tgt.dataset.id]) { play(byId[tgt.dataset.id]); return; }
    if (!current) return;
    bumpUi();
    if (e.key === 'ArrowUp') { e.preventDefault(); zap(-1); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); zap(1); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); seekBy(-15); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); seekBy(15); }
    else if (e.code === 'KeyF') { e.preventDefault(); toggleFull(); }
    else if (e.code === 'KeyM') { e.preventDefault(); toggleMute(); }
    else if (e.code === 'Space') { e.preventDefault(); togglePlayPause(); }
  });
}

async function boot() {
  if (booted) return; booted = true;
  api = window.pywebview.api;
  const data = await api.boot();
  proxy = data.proxy || proxy; savedTvs = data.savedTvs || [];
  const st = data.state || {};
  state = { favorites: st.favorites || [], recent: st.recent || [], lastChannel: st.lastChannel || null, dead: st.dead || [], lastTest: st.lastTest || 0, order: st.order || {}, settings: { ...DEFAULTS, ...(st.settings || {}) } };
  setChannels(data.channels || []); applySettings(); bindSettings(); bindPlayer(); bindHome(); bindKeys(); renderAll();
  if (state.settings.autoplayLast && byId[state.lastChannel]) play(byId[state.lastChannel]);
  setTimeout(() => runTest(true), 800);
  if (state.settings.autoUpdate && state.settings.channelsUrl) setTimeout(() => checkUpdate(true), 2500);
}
if (window.pywebview && window.pywebview.api) boot();
else window.addEventListener('pywebviewready', boot);
})();
