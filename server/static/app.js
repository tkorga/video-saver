// Video Saver web page: paste a link, preview it, pick a quality, download.
// Talks to the server's /api (docs/API.md). The API key comes from the link the server prints (#key=...)
// and is remembered in this browser only.

(() => {
  'use strict';

  const KEY_STORE = 'video-saver-key';
  const QUALITY_STORE = 'video-saver-quality';
  const RECENT_STORE = 'video-saver-recent';
  const RECENT_MAX = 8;
  const $ = (id) => document.getElementById(id);

  const QUALITY_TEXT = {
    best: { name: 'Best', note: 'Highest quality that plays everywhere (iPhone Photos, Mac, Windows).' },
    max: { name: 'Max', note: 'Highest resolution the site has. Some players (older QuickTime/Photos) may not open it; VLC and browsers will.' },
    '720p': { name: '720p', note: 'Smaller file, still sharp on a phone.' },
    audio: { name: 'Audio', note: 'Just the sound, as an M4A file.' },
  };

  const state = { key: null, info: null, url: '', quality: 'best', jobId: null, polling: null, shareFile: null };

  // ---------- storage (may be unavailable in private browsing) ----------
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* not saved; still works this visit */ } },
    remove(k) { try { localStorage.removeItem(k); } catch { /* ignore */ } },
  };

  // ---------- API ----------
  async function api(path, body) {
    const res = await fetch(path, {
      method: body ? 'POST' : 'GET',
      headers: { 'Content-Type': 'application/json', 'X-API-Key': state.key || '' },
      body: body ? JSON.stringify(body) : undefined,
    });
    let data = {};
    try { data = await res.json(); } catch { /* not JSON */ }
    if (!res.ok) {
      const err = new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong. Try again.');
      err.status = res.status;
      throw err;
    }
    return data;
  }

  // ---------- helpers ----------
  const show = (el, on = true) => { el.hidden = !on; };
  const setError = (el, msg) => { el.textContent = msg || ''; show(el, !!msg); };

  function busy(button, on, label) {
    button.disabled = on;
    button.classList.toggle('loading', on);
    if (label) button.textContent = label;
  }

  function duration(seconds) {
    if (!seconds && seconds !== 0) return '';
    const s = Math.round(seconds);
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = String(s % 60).padStart(2, '0');
    return h ? `${h}:${String(m).padStart(2, '0')}:${r}` : `${m}:${r}`;
  }

  function size(bytes) {
    if (!bytes) return '';
    const mb = bytes / 1048576;
    return mb >= 1000 ? `${(mb / 1024).toFixed(1)} GB` : mb >= 10 ? `${Math.round(mb)} MB` : `${mb.toFixed(1)} MB`;
  }

  // The first http(s) link in some pasted text (share sheets often add words around it).
  function findLink(text) {
    const match = (text || '').match(/https?:\/\/[^\s<>"']+/i);
    return match ? match[0].replace(/[),.;!?]+$/, '') : (text || '').trim();
  }

  const isIOS = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);

  // ---------- connect ----------
  function readKeyFromAddress() {
    const hash = new URLSearchParams(location.hash.slice(1));
    const key = hash.get('key');
    if (key) {
      store.set(KEY_STORE, key);
      hash.delete('key');
      const rest = hash.toString();
      history.replaceState(null, '', location.pathname + location.search + (rest ? `#${rest}` : ''));
    }
    return key || store.get(KEY_STORE);
  }

  async function connect(key) {
    state.key = key;
    if (!key) return showConnect();
    try {
      // /api/jobs/x needs the key: 404 means the key is right, 401 means it's wrong.
      await api('/api/jobs/check');
    } catch (err) {
      if (err.status === 401) {
        store.remove(KEY_STORE);
        state.key = null;
        return showConnect('That key didn\'t work. Use the link from the Mac\'s Terminal window.');
      }
      if (err.status === 429) return showConnect(err.message);
      if (err.status !== 404) return showConnect('Can\'t reach the Mac. Is Video Saver still running there?');
    }
    showApp();
  }

  function showConnect(message) {
    show($('connect'));
    show($('app'), false);
    show($('forget'), false);
    setStatus(false);
    setError($('key-error'), message);
  }

  function showApp() {
    show($('connect'), false);
    show($('app'));
    show($('forget'));
    setStatus(true);
    const shared = new URLSearchParams(location.search).get('url');
    if (shared) {
      $('url').value = findLink(shared);
      history.replaceState(null, '', location.pathname);
      onInput();
      lookup();
    } else if (!matchMedia('(pointer: coarse)').matches) {
      $('url').focus();
    }
  }

  function setStatus(connected) {
    const el = $('status');
    el.textContent = connected ? 'Connected' : 'Not connected';
    el.classList.toggle('off', !connected);
    show(el);
  }

  // ---------- look up a link ----------
  function onInput() {
    show($('clear'), !!$('url').value);
    setError($('link-error'), '');
  }

  async function lookup(event) {
    if (event) event.preventDefault();
    const url = findLink($('url').value);
    if (!url) return setError($('link-error'), 'Paste a link to a video first.');
    if (!/^https?:\/\//i.test(url)) return setError($('link-error'), 'That doesn\'t look like a link. It should start with https://');
    $('url').value = url;
    stopPolling();
    show($('result'), false);
    setError($('link-error'), '');
    busy($('lookup'), true, 'Looking…');
    try {
      const info = await api('/api/info', { url });
      state.info = info;
      state.url = url;
      renderResult(info);
    } catch (err) {
      if (err.status === 401) return showConnect('This browser was disconnected. Use the link from the Mac\'s Terminal window.');
      setError($('link-error'), err.message);
    } finally {
      busy($('lookup'), false, 'Get video');
    }
  }

  function renderResult(info) {
    const thumb = $('thumb');
    if (info.thumbnail) {
      thumb.src = info.thumbnail;
      show(thumb);
      thumb.onerror = () => show(thumb, false);
    } else {
      show(thumb, false);
    }
    $('title').textContent = info.title || 'Video';
    $('details').textContent = [info.site, info.uploader, duration(info.duration)].filter(Boolean).join(' · ');

    // Offer only choices that differ: no "Max" when it's the same as "Best", no "720p" for small videos.
    const q = info.qualities || {};
    const offered = Object.keys(QUALITY_TEXT).filter((k) => {
      if (!q[k]) return false;
      if (k === 'max') return q.max !== q.best;
      if (k === '720p') return q['720p'] !== q.best;
      return true;
    });
    const remembered = store.get(QUALITY_STORE);
    state.quality = offered.includes(remembered) ? remembered : offered[0] || 'best';

    const list = $('quality-list');
    list.replaceChildren(...offered.map((k) => {
      const label = document.createElement('label');
      const input = Object.assign(document.createElement('input'), { type: 'radio', name: 'quality', value: k, checked: k === state.quality });
      input.addEventListener('change', () => { state.quality = k; store.set(QUALITY_STORE, k); updateQuality(); });
      const name = document.createElement('b');
      name.textContent = QUALITY_TEXT[k].name;
      const detail = document.createElement('span');
      detail.textContent = k === 'audio' ? 'M4A' : q[k] === QUALITY_TEXT[k].name ? 'Smaller file' : q[k];
      label.append(input, name, detail);
      return label;
    }));
    show($('qualities'), offered.length > 1);
    updateQuality();

    show($('download'));
    show($('progress'), false);
    show($('done'), false);
    show($('result'));
    $('result').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function updateQuality() {
    $('quality-note').textContent = QUALITY_TEXT[state.quality].note;
    $('download').textContent = state.quality === 'audio' ? 'Download audio' : 'Download video';
  }

  // ---------- download ----------
  async function download() {
    busy($('download'), true, 'Starting…');
    setError($('link-error'), '');
    try {
      const job = await api('/api/jobs', { url: state.url, quality: state.quality });
      state.jobId = job.id;
      show($('download'), false);
      show($('qualities'), false);
      show($('progress'));
      renderProgress(job);
      state.polling = setInterval(poll, 700);
    } catch (err) {
      setError($('link-error'), err.message);
    } finally {
      busy($('download'), false);
      updateQuality();
    }
  }

  async function poll() {
    try {
      const job = await api(`/api/jobs/${state.jobId}`);
      renderProgress(job);
      if (job.status === 'done') {
        stopPolling();
        finish(job);
      } else if (job.status === 'error') {
        stopPolling();
        failed(job.error);
      }
    } catch (err) {
      stopPolling();
      failed(err.message);
    }
  }

  function stopPolling() {
    clearInterval(state.polling);
    state.polling = null;
  }

  function renderProgress(job) {
    const bar = $('bar').parentElement;
    const pct = Math.round((job.progress || 0) * 100);
    const waiting = job.status === 'queued' || (job.status === 'downloading' && !job.progress);
    bar.classList.toggle('indeterminate', waiting || job.status === 'finishing');
    bar.setAttribute('aria-valuenow', String(pct));
    $('bar').style.width = waiting || job.status === 'finishing' ? '' : `${pct}%`;
    let text = 'Getting the video ready…';
    if (job.status === 'downloading' && job.progress) {
      const parts = [`Downloading ${pct}%`];
      if (job.speed) parts.push(`${size(job.speed)}/s`);
      if (job.eta) parts.push(`${duration(job.eta)} left`);
      text = parts.join(' · ');
    } else if (job.status === 'finishing') {
      text = 'Finishing up…';
    }
    $('progress-text').textContent = text;
  }

  // iPhone and iPad can hand a file straight to the share sheet, where "Save Video" puts it in Photos.
  // That needs the whole file in memory, so very large files still go to Files as a normal download.
  const SHARE_MAX_BYTES = 400 * 1024 * 1024;

  function canShareFiles() {
    if (!isIOS || !navigator.canShare) return false;
    try {
      return navigator.canShare({ files: [new File(['x'], 'x.mp4', { type: 'video/mp4' })] });
    } catch {
      return false;
    }
  }

  function finish(job) {
    show($('progress'), false);
    const link = $('again');
    link.href = job.file;
    link.setAttribute('download', job.filename || '');
    const sharable = canShareFiles() && job.filename.endsWith('.mp4') && job.size && job.size <= SHARE_MAX_BYTES;
    $('done-text').textContent = `${sharable ? 'Ready' : 'Saved'}${job.size ? ` (${size(job.size)})` : ''}.${sharable ? '' : ' Check your downloads.'}`;
    link.textContent = sharable ? 'Save to Files' : 'Download again';
    show($('ios-tip'), isIOS && !sharable);
    show($('share-box'), sharable);
    $('another').classList.toggle('primary', !sharable); // one main button at a time
    show($('done'));
    remember({ url: state.url, title: state.info?.title || job.title || 'Video', site: state.info?.site || job.site, at: Date.now() });
    if (sharable) prepareShare(job);
    else link.click(); // starts the download in the browser
  }

  // Fetch the finished file now, so tapping "Save to Photos" can open the share sheet straight away
  // (iPhone only allows that right after a tap).
  async function prepareShare(job) {
    const button = $('save-photos');
    busy(button, true, 'Getting it ready…');
    state.shareFile = null;
    try {
      const res = await fetch(job.file);
      if (!res.ok) throw new Error('fetch failed');
      const blob = await res.blob();
      const file = new File([blob], job.filename, { type: blob.type || 'video/mp4' });
      if (!navigator.canShare({ files: [file] })) throw new Error('cannot share');
      state.shareFile = file;
      busy(button, false, 'Save to Photos');
    } catch {
      // Fall back to a normal download, with the Files instructions.
      show($('share-box'), false);
      show($('ios-tip'));
      $('again').textContent = 'Download again';
      $('done-text').textContent = `Saved${job.size ? ` (${size(job.size)})` : ''}. Check your downloads.`;
      $('again').click();
    }
  }

  async function saveToPhotos() {
    if (!state.shareFile) return;
    try {
      await navigator.share({ files: [state.shareFile] });
    } catch (err) {
      if (err.name !== 'AbortError') {
        show($('ios-tip'));
        setError($('link-error'), 'Couldn\'t open the share sheet. Use Save to Files instead.');
      }
    }
  }

  function failed(message) {
    show($('progress'), false);
    show($('download'));
    show($('qualities'), Object.keys(state.info?.qualities || {}).length > 1);
    setError($('link-error'), message || 'The download failed. Try again.');
  }

  function reset() {
    stopPolling();
    state.shareFile = null;
    state.info = null;
    $('url').value = '';
    onInput();
    show($('result'), false);
    $('url').focus();
  }

  // ---------- recent downloads (this browser only) ----------
  function readRecent() {
    try {
      const list = JSON.parse(store.get(RECENT_STORE) || '[]');
      return Array.isArray(list) ? list.filter((r) => r && typeof r.url === 'string' && typeof r.title === 'string') : [];
    } catch {
      return [];
    }
  }

  function remember(entry) {
    const list = [entry, ...readRecent().filter((r) => r.url !== entry.url)].slice(0, RECENT_MAX);
    store.set(RECENT_STORE, JSON.stringify(list));
    renderRecent();
  }

  function ago(time) {
    const minutes = Math.round((Date.now() - time) / 60000);
    if (minutes < 1) return 'just now';
    if (minutes < 60) return `${minutes} min ago`;
    const hours = Math.round(minutes / 60);
    if (hours < 24) return `${hours} h ago`;
    return new Date(time).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
  }

  function renderRecent() {
    const list = readRecent();
    show($('recent'), list.length > 0);
    $('recent-list').replaceChildren(...list.map((r) => {
      const item = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      button.setAttribute('aria-label', `Get again: ${r.title}`);
      const title = Object.assign(document.createElement('span'), { className: 'r-title', textContent: r.title });
      const meta = Object.assign(document.createElement('span'), { className: 'r-meta', textContent: [r.site, ago(r.at)].filter(Boolean).join(' · ') });
      button.append(title, meta);
      button.addEventListener('click', () => {
        $('url').value = r.url;
        onInput();
        lookup();
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
      item.append(button);
      return item;
    }));
  }

  // ---------- wire up ----------
  $('link-form').addEventListener('submit', lookup);
  $('url').addEventListener('input', onInput);
  $('url').addEventListener('paste', () => setTimeout(() => { onInput(); if (findLink($('url').value).startsWith('http')) lookup(); }, 0));
  $('clear').addEventListener('click', reset);
  $('download').addEventListener('click', download);
  $('another').addEventListener('click', reset);
  $('save-photos').addEventListener('click', saveToPhotos);
  $('clear-recent').addEventListener('click', () => { store.remove(RECENT_STORE); renderRecent(); });
  renderRecent();
  $('forget').addEventListener('click', () => { store.remove(KEY_STORE); state.key = null; showConnect(); });

  if (navigator.clipboard?.readText) {
    show($('paste'));
    $('paste').addEventListener('click', async () => {
      try {
        $('url').value = findLink(await navigator.clipboard.readText());
        onInput();
        if ($('url').value) lookup();
      } catch {
        setError($('link-error'), 'Couldn\'t read the clipboard. Long-press the box and choose Paste.');
      }
    });
  }

  $('key-form').addEventListener('submit', (event) => {
    event.preventDefault();
    const key = $('key-input').value.trim();
    if (!key) return;
    store.set(KEY_STORE, key);
    $('key-input').value = '';
    connect(key);
  });

  fetch('/api/health').then((r) => r.json()).then((h) => {
    $('site-list').replaceChildren(...h.sites.map((name) => Object.assign(document.createElement('li'), { textContent: name })));
  }).catch(() => {});

  // Opening the key link in a tab that already shows this page only changes the #part, so listen for that too.
  window.addEventListener('hashchange', () => {
    if (new URLSearchParams(location.hash.slice(1)).has('key')) connect(readKeyFromAddress());
  });

  connect(readKeyFromAddress());
})();
