/* Denza AI Studio — Mobile-first control panel (vanilla JS, zero build step) */
(function () {
  'use strict';

  const LS_SETTINGS = 'denza_settings_v1';
  const LS_UI = 'denza_ui_v1';

  const DEFAULT_BRAIN = {
    brand_name: 'Denza',
    page_handle: '@yourpage',
    niche: 'AI tools and practical tech news for Indian creators',
    search_query: 'AI tools India technology',
    language: 'hinglish',
    voice: 'en-IN-NeerjaNeural',
    voice_rate: '+8%',
    target_duration_sec: 38,
    resolution: '720x1280',
    mode: 'approve',
    paused: false,
    qc_min_score: 72,
    daily_post_limit: 4,
    banned_words: ['guaranteed profit', '100% guarantee', 'sure shot'],
    custom_instructions: 'Hook pehle 2 second mein sharp ho. Fake statistics ya unverified views/income claims mat banao.',
    rss_feeds: [],
    auto_post_youtube: false,
    youtube_privacy: 'private',
    auto_post_instagram: false,
    autopilot_enabled: false,
    team_mode_enabled: false,
  };

  const SAMPLE_JOB = {
  "id": "denza-sample-01",
  "is_sample": true,
  "status": "awaiting_approval",
  "created_at": "2026-12-24T14:30:00Z",
  "duration_sec": 42.18,
  "resolution": "720x1280",
  "video_url": "assets/sample.mp4",
  "thumbnail": "assets/sample-cover.jpg",
  "llm_provider": "demo",
  "script": {
    "topic": "UK-India AI partnership update",
    "headline": "4 UK AI firms partner with India",
    "hook": "AI world mein ek fresh international deal aayi hai — creators ko kya fayda?",
    "scenes": [
      {
        "narration": "AI world mein ek fresh international deal aayi hai — creators ko kya fayda?",
        "visual_query": "ai technology abstract",
        "on_screen": "AI DEAL NEWS"
      },
      {
        "narration": "UK AI Minister ke announcement ke mutabik, chaar British AI companies ne Indian developers ke saath naye partnerships announce kiye hain.",
        "visual_query": "developers teamwork technology",
        "on_screen": "4 AI PARTNERSHIPS"
      },
      {
        "narration": "Aise collaborations ka matlab hota hai local developers ko global AI tools aur research tak aur tezi se access mil sakta hai.",
        "visual_query": "coding laptop screen",
        "on_screen": "WHAT IT MEANS"
      },
      {
        "narration": "Lekin yaad raho, partnership ka announcement aur ready product mein farq hota hai — real tools ka launch kab hoga woh official update se hi pata chalega.",
        "visual_query": "tech keynote stage",
        "on_screen": "KEEP IT REAL"
      },
      {
        "narration": "Aisi honest AI updates aur tools ki jaankari ke liye follow karo aur yeh reel save kar lo.",
        "visual_query": "smartphone social media",
        "on_screen": "SAVE & FOLLOW"
      }
    ],
    "caption": "UK ke AI Minister ke announcement ke aadhar par 4 British AI firms aur Indian developers ke partnerships ki quick Hinglish breakdown. Official launch updates ke liye primary sources follow karo.",
    "hashtags": [
      "ai",
      "ainews",
      "tech",
      "creators",
      "hinglish"
    ],
    "sources": [
      "https://news.google.com/"
    ]
  },
  "qc": {
    "score": 100,
    "passed": true,
    "critical": false,
    "estimated_seconds": 41.6,
    "word_count": 102,
    "checks": [
      {
        "name": "Hook strength & length",
        "passed": true,
        "detail": "14 words — scroll-stopping window mein hai"
      },
      {
        "name": "Scene pacing structure",
        "passed": true,
        "detail": "5 scenes — fast visual switching"
      },
      {
        "name": "Duration fit",
        "passed": true,
        "detail": "Est. 41.6s (target ~38s)"
      },
      {
        "name": "Policy & false-claim filter",
        "passed": true,
        "detail": "Koi banned phrase ya guarantee claim nahi"
      },
      {
        "name": "Originality / anti-repeat",
        "passed": true,
        "detail": "Recent posts se distinct hook"
      },
      {
        "name": "Source grounding",
        "passed": true,
        "detail": "1 source link attached"
      }
    ]
  }
};

  const state = {
    tab: 'studio',
    filter: 'all',
    search: '',
    jobs: [],
    brain: Object.assign({}, DEFAULT_BRAIN),
    bannedList: [],
    settings: loadLS(LS_SETTINGS, { repo: '', branch: 'main', token: '' }),
    ui: loadLS(LS_UI, { theme: 'dark', hideSample: false }),
    verified: false,
    lastFocus: null,
    jobsUpdatedAt: null,
    liveDataError: null,
  };

  function loadLS(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      const value = raw ? Object.assign({}, fallback, JSON.parse(raw)) : Object.assign({}, fallback);
      // Migrate legacy settings that may contain a token from older dashboard versions.
      if (key === LS_SETTINGS) {
        // Migrate legacy credentials and validate persisted repository routing values.
        if (Object.prototype.hasOwnProperty.call(value, 'token')) delete value.token;
        const repoParts = typeof value.repo === 'string' ? value.repo.split('/') : [];
        if (repoParts.length !== 2 || !/^[\w.-]+\/[\w.-]+$/.test(value.repo) || repoParts.some(function (part) { return part === '.' || part === '..'; })) value.repo = '';
        if (typeof value.branch !== 'string' || !/^[A-Za-z0-9._/-]{1,100}$/.test(value.branch) ||
            value.branch.charAt(0) === '/' || value.branch.charAt(value.branch.length - 1) === '/' ||
            value.branch.indexOf('..') !== -1 || value.branch.indexOf('//') !== -1) value.branch = 'main';
        try { localStorage.setItem(key, JSON.stringify(value)); } catch (_) {}
      }
      return value;
    } catch (_) {
      return Object.assign({}, fallback);
    }
  }
  function saveLS(key, obj) {
    try {
      const value = Object.assign({}, obj);
      // Keep repository preferences, but never write access tokens to localStorage.
      if (key === LS_SETTINGS) delete value.token;
      localStorage.setItem(key, JSON.stringify(value));
    } catch (_) {}
  }
  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function safeMediaUrl(value) {
    if (typeof value !== 'string' || !value.trim()) return '';
    const raw = value.trim();
    // Reject protocol-relative URLs and executable/data schemes.
    if (raw.indexOf('//') === 0 || raw.indexOf('\\\\') !== -1) return '';
    try {
      const parsed = new URL(raw, location.href);
      if (parsed.username || parsed.password) return '';
      if (parsed.protocol !== 'https:' && !(parsed.protocol === 'http:' && parsed.origin === location.origin)) return '';
      return parsed.href;
    } catch (_) {
      return '';
    }
  }
  function icon(name) {
    return '<svg class="ico" aria-hidden="true"><use href="#i-' + name + '"></use></svg>';
  }
  function $(id) { return document.getElementById(id); }

  function detectRepoFromUrl() {
    if (state.settings.repo) return state.settings.repo;
    const host = location.hostname || '';
    if (host.endsWith('.github.io')) {
      const owner = host.split('.')[0];
      const seg = (location.pathname || '/').split('/').filter(Boolean)[0];
      if (owner && seg && seg !== 'assets' && seg !== 'data') return owner + '/' + seg;
    }
    return '';
  }

  /* ---------- Toast & Modals ---------- */
  function toast(msg, actionLabel, actionFn) {
    const region = $('toast-region');
    const el = document.createElement('div');
    el.className = 'toast';
    el.innerHTML = '<span>' + esc(msg) + '</span>';
    if (actionLabel && typeof actionFn === 'function') {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.textContent = actionLabel;
      btn.addEventListener('click', function () {
        el.remove();
        actionFn();
      });
      el.appendChild(btn);
    }
    region.appendChild(el);
    setTimeout(function () { if (el.parentNode) el.remove(); }, 7000);
  }

  function openModal(id) {
    state.lastFocus = document.activeElement;
    const m = $(id);
    m.hidden = false;
    document.body.classList.add('modal-open');
    const focusable = m.querySelector('input:not([disabled]), button:not([disabled]), a[href], select:not([disabled]), textarea:not([disabled])');
    if (focusable) setTimeout(function () { focusable.focus(); }, 20);
  }

  function closeModal(m) {
    if (!m) return;
    const vid = m.querySelector('video');
    if (vid) { try { vid.pause(); vid.removeAttribute('src'); vid.load(); } catch (_) {} }
    m.hidden = true;
    if (!document.querySelector('.modal-backdrop:not([hidden])')) document.body.classList.remove('modal-open');
    if (state.lastFocus && state.lastFocus.focus) state.lastFocus.focus();
  }

  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Tab') return;
    const modal = document.querySelector('.modal-backdrop:not([hidden])');
    if (!modal) return;
    const items = Array.from(modal.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'))
      .filter(function (el) { return el.offsetParent !== null; });
    if (!items.length) { e.preventDefault(); return; }
    const first = items[0], last = items[items.length - 1];
    if (e.shiftKey && (document.activeElement === first || !modal.contains(document.activeElement))) {
      e.preventDefault(); last.focus();
    } else if (!e.shiftKey && (document.activeElement === last || !modal.contains(document.activeElement))) {
      e.preventDefault(); first.focus();
    }
  });

  document.querySelectorAll('[data-close-modal]').forEach(function (btn) {
    btn.addEventListener('click', function () { closeModal(btn.closest('.modal-backdrop')); });
  });
  document.querySelectorAll('.modal-backdrop').forEach(function (bd) {
    bd.addEventListener('click', function (e) { if (e.target === bd) closeModal(bd); });
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      document.querySelectorAll('.modal-backdrop:not([hidden])').forEach(closeModal);
    }
  });

  /* ---------- Theme & Navigation ---------- */
  function applyTheme() {
    document.documentElement.setAttribute('data-theme', state.ui.theme === 'dark' ? 'dark' : 'light');
    $('theme-icon').innerHTML = '<use href="#i-' + (state.ui.theme === 'dark' ? 'sun' : 'moon') + '"></use>';
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', state.ui.theme === 'dark' ? '#090b0f' : '#f4f5f7');
  }
  $('theme-btn').addEventListener('click', function () {
    state.ui.theme = state.ui.theme === 'dark' ? 'light' : 'dark';
    saveLS(LS_UI, state.ui);
    applyTheme();
  });

  function switchTab(tab) {
    state.tab = tab;
    document.querySelectorAll('.view').forEach(function (v) { v.classList.toggle('active', v.id === 'view-' + tab); });
    document.querySelectorAll('[data-tab]').forEach(function (b) {
      const active = b.getAttribute('data-tab') === tab;
      b.classList.toggle('active', active);
      if (b.classList.contains('tab-btn') || b.classList.contains('bnav-btn')) {
        if (active) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
      }
    });
    const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
  }

  document.querySelectorAll('[data-tab]').forEach(function (b) {
    b.addEventListener('click', function () { switchTab(b.getAttribute('data-tab')); });
  });
  $('brand-home').addEventListener('click', function (e) { e.preventDefault(); switchTab('studio'); });
  $('head-new-run').addEventListener('click', function () { switchTab('run'); });
  $('side-run-btn').addEventListener('click', function () { switchTab('run'); });
  $('side-edit-brain').addEventListener('click', function () { switchTab('brain'); });

  function openSettings(feedbackMsg) {
    $('s-repo').value = state.settings.repo || detectRepoFromUrl();
    $('s-branch').value = state.settings.branch || 'main';
    $('s-token').value = state.settings.token || '';
    setFeedback('settings-feedback', feedbackMsg || '', '');
    openModal('settings-modal');
  }
  $('settings-btn').addEventListener('click', function () { openSettings(''); });
  $('side-connect-btn').addEventListener('click', function () { openSettings(''); });

  $('toggle-token-vis').addEventListener('click', function () {
    const inp = $('s-token');
    const show = inp.type === 'password';
    inp.type = show ? 'text' : 'password';
    $('toggle-token-vis').textContent = show ? 'Hide' : 'Show';
  });

  /* ---------- GitHub API ---------- */
  function ghHeaders() {
    return {
      'Accept': 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      'Authorization': 'Bearer ' + state.settings.token,
    };
  }

  async function ghRequest(path, options) {
    options = options || {};
    const method = options.method || 'GET';
    const headers = ghHeaders();
    if (options.body) headers['Content-Type'] = 'application/json';
    const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timeoutId = controller ? setTimeout(function () { controller.abort(); }, 30000) : null;
    try {
      const resp = await fetch('https://api.github.com' + path, {
        method: method,
        headers: headers,
        body: options.body ? JSON.stringify(options.body) : undefined,
        cache: 'no-store',
        signal: controller ? controller.signal : undefined,
      });
      let data = {};
      try { data = await resp.json(); } catch (_) {}
      if (!resp.ok) {
        let msg = data && data.message ? data.message : ('HTTP ' + resp.status);
        if (resp.status === 403 && resp.headers.get('X-RateLimit-Remaining') === '0') {
          msg = 'GitHub API rate limit reached. Kuch der baad retry karo.';
        } else if (resp.status === 403) {
          msg = 'GitHub ne request deny ki. Repository Contents/Actions permissions aur branch access check karo.';
        } else if (resp.status === 404) {
          msg = 'GitHub resource nahi mila. Repository, branch, workflow path aur token access check karo.';
        }
        const err = new Error(msg);
        err.status = resp.status;
        throw err;
      }
      return data;
    } catch (requestError) {
      if (requestError && requestError.name === 'AbortError') {
        throw new Error('GitHub request timed out after 30 seconds. Network check karke retry karo.');
      }
      throw requestError;
    } finally {
      if (timeoutId !== null) clearTimeout(timeoutId);
    }
  }

  function b64EncodeUnicode(str) {
    const bytes = new TextEncoder().encode(str);
    let bin = '';
    for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    return btoa(bin);
  }
  function b64DecodeUnicode(b64) {
    const bin = atob(b64.replace(/\n/g, ''));
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder().decode(bytes);
  }

  async function writeRepoFile(path, contentStr, message) {
    const repo = state.settings.repo;
    const branch = state.settings.branch || 'main';
    const encodedPath = path.split('/').map(encodeURIComponent).join('/');
    const endpoint = '/repos/' + repo + '/contents/' + encodedPath;
    async function attempt(allowRetry) {
      let sha;
      try {
        const meta = await ghRequest(endpoint + '?ref=' + encodeURIComponent(branch));
        sha = meta.sha;
      } catch (e) {
        // A missing file is the only expected GET failure; permission, rate-limit,
        // timeout and network failures must stop before attempting a write.
        if (e.status !== 404) throw e;
      }
      const body = { message: message, content: b64EncodeUnicode(contentStr), branch: branch };
      if (sha) body.sha = sha;
      try {
        await ghRequest(endpoint, { method: 'PUT', body: body });
      } catch (e) {
        // A single fresh read handles a concurrent update without masking other errors.
        if (allowRetry && (e.status === 409 || e.status === 422)) return attempt(false);
        throw e;
      }
    }
    return attempt(true);
  }

  function requireConnection(reasonText) {
    openSettings('Live action ke liye pehle GitHub token connect karo. ' + (reasonText || ''));
  }

  /* ---------- Connection & Settings ---------- */
  function setFeedback(id, text, kind) {
    const el = $(id);
    el.textContent = text || '';
    el.className = 'form-feedback' + (kind ? ' ' + kind : '');
  }

  function updateConnectionUI() {
    const hasTok = Boolean(state.settings.token);
    const hasRepo = Boolean(state.settings.repo || detectRepoFromUrl());
    const live = state.verified && hasTok && hasRepo;
    $('conn-pill').classList.toggle('connected', live);
    $('conn-label').textContent = live ? 'Connected' : (hasTok ? 'Session only' : 'Demo mode');

    $('chk-repo').classList.toggle('done', hasRepo);
    $('chk-token').classList.toggle('done', hasTok);
    $('chk-live').classList.toggle('done', live);

    const repo = state.settings.repo || detectRepoFromUrl();
    const base = repo ? 'https://github.com/' + repo : 'https://github.com';
    $('link-secrets').href = base + (repo ? '/settings/secrets/actions' : '');
    $('link-actions').href = base + (repo ? '/actions' : '');
    $('link-pages').href = base + (repo ? '/settings/pages' : '');
  }

  $('settings-form').addEventListener('submit', async function (e) {
    e.preventDefault();
    const repo = $('s-repo').value.trim().replace(/^https?:\/\/github\.com\//i, '').replace(/\.git$/, '').replace(/\/+$/, '');
    const branch = $('s-branch').value.trim() || 'main';
    const token = $('s-token').value.trim();
    if (!/^[\w.-]+\/[\w.-]+$/.test(repo)) {
      setFeedback('settings-feedback', 'Repository format sahi nahi hai. Example: yourusername/denza-ai', 'err');
      return;
    }
    if (!token) {
      setFeedback('settings-feedback', 'Personal Access Token paste karo (repo aur workflow permissions ke saath).', 'err');
      return;
    }
    const btn = $('settings-save-btn');
    btn.disabled = true;
    btn.textContent = 'Verifying…';
    setFeedback('settings-feedback', 'GitHub API se connection check ho raha hai…', '');
    const prevToken = state.settings.token;
    state.settings.token = token;
    try {
      const info = await ghRequest('/repos/' + repo);
      state.settings.repo = repo;
      state.settings.branch = branch;
      state.verified = true;
      saveLS(LS_SETTINGS, state.settings);
      updateConnectionUI();
      setFeedback('settings-feedback', 'Connected! Repo: ' + info.full_name, 'ok');
      closeModal($('settings-modal'));
      toast('GitHub connect ho gaya. Ab Brain Save aur Approve live chalenge.');
      loadLiveData(true);
      loadRuns();
    } catch (err) {
      state.settings.token = prevToken;
      let hint = err.message;
      if (err.status === 401) hint = 'Token invalid ya expire ho gaya (401). Naya PAT generate karke paste karo.';
      else if (err.status === 404) hint = 'Repo nahi mila ya token ko access nahi hai (404). Repo public hai ya token mein Contents access hai check karo.';
      setFeedback('settings-feedback', hint, 'err');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Verify & Save';
    }
  });

  $('settings-clear-btn').addEventListener('click', function () {
    state.settings.token = '';
    $('s-token').value = '';
    state.verified = false;
    saveLS(LS_SETTINGS, state.settings);
    updateConnectionUI();
    closeModal($('settings-modal'));
    toast('GitHub token is browser se hata diya.');
  });

  /* ---------- Status & Data ---------- */
  async function fetchLocalJSON(rel) {
    const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timeoutId = controller ? setTimeout(function () { controller.abort(); }, 10000) : null;
    try {
      const r = await fetch(rel + '?ts=' + Date.now(), {
        cache: 'no-store',
        signal: controller ? controller.signal : undefined,
        headers: { 'Accept': 'application/json' },
      });
      if (!r.ok) return null;
      const contentType = r.headers && r.headers.get('Content-Type');
      if (contentType && !/application\/(?:[a-z.+-]*\+)?json\b/i.test(contentType)) return null;
      return await r.json();
    } catch (_) {
      return null;
    } finally {
      if (timeoutId !== null) clearTimeout(timeoutId);
    }
  }

  async function loadLiveData(silent) {
    try {
      let statusData = null;
      let brainData = null;
      if (state.verified && state.settings.token && state.settings.repo) {
        try {
          const stRes = await ghRequest('/repos/' + state.settings.repo + '/contents/docs/data/status.json?ref=' + encodeURIComponent(state.settings.branch || 'main'));
          statusData = JSON.parse(b64DecodeUnicode(stRes.content));
          const bRes = await ghRequest('/repos/' + state.settings.repo + '/contents/docs/data/brain.json?ref=' + encodeURIComponent(state.settings.branch || 'main'));
          brainData = JSON.parse(b64DecodeUnicode(bRes.content));
          state.liveDataError = null;
        } catch (liveError) {
          state.liveDataError = liveError && liveError.message ? liveError.message : 'Live GitHub sync failed';
          statusData = await fetchLocalJSON('data/status.json');
          brainData = await fetchLocalJSON('data/brain.json');
        }
      } else {
        statusData = await fetchLocalJSON('data/status.json');
        brainData = await fetchLocalJSON('data/brain.json');
      }
      if (statusData && Array.isArray(statusData.queue)) {
        state.jobs = statusData.queue;
        state.jobsUpdatedAt = statusData.updated_at || null;
      }
      if (brainData && typeof brainData === 'object') {
        state.brain = Object.assign({}, DEFAULT_BRAIN, brainData);
        state.bannedList = Array.isArray(state.brain.banned_words) ? state.brain.banned_words.slice() : [];
      }
      renderJobs();
      populateBrainForm();
      updateSidebarBrain();
      if (!silent) {
        const t = new Date().toLocaleTimeString();
        toast('Queue refreshed at ' + t);
      }
    } catch (err) {
      if (!silent) toast('Refresh error: ' + err.message);
    }
  }

  $('refresh-btn').addEventListener('click', function () {
    const btn = $('refresh-btn');
    btn.classList.add('spin');
    loadLiveData(false).finally(function () { btn.classList.remove('spin'); });
  });
  $('runs-refresh-btn').addEventListener('click', loadRuns);

  const carouselForm = $('carousel-form');
  const carouselFields = $('carousel-fields');
  const carouselSubmit = $('carousel-submit');

  function setCarouselEnabled(enabled) {
    carouselFields.disabled = !enabled;
    carouselSubmit.disabled = !enabled;
  }

  function renderCarouselRuns(runs) {
    const box = $('carousel-runs-list');
    box.textContent = '';
    if (!runs.length) {
      const empty = document.createElement('p');
      empty.className = 'job-meta';
      empty.textContent = 'Abhi koi carousel run nahi mila.';
      box.appendChild(empty);
      return;
    }
    runs.forEach(function (run) {
      const row = document.createElement('div');
      row.className = 'run-row';
      const main = document.createElement('div');
      main.className = 'run-row-main';
      const title = document.createElement('div');
      title.className = 'run-row-title';
      title.textContent = run.display_title || run.name || 'Carousel workflow';
      const sub = document.createElement('div');
      sub.className = 'run-row-sub';
      sub.textContent = formatDate(run.created_at) + (run.event ? ' · ' + run.event : '');
      main.appendChild(title);
      main.appendChild(sub);
      const actions = document.createElement('div');
      actions.className = 'carousel-run-actions';
      const status = document.createElement('span');
      const completed = run.status === 'completed';
      status.className = 'pill ' + (completed && run.conclusion === 'success' ? 'pill-posted' : (completed ? 'pill-rejected' : 'pill-review'));
      status.textContent = completed ? (run.conclusion || 'completed') : (run.status || 'queued');
      const link = document.createElement('a');
      link.href = run.html_url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = 'Open run';
      link.setAttribute('aria-label', 'Open carousel workflow run on GitHub');
      actions.appendChild(status);
      actions.appendChild(link);
      if (run.status === 'completed' && run.conclusion === 'success') {
        const previewButton = document.createElement('button');
        previewButton.type = 'button';
        previewButton.className = 'btn btn-ghost btn-sm';
        previewButton.textContent = 'Preview & download';
        previewButton.addEventListener('click', function () { loadCarouselArtifact(run); });
        actions.appendChild(previewButton);
      }
      row.appendChild(main);
      row.appendChild(actions);
      box.appendChild(row);
    });
  }

  const CAROUSEL_ZIP_MAX_BYTES = 50 * 1024 * 1024;
  const CAROUSEL_ZIP_MAX_ENTRIES = 100;
  const CAROUSEL_ZIP_MAX_ENTRY_BYTES = 8 * 1024 * 1024;
  const CAROUSEL_ZIP_MAX_TOTAL_BYTES = 24 * 1024 * 1024;

  async function collectBoundedStream(stream, limit) {
    const reader = stream.getReader();
    const chunks = [];
    let total = 0;
    try {
      while (true) {
        const part = await reader.read();
        if (part.done) break;
        total += part.value.byteLength;
        if (total > limit) {
          await reader.cancel();
          throw new Error('ZIP entry expanded beyond the preview size limit.');
        }
        chunks.push(part.value);
      }
    } finally {
      reader.releaseLock();
    }
    const output = new Uint8Array(total);
    let offset = 0;
    chunks.forEach(function (chunk) { output.set(chunk, offset); offset += chunk.byteLength; });
    return output;
  }

  async function readZipEntry(bytes, entry) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const offset = entry.localHeaderOffset;
    if (!Number.isSafeInteger(offset) || offset < 0 || offset + 30 > bytes.length ||
        view.getUint32(offset, true) !== 0x04034b50) {
      throw new Error('Artifact ZIP entry header invalid hai.');
    }
    const nameLength = view.getUint16(offset + 26, true);
    const extraLength = view.getUint16(offset + 28, true);
    const start = offset + 30 + nameLength + extraLength;
    const finish = start + entry.compressedSize;
    if (start < offset + 30 || finish > bytes.length || finish < start) {
      throw new Error('Artifact ZIP entry data bounds invalid hain.');
    }
    const compressed = bytes.slice(start, finish);
    let output;
    if (entry.method === 0) {
      output = compressed;
    } else {
      if (entry.method !== 8 || typeof DecompressionStream === 'undefined') {
        throw new Error('Is browser mein ZIP preview compression supported nahi hai. ZIP download karke open karo.');
      }
      const stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
      output = await collectBoundedStream(stream, CAROUSEL_ZIP_MAX_ENTRY_BYTES);
    }
    if (output.byteLength !== entry.uncompressedSize || output.byteLength > CAROUSEL_ZIP_MAX_ENTRY_BYTES) {
      throw new Error('ZIP entry size manifest se match nahi karta ya preview limit se bada hai.');
    }
    return output;
  }

  async function readCarouselZip(bytes) {
    if (!(bytes instanceof Uint8Array) || bytes.byteLength > CAROUSEL_ZIP_MAX_BYTES) {
      throw new Error('Carousel ZIP preview 50 MB limit se bada hai.');
    }
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    let end = -1;
    for (let i = bytes.length - 22; i >= Math.max(0, bytes.length - 65557); i--) {
      if (view.getUint32(i, true) === 0x06054b50) { end = i; break; }
    }
    if (end < 0 || end + 22 > bytes.length) throw new Error('ZIP directory nahi mila. Artifact incomplete ho sakta hai.');
    const count = view.getUint16(end + 10, true);
    const directorySize = view.getUint32(end + 12, true);
    let cursor = view.getUint32(end + 16, true);
    const directoryEnd = cursor + directorySize;
    if (count > CAROUSEL_ZIP_MAX_ENTRIES || cursor > end || directoryEnd > end || directoryEnd < cursor) {
      throw new Error('ZIP directory preview limits ya bounds invalid hain.');
    }
    const entries = [];
    let declaredTotal = 0;
    for (let i = 0; i < count; i++) {
      if (cursor + 46 > directoryEnd || view.getUint32(cursor, true) !== 0x02014b50) {
        throw new Error('ZIP directory entry invalid hai.');
      }
      const method = view.getUint16(cursor + 10, true);
      const compressedSize = view.getUint32(cursor + 20, true);
      const uncompressedSize = view.getUint32(cursor + 24, true);
      const nameLength = view.getUint16(cursor + 28, true);
      const extraLength = view.getUint16(cursor + 30, true);
      const commentLength = view.getUint16(cursor + 32, true);
      const localHeaderOffset = view.getUint32(cursor + 42, true);
      const next = cursor + 46 + nameLength + extraLength + commentLength;
      if (next > directoryEnd || uncompressedSize > CAROUSEL_ZIP_MAX_ENTRY_BYTES) {
        throw new Error('ZIP entry preview size ya directory bounds invalid hain.');
      }
      declaredTotal += uncompressedSize;
      if (declaredTotal > CAROUSEL_ZIP_MAX_TOTAL_BYTES) {
        throw new Error('Carousel ZIP ka expanded preview total 24 MB limit se bada hai.');
      }
      const nameBytes = bytes.slice(cursor + 46, cursor + 46 + nameLength);
      const name = new TextDecoder().decode(nameBytes);
      entries.push({ name: name, method: method, compressedSize: compressedSize,
        uncompressedSize: uncompressedSize, localHeaderOffset: localHeaderOffset });
      cursor = next;
    }
    if (cursor !== directoryEnd) throw new Error('ZIP directory length mismatch hai.');
    const files = {};
    for (const entry of entries) {
      if (entry.name.endsWith('/') || entry.name.indexOf('..') !== -1 || entry.name.startsWith('/')) continue;
      files[entry.name.split('/').pop()] = await readZipEntry(bytes, entry);
    }
    return files;
  }

  async function loadCarouselArtifact(run) {
    const panel = $('carousel-preview');
    const meta = $('carousel-preview-meta');
    panel.hidden = false;
    $('carousel-preview-title').textContent = run.display_title || 'Carousel draft preview';
    $('carousel-preview-image').hidden = true;
    $('carousel-preview-slides').textContent = '';
    $('carousel-download-link').hidden = true;
    meta.textContent = 'GitHub artifact fetch ho raha hai…';
    try {
      const data = await ghRequest('/repos/' + state.settings.repo + '/actions/runs/' + encodeURIComponent(run.id) + '/artifacts');
      const artifacts = (data.artifacts || []).filter(function (a) { return !a.expired; });
      const artifact = artifacts.find(function (a) { return a.name === 'denza-carousel-' + run.id; }) || artifacts[0];
      if (!artifact) throw new Error('Is run ka artifact available nahi hai ya expire ho chuka hai.');
      const response = await fetch(artifact.archive_download_url, {
        headers: ghHeaders(),
        cache: 'no-store'
      });
      if (!response.ok) throw new Error('Artifact download fail hua (HTTP ' + response.status + '). Token mein Actions: read permission check karo.');
      const zipBlob = await response.blob();
      if (zipBlob.size > CAROUSEL_ZIP_MAX_BYTES) {
        throw new Error('Carousel ZIP preview 50 MB limit se bada hai. Artifact ko GitHub run page se download karo.');
      }
      const download = $('carousel-download-link');
      if (download.href && download.href.indexOf('blob:') === 0) URL.revokeObjectURL(download.href);
      download.href = URL.createObjectURL(zipBlob);
      download.download = artifact.name + '.zip';
      download.hidden = false;
      const zipBytes = new Uint8Array(await zipBlob.arrayBuffer());
      const files = await readCarouselZip(zipBytes);
      const manifestBytes = files['manifest.json'];
      if (manifestBytes) {
        const manifest = JSON.parse(new TextDecoder().decode(manifestBytes));
        const slides = Array.isArray(manifest.slides) ? manifest.slides : [];
        const titles = slides.map(function (slide) { return slide && slide.title ? slide.title : 'Untitled slide'; });
        titles.forEach(function (title, index) {
          const item = document.createElement('li');
          item.textContent = 'Slide ' + (index + 1) + ': ' + String(title);
          $('carousel-preview-slides').appendChild(item);
        });
        meta.textContent = (manifest.topic || 'Carousel draft') + ' · ' + (manifest.slide_count || titles.length) + ' slides · Approval required';
      } else {
        meta.textContent = 'Manifest missing; previewing available PNG files only.';
      }
      const pngName = Object.keys(files).filter(function (name) { return /^slide[_-]?0?1\.png$/i.test(name) || /^01[_-].*\.png$/i.test(name); }).sort()[0]
        || Object.keys(files).filter(function (name) { return /\.png$/i.test(name); }).sort()[0];
      if (pngName) {
        const imageBlob = new Blob([files[pngName]], { type: 'image/png' });
        const image = $('carousel-preview-image');
        if (image.dataset.objectUrl) URL.revokeObjectURL(image.dataset.objectUrl);
        image.dataset.objectUrl = URL.createObjectURL(imageBlob);
        image.src = image.dataset.objectUrl;
        image.hidden = false;
      }
      meta.textContent += ' · ZIP ready (' + Math.round(zipBlob.size / 1024) + ' KB)';
    } catch (err) {
      meta.textContent = 'Preview load nahi hua: ' + err.message;
    }
  }

  $('carousel-preview-close').addEventListener('click', function () {
    const image = $('carousel-preview-image');
    if (image.dataset.objectUrl) URL.revokeObjectURL(image.dataset.objectUrl);
    image.dataset.objectUrl = '';
    image.removeAttribute('src');
    const download = $('carousel-download-link');
    if (download.href && download.href.indexOf('blob:') === 0) URL.revokeObjectURL(download.href);
    download.removeAttribute('href');
    $('carousel-preview').hidden = true;
  });

  async function loadCarouselRuns(workflowId) {
    const box = $('carousel-runs-list');
    if (!state.settings.token || !state.settings.repo || !workflowId) return;
    box.textContent = 'Carousel runs load ho rahe hain…';
    try {
      const data = await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/' + encodeURIComponent(workflowId) + '/runs?per_page=5');
      renderCarouselRuns(data.workflow_runs || []);
    } catch (err) {
      box.textContent = 'Carousel runs load nahi hue: ' + err.message;
    }
  }

  async function loadCarouselStudio() {
    const feedback = $('carousel-feedback');
    if (!state.settings.token || !state.settings.repo) {
      setCarouselEnabled(false);
      feedback.textContent = 'Pehle Settings mein GitHub repository aur token connect karo.';
      return;
    }
    setCarouselEnabled(false);
    feedback.textContent = 'Default branch par Carousel workflow availability check ho rahi hai…';
    try {
      const branch = state.settings.branch || 'main';
      await ghRequest('/repos/' + state.settings.repo + '/contents/.github/workflows/carousel.yml?ref=' + encodeURIComponent(branch));
      const workflow = await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/carousel.yml');
      if (workflow.state !== 'active') {
        feedback.textContent = 'Carousel workflow disabled hai. GitHub Actions mein enable karo.';
        return;
      }
      setCarouselEnabled(true);
      feedback.textContent = 'Connected. Topic submit karne par workflow draft generation start karega; publishing nahi hogi.';
      await loadCarouselRuns(workflow.id);
    } catch (err) {
      if (err.status === 404) {
        feedback.textContent = 'Carousel workflow abhi selected branch par available nahi hai. Workflow PR #38 ko default branch mein merge karne ke baad yahan se generation enable hogi.';
      } else {
        feedback.textContent = 'Workflow availability check failed: ' + err.message;
      }
      $('carousel-runs-list').textContent = '';
    }
  }

  carouselForm.addEventListener('submit', async function (event) {
    event.preventDefault();
    const topic = $('carousel-topic').value.trim();
    if (!topic || topic.length > 500 || /[\x00-\x1f\x7f]/.test(topic)) {
      setFeedback('carousel-feedback', 'Topic 1–500 characters ka hona chahiye aur control characters allowed nahi hain.', 'err');
      return;
    }
    if (!state.settings.token || !state.settings.repo) {
      requireConnection('Carousel generation ke liye GitHub Actions write permission chahiye.');
      return;
    }
    const branch = state.settings.branch || 'main';
    if (!/^[A-Za-z0-9._/-]+$/.test(branch) || branch.indexOf('..') !== -1 || branch.startsWith('/')) {
      setFeedback('carousel-feedback', 'Configured branch name invalid hai. GitHub Settings mein branch check karo.', 'err');
      return;
    }
    carouselSubmit.disabled = true;
    carouselSubmit.textContent = 'Starting…';
    setFeedback('carousel-feedback', 'GitHub Actions workflow dispatch ho raha hai…', '');
    try {
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/carousel.yml/dispatches', {
        method: 'POST',
        body: {
          ref: branch,
          inputs: {
            topic: topic,
            slides: $('carousel-slides').value,
            language: $('carousel-language').value,
            theme: $('carousel-theme').value
          }
        }
      });
      setFeedback('carousel-feedback', 'Workflow dispatch request accepted. Run appear hone mein kuch seconds lag sakte hain; Recent carousel runs refresh karo.', 'ok');
      setTimeout(loadCarouselStudio, 2500);
    } catch (err) {
      setFeedback('carousel-feedback', 'Workflow start nahi hua: ' + err.message + ' Token mein Actions: write permission verify karo.', 'err');
    } finally {
      carouselSubmit.disabled = false;
      carouselSubmit.textContent = 'Generate draft carousel';
    }
  });

  $('carousel-refresh-btn').addEventListener('click', loadCarouselStudio);

  function statusLabel(status) {
    return ({
      awaiting_approval: 'Needs Review',
      approved: 'Approved',
      posted: 'Posted',
      rejected: 'Rejected',
      failed: 'Failed',
      rendering: 'Rendering',
    })[status] || status;
  }

  function pillClass(status) {
    return ({
      awaiting_approval: 'pill-review',
      approved: 'pill-approved',
      posted: 'pill-posted',
      rejected: 'pill-rejected',
      failed: 'pill-failed',
      rendering: 'pill-approved',
    })[status] || 'pill-sample';
  }

  function formatDate(iso) {
    if (!iso) return '';
    try {
      return new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
    } catch (_) { return iso; }
  }

  function getDisplayJobs() {
    const all = state.jobs.slice();
    if (!state.ui.hideSample) all.push(SAMPLE_JOB);
    return all;
  }

  function renderInsights(jobs) {
    const days = [];
    for (let i = 6; i >= 0; i--) {
      const d = new Date();
      d.setDate(d.getDate() - i);
      const count = jobs.filter(function (j) { return j.created_at && new Date(j.created_at).toDateString() === d.toDateString(); }).length;
      days.push({ label: d.toLocaleDateString('en', { weekday: 'short' }), count: count });
    }
    const max = Math.max.apply(null, days.map(function (d) { return d.count; }).concat(1));
    $('week-chart').innerHTML = days.map(function (d) {
      return '<div><b>' + d.count + '</b><i style="height:' + Math.round(d.count / max * 70 + 3) + 'px"></i>' + d.label + '</div>';
    }).join('');
    const list = $('activity-list');
    list.textContent = '';
    jobs.slice(0, 4).forEach(function (j) {
      const li = document.createElement('li');
      li.textContent = String(j.status || '').replace(/_/g, ' ') + ' · ' + ((j.script && j.script.headline) || j.source_title || j.id) + ' · ' + formatDate(j.created_at);
      list.appendChild(li);
    });
    if (!jobs.length) list.innerHTML = '<li>Abhi koi activity nahi. Pehli reel banao.</li>';
  }

  function renderJobs() {
    renderInsights(state.jobs);
    const jobs = getDisplayJobs();
    const realJobs = state.jobs;
    $('stat-total').textContent = realJobs.length || (state.ui.hideSample ? '0' : '1 (sample)');
    $('stat-review').textContent = realJobs.filter(function (j) { return j.status === 'awaiting_approval'; }).length;
    $('stat-done').textContent = realJobs.filter(function (j) { return j.status === 'approved' || j.status === 'posted'; }).length;
    const scores = realJobs.map(function (j) { return j.qc && j.qc.score; }).filter(function (n) { return typeof n === 'number'; });
    $('stat-qc').textContent = scores.length ? Math.round(scores.reduce(function (a, b) { return a + b; }, 0) / scores.length) : (state.ui.hideSample ? '—' : '100*');

    const synLabel = state.liveDataError ? 'Live sync failed — showing local snapshot. ' + state.liveDataError : (state.jobsUpdatedAt ? ('Last sync: ' + formatDate(state.jobsUpdatedAt)) : 'Sample preview active — live runs ka data yahan aayega.');
    $('sync-time-label').textContent = synLabel;
    $('sample-banner').hidden = state.ui.hideSample;

    const filtered = jobs.filter(function (j) {
      if (state.filter === 'review' && j.status !== 'awaiting_approval') return false;
      if (state.filter === 'approved' && j.status !== 'approved') return false;
      if (state.filter === 'posted' && j.status !== 'posted') return false;
      if (state.filter === 'rejected' && j.status !== 'rejected' && j.status !== 'failed') return false;
      if (state.search) {
        const hay = ((j.script && j.script.headline) || '') + ' ' + ((j.script && j.script.hook) || '') + ' ' + (j.topic || '') + ' ' + (j.source_title || '');
        if (hay.toLowerCase().indexOf(state.search.toLowerCase()) === -1) return false;
      }
      return true;
    });

    const container = $('jobs-list');
    if (!filtered.length) {
      container.innerHTML = '<div class="empty-state"><h3>Is filter mein koi reel nahi hai</h3><p>Naya topic banao ya filter badal kar dekho.</p><button type="button" class="btn btn-primary btn-sm" id="empty-run-btn">Generate New Reel</button></div>';
      $('empty-run-btn').addEventListener('click', function () { switchTab('run'); });
      return;
    }

    container.innerHTML = filtered.map(function (j) {
      const sc = j.script || {};
      const qc = j.qc || { score: 0, checks: [] };
      const qcClass = qc.score >= 80 ? 'pill-posted' : (qc.score >= 65 ? 'pill-review' : 'pill-rejected');
      const thumb = safeMediaUrl(j.thumbnail || 'assets/sample-cover.jpg');
      const videoUrl = safeMediaUrl(j.video_url);
      const dur = j.duration_sec ? Math.round(j.duration_sec) + 's' : '';
      const checksHtml = (qc.checks || []).map(function (c) {
        return '<li class="' + (c.passed ? 'ok' : 'bad') + '"><strong>' + esc(c.name) + ':</strong> ' + esc(c.detail) + '</li>';
      }).join('');
      const teamReview = j.team_review && typeof j.team_review === 'object' ? j.team_review : null;
      const judgeResults = teamReview && teamReview.judge_results && typeof teamReview.judge_results === 'object'
        ? teamReview.judge_results : {};
      const judgeHtml = Object.keys(judgeResults).map(function (name) {
        const review = judgeResults[name] || {};
        return '<li><strong>' + esc(name) + ':</strong> ' + esc(review.decision || 'unknown') +
          (review.evidence ? ' — ' + esc(String(review.evidence).slice(0, 500)) : '') + '</li>';
      }).join('');
      const teamHtml = teamReview
        ? '<div class="caption-box"><strong>AI Team Review</strong>' +
          '<p>' + esc(teamReview.team_status || 'Team review complete') + ' · ' +
          esc(teamReview.revision_rounds || 0) + ' revision rounds</p>' +
          '<p>Agents: ' + esc((Array.isArray(teamReview.agents) ? teamReview.agents : []).join(', ')) + '</p>' +
          '<ul>' + judgeHtml + '</ul><p>' +
          (teamReview.human_approval_required ? 'Human approval required.' : 'Approval state unavailable.') +
          (teamReview.published ? ' Published.' : ' Not published by the AI team.') + '</p></div>'
        : '';
      const canApprove = j.status === 'awaiting_approval' || j.status === 'approved' || j.is_sample;
      return '<article class="job-card" data-jobcard="' + esc(j.id) + '">' +
        '<button type="button" class="job-thumb-btn" data-play="' + esc(j.id) + '"' + (videoUrl ? '' : ' disabled') + ' aria-label="' + (videoUrl ? 'Watch reel preview: ' : 'Private preview unavailable: ') + esc(sc.headline || sc.topic || '') + '">' +
          (thumb ? '<img src="' + esc(thumb) + '" alt="Reel cover" loading="lazy" onerror="this.style.display=\'none\'" />' : '') +
          '<span class="play-overlay"><span>' + icon('play') + '</span></span>' +
        '</button>' +
        '<div class="job-info">' +
          '<div class="badge-row">' +
            '<span class="pill ' + pillClass(j.status) + '">' + esc(j.is_sample ? 'Sample Preview' : statusLabel(j.status)) + '</span>' +
            '<span class="pill ' + qcClass + '">QC ' + esc(qc.score) + '/100</span>' +
            (dur ? '<span class="job-meta">' + esc(dur) + '</span>' : '') +
          '</div>' +
          '<h3 class="job-headline">' + esc(sc.headline || sc.topic || 'Untitled Reel') + '</h3>' +
          '<p class="job-meta">' + esc(formatDate(j.created_at)) + (j.resolution ? ' · ' + esc(j.resolution) : '') + '</p>' +
          '<div class="job-actions">' +
            (canApprove ? '<button type="button" class="btn btn-primary btn-sm" data-act="approve" data-id="' + esc(j.id) + '">' + icon('check') + '<span>Approve</span></button>' : '') +
            (j.status !== 'rejected' ? '<button type="button" class="btn btn-outline-danger btn-sm" data-act="reject" data-id="' + esc(j.id) + '">' + icon('x') + '<span>Reject</span></button>' : '') +
            (videoUrl ? '<a class="btn btn-ghost btn-sm" href="' + esc(videoUrl) + '" target="_blank" rel="noopener">Download MP4</a>' : '<span class="btn btn-ghost btn-sm" aria-disabled="true">Private media · preview not connected</span>') +
          '</div>' +
          '<details class="job-details"><summary>QC report, script &amp; caption</summary>' +
            '<p class="job-meta"><strong>Spoken hook:</strong> ' + esc(sc.hook || '') + '</p>' +
            '<ul class="qc-list">' + checksHtml + '</ul>' +
            teamHtml +
            '<div class="caption-box">' + esc(sc.caption || '') + '\n\n' + esc((sc.hashtags || []).map(function (t) { return '#' + t; }).join(' ')) + '</div>' +
          '</details>' +
        '</div>' +
      '</article>';
    }).join('');
  }

  document.querySelectorAll('.filter-chip').forEach(function (chip) {
    chip.addEventListener('click', function () {
      document.querySelectorAll('.filter-chip').forEach(function (c) { c.classList.remove('active'); });
      chip.classList.add('active');
      state.filter = chip.getAttribute('data-filter');
      renderJobs();
    });
  });
  $('job-search').addEventListener('input', function (e) { state.search = e.target.value || ''; renderJobs(); });
  $('hide-sample-btn').addEventListener('click', function () {
    state.ui.hideSample = true;
    saveLS(LS_UI, state.ui);
    renderJobs();
    toast('Sample card hide ho gaya.', 'Show again', function () {
      state.ui.hideSample = false; saveLS(LS_UI, state.ui); renderJobs();
    });
  });

  function findJob(id) {
    if (id === SAMPLE_JOB.id) return SAMPLE_JOB;
    return state.jobs.find(function (j) { return j.id === id; });
  }

  $('jobs-list').addEventListener('click', function (e) {
    const playBtn = e.target.closest('[data-play]');
    if (playBtn) {
      const j = findJob(playBtn.getAttribute('data-play'));
      if (j) openVideoModal(j);
      return;
    }
    const actBtn = e.target.closest('[data-act]');
    if (actBtn) {
      doJobAction(actBtn.getAttribute('data-act'), actBtn.getAttribute('data-id'), actBtn);
    }
  });

  function openVideoModal(job) {
    if (!job) return;
    const mediaUrl = safeMediaUrl(job.video_url) || (job.id && !job.is_sample
      ? '/api/media/' + encodeURIComponent(job.id) : '');
    if (!mediaUrl) {
      toast('Private preview ke liye authenticated DENZA media backend connect hona chahiye.', 'Private media');
      return;
    }
    $('video-modal-title').textContent = (job.script && job.script.headline) || 'Reel Preview';
    const v = $('preview-video');
    v.onerror = function () {
      toast('Private preview unavailable: same-origin backend, login, account access aur persistent media storage verify karo.', 'Private media');
    };
    v.src = mediaUrl;
    const actions = $('video-modal-actions');
    actions.innerHTML = '';
    const dl = document.createElement('a');
    dl.className = 'btn btn-ghost btn-sm';
    dl.href = mediaUrl;
    dl.target = '_blank';
    dl.rel = 'noopener';
    dl.textContent = 'Open / Download MP4';
    actions.appendChild(dl);
    if (job.status === 'awaiting_approval') {
      const app = document.createElement('button');
      app.type = 'button';
      app.className = 'btn btn-primary btn-sm';
      app.textContent = 'Approve';
      app.addEventListener('click', function () { doJobAction('approve', job.id, app); });
      actions.appendChild(app);
    }
    openModal('video-modal');
  }

  async function doJobAction(action, jobId, btn) {
    if (action !== 'approve' && action !== 'reject') {
      toast('Unsupported dashboard action blocked.');
      return;
    }
    if (typeof jobId !== 'string' || !/^[A-Za-z0-9_-]{1,100}$/.test(jobId)) {
      toast('Invalid job ID. Action blocked.');
      return;
    }
    const job = findJob(jobId);
    if (job && job.is_sample) {
      toast('Yeh sample preview hai. Apne live reels par Approve use karne ke liye GitHub connect karo.', 'Connect GitHub', function () { openSettings(''); });
      openSettings('Sample par live action nahi hoga. Apne GitHub repo ka token connect karo.');
      return;
    }
    if (!state.settings.token || !state.settings.repo) {
      requireConnection('Approve/Reject GitHub workflow ko dispatch karta hai.');
      return;
    }
    const origHtml = btn ? btn.innerHTML : '';
    if (btn) { btn.disabled = true; btn.textContent = 'Dispatching…'; }
    try {
      await ghRequest('/repos/' + state.settings.repo + '/dispatches', {
        method: 'POST',
        body: { event_type: 'denza_control', client_payload: { action: action, job_id: jobId } },
      });
      toast('Action bhej diya (' + action + '). Denza cloud par 1–3 minute mein complete hoga — Refresh dabakar status dekho.');
      if (btn) btn.textContent = 'Sent ✓';
      setTimeout(function () { loadLiveData(true); }, 20000);
    } catch (err) {
      let msg = 'Action fail: ' + err.message;
      if (err.status === 404) msg = 'GitHub Actions ya token permissions issue (404). Token mein Actions: Read & Write aur Contents: Read & Write hona chahiye.';
      toast(msg);
      if (btn) { btn.disabled = false; btn.innerHTML = origHtml; }
    }
  }

  /* ---------- Brain Form ---------- */
  function renderBannedChips() {
    const box = $('banned-chips');
    if (!state.bannedList.length) {
      box.innerHTML = '<span class="job-meta">Koi banned word nahi — add karoge toh script controller isse reject karega.</span>';
      return;
    }
    box.innerHTML = state.bannedList.map(function (w, i) {
      return '<span class="banned-chip">' + esc(w) + '<button type="button" data-del-banned="' + i + '" aria-label="Remove ' + esc(w) + '">' + icon('x') + '</button></span>';
    }).join('');
  }

  function populateBrainForm() {
    const b = state.brain;
    $('b-brand_name').value = b.brand_name || 'Denza';
    $('b-page_handle').value = b.page_handle || '';
    $('b-niche').value = b.niche || '';
    $('b-search_query').value = b.search_query || '';
    $('b-language').value = b.language || 'hinglish';
    $('b-voice').value = b.voice || 'en-IN-NeerjaNeural';
    if (!Array.from($('b-voice').options).some(function (o) { return o.value === b.voice; })) {
      const opt = document.createElement('option');
      opt.value = b.voice; opt.textContent = b.voice + ' (custom)';
      $('b-voice').appendChild(opt);
      $('b-voice').value = b.voice;
    }
    $('b-target_duration_sec').value = b.target_duration_sec || 38;
    $('dur-val').textContent = (b.target_duration_sec || 38) + 's';
    $('b-resolution').value = b.resolution || '720x1280';
    document.querySelectorAll('input[name="b-mode"]').forEach(function (r) { r.checked = r.value === (b.mode || 'approve'); });
    $('b-qc_min_score').value = b.qc_min_score || 72;
    $('qc-val').textContent = b.qc_min_score || 72;
    $('b-daily_post_limit').value = b.daily_post_limit || 4;
    $('b-custom_instructions').value = b.custom_instructions || '';
    $('b-rss').value = (b.rss_feeds || []).join('\n');
    $('b-auto_post_youtube').checked = Boolean(b.auto_post_youtube);
    $('b-youtube_privacy').value = b.youtube_privacy || 'private';
    $('b-auto_post_instagram').checked = Boolean(b.auto_post_instagram);
    $('b-paused').checked = Boolean(b.paused);
    $('b-autopilot_enabled').checked = Boolean(b.autopilot_enabled);
    $('b-team_mode_enabled').checked = Boolean(b.team_mode_enabled);
    state.bannedList = Array.isArray(b.banned_words) ? b.banned_words.slice() : [];
    renderBannedChips();
  }

  function updateSidebarBrain() {
    const b = state.brain;
    $('side-niche').textContent = b.niche || '—';
    $('side-lang').textContent = ({ hinglish: 'Hinglish', hindi: 'Hindi', english: 'English' })[b.language] || b.language;
    $('side-mode').textContent = b.mode === 'auto' ? 'Full Auto' : 'Approve-first';
    $('side-voice').textContent = b.voice || '—';
    $('side-dur').textContent = (b.target_duration_sec || 38) + 's';
  }

  $('b-target_duration_sec').addEventListener('input', function (e) { $('dur-val').textContent = e.target.value + 's'; });
  $('b-qc_min_score').addEventListener('input', function (e) { $('qc-val').textContent = e.target.value; });
  $('b-language').addEventListener('change', function (e) {
    const v = { hindi: 'hi-IN-SwaraNeural', english: 'en-US-AriaNeural', hinglish: 'en-IN-NeerjaNeural' }[e.target.value];
    if (v) $('b-voice').value = v;
  });

  function addBannedFromInput() {
    const val = $('banned-input').value.trim();
    if (!val) return;
    if (val.length < 2 || val.length > 60) { toast('Banned phrase 2–60 characters ke beech rakho.'); return; }
    if (!state.bannedList.some(function (w) { return w.toLowerCase() === val.toLowerCase(); })) {
      state.bannedList.push(val);
      renderBannedChips();
    }
    $('banned-input').value = '';
    $('banned-input').focus();
  }
  $('add-banned-btn').addEventListener('click', addBannedFromInput);
  $('banned-input').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); addBannedFromInput(); } });
  $('banned-chips').addEventListener('click', function (e) {
    const b = e.target.closest('[data-del-banned]');
    if (b) { state.bannedList.splice(Number(b.getAttribute('data-del-banned')), 1); renderBannedChips(); }
  });

  function collectBrainForm() {
    const modeRadio = document.querySelector('input[name="b-mode"]:checked');
    const rssLines = $('b-rss').value.split('\n').map(function (s) { return s.trim(); }).filter(Boolean);
    for (const u of rssLines) {
      if (!/^https?:\/\//i.test(u)) {
        return { error: 'RSS URL sahi format mein nahi hai: ' + u + ' (https:// se shuru hona chahiye)' };
      }
    }
    const niche = $('b-niche').value.trim();
    if (niche.length < 3) return { error: 'Niche kam se kam 3 characters ka hona chahiye.' };
    const brand = $('b-brand_name').value.trim();
    if (!brand) return { error: 'Brand name khaali nahi ho sakta.' };

    const merged = Object.assign({}, state.brain, {
      brand_name: brand,
      page_handle: $('b-page_handle').value.trim(),
      niche: niche,
      search_query: $('b-search_query').value.trim() || niche,
      language: $('b-language').value,
      voice: $('b-voice').value,
      target_duration_sec: Number($('b-target_duration_sec').value),
      resolution: $('b-resolution').value,
      mode: modeRadio ? modeRadio.value : 'approve',
      qc_min_score: Number($('b-qc_min_score').value),
      daily_post_limit: Math.max(1, Math.min(10, Number($('b-daily_post_limit').value) || 4)),
      custom_instructions: $('b-custom_instructions').value.trim(),
      rss_feeds: rssLines,
      banned_words: state.bannedList.slice(),
      auto_post_youtube: $('b-auto_post_youtube').checked,
      youtube_privacy: $('b-youtube_privacy').value,
      auto_post_instagram: $('b-auto_post_instagram').checked,
      paused: $('b-paused').checked,
      autopilot_enabled: $('b-autopilot_enabled').checked,
      team_mode_enabled: $('b-team_mode_enabled').checked,
    });
    return { brain: merged };
  }

  $('brain-form').addEventListener('submit', async function (e) {
    e.preventDefault();
    const res = collectBrainForm();
    if (res.error) { setFeedback('brain-feedback', res.error, 'err'); toast(res.error); return; }
    if (!state.settings.token || !state.settings.repo) {
      setFeedback('brain-feedback', 'Changes form mein ready hain, par GitHub connect nahi hai — isliye repo par save nahi hue. “Download brain.json” se file save karke repo mein replace kar sakte ho, ya GitHub connect karo.', 'err');
      toast('GitHub connect karoge toh Brain ek click mein live save hoga.', 'Connect GitHub', function () { openSettings(''); });
      return;
    }
    const btn = $('brain-save-btn');
    btn.disabled = true;
    setFeedback('brain-feedback', 'brain.json GitHub par save ho raha hai…', '');
    try {
      await writeRepoFile('brain.json', JSON.stringify(res.brain, null, 2), 'denza: update Brain rules from dashboard');
      state.brain = res.brain;
      updateSidebarBrain();
      setFeedback('brain-feedback', 'Saved! Nayi Brain rules agli generation run se apply hongi.', 'ok');
      toast('Brain rules GitHub par save ho gayi.');
    } catch (err) {
      setFeedback('brain-feedback', 'Save failed: ' + err.message + ' (Contents: Read and Write permission check karo).', 'err');
    } finally {
      btn.disabled = false;
    }
  });

  $('brain-download-btn').addEventListener('click', function () {
    const res = collectBrainForm();
    if (res.error) { toast(res.error); return; }
    const blob = new Blob([JSON.stringify(res.brain, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'brain.json';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    toast('brain.json download ho gaya — isse repo root mein upload/replace kar sakte ho.');
  });

  /* ---------- New Run & Runs List ---------- */
  $('run-form').addEventListener('submit', async function (e) {
    e.preventDefault();
    const topic = $('run-topic').value.trim();
    const count = $('run-count').value || '1';
    const mode = $('run-mode').value || 'approve';
    if (!state.settings.token || !state.settings.repo) {
      requireConnection('Cloud Run start karne ke liye GitHub connection chahiye.');
      return;
    }
    const btn = $('run-submit-btn');
    btn.disabled = true;
    btn.classList.add('spin');
    setFeedback('run-feedback', 'GitHub Actions workflow trigger ho raha hai…', '');
    try {
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/autopilot.yml/dispatches', {
        method: 'POST',
        body: { ref: state.settings.branch || 'main', inputs: { topic: topic, count: String(count), mode: mode } },
      });
      setFeedback('run-feedback', 'Workflow dispatch successful. Job status DENZA dashboard queue mein check karo; private video preview ke liye authenticated same-origin media backend required hai. Telegram par video nahi bheja jayega.', 'ok');
      toast('Run started on GitHub Actions.');
      setTimeout(loadRuns, 4000);
    } catch (err) {
      let hint = err.message;
      if (err.status === 404) hint = 'Workflow file nahi mili (404). Check karo repo root mein .github/workflows/autopilot.yml upload hua hai aur Actions tab enable hai. Branch name bhi check karo.';
      setFeedback('run-feedback', 'Run start nahi hua: ' + hint, 'err');
    } finally {
      btn.disabled = false;
      btn.classList.remove('spin');
    }
  });

  async function loadRuns() {
    const box = $('runs-list');
    if (!state.settings.token || !state.settings.repo) {
      box.innerHTML = '<div class="empty-state"><h3>Live cloud runs connect nahi hain</h3><p>Settings mein GitHub token save karoge toh yahan actual GitHub Actions runs dikhenge.</p><button type="button" class="btn btn-primary btn-sm" id="runs-connect-btn">Connect GitHub</button></div>';
      $('runs-connect-btn').addEventListener('click', function () { openSettings(''); });
      return;
    }
    box.innerHTML = '<p class="job-meta">GitHub se runs load ho rahe hain…</p>';
    try {
      const data = await ghRequest('/repos/' + state.settings.repo + '/actions/runs?per_page=6');
      const runs = data.workflow_runs || [];
      if (!runs.length) {
        box.innerHTML = '<p class="job-meta">Abhi koi workflow run nahi mila. Upar se pehla run trigger karo.</p>';
        return;
      }
      box.innerHTML = runs.map(function (r) {
        const statusText = r.status === 'completed' ? (r.conclusion || 'completed') : r.status;
        const cls = r.conclusion === 'success' ? 'pill-posted' : (r.status === 'in_progress' || r.status === 'queued' ? 'pill-review' : (r.conclusion ? 'pill-rejected' : 'pill-sample'));
        return '<div class="run-row"><div class="run-row-main"><div class="run-row-title">' + esc(r.name || r.display_title) + '</div><div class="run-row-sub">' + esc(formatDate(r.created_at)) + '</div></div><div style="display:flex;align-items:center;gap:8px"><span class="pill ' + cls + '">' + esc(statusText) + '</span><a href="' + esc(r.html_url) + '" target="_blank" rel="noopener" aria-label="Open workflow run on GitHub">' + icon('external') + '</a></div></div>';
      }).join('');
    } catch (err) {
      box.innerHTML = '<p class="form-feedback err">Runs load nahi hue: ' + esc(err.message) + '</p>';
    }
  }

  /* ---------- Copy & PWA ---------- */
  document.querySelectorAll('.copy-btn').forEach(function (btn) {
    btn.addEventListener('click', async function () {
      const txt = btn.getAttribute('data-copy') || '';
      let ok = false;
      try { await navigator.clipboard.writeText(txt); ok = true; } catch (_) {}
      if (!ok) {
        const ta = document.createElement('textarea');
        ta.value = txt; document.body.appendChild(ta); ta.select();
        try { ok = document.execCommand('copy'); } catch (_) {}
        ta.remove();
      }
      const orig = btn.textContent;
      btn.textContent = ok ? 'Copied' : 'Select & copy';
      setTimeout(function () { btn.textContent = orig; }, 1800);
    });
  });

  function applyDeepLink() {
    try {
      const params = new URLSearchParams(location.search);
      const jobId = params.get('job');
      if (!jobId) return;
      const card = document.querySelector('[data-jobcard="' + CSS.escape(jobId) + '"]');
      if (card) {
        card.classList.add('deep-linked');
        const det = card.querySelector('details');
        if (det) det.open = true;
        setTimeout(function () { card.scrollIntoView({ behavior: 'smooth', block: 'center' }); }, 200);
      }
    } catch (_) {}
  }


  /* ---------- Clip Lab: transcript-window draft ranking ---------- */
  const rankTranscriptWindows = window.DenzaClipRanker.rankTranscriptWindows;

  /* Local-only source preview and editable in/out points. No upload or export. */
  const clipVideo = $('clip-source-video');
  const clipMediaInput = $('clip-media');
  let clipObjectUrl = '';
  let clipPreviewActive = false;
  let privateMediaActive = false;
  const privateMediaJobInput = $('private-media-job');
  const loadPrivateMediaButton = $('load-private-media-btn');
  function clearClipObjectUrl() {
    if (clipObjectUrl) { URL.revokeObjectURL(clipObjectUrl); clipObjectUrl = ''; }
  }
  if (loadPrivateMediaButton && privateMediaJobInput && clipVideo) {
    loadPrivateMediaButton.addEventListener('click', function () {
      const jobId = privateMediaJobInput.value.trim();
      if (!/^[A-Za-z0-9_-]{1,100}$/.test(jobId)) {
        $('clip-preview-feedback').textContent = 'Valid job ID enter karo.';
        return;
      }
      if (location.protocol !== 'https:' && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') {
        $('clip-preview-feedback').textContent = 'Private media preview ke liye HTTPS backend required hai.';
        return;
      }
      clearClipObjectUrl();
      clipVideo.pause();
      clipVideo.removeAttribute('src');
      clipVideo.src = '/api/media/' + encodeURIComponent(jobId);
      clipVideo.load();
      privateMediaActive = true;
      $('clip-preview-feedback').textContent = 'Private preview request sent. Backend login aur account permission verify karega; access fail hone par sign in ya ownership check karo.';
    });
  }
  if (clipMediaInput && clipVideo) {
    clipMediaInput.addEventListener('change', function () {
      const file = clipMediaInput.files && clipMediaInput.files[0];
      if (!file) return;
      if (!file.type.startsWith('video/')) {
        $('clip-preview-feedback').textContent = 'Please select a video file.';
        return;
      }
      clearClipObjectUrl();
      privateMediaActive = false;
      clipObjectUrl = URL.createObjectURL(file);
      clipVideo.src = clipObjectUrl;
      clipVideo.load();
      $('clip-preview-feedback').textContent = 'Local preview ready. The file has not been uploaded.';
    });
    clipVideo.addEventListener('loadedmetadata', function () {
      $('clip-start').max = String(Math.max(0, clipVideo.duration));
      $('clip-end').max = String(Math.max(0, clipVideo.duration));
      $('clip-end').value = String(Math.min(15, clipVideo.duration));
    });
    clipVideo.addEventListener('timeupdate', function () {
      const end = Number($('clip-end').value);
      if (clipPreviewActive && Number.isFinite(end) && clipVideo.currentTime >= end) {
        clipVideo.pause();
        clipPreviewActive = false;
      }
    });
    const previewButton = $('preview-clip-btn');
    if (previewButton) previewButton.addEventListener('click', function () {
      const start = Number($('clip-start').value), end = Number($('clip-end').value);
      if (!clipVideo.src || !Number.isFinite(clipVideo.duration)) {
        $('clip-preview-feedback').textContent = 'Select a local video first.';
        return;
      }
      if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end <= start || end > clipVideo.duration) {
        $('clip-preview-feedback').textContent = 'Set valid in/out points within the video duration.';
        return;
      }
      clipVideo.currentTime = start;
      clipPreviewActive = true;
      clipVideo.play().catch(function () {
        clipPreviewActive = false;
        $('clip-preview-feedback').textContent = 'Playback was blocked by the browser. Press Play on the video.';
      });
      $('clip-preview-feedback').textContent = privateMediaActive ? 'Previewing authorized private server media.' : 'Previewing selected local range. This is not an exported clip.';
    });
    const stopButton = $('stop-clip-btn');
    if (stopButton) stopButton.addEventListener('click', function () {
      clipVideo.pause(); clipPreviewActive = false;
      $('clip-preview-feedback').textContent = 'Preview stopped.';
    });
    window.addEventListener('beforeunload', function () {
      clearClipObjectUrl();
    });
  }

  const rankClipsBtn = $('rank-clips-btn');
  if (rankClipsBtn) rankClipsBtn.addEventListener('click', function () {
    const feedback = $('clip-feedback'), results = $('clip-results');
    try {
      const raw = JSON.parse($('clip-transcript').value);
      if (!Array.isArray(raw) || !raw.length) throw new Error('Transcript JSON must be a non-empty array.');
      const min = Number($('clip-min').value), max = Number($('clip-max').value);
      if (!Number.isFinite(min) || !Number.isFinite(max) || min <= 0 || max < min) throw new Error('Duration range invalid hai.');
      const terms = $('clip-terms').value.toLowerCase().split(',').map(function (x) { return x.trim(); }).filter(Boolean);
      const ranked = rankTranscriptWindows(raw, min, max, terms);
      if (!ranked.length) throw new Error('Is duration range mein koi valid clip window nahi mili.');
      results.innerHTML = ranked.map(function (c, index) {
        return '<article class="clip-result-card"><div class="clip-result-top"><strong>Draft ' + (index + 1) + '</strong><span class="pill pill-review">Heuristic · ' + c.score + '/100</span></div>' +
          '<p class="clip-time">' + c.start.toFixed(2) + 's — ' + c.end.toFixed(2) + 's · ' + c.duration.toFixed(1) + 's</p>' +
          '<p class="clip-transcript">' + esc(c.transcript) + '</p><p class="clip-reasons">' + esc(c.reasons.join(' · ')) + '</p></article>';
      }).join('');
      feedback.textContent = ranked.length + ' heuristic clip windows ready. Approval required; no media rendered or published.';
      feedback.className = 'form-feedback ok';
    } catch (err) {
      feedback.textContent = err.message || 'Transcript parse nahi hua.';
      feedback.className = 'form-feedback err';
      results.innerHTML = '';
    }
  });
  const clearClipsBtn = $('clear-clips-btn');
  if (clearClipsBtn) clearClipsBtn.addEventListener('click', function () {
    $('clip-transcript').value = ''; $('clip-results').innerHTML = '<div class="empty-state"><h3>No clip drafts yet</h3><p>Paste a timestamped transcript to create heuristic candidate windows.</p></div>';
    $('clip-feedback').textContent = ''; $('clip-feedback').className = 'form-feedback';
  });


  // Approval-only Instagram DM composer. It creates a local draft and never sends.
  const dmForm = $('dm-draft-form');
  if (dmForm) {
    let currentDmText = '';
    dmForm.addEventListener('submit', function (event) {
      event.preventDefault();
      const account = $('dm-account').value.trim();
      const recipient = $('dm-recipient').value.trim();
      const message = $('dm-message').value.trim();
      const link = $('dm-link').value.trim();
      const feedback = $('dm-feedback');
      try {
        if (!account || account.length > 120) throw new Error('Account label required (max 120 characters).');
        if (!recipient || recipient.length > 200) throw new Error('Recipient reference required (max 200 characters).');
        if (!message || message.length > 2000) throw new Error('Message must be 1–2000 characters.');
        if (link.length > 2048) throw new Error('Link is too long.');
        const parsed = new URL(link);
        if (parsed.protocol !== 'https:' || !parsed.hostname || parsed.username || parsed.password) throw new Error('Only credential-free HTTPS links are accepted.');
        currentDmText = message + '\\n\\n' + link;
        $('dm-preview-text').textContent = currentDmText;
        $('dm-preview-meta').textContent = 'Account: ' + account + ' · Recipient: ' + recipient + ' · Local draft only; account permissions are not verified.';
        $('dm-preview').hidden = false;
        feedback.textContent = 'Draft created in this page only. Nothing was sent or saved to an account.';
        feedback.className = 'form-feedback ok';
      } catch (error) {
        $('dm-preview').hidden = true;
        feedback.textContent = error.message || 'Could not create draft.';
        feedback.className = 'form-feedback err';
      }
    });
    dmForm.addEventListener('reset', function () {
      currentDmText = '';
      $('dm-preview').hidden = true;
      $('dm-feedback').textContent = '';
    });
    $('dm-copy-btn').addEventListener('click', async function () {
      if (!currentDmText) return;
      try {
        await navigator.clipboard.writeText(currentDmText);
        $('dm-feedback').textContent = 'Draft copied. It has not been sent.';
        $('dm-feedback').className = 'form-feedback ok';
      } catch (_) {
        $('dm-feedback').textContent = 'Clipboard unavailable. Select and copy the preview text manually.';
        $('dm-feedback').className = 'form-feedback err';
      }
    });
  }

  async function boot() {
    applyTheme();
    if (!state.settings.repo) state.settings.repo = detectRepoFromUrl();
    updateConnectionUI();
    populateBrainForm();
    renderJobs();
    loadRuns();
    loadCarouselStudio();
    await loadLiveData(true);
    applyDeepLink();

    if (state.settings.token && state.settings.repo) {
      try {
        await ghRequest('/repos/' + state.settings.repo);
        state.verified = true;
      } catch (_) {
        state.verified = false;
      }
      updateConnectionUI();
      if (state.verified) {
        loadLiveData(true);
        loadRuns();
        loadCarouselStudio();
      }
    }

    if ('serviceWorker' in navigator && location.protocol.indexOf('http') === 0) {
      navigator.serviceWorker.register('sw.js').catch(function () {});
    }
  }

  boot();
})();
