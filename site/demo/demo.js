// Demo mode for the GitHub Pages site. Loaded before the real app.js, it answers the app's /api calls
// with sample data in the browser, so the demo runs the same page as the real app with no server.
// Only the sample link works; nothing is sent anywhere.

(() => {
  'use strict';

  const SAMPLE_URL = 'https://www.youtube.com/watch?v=aqz-KE-bpKQ';
  const SAMPLE = {
    site: 'YouTube',
    title: 'Big Buck Bunny 60fps 4K - Official Blender Foundation Short Film',
    uploader: 'Blender',
    duration: 635,
    thumbnail: 'samples/big-buck-bunny.jpg',
    url: SAMPLE_URL,
    qualities: { best: '1080p · 60fps', max: '2160p · 60fps', '720p': '720p · 60fps', audio: 'Audio (M4A)' },
  };
  // A 5-second excerpt stands in for the full download.
  const FILES = {
    video: { file: 'samples/big-buck-bunny-sample.mp4', filename: 'Big Buck Bunny (5-second demo sample).mp4', size: 165614 },
    audio: { file: 'samples/big-buck-bunny-sample.m4a', filename: 'Big Buck Bunny (5-second demo sample).m4a', size: 81800 },
  };
  // What the real download would weigh, for a believable progress line.
  const FULL_SIZE = { best: 313562217, max: 1250000000, '720p': 191338661, audio: 30760667 };
  const DOWNLOAD_MS = 3500;

  try { localStorage.setItem('video-saver-key', 'demo'); } catch { /* the app still connects below */ }
  if (!location.hash.includes('key=')) history.replaceState(null, '', `${location.pathname}${location.search}#key=demo`);

  const sitesReady = fetch('sites.json').then((r) => r.json());
  const jobs = new Map();
  const realFetch = window.fetch.bind(window);

  const reply = (status, body) =>
    Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }));

  async function siteFor(url) {
    const { sites } = await sitesReady;
    let host;
    try {
      const u = new URL(url.trim());
      if (!/^https?:$/.test(u.protocol)) return null;
      host = u.hostname.toLowerCase();
    } catch {
      return null;
    }
    return sites.find((s) => s.domains.some((d) => host === d || host.endsWith(`.${d}`)))?.name || null;
  }

  const isSample = (url) => /(?:youtube\.com\/watch\?v=|youtu\.be\/)aqz-KE-bpKQ/.test(url);

  function jobView(job) {
    const elapsed = Date.now() - job.started;
    const progress = Math.min(elapsed / DOWNLOAD_MS, 1);
    const done = elapsed >= DOWNLOAD_MS + 600;
    const files = FILES[job.quality === 'audio' ? 'audio' : 'video'];
    const total = FULL_SIZE[job.quality];
    return {
      id: job.id,
      site: 'YouTube',
      quality: job.quality,
      title: SAMPLE.title,
      status: done ? 'done' : progress >= 1 ? 'finishing' : elapsed < 400 ? 'queued' : 'downloading',
      progress: done ? 1 : progress,
      speed: total / (DOWNLOAD_MS / 1000),
      eta: Math.max(0, Math.ceil((DOWNLOAD_MS - elapsed) / 1000)),
      error: '',
      filename: done ? files.filename : '',
      size: done ? files.size : null,
      file: done ? files.file : null,
    };
  }

  window.fetch = async (input, init = {}) => {
    const url = new URL(typeof input === 'string' ? input : input.url, location.href);
    const at = url.pathname.indexOf('/api/');
    if (at === -1) return realFetch(input, init);
    const path = url.pathname.slice(at);
    const body = init.body ? JSON.parse(init.body) : {};
    await new Promise((r) => setTimeout(r, 250)); // feel like a network

    if (path === '/api/health') {
      const { sites } = await sitesReady;
      return reply(200, { ok: true, version: 'demo', sites: sites.map((s) => s.name), qualities: ['best', 'max', '720p', 'audio'] });
    }
    if (path === '/api/info') {
      if (!(await siteFor(body.url || ''))) return reply(400, { detail: "That link isn't from a supported site. See the list under the box." });
      if (!isSample(body.url)) return reply(422, { detail: 'This demo only works with the sample link. Install Video Saver on your Mac to save any video.' });
      await new Promise((r) => setTimeout(r, 700));
      return reply(200, SAMPLE);
    }
    if (path === '/api/jobs' && init.method === 'POST') {
      const job = { id: Math.random().toString(36).slice(2), quality: body.quality || 'best', started: Date.now() };
      jobs.set(job.id, job);
      return reply(202, jobView(job));
    }
    const match = path.match(/^\/api\/jobs\/([^/]+)$/);
    if (match) {
      const job = jobs.get(match[1]);
      return job ? reply(200, jobView(job)) : reply(404, { detail: 'That download has expired. Start it again.' });
    }
    return reply(404, { detail: 'Not found' });
  };

  // A banner saying what this is, and a button that fills in the sample link.
  document.addEventListener('DOMContentLoaded', () => {
    const banner = document.createElement('div');
    banner.className = 'demo-banner';
    banner.innerHTML =
      '<p><b>Demo.</b> Runs in your browser with one sample video, and gives you a 5-second clip of it. ' +
      'To save any video, <a href="../#install">install Video Saver</a> on your Mac.</p>';
    document.querySelector('.top').after(banner);

    const tryButton = document.createElement('button');
    tryButton.type = 'button';
    tryButton.className = 'link demo-try';
    tryButton.textContent = 'Try the sample link';
    tryButton.addEventListener('click', () => {
      const input = document.getElementById('url');
      input.value = SAMPLE_URL;
      input.dispatchEvent(new Event('input'));
      document.getElementById('link-form').requestSubmit();
    });
    document.getElementById('link-form').append(tryButton);

    const style = document.createElement('style');
    style.textContent = `
      .demo-banner { background: var(--accent-soft); border-radius: 14px; padding: 10px 14px; margin: 8px 0 4px; font-size: 14px; }
      .demo-banner p { margin: 0; }
      .demo-banner a { color: inherit; font-weight: 600; }
      .demo-try { display: block; margin: 12px auto 0; font-size: 15px; }
      #forget { display: none; }`;
    document.head.append(style);
  });
})();
