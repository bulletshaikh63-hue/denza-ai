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
  };

  function loadLS(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? Object.assign({}, fallback, JSON.parse(raw)) : Object.assign({}, fallback);
    } catch (_) {
      return Object.assign({}, fallback);
    }
  }
  function saveLS(key, obj) {
    try { localStorage.setItem(key, JSON.stringify(obj)); } catch (_) {}
  }
  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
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
    const focusable = m.querySelector('input, button');
    if (focusable) setTimeout(function () { focusable.focus(); }, 20);
  }

  function closeModal(m) {
    if (!m) return;
    const vid = m.querySelector('video');
    if (vid) { try { vid.pause(); vid.removeAttribute('src'); vid.load(); } catch (_) {} }
    m.hidden = true;
    if (state.lastFocus && state.lastFocus.focus) state.lastFocus.focus();
  }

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
    if (meta) meta.setAttribute('content', state.ui.theme === 'dark' ? '#0a0618' : '#0064E6');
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
    window.scrollTo({ top: 0, behavior: 'smooth' });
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
    const resp = await fetch('https://api.github.com' + path, {
      method: method,
      headers: headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      cache: 'no-store',
    });
    let data = {};
    try { data = await resp.json(); } catch (_) {}
    if (!resp.ok) {
      const msg = data && data.message ? data.message : ('HTTP ' + resp.status);
      const err = new Error(msg);
      err.status = resp.status;
      throw err;
    }
    return data;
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
    async function attempt(allowRetry) {
      const getResp = await fetch('https://api.github.com/repos/' + repo + '/contents/' + path + '?ref=' + encodeURIComponent(branch), {
        headers: ghHeaders(), cache: 'no-store',
      });
      let sha;
      if (getResp.status === 200) {
        const meta = await getResp.json();
        sha = meta.sha;
      }
      try {
        await ghRequest('/repos/' + repo + '/contents/' + path, {
          method: 'PUT',
          body: { message: message, content: b64EncodeUnicode(contentStr), branch: branch, sha: sha },
        });
      } catch (e) {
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
    $('conn-label').textContent = live ? 'Connected' : (hasTok ? 'Token saved' : 'Demo mode');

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
    state.verified = false;
    saveLS(LS_SETTINGS, state.settings);
    updateConnectionUI();
    closeModal($('settings-modal'));
    toast('GitHub token is browser se hata diya.');
  });

  /* ---------- Status & Data ---------- */
  async function fetchLocalJSON(rel) {
    try {
      const r = await fetch(rel + '?ts=' + Date.now(), { cache: 'no-store' });
      if (!r.ok) return null;
      return await r.json();
    } catch (_) { return null; }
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
        } catch (_) {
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

    const synLabel = state.jobsUpdatedAt ? ('Last sync: ' + formatDate(state.jobsUpdatedAt)) : 'Sample preview active — live runs ka data yahan aayega.';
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
      const thumb = j.thumbnail || 'assets/sample-cover.jpg';
      const dur = j.duration_sec ? Math.round(j.duration_sec) + 's' : '';
      const checksHtml = (qc.checks || []).map(function (c) {
        return '<li class="' + (c.passed ? 'ok' : 'bad') + '"><strong>' + esc(c.name) + ':</strong> ' + esc(c.detail) + '</li>';
      }).join('');
      const canApprove = j.status === 'awaiting_approval' || j.status === 'approved' || j.is_sample;
      return '<article class="job-card" data-jobcard="' + esc(j.id) + '">' +
        '<button type="button" class="job-thumb-btn" data-play="' + esc(j.id) + '" aria-label="Watch reel preview: ' + esc(sc.headline || sc.topic || '') + '">' +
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
            '<a class="btn btn-ghost btn-sm" href="' + esc(j.video_url || '#') + '" target="_blank" rel="noopener">Download MP4</a>' +
          '</div>' +
          '<details class="job-details"><summary>QC report, script &amp; caption</summary>' +
            '<p class="job-meta"><strong>Spoken hook:</strong> ' + esc(sc.hook || '') + '</p>' +
            '<ul class="qc-list">' + checksHtml + '</ul>' +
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
    $('video-modal-title').textContent = (job.script && job.script.headline) || 'Reel Preview';
    const v = $('preview-video');
    v.src = job.video_url || '';
    const actions = $('video-modal-actions');
    actions.innerHTML = '';
    const dl = document.createElement('a');
    dl.className = 'btn btn-ghost btn-sm';
    dl.href = job.video_url || '';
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
      setFeedback('run-feedback', 'Success! Workflow dispatch ho gaya. GitHub runner queue + render milakar ~5–8 minute mein reel Telegram par aayegi (auto mode mein post bhi).', 'ok');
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

  /* ---------- Clips Library / Long Video Worker ---------- */
  function updateClipsReleaseLink() {
    const repo = state.settings.repo || detectRepoFromUrl();
    $('clips-release-link').href = repo ? 'https://github.com/' + repo + '/releases/new' : 'https://github.com';
  }

  async function downloadClipArtifact(artifactId, fileName) {
    if (!state.settings.token || !state.settings.repo) return requireConnection('Artifact download ke liye GitHub connection chahiye.');
    try {
      toast('Clip artifact download start ho raha hai…');
      const response = await fetch('https://api.github.com/repos/' + state.settings.repo + '/actions/artifacts/' + encodeURIComponent(artifactId) + '/zip', {
        headers: ghHeaders(), cache: 'no-store'
      });
      if (!response.ok) {
        let detail = '';
        try { const body = await response.json(); detail = body.message || ''; } catch (_) {}
        throw new Error(detail || 'GitHub artifact download failed (HTTP ' + response.status + ').');
      }
      const blob = await response.blob();
      if (!blob.size) throw new Error('Artifact ZIP empty hai.');
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = fileName || 'denza-clips.zip';
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(function () { URL.revokeObjectURL(objectUrl); }, 60000);
      toast('Clip review ZIP download ho gaya.');
    } catch (err) {
      toast('Artifact download nahi hua: ' + err.message);
    }
  }

  $('clips-jobs-list').addEventListener('click', function (event) {
    const button = event.target.closest('[data-download-artifact]');
    if (!button) return;
    downloadClipArtifact(button.getAttribute('data-download-artifact'), button.getAttribute('data-download-name'));
  });

  const clipPreviewUrls = [];
  function clearClipPreviewUrls() {
    while (clipPreviewUrls.length) URL.revokeObjectURL(clipPreviewUrls.pop());
  }

  async function readArtifactZip(blob) {
    const bytes = await blob.arrayBuffer();
    const view = new DataView(bytes);
    let eocd = -1;
    for (let p = Math.max(0, bytes.byteLength - 22 - 65535); p <= bytes.byteLength - 22; p++) {
      if (view.getUint32(p, true) === 0x06054b50) eocd = p;
    }
    if (eocd < 0) throw new Error('ZIP directory nahi mila; artifact format unsupported ho sakta hai.');
    const entries = view.getUint16(eocd + 10, true);
    let offset = view.getUint32(eocd + 16, true);
    const decoder = new TextDecoder();
    const files = {};
    for (let i = 0; i < entries; i++) {
      if (view.getUint32(offset, true) !== 0x02014b50) throw new Error('ZIP entry corrupt hai.');
      const method = view.getUint16(offset + 10, true);
      const compressedSize = view.getUint32(offset + 20, true);
      const nameLength = view.getUint16(offset + 28, true);
      const extraLength = view.getUint16(offset + 30, true);
      const commentLength = view.getUint16(offset + 32, true);
      const localOffset = view.getUint32(offset + 42, true);
      const name = decoder.decode(new Uint8Array(bytes, offset + 46, nameLength)).replace(/^\/+/, '');
      offset += 46 + nameLength + extraLength + commentLength;
      if (!name || name.endsWith('/')) continue;
      if (view.getUint32(localOffset, true) !== 0x04034b50) continue;
      const localNameLength = view.getUint16(localOffset + 26, true);
      const localExtraLength = view.getUint16(localOffset + 28, true);
      const dataStart = localOffset + 30 + localNameLength + localExtraLength;
      const compressed = bytes.slice(dataStart, dataStart + compressedSize);
      let output;
      if (method === 0) output = compressed;
      else if (method === 8 && typeof DecompressionStream !== 'undefined') {
        const stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
        output = await new Response(stream).arrayBuffer();
      } else {
        throw new Error('ZIP compression method supported nahi hai: ' + method);
      }
      files[name] = new Blob([output]);
    }
    return files;
  }

  async function saveClipReview(runId, clip, decision) {
    const safeRun = String(runId).replace(/[^0-9]/g, '');
    const safeClip = String(clip.id || '').replace(/[^a-zA-Z0-9_-]/g, '');
    if (!safeRun || !safeClip) throw new Error('Invalid clip review identifier.');
    const record = {
      run_id: Number(safeRun), clip_id: safeClip, decision: decision,
      decided_at: new Date().toISOString(), reviewer: 'dashboard-user',
      published: false, note: 'Review decision only; no publishing action.'
    };
    await writeRepoFile('data/clip-reviews/' + safeRun + '-' + safeClip + '.json',
      JSON.stringify(record, null, 2), 'Record clip review: ' + safeClip + ' ' + decision);
    return record;
  }

  async function handleClipReview(button) {
    const runId = button.getAttribute('data-review-run');
    const clipId = button.getAttribute('data-review-clip');
    const decision = button.getAttribute('data-review-decision');
    const card = button.closest('[data-clip-card]');
    const clip = card && card._clipData;
    if (!clip || !['approved', 'rejected'].includes(decision)) return;
    if (!state.settings.token || !state.settings.repo) return requireConnection('Clip review save karne ke liye GitHub connection chahiye.');
    const buttons = card.querySelectorAll('button');
    buttons.forEach(function (item) { item.disabled = true; });
    try {
      await saveClipReview(runId, clip, decision);
      const status = card.querySelector('[data-clip-status]');
      if (status) status.textContent = decision === 'approved' ? 'Approved for next step' : 'Rejected';
      card.querySelectorAll('[data-review-decision]').forEach(function (item) { item.remove(); });
      toast('Clip review GitHub par save ho gaya. Publish nahi hua.');
    } catch (err) {
      buttons.forEach(function (item) { item.disabled = false; });
      toast('Review save nahi hua: ' + err.message);
    }
  }

  $('clips-jobs-list').addEventListener('click', function (event) {
    const download = event.target.closest('[data-download-artifact]');
    if (download) {
      downloadClipArtifact(download.getAttribute('data-download-artifact'), download.getAttribute('data-download-name'));
      return;
    }
    const review = event.target.closest('[data-review-decision]');
    if (review) handleClipReview(review);
    const retry = event.target.closest('[data-retry-video-job]');
    if (retry) retryVideoJob(retry.getAttribute('data-retry-video-job'), retry);
    const resume = event.target.closest('[data-resume-live-job]');
    if (resume) resumeLiveJob(resume.getAttribute('data-resume-live-job'), resume);
    const carouselReview = event.target.closest('[data-carousel-review-decision]');
    if (carouselReview) handleCarouselReview(carouselReview);
  });

  async function handleCarouselReview(button) {
    if (!state.settings.token || !state.settings.repo) {
      requireConnection('Carousel review save karne ke liye GitHub access chahiye.');
      return;
    }
    const jobId = button.getAttribute('data-carousel-review-job') || '';
    const slideId = button.getAttribute('data-carousel-review-slide') || '';
    const decision = button.getAttribute('data-carousel-review-decision') || '';
    if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$/.test(jobId) || !/^slide-[1-6]$/.test(slideId) || !['approved', 'rejected'].includes(decision)) {
      toast('Invalid carousel review action.');
      return;
    }
    const card = button.closest('[data-carousel-slide]');
    const status = card && card.querySelector('[data-carousel-status]');
    const original = button.textContent;
    button.disabled = true;
    button.textContent = 'Saving…';
    try {
      const rawJob = await ghRequest('/repos/' + state.settings.repo + '/contents/data/video-jobs/' + encodeURIComponent(jobId) + '.json?ref=' + encodeURIComponent(state.settings.branch || 'main'));
      const job = JSON.parse(b64DecodeUnicode(rawJob.content || ''));
      if (job.job_id !== jobId || job.source_type !== 'topic_carousel' || job.status !== 'completed') {
        throw new Error('Sirf completed carousel job ke slides review ho sakte hain.');
      }
      const review = {
        job_id: jobId,
        slide_id: slideId,
        decision: decision,
        updated_at: new Date().toISOString(),
        published: false
      };
      await writeRepoFile('data/carousel-reviews/' + jobId + '/' + slideId + '.json',
        JSON.stringify(review, null, 2), 'Save carousel slide review ' + jobId + ' ' + slideId);
      if (status) status.textContent = decision;
      if (card) card.querySelectorAll('[data-carousel-review-decision]').forEach(function (item) { item.disabled = true; });
      toast('Slide review save ho gaya. Publishing automatic nahi hoti.');
    } catch (err) {
      toast('Review save nahi hua: ' + err.message);
      button.disabled = false;
      button.textContent = original;
    }
  }

  async function resumeLiveJob(jobId, button) {
    if (!state.settings.token || !state.settings.repo) {
      requireConnection('Live artifact resume karne ke liye GitHub Actions access chahiye.');
      return;
    }
    if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$/.test(jobId || '')) {
      toast('Invalid live job ID.');
      return;
    }
    button.disabled = true;
    const originalLabel = button.textContent;
    button.textContent = 'Preparing resume…';
    try {
      const raw = await ghRequest('/repos/' + state.settings.repo + '/contents/data/video-jobs/' + encodeURIComponent(jobId) + '.json?ref=' + encodeURIComponent(state.settings.branch || 'main'));
      const sourceRecord = JSON.parse(b64DecodeUnicode(raw.content || ''));
      if (sourceRecord.job_id !== jobId || sourceRecord.status !== 'completed' || sourceRecord.source_type !== 'authorized_hls_live') {
        throw new Error('Sirf completed authorized live job resume ho sakta hai.');
      }
      if (!/^\\d+$/.test(String(sourceRecord.run_id || ''))) throw new Error('Original workflow run ID missing hai.');
      let parsed;
      try { parsed = new URL(sourceRecord.stream_url); } catch (_) { throw new Error('Saved live stream URL invalid hai.'); }
      if (parsed.protocol !== 'https:' || parsed.username || parsed.password) throw new Error('Saved live stream URL must be HTTPS without credentials.');
      const seconds = String(sourceRecord.capture_seconds || 300);
      const maxClips = String(sourceRecord.max_clips || 5);
      if (!['60', '180', '300', '600', '900'].includes(seconds) || !['1', '2', '3', '4', '5'].includes(maxClips)) {
        throw new Error('Saved live capture options invalid hain.');
      }
      const artifactData = await ghRequest('/repos/' + state.settings.repo + '/actions/runs/' + encodeURIComponent(sourceRecord.run_id) + '/artifacts?per_page=10');
      const artifact = (artifactData.artifacts || []).find(function (item) {
        return item.name && item.name.indexOf('denza-live-clips-') === 0 && !item.expired;
      });
      if (!artifact) throw new Error('Original live capture artifact expire ya unavailable ho chuka hai.');
      const newJobId = 'live-resume-' + Date.now() + '-' + Math.random().toString(36).slice(2, 6);
      const now = new Date().toISOString();
      const resumeRecord = {
        job_id: newJobId,
        status: 'queued',
        source_type: 'authorized_hls_live',
        stream_url: sourceRecord.stream_url,
        capture_seconds: Number(seconds),
        language: sourceRecord.language || '',
        max_clips: Number(maxClips),
        resume_run_id: String(sourceRecord.run_id),
        resumed_from_job_id: jobId,
        created_at: now,
        updated_at: now,
        requested_from: 'Denza Clips Library resume'
      };
      await writeRepoFile('data/video-jobs/' + newJobId + '.json', JSON.stringify(resumeRecord, null, 2), 'Resume Denza live job ' + newJobId);
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/live-stream-worker.yml/dispatches', {
        method: 'POST',
        body: { ref: state.settings.branch || 'main', inputs: {
          job_id: newJobId,
          stream_url: sourceRecord.stream_url,
          capture_seconds: seconds,
          language: sourceRecord.language || '',
          max_clips: maxClips,
          resume_run_id: String(sourceRecord.run_id)
        }}
      });
      toast('Captured live segments resume workflow mein dispatch ho gaye; naya capture start nahi hoga.');
      await loadClipJobs();
    } catch (err) {
      toast('Resume nahi hua: ' + err.message);
    } finally {
      button.disabled = false;
      button.textContent = originalLabel;
    }
  }

  async function retryVideoJob(jobId, button) {
    if (!state.settings.token || !state.settings.repo) {
      requireConnection('Failed video job retry karne ke liye GitHub Actions access chahiye.');
      return;
    }
    if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$/.test(jobId || '')) {
      toast('Invalid video job ID.');
      return;
    }
    button.disabled = true;
    const originalLabel = button.textContent;
    const expectedStatus = button.getAttribute('data-retry-status') || 'failed';
    if (!['failed', 'queued'].includes(expectedStatus)) {
      toast('Unsupported queue action.');
      return;
    }
    button.textContent = 'Dispatching…';
    try {
      const path = 'data/video-jobs/' + jobId + '.json';
      const raw = await ghRequest('/repos/' + state.settings.repo + '/contents/' + path + '?ref=' + encodeURIComponent(state.settings.branch || 'main'));
      const record = JSON.parse(b64DecodeUnicode(raw.content || ''));
      if (record.job_id !== jobId || record.status !== expectedStatus) {
        throw new Error('Job status badal gaya hai. Refresh karke queue status check karo.');
      }
      const isLive = record.source_type === 'authorized_hls_live';
      const isCarousel = record.source_type === 'topic_carousel';
      if (record.source_type && !['authorized_hls_live', 'topic_carousel', 'long_video'].includes(record.source_type)) {
        throw new Error('Unsupported video job source type.');
      }
      const source = isLive ? record.stream_url : record.source_url;
      let parsed;
      try { parsed = new URL(source); } catch (_) { throw new Error('Saved source URL missing ya invalid hai.'); }
      if (parsed.protocol !== 'https:' || parsed.username || parsed.password) {
        throw new Error('Saved source URL HTTPS hona chahiye aur credentials allowed nahi hain.');
      }
      let inputs;
      let workflow;
      if (isLive) {
        const maxClips = String(record.max_clips || 5);
        const captureSeconds = String(record.capture_seconds || 300);
        if (!['1', '2', '3', '4', '5'].includes(maxClips) || !['60', '180', '300', '600', '900'].includes(captureSeconds)) {
          throw new Error('Saved live capture options invalid hain.');
        }
        inputs = { job_id: jobId, stream_url: source, capture_seconds: captureSeconds, language: record.language || '', max_clips: maxClips, resume_run_id: record.resume_run_id || '' };
        workflow = 'live-stream-worker.yml';
      } else if (isCarousel) {
        const topic = String(record.topic || '').trim();
        if (!topic || topic.length > 180) throw new Error('Saved carousel topic invalid hai.');
        inputs = { job_id: jobId, topic: topic, source_url: source, source_summary: record.source_summary || '' };
        workflow = 'carousel-worker.yml';
      } else {
        const maxClips = String(record.max_clips || 5);
        if (!['1', '2', '3', '4', '5'].includes(maxClips)) throw new Error('Saved max-clips setting invalid hai.');
        inputs = { job_id: jobId, video_url: source, language: record.language || '', max_clips: maxClips };
        workflow = 'long-video-worker.yml';
      }
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/' + workflow + '/dispatches', {
        method: 'POST',
        body: { ref: state.settings.branch || 'main', inputs: inputs }
      });
      toast(expectedStatus === 'queued' ? 'Stale queued job dispatch ho gaya.' : 'Failed job retry dispatch ho gaya. Existing human review/approval flow unchanged hai.');
      await loadClipJobs();
    } catch (err) {
      toast('Retry nahi hua: ' + err.message);
      button.disabled = false;
      button.textContent = originalLabel;
    }
  }

  async function loadClipJobs() {
    const box = $('clips-jobs-list');
    if (!state.settings.token || !state.settings.repo) {
      box.innerHTML = '<p class="job-meta">Clips Library connect karne ke liye Settings mein GitHub token connect karo.</p>';
      return;
    }
    clearClipPreviewUrls();
    box.innerHTML = '<p class="job-meta">Video worker runs load ho rahe hain…</p>';
    try {
      const data = await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/long-video-worker.yml/runs?per_page=100');
      let allWorkflowRuns = data.workflow_runs || [];
      try {
        const liveData = await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/live-stream-worker.yml/runs?per_page=100');
        allWorkflowRuns = allWorkflowRuns.concat(liveData.workflow_runs || []);
      } catch (_) {}
      try {
        const carouselData = await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/carousel-worker.yml/runs?per_page=100');
        allWorkflowRuns = allWorkflowRuns.concat(carouselData.workflow_runs || []);
      } catch (_) {}
      allWorkflowRuns.sort(function (a, b) { return new Date(b.created_at) - new Date(a.created_at); });
      let runs = allWorkflowRuns.slice(0, 8);
      if (!runs.length) {
        try {
          const files = await ghRequest('/repos/' + state.settings.repo + '/contents/data/video-jobs?ref=' + encodeURIComponent(state.settings.branch || 'main'));
          const queueFiles = Array.isArray(files) ? files.filter(function (item) { return item.name && item.name.endsWith('.json'); }).slice(-8) : [];
          const records = await Promise.all(queueFiles.map(async function (item) {
            try {
              const raw = await ghRequest('/repos/' + state.settings.repo + '/contents/' + item.path + '?ref=' + encodeURIComponent(state.settings.branch || 'main'));
              return JSON.parse(b64DecodeUnicode(raw.content || ''));
            } catch (_) { return null; }
          }));
          const valid = records.filter(Boolean);
          if (valid.length) {
            box.innerHTML = valid.map(function (record) {
              return '<div class="run-row"><div class="run-row-main"><div class="run-row-title">' + esc(record.job_id || 'Video job') + '</div><div class="run-row-sub">' + esc(formatDate(record.created_at)) + '</div></div><span class="pill pill-review">' + esc(record.status || 'queued') + '</span></div>';
            }).join('');
            return;
          }
        } catch (_) {}
        box.innerHTML = '<p class="job-meta">Abhi koi long-video job nahi. Upar source URL paste karke processing start karo.</p>';
        return;
      }
      const rows = await Promise.all(runs.map(async function (run) {
        const displayName = run.display_title || run.name || 'Long video processing';
        const jobMatch = String(displayName).match(/(?:Denza video|Denza live capture|Denza carousel) ([A-Za-z0-9_-]+)/i);
        let queueHint = '';
        let queueRecord = null;
        if (jobMatch) {
          try {
            const recordData = await ghRequest('/repos/' + state.settings.repo + '/contents/data/video-jobs/' + encodeURIComponent(jobMatch[1]) + '.json?ref=' + encodeURIComponent(state.settings.branch || 'main'));
            queueRecord = JSON.parse(b64DecodeUnicode(recordData.content || ''));
            if (queueRecord.job_id !== jobMatch[1]) queueRecord = null;
            queueHint = ' · ' + jobMatch[1] + ' · queue ' + String(queueRecord && queueRecord.status || 'unknown');
          } catch (_) { queueHint = ' · ' + jobMatch[1]; }
        }
        let executionHint = '';
        let executionProgress = '';
        if (run.status === 'in_progress') {
          try {
            const jobData = await ghRequest('/repos/' + state.settings.repo + '/actions/runs/' + run.id + '/jobs?per_page=20');
            const jobs = jobData.jobs || [];
            const steps = jobs.reduce(function (all, job) { return all.concat((job.steps || []).map(function (step) { return { name: step.name, status: step.status, conclusion: step.conclusion }; })); }, []);
            const finished = steps.filter(function (step) { return step.status === 'completed'; }).length;
            const current = steps.find(function (step) { return step.status === 'in_progress'; });
            const next = steps.find(function (step) { return step.status === 'pending'; });
            const active = current || next;
            if (active) executionHint = ' · ' + (current ? 'Now: ' : 'Next: ') + active.name;
            if (steps.length) {
              const percent = Math.round((finished / steps.length) * 100);
              executionProgress = '<span class="job-meta">' + percent + '% workflow steps · ' + finished + '/' + steps.length + ' complete</span>';
            }
          } catch (_) { executionHint = ' · Workflow details unavailable'; }
        } else if (run.status === 'queued') {
          executionHint = ' · Waiting for an available runner';
        }
        let artifact = null;
        if (run.status === 'completed' && run.conclusion === 'success') {
          try {
            const result = await ghRequest('/repos/' + state.settings.repo + '/actions/runs/' + run.id + '/artifacts?per_page=10');
            artifact = (result.artifacts || []).find(function (item) {
              return item.name && (item.name.indexOf('denza-clips-') === 0 || item.name.indexOf('denza-live-clips-') === 0 || item.name.indexOf('denza-carousel-') === 0) && !item.expired;
            }) || null;
          } catch (_) { artifact = null; }
        }
        const status = run.status === 'completed' ? (run.conclusion || 'completed') : run.status;
        const cls = run.conclusion === 'success' ? 'pill-posted' : (run.status === 'queued' || run.status === 'in_progress' ? 'pill-review' : 'pill-sample');
        const artifactAction = artifact
          ? '<button type="button" class="btn btn-ghost btn-sm" data-download-artifact="' + esc(artifact.id) + '" data-download-name="' + esc(artifact.name + '.zip') + '">Download ZIP</button>'
          : '';
        const retryAction = run.status === 'completed' && run.conclusion === 'failure' &&
          queueRecord && queueRecord.status === 'failed' &&
          (queueRecord.source_type === 'authorized_hls_live' ? queueRecord.stream_url : queueRecord.source_url)
          ? '<button type="button" class="btn btn-ghost btn-sm" data-retry-video-job="' + esc(queueRecord.job_id) + '">Retry failed job</button>'
          : '';
        const resumeAction = run.status === 'completed' && run.conclusion === 'success' && artifact &&
          queueRecord && queueRecord.status === 'completed' && queueRecord.source_type === 'authorized_hls_live'
          ? '<button type="button" class="btn btn-ghost btn-sm" data-resume-live-job="' + esc(queueRecord.job_id) + '">Resume captured segments</button>'
          : '';
        const artifactHint = esc(queueHint) + esc(executionHint) + (artifact ? ' · ' + Math.max(1, Math.round((artifact.size_in_bytes || 0) / 1024 / 1024)) + ' MB · expires ' + esc(formatDate(artifact.expires_at)) : (run.conclusion === 'success' ? ' · Artifact unavailable or expired' : ''));
        let previews = '';
        if (artifact) {
          try {
            const response = await fetch('https://api.github.com/repos/' + state.settings.repo + '/actions/artifacts/' + encodeURIComponent(artifact.id) + '/zip', { headers: ghHeaders(), cache: 'no-store' });
            if (!response.ok) throw new Error('Artifact preview HTTP ' + response.status);
            const files = await readArtifactZip(await response.blob());
            const manifestEntry = Object.keys(files).find(function (name) { return name.endsWith('manifest.json'); });
            if (!manifestEntry) throw new Error('manifest.json artifact mein nahi mila.');
            const manifest = JSON.parse(await files[manifestEntry].text());
            const slides = Array.isArray(manifest.slides) ? manifest.slides : [];
            if (slides.length) {
              const slideFiles = Array.isArray(manifest.slide_files) ? manifest.slide_files : [];
              const carouselJobId = queueRecord && queueRecord.job_id ? queueRecord.job_id : (jobMatch ? jobMatch[1] : '');
              const pdfName = Object.keys(files).find(function (name) { return name === 'denza-carousel.pdf' || name.endsWith('/denza-carousel.pdf'); });
              const pdfUrl = pdfName ? URL.createObjectURL(files[pdfName]) : '';
              if (pdfUrl) clipPreviewUrls.push(pdfUrl);
              previews = (await Promise.all(slides.map(async function (slide, index) {
                const filename = slideFiles[index] || ('slide-' + String(index + 1).padStart(2, '0') + '.png');
                const imageName = Object.keys(files).find(function (name) { return name.endsWith('/' + filename) || name === filename; });
                if (!imageName) return '<p class="job-meta">Slide preview missing: ' + esc(filename) + '</p>';
                const imageUrl = URL.createObjectURL(files[imageName]);
                clipPreviewUrls.push(imageUrl);
                const slideId = 'slide-' + String(index + 1);
                let savedDecision = '';
                try {
                  const reviewData = await ghRequest('/repos/' + state.settings.repo + '/contents/data/carousel-reviews/' + encodeURIComponent(carouselJobId) + '/' + slideId + '.json?ref=' + encodeURIComponent(state.settings.branch || 'main'));
                  const review = JSON.parse(b64DecodeUnicode(reviewData.content || ''));
                  if (review.job_id === carouselJobId && review.slide_id === slideId && ['approved', 'rejected'].includes(review.decision)) savedDecision = review.decision;
                } catch (_) {}
                const statusText = savedDecision || 'awaiting_human_review';
                const pdfAction = index === 0 && pdfUrl ? '<a class="btn btn-ghost btn-sm" href="' + pdfUrl + '" download="denza-carousel.pdf">Download PDF</a>' : '';
                const slideAction = '<a class="btn btn-ghost btn-sm" href="' + imageUrl + '" download="' + esc(filename) + '">PNG</a>';
                const card = '<article class="clip-review-card" data-carousel-slide><div class="clip-review-player"><img src="' + imageUrl + '" alt="' + esc(slide.heading || ('Slide ' + (index + 1))) + '" style="width:100%;height:auto;display:block" /></div><div class="clip-review-info"><strong>' + esc(slide.label || ('Slide ' + (index + 1))) + ' · ' + esc(slide.heading || '') + '</strong><span class="job-meta">' + esc(slide.body || '') + '</span><span class="pill pill-review" data-carousel-status>' + esc(statusText) + '</span><div class="clip-review-actions">' + pdfAction + slideAction + '<button type="button" class="btn btn-primary btn-sm" data-carousel-review-job="' + esc(carouselJobId) + '" data-carousel-review-slide="' + esc(slideId) + '" data-carousel-review-decision="approved">Approve</button><button type="button" class="btn btn-ghost btn-sm" data-carousel-review-job="' + esc(carouselJobId) + '" data-carousel-review-slide="' + esc(slideId) + '" data-carousel-review-decision="rejected">Reject</button></div></div></article>';
                return card;
              }))).join('');
            } else {
              const clips = Array.isArray(manifest.clips) ? manifest.clips : [];
              previews = clips.map(function (clip) {
                const videoName = Object.keys(files).find(function (name) { return name.endsWith('/' + clip.video) || name === clip.video; });
                if (!videoName) return '<p class="job-meta">Preview missing: ' + esc(clip.video || clip.id) + '</p>';
                const url = URL.createObjectURL(files[videoName]);
                clipPreviewUrls.push(url);
                const srtName = Object.keys(files).find(function (name) { return name.endsWith('/' + clip.captions) || name === clip.captions; });
                const captionLink = srtName ? '<a class="btn btn-ghost btn-sm" href="' + urlForBlob(files[srtName]) + '" download="' + esc(clip.captions) + '">Captions SRT</a>' : '';
                const card = '<article class="clip-review-card" data-clip-card><div class="clip-review-player"><video controls playsinline preload="metadata" src="' + url + '"></video></div><div class="clip-review-info"><strong>' + esc(clip.title || clip.id || 'Clip') + '</strong><span class="job-meta">' + esc(Number(clip.start).toFixed(1)) + 's – ' + esc(Number(clip.end).toFixed(1)) + 's · score ' + esc(clip.score) + '</span><span class="pill pill-review" data-clip-status>' + esc(clip.status || 'awaiting_human_review') + '</span><div class="clip-review-actions">' + captionLink + '<button type="button" class="btn btn-primary btn-sm" data-review-run="' + esc(run.id) + '" data-review-clip="' + esc(clip.id) + '" data-review-decision="approved">Approve</button><button type="button" class="btn btn-ghost btn-sm" data-review-run="' + esc(run.id) + '" data-review-clip="' + esc(clip.id) + '" data-review-decision="rejected">Reject</button></div></div></article>';
                const wrapper = document.createElement('div');
                wrapper.innerHTML = card;
                wrapper.firstElementChild._clipData = clip;
                return wrapper.firstElementChild.outerHTML;
              }).join('');
            }
            // Reattach clip data after HTML rendering below.
          } catch (previewError) {
            previews = '<p class="job-meta">Inline preview unavailable: ' + esc(previewError.message) + '. Download ZIP se review kar sakte ho.</p>';
          }
        }
        return { html: '<div class="run-row"><div class="run-row-main"><div class="run-row-title">' + esc(displayName) + '</div><div class="run-row-sub">' + esc(formatDate(run.created_at)) + artifactHint + (executionProgress ? '<br>' + executionProgress : '') + '</div></div><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><span class="pill ' + cls + '">' + esc(status) + '</span>' + retryAction + resumeAction + artifactAction + '<a href="' + esc(run.html_url) + '" target="_blank" rel="noopener" aria-label="Open workflow run">' + icon('external') + '</a></div></div>' + (previews ? '<div class="clip-review-grid" data-review-grid="' + esc(run.id) + '">' + previews + '</div>' : '') , runId: run.id, manifest: null };
      }));
      let queueHistoryHtml = '';
      try {
        const queueFiles = await ghRequest('/repos/' + state.settings.repo + '/contents/data/video-jobs?ref=' + encodeURIComponent(state.settings.branch || 'main'));
        const activeIds = new Set(allWorkflowRuns.map(function (run) {
          const title = String(run.display_title || run.name || '');
          const match = title.match(/(?:Denza video|Denza live capture|Denza carousel) ([A-Za-z0-9_-]+)/i);
          return match ? match[1] : '';
        }).filter(Boolean));
        const records = await Promise.all((Array.isArray(queueFiles) ? queueFiles : [])
          .filter(function (item) { return item.name && item.name.endsWith('.json'); })
          .sort(function (a, b) {
            const aTime = Number((a.name.match(/(?:job|live)-(\\d{13})-/) || [])[1] || 0);
            const bTime = Number((b.name.match(/(?:job|live)-(\\d{13})-/) || [])[1] || 0);
            return aTime - bTime;
          }).slice(-12).map(async function (item) {
            try {
              const raw = await ghRequest('/repos/' + state.settings.repo + '/contents/' + item.path + '?ref=' + encodeURIComponent(state.settings.branch || 'main'));
              return JSON.parse(b64DecodeUnicode(raw.content || ''));
            } catch (_) { return null; }
          }));
        const validRecords = records.filter(function (record) { return record && record.job_id; });
        const counts = { queued: 0, running: 0, capturing: 0, processing: 0, completed: 0, failed: 0 };
        validRecords.forEach(function (record) { if (Object.prototype.hasOwnProperty.call(counts, record.status)) counts[record.status] += 1; });
        const history = validRecords.filter(function (record) { return !activeIds.has(record.job_id); })
          .sort(function (a, b) { return new Date(b.updated_at || b.created_at || 0) - new Date(a.updated_at || a.created_at || 0); });
        const historyRows = await Promise.all(history.map(async function (record) {
          let actions = '';
          const sourceReady = record.source_type === 'authorized_hls_live' ? record.stream_url : record.source_url;
          if (record.status === 'failed' && sourceReady) {
            actions += '<button type="button" class="btn btn-ghost btn-sm" data-retry-video-job="' + esc(record.job_id) + '">Retry failed job</button>';
          } else if (record.status === 'queued') {
            const ageMs = Date.now() - new Date(record.created_at || 0).getTime();
            if (Number.isFinite(ageMs) && ageMs > 5 * 60 * 1000 && sourceReady) {
              actions += '<button type="button" class="btn btn-ghost btn-sm" data-retry-video-job="' + esc(record.job_id) + '" data-retry-status="queued">Dispatch queued job</button>';
            }
          }
          let artifactHint = '';
          if (record.status === 'completed' && /^\\d+$/.test(String(record.run_id || ''))) {
            try {
              const artifactData = await ghRequest('/repos/' + state.settings.repo + '/actions/runs/' + encodeURIComponent(record.run_id) + '/artifacts?per_page=10');
              const artifact = (artifactData.artifacts || []).find(function (item) {
                return item.name && (item.name.indexOf('denza-clips-') === 0 || item.name.indexOf('denza-live-clips-') === 0 || item.name.indexOf('denza-carousel-') === 0) && !item.expired;
              });
              if (artifact) {
                actions += '<button type="button" class="btn btn-ghost btn-sm" data-download-artifact="' + esc(artifact.id) + '" data-download-name="' + esc(artifact.name + '.zip') + '">Download ZIP</button>';
                if (record.source_type === 'authorized_hls_live') {
                  actions += '<button type="button" class="btn btn-ghost btn-sm" data-resume-live-job="' + esc(record.job_id) + '">Resume captured segments</button>';
                }
                artifactHint = ' · ' + Math.max(1, Math.round((artifact.size_in_bytes || 0) / 1024 / 1024)) + ' MB · expires ' + formatDate(artifact.expires_at);
              } else artifactHint = ' · Artifact unavailable or expired';
            } catch (_) { artifactHint = ' · Artifact lookup unavailable'; }
          }
          const runLink = /^\\d+$/.test(String(record.run_id || ''))
            ? '<a href="https://github.com/' + esc(state.settings.repo) + '/actions/runs/' + encodeURIComponent(record.run_id) + '" target="_blank" rel="noopener">Open run</a>'
            : '';
          const updated = record.updated_at ? ' · updated ' + formatDate(record.updated_at) : '';
          const statusClass = record.status === 'completed' ? 'pill-posted' : (record.status === 'failed' ? 'pill-sample' : 'pill-review');
          return '<div class="run-row"><div class="run-row-main"><div class="run-row-title">' + esc(record.job_id) + '</div><div class="run-row-sub">' + esc(record.source_type === 'authorized_hls_live' ? 'Authorized live stream' : (record.source_type === 'topic_carousel' ? 'Carousel' : 'Long video')) + ' · ' + esc(formatDate(record.created_at)) + esc(updated) + esc(artifactHint) + '</div></div><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><span class="pill ' + statusClass + '">' + esc(record.status) + '</span>' + actions + runLink + '</div></div>';
        }));
        const summaryPills = ['queued', 'running', 'capturing', 'processing', 'completed', 'failed'].filter(function (status) { return counts[status] > 0; })
          .map(function (status) { const cls = status === 'completed' ? 'pill-posted' : (status === 'failed' ? 'pill-sample' : 'pill-review'); return '<span class="pill ' + cls + '">' + esc(status) + ' ' + counts[status] + '</span>'; }).join('');
        queueHistoryHtml = (validRecords.length ? '<div class="run-row"><div class="run-row-main"><div class="run-row-title">Recent queue · ' + validRecords.length + ' jobs</div><div class="run-row-sub">Persistent queue snapshot</div></div><div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">' + summaryPills + '</div></div>' : '') + historyRows.join('');
      } catch (_) {}
      box.innerHTML = rows.map(function (row) { return row.html; }).join('') + queueHistoryHtml;
      // Bind manifest clip objects to their rendered cards for review actions.
      const grids = box.querySelectorAll('[data-review-grid]');
      for (const grid of grids) {
        const runId = grid.getAttribute('data-review-grid');
        const run = runs.find(function (item) { return String(item.id) === String(runId); });
        if (!run) continue;
        // Clip metadata is attached through safe data attributes; reconstruct only identifiers.
        grid.querySelectorAll('[data-clip-card]').forEach(function (card) {
          const approve = card.querySelector('[data-review-decision="approved"]');
          const reject = card.querySelector('[data-review-decision="rejected"]');
          card._clipData = { id: approve ? approve.getAttribute('data-review-clip') : (reject && reject.getAttribute('data-review-clip')) };
        });
      }
    } catch (err) {
      box.innerHTML = '<p class="form-feedback err">Clip jobs load nahi hue: ' + esc(err.message) + '</p>';
    }
  }

  function urlForBlob(blob) {
    const url = URL.createObjectURL(blob);
    clipPreviewUrls.push(url);
    return url;
  }

  $('clips-run-form').addEventListener('submit', async function (e) {
    e.preventDefault();
    if (!$('clips-public-consent').checked) {
      setFeedback('clips-feedback', 'Public GitHub Release visibility ko samajhkar acknowledgement checkbox select karo; sirf wahi video use karo jise publicly share karne ka adhikar hai.', 'err');
      return;
    }
    if (!state.settings.token || !state.settings.repo) {
      requireConnection('Cloud video worker start karne ke liye GitHub Actions access chahiye.');
      return;
    }
    let url = $('clips-video-url').value.trim();
    const file = $('clips-video-file').files && $('clips-video-file').files[0];
    const allowed = /\.(mp4|mov|mkv|webm)$/i;
    if (file) {
      if (file.size > 500 * 1024 * 1024) { setFeedback('clips-feedback', 'Video 500 MB se chhoti honi chahiye.', 'err'); return; }
      if (!allowed.test(file.name)) { setFeedback('clips-feedback', 'Sirf MP4, MOV, MKV ya WebM supported hai.', 'err'); return; }
    }
    let parsed = null;
    if (!file) {
      try { parsed = new URL(url); } catch (_) { setFeedback('clips-feedback', 'Video file choose karo ya valid GitHub Release URL paste karo.', 'err'); return; }
      if (parsed.protocol !== 'https:' || parsed.hostname !== 'github.com' || !parsed.pathname.includes('/releases/download/') || !allowed.test(parsed.pathname)) {
        setFeedback('clips-feedback', 'Sirf HTTPS GitHub Release asset URL accepted hai.', 'err');
        return;
      }
    }
    const btn = $('clips-run-btn');
    btn.disabled = true;
    btn.textContent = 'Starting…';
    setFeedback('clips-feedback', 'GitHub Actions worker trigger ho raha hai…', '');
    try {
      if (file) {
        setFeedback('clips-feedback', 'GitHub Release ban raha hai aur video upload ho rahi hai…', '');
        const repoInfo = await ghRequest('/repos/' + state.settings.repo);
        if (repoInfo.private) throw new Error('Direct upload ke liye public repository chahiye; private repo asset worker se download nahi ho sakta.');
        const tag = 'denza-source-' + Date.now();
        const release = await ghRequest('/repos/' + state.settings.repo + '/releases', {
          method: 'POST',
          body: { tag_name: tag, name: 'Denza source video ' + new Date().toLocaleString(), draft: false, prerelease: true }
        });
        const uploadBase = String(release.upload_url || '').split('{')[0];
        if (!uploadBase) throw new Error('GitHub Release upload URL missing.');
        const uploadResponse = await fetch(uploadBase + '?name=' + encodeURIComponent(file.name), {
          method: 'POST',
          headers: {
            'Accept': 'application/vnd.github+json',
            'Authorization': 'Bearer ' + state.settings.token,
            'Content-Type': file.type || 'application/octet-stream',
            'X-GitHub-Api-Version': '2022-11-28'
          },
          body: file
        });
        let uploaded = {};
        try { uploaded = await uploadResponse.json(); } catch (_) {}
        if (!uploadResponse.ok || !uploaded.browser_download_url) throw new Error((uploaded && uploaded.message) || 'Release asset upload failed.');
        url = uploaded.browser_download_url;
        $('clips-video-url').value = url;
      }
      parsed = new URL(url);
      const jobId = 'job-' + Date.now() + '-' + Math.random().toString(36).slice(2, 6);
      const language = $('clips-language').value.trim();
      const maxClips = $('clips-max').value;
      const jobRecord = {
        job_id: jobId, status: 'queued', source_url: url,
        language: language, max_clips: Number(maxClips),
        created_at: new Date().toISOString(), updated_at: new Date().toISOString(),
        requested_from: 'Denza Clips Library'
      };
      await writeRepoFile('data/video-jobs/' + jobId + '.json',
        JSON.stringify(jobRecord, null, 2), 'Queue Denza video job ' + jobId);
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/long-video-worker.yml/dispatches', {
        method: 'POST',
        body: { ref: state.settings.branch || 'main', inputs: {
          job_id: jobId,
          video_url: url,
          language: language,
          max_clips: maxClips
        }}
      });
      setFeedback('clips-feedback', 'Job queue mein save ho gaya. GitHub Actions worker queued/running status handle karega.', 'ok');
      toast('Long-video worker trigger ho gaya.');
      loadClipJobs();
    } catch (err) {
      setFeedback('clips-feedback', 'Worker start nahi hua: ' + err.message + '. PAT mein Actions write permission aur branch par workflow file check karo.', 'err');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Start Video Processing';
    }
  });
  $('clips-live-form').addEventListener('submit', async function (e) {
    e.preventDefault();
    if (!state.settings.token || !state.settings.repo) {
      requireConnection('Live capture start karne ke liye GitHub Actions access chahiye.');
      return;
    }
    let parsed;
    const streamUrl = $('clips-live-url').value.trim();
    try { parsed = new URL(streamUrl); } catch (_) { setFeedback('clips-live-feedback', 'Valid HTTPS HLS media-playlist URL enter karo.', 'err'); return; }
    if (parsed.protocol !== 'https:' || parsed.username || parsed.password) {
      setFeedback('clips-live-feedback', 'Sirf public HTTPS HLS URL accepted hai; credentials allowed nahi.', 'err');
      return;
    }
    const btn = $('clips-live-btn');
    btn.disabled = true;
    btn.textContent = 'Queueing…';
    setFeedback('clips-live-feedback', 'Authorized live capture job queue mein save ho raha hai…', '');
    const jobId = 'live-' + Date.now() + '-' + Math.random().toString(36).slice(2, 6);
    const seconds = $('clips-live-seconds').value;
    const language = $('clips-live-language').value.trim();
    const maxClips = $('clips-live-max').value;
    try {
      const record = {
        job_id: jobId, status: 'queued', source_type: 'authorized_hls_live',
        stream_url: streamUrl, capture_seconds: Number(seconds),
        language: language, max_clips: Number(maxClips),
        created_at: new Date().toISOString(), updated_at: new Date().toISOString(),
        requested_from: 'Denza Clips Library'
      };
      await writeRepoFile('data/video-jobs/' + jobId + '.json',
        JSON.stringify(record, null, 2), 'Queue Denza live capture ' + jobId);
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/live-stream-worker.yml/dispatches', {
        method: 'POST',
        body: { ref: state.settings.branch || 'main', inputs: {
          job_id: jobId, stream_url: streamUrl, capture_seconds: seconds,
          language: language, max_clips: maxClips
        }}
      });
      setFeedback('clips-live-feedback', 'Live capture queue ho gaya. Clips Library mein worker status refresh kar sakte ho.', 'ok');
      toast('Authorized live capture queued.');
      loadClipJobs();
    } catch (err) {
      setFeedback('clips-live-feedback', 'Live capture start nahi hua: ' + err.message + '. Actions write permission aur DENZA_LIVE_ALLOWED_HOSTS repository variable check karo.', 'err');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Capture Authorized Stream';
    }
  });
  $('clips-carousel-form').addEventListener('submit', async function (e) {
    e.preventDefault();
    if (!state.settings.token || !state.settings.repo) {
      requireConnection('Carousel generation ke liye GitHub Actions access chahiye.');
      return;
    }
    const topic = $('clips-carousel-topic').value.trim();
    const sourceUrl = $('clips-carousel-source').value.trim();
    const sourceSummary = $('clips-carousel-summary').value.trim();
    let parsed;
    try { parsed = new URL(sourceUrl); } catch (_) {
      setFeedback('clips-carousel-feedback', 'Valid HTTPS source URL enter karo.', 'err');
      return;
    }
    if (!topic || topic.length > 180 || !sourceSummary || sourceSummary.length > 1800 || parsed.protocol !== 'https:' || parsed.username || parsed.password) {
      setFeedback('clips-carousel-feedback', 'Topic, verified source summary (max 1800 chars) aur credential-free HTTPS URL required hain.', 'err');
      return;
    }
    const btn = $('clips-carousel-btn');
    btn.disabled = true;
    btn.textContent = 'Queueing…';
    setFeedback('clips-carousel-feedback', 'Carousel job queue mein save ho raha hai…', '');
    const jobId = 'carousel-' + Date.now() + '-' + Math.random().toString(36).slice(2, 6);
    const now = new Date().toISOString();
    try {
      const record = {
        job_id: jobId,
        status: 'queued',
        source_type: 'topic_carousel',
        topic: topic,
        source_url: sourceUrl,
        source_summary: sourceSummary,
        created_at: now,
        updated_at: now,
        requested_from: 'Denza Carousel Studio'
      };
      await writeRepoFile('data/video-jobs/' + jobId + '.json', JSON.stringify(record, null, 2), 'Queue Denza carousel ' + jobId);
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/carousel-worker.yml/dispatches', {
        method: 'POST',
        body: { ref: state.settings.branch || 'main', inputs: {
          job_id: jobId,
          topic: topic,
          source_url: sourceUrl,
          source_summary: sourceSummary
        }}
      });
      setFeedback('clips-carousel-feedback', 'Carousel job queue ho gaya. Six slides review artifact mein aayengi.', 'ok');
      toast('Carousel worker trigger ho gaya.');
      loadClipJobs();
    } catch (err) {
      setFeedback('clips-carousel-feedback', 'Carousel start nahi hua: ' + err.message + '. Actions write permission check karo; saved queued job history mein rahega.', 'err');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Generate Carousel';
    }
  });

  $('clips-refresh-btn').addEventListener('click', loadClipJobs);
  $('clips-jobs-refresh').addEventListener('click', loadClipJobs);
  document.querySelectorAll('[data-tab="clips"]').forEach(function (tab) {
    tab.addEventListener('click', function () { updateClipsReleaseLink(); loadClipJobs(); });
  });
  updateClipsReleaseLink();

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

  async function boot() {
    applyTheme();
    if (!state.settings.repo) state.settings.repo = detectRepoFromUrl();
    updateConnectionUI();
    populateBrainForm();
    renderJobs();
    loadRuns();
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
      }
    }

    if ('serviceWorker' in navigator && location.protocol.indexOf('http') === 0) {
      navigator.serviceWorker.register('sw.js').catch(function () {});
    }
  }

  boot();
})();
