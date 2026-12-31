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
    autopilot_enabled: false,
    paused: false,
    qc_min_score: 72,
    daily_post_limit: 4,
    banned_words: ['guaranteed profit', '100% guarantee', 'sure shot'],
    custom_instructions: 'Hook pehle 2 second mein sharp ho. Fake statistics ya unverified views/income claims mat banao.',
    rss_feeds: [],
    auto_post_youtube: false,
    youtube_privacy: 'private',
    auto_post_instagram: false,
    team_mode_enabled: false,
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
    pageProfiles: [],
    activePageId: '',
    calendarEntries: [],
    calendarAudit: [],
    analyticsSuggestions: [],
    analyticsImportedAt: '',
    analyticsApprovalEligible: false,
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

  // GitHub credentials are session-scoped; never persist a PAT in localStorage.
  function loadSessionToken() {
    try { return sessionStorage.getItem('denza_github_token_v1') || ''; } catch (_) { return ''; }
  }
  function persistSettings() {
    saveLS(LS_SETTINGS, { repo: state.settings.repo || '', branch: state.settings.branch || 'main' });
    try {
      if (state.settings.token) sessionStorage.setItem('denza_github_token_v1', state.settings.token);
      else sessionStorage.removeItem('denza_github_token_v1');
    } catch (_) {}
  }
  state.settings.token = loadSessionToken() || state.settings.token || '';
  // Also migrate and remove any legacy token previously stored in localStorage.
  persistSettings();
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
      persistSettings();
      updateConnectionUI();
      setFeedback('settings-feedback', 'Connected! Repo: ' + info.full_name, 'ok');
      closeModal($('settings-modal'));
      toast('GitHub connect ho gaya. Ab Brain Save aur Approve live chalenge.');
      loadLiveData(true);
      loadRuns();
      loadPageProfiles(state.activePageId);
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
    persistSettings();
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
  document.querySelectorAll('[data-tab]').forEach(function (button) {
    button.addEventListener('click', function () {
      const tab = button.getAttribute('data-tab');
      if (tab === 'research' || tab === 'media') loadFeatureRuns();
      if (tab === 'calendar') loadCalendar();
    });
  });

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
    return state.jobs.slice();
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
    $('stat-total').textContent = String(realJobs.length);
    $('stat-review').textContent = realJobs.filter(function (j) { return j.status === 'awaiting_approval'; }).length;
    $('stat-done').textContent = realJobs.filter(function (j) { return j.status === 'approved' || j.status === 'posted'; }).length;
    const scores = realJobs.map(function (j) { return j.qc && j.qc.score; }).filter(function (n) { return typeof n === 'number'; });
    $('stat-qc').textContent = scores.length ? Math.round(scores.reduce(function (a, b) { return a + b; }, 0) / scores.length) : '—';

    const synLabel = state.jobsUpdatedAt ? ('Last sync: ' + formatDate(state.jobsUpdatedAt)) : 'No live sync yet — connect repository and run Denza.';
    $('sync-time-label').textContent = synLabel;
    $('sample-banner').hidden = true;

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
      const thumb = j.thumbnail || '';
      const dur = j.duration_sec ? Math.round(j.duration_sec) + 's' : '';
      const checksHtml = (qc.checks || []).map(function (c) {
        return '<li class="' + (c.passed ? 'ok' : 'bad') + '"><strong>' + esc(c.name) + ':</strong> ' + esc(c.detail) + '</li>';
      }).join('');
      const canApprove = j.status === 'awaiting_approval' || j.status === 'approved';
      return '<article class="job-card" data-jobcard="' + esc(j.id) + '">' +
        '<button type="button" class="job-thumb-btn" data-play="' + esc(j.id) + '" aria-label="Watch reel preview: ' + esc(sc.headline || sc.topic || '') + '">' +
          (thumb ? '<img src="' + esc(thumb) + '" alt="Reel cover" loading="lazy" onerror="this.style.display=\'none\'" />' : '') +
          '<span class="play-overlay"><span>' + icon('play') + '</span></span>' +
        '</button>' +
        '<div class="job-info">' +
          '<div class="badge-row">' +
            '<span class="pill ' + pillClass(j.status) + '">' + esc(statusLabel(j.status)) + '</span>' +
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
    $('sample-banner').hidden = true;
  });

  function findJob(id) {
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
    $('b-autopilot_enabled').checked = Boolean(b.autopilot_enabled);
    $('b-team_mode_enabled').checked = Boolean(b.team_mode_enabled);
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
      autopilot_enabled: $('b-autopilot_enabled').checked,
      team_mode_enabled: $('b-team_mode_enabled').checked,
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

  /* ---------- Per-page style profiles ---------- */
  const PAGE_PROFILE_DEFAULTS = {
    brand_name: '', brand_voice: '', language: '', niche: '', audience: '',
    content_pillars: [], preferred_hooks: [], banned_words: [], caption_style: '', caption_footer: '',
    framing: '9:16', cut_style: 'balanced', caption_font: 'sans',
    caption_color: '#FFFFFF', caption_size: 'medium',
    caption_position: 'lower_third', target_duration_sec: 38,
  };

  function pageProfileFields(profile) {
    const p = Object.assign({}, PAGE_PROFILE_DEFAULTS, profile || {});
    if (!Array.isArray(p.content_pillars)) p.content_pillars = [];
    if (!Array.isArray(p.preferred_hooks)) p.preferred_hooks = [];
    if (!Array.isArray(p.banned_words)) p.banned_words = [];
    $('pp-brand-name').value = p.brand_name;
    $('pp-brand-voice').value = p.brand_voice;
    $('pp-language').value = p.language;
    $('pp-niche').value = p.niche;
    $('pp-audience').value = p.audience;
    $('pp-pillars').value = p.content_pillars.join('\n');
    $('pp-preferred-hooks').value = p.preferred_hooks.join('\n');
    $('pp-banned').value = p.banned_words.join('\n');
    $('pp-caption-style').value = p.caption_style;
    $('pp-caption-footer').value = p.caption_footer;
    $('pp-framing').value = p.framing;
    $('pp-cut-style').value = p.cut_style;
    $('pp-caption-font').value = p.caption_font;
    $('pp-caption-color').value = /^#[0-9a-f]{6}$/i.test(p.caption_color) ? p.caption_color : '#FFFFFF';
    $('pp-caption-size').value = p.caption_size;
    $('pp-caption-position').value = p.caption_position;
    $('pp-duration').value = p.target_duration_sec;
  }

  function renderPageProfileOptions() {
    const select = $('page-profile-select');
    const selected = state.activePageId;
    select.innerHTML = '<option value="">Select a page…</option>' + state.pageProfiles.map(function (id) {
      return '<option value="' + esc(id) + '">' + esc(id) + '</option>';
    }).join('');
    select.value = selected;
    const runSelect = $('run-page-id');
    if (runSelect) {
      runSelect.innerHTML = '<option value="">Default Brain (no page profile)</option>' + state.pageProfiles.map(function (id) {
        return '<option value="' + esc(id) + '">' + esc(id) + '</option>';
      }).join('');
      runSelect.value = selected;
    }
  }

  function collectPageProfile() {
    const pageId = $('page-profile-id').value.trim();
    if (!/^[A-Za-z0-9_-]{1,80}$/.test(pageId)) return { error: 'Page ID 1–80 characters ka ho: letters, numbers, _ ya -.' };
    const lines = function (id) { return $(id).value.split('\n').map(function (v) { return v.trim(); }).filter(Boolean); };
    const duration = Number($('pp-duration').value);
    if (!Number.isInteger(duration) || duration < 10 || duration > 180) return { error: 'Duration 10 se 180 seconds ke beech integer hona chahiye.' };
    const profile = {
      brand_name: $('pp-brand-name').value.trim(),
      brand_voice: $('pp-brand-voice').value.trim(),
      language: $('pp-language').value.trim(),
      niche: $('pp-niche').value.trim(),
      audience: $('pp-audience').value.trim(),
      content_pillars: lines('pp-pillars'),
      preferred_hooks: lines('pp-preferred-hooks'),
      banned_words: lines('pp-banned'),
      caption_style: $('pp-caption-style').value.trim(),
      caption_footer: $('pp-caption-footer').value.trim(),
      framing: $('pp-framing').value,
      cut_style: $('pp-cut-style').value,
      caption_font: $('pp-caption-font').value,
      caption_color: $('pp-caption-color').value.toUpperCase(),
      caption_size: $('pp-caption-size').value,
      caption_position: $('pp-caption-position').value,
      target_duration_sec: duration,
    };
    for (const key of ['brand_name','brand_voice','language','niche','audience','caption_style','caption_footer']) {
      if (profile[key].length > 500) return { error: key + ' maximum 500 characters.' };
    }
    for (const key of ['content_pillars','preferred_hooks','banned_words']) {
      if (profile[key].length > 50 || profile[key].some(function (v) { return v.length > 120; })) {
        return { error: key + ' mein maximum 50 entries aur har entry 120 characters tak ho sakti hai.' };
      }
    }
    return { pageId: pageId, profile: profile };
  }

  async function loadPageProfiles(selectedId) {
    if (!state.settings.token || !state.settings.repo) {
      setFeedback('page-profile-feedback', 'Profiles load/save karne ke liye GitHub connect karo.', 'err');
      return;
    }
    setFeedback('page-profile-feedback', 'Saved profiles load ho rahe hain…', '');
    try {
      const path = '/repos/' + state.settings.repo + '/contents/data/pages?ref=' + encodeURIComponent(state.settings.branch || 'main');
      let entries = [];
      try { entries = await ghRequest(path); } catch (err) { if (err.status !== 404) throw err; }
      state.pageProfiles = Array.isArray(entries) ? entries.filter(function (entry) { return entry.type === 'dir' && /^[A-Za-z0-9_-]{1,80}$/.test(entry.name); }).map(function (entry) { return entry.name; }).sort() : [];
      renderPageProfileOptions();
      if (selectedId && state.pageProfiles.indexOf(selectedId) !== -1) {
        const file = await ghRequest('/repos/' + state.settings.repo + '/contents/data/pages/' + encodeURIComponent(selectedId) + '/style.json?ref=' + encodeURIComponent(state.settings.branch || 'main'));
        const profile = JSON.parse(b64DecodeUnicode(file.content));
        state.activePageId = selectedId;
        $('page-profile-id').value = selectedId;
        pageProfileFields(profile);
        renderPageProfileOptions();
        setFeedback('page-profile-feedback', 'Profile loaded: ' + selectedId, 'ok');
      } else {
        state.activePageId = '';
        $('page-profile-id').value = selectedId || '';
        pageProfileFields(PAGE_PROFILE_DEFAULTS);
        renderPageProfileOptions();
        setFeedback('page-profile-feedback', state.pageProfiles.length ? 'Profile select karo ya naya Page ID likho.' : 'Abhi saved profile nahi hai. Pehla Page ID likhkar save karo.', '');
      }
    } catch (err) {
      setFeedback('page-profile-feedback', 'Profile load failed: ' + err.message, 'err');
    }
  }

  $('page-profile-select').addEventListener('change', function () {
    const id = $('page-profile-select').value;
    loadPageProfiles(id);
  });
  $('page-profile-new').addEventListener('click', function () {
    state.activePageId = '';
    $('page-profile-select').value = '';
    $('run-page-id').value = '';
    $('page-profile-id').value = '';
    pageProfileFields(PAGE_PROFILE_DEFAULTS);
    setFeedback('page-profile-feedback', 'Naya profile ready. Unique Page ID daalo.', '');
  });
  $('page-profile-save').addEventListener('click', async function () {
    const result = collectPageProfile();
    if (result.error) { setFeedback('page-profile-feedback', result.error, 'err'); return; }
    if (!state.settings.token || !state.settings.repo) {
      setFeedback('page-profile-feedback', 'GitHub connect nahi hai. Profile browser se repo mein save nahi hua.', 'err');
      requireConnection('Page profile save karne ke liye Contents: Read and Write permission chahiye.');
      return;
    }
    const btn = $('page-profile-save');
    btn.disabled = true;
    setFeedback('page-profile-feedback', 'Page profile GitHub par save ho raha hai…', '');
    try {
      await writeRepoFile('data/pages/' + result.pageId + '/style.json', JSON.stringify(result.profile, null, 2), 'denza: save page style profile ' + result.pageId);
      state.activePageId = result.pageId;
      if (state.pageProfiles.indexOf(result.pageId) === -1) state.pageProfiles.push(result.pageId);
      state.pageProfiles.sort();
      renderPageProfileOptions();
      $('page-profile-id').value = result.pageId;
      setFeedback('page-profile-feedback', 'Saved: data/pages/' + result.pageId + '/style.json', 'ok');
      toast('Page style profile GitHub par save ho gaya.');
    } catch (err) {
      setFeedback('page-profile-feedback', 'Save failed: ' + err.message, 'err');
    } finally {
      btn.disabled = false;
    }
  });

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
        body: { ref: state.settings.branch || 'main', inputs: { topic: topic, count: String(count), mode: mode, page_id: $('run-page-id').value || '' } },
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

  $('carousel-form').addEventListener('submit', async function (e) {
    e.preventDefault();
    const topic = $('carousel-topic').value.trim();
    const topicsText = $('carousel-topics').value.trim();
    const topics = topicsText ? topicsText.split(/\r?\n/).map(function (item) { return item.trim(); }).filter(Boolean) : [];
    const allTopics = [topic].concat(topics).filter(Boolean);
    if (allTopics.length < 1 || allTopics.length > 5 || allTopics.some(function (item) { return item.length < 3 || item.length > 500; })) {
      setFeedback('carousel-feedback', '1–5 valid topics enter karo; har topic 3–500 characters ka ho.', 'err');
      return;
    }
    if (new Set(allTopics.map(function (item) { return item.toLowerCase(); })).size !== allTopics.length) {
      setFeedback('carousel-feedback', 'Duplicate topics hatao.', 'err');
      return;
    }
    if (!requireLiveConnection('Carousel workflow ke liye GitHub connection chahiye.')) return;
    const btn = $('carousel-submit-btn');
    btn.disabled = true;
    btn.classList.add('spin');
    setFeedback('carousel-feedback', 'Approval-required draft generate ho raha hai…', '');
    try {
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/carousel.yml/dispatches', {
        method: 'POST',
        body: { ref: state.settings.branch || 'main', inputs: {
          stage: 'draft', topics: allTopics.join('\n'),
          slides: $('carousel-slides').value, language: $('carousel-language').value,
          theme: $('carousel-theme').value, style_preset: $('carousel-style-preset').value,
          caption_style: $('carousel-caption-style').value,
          analysis_brief: $('carousel-analysis-brief').value.trim(), approved: false
        } },
      });
      setFeedback('carousel-feedback', 'Draft workflow queue ho gaya. Pehle draft review hoga; render abhi nahi hua.', 'ok');
      toast('Carousel draft started.');
      setTimeout(loadCarouselRuns, 5000);
    } catch (err) {
      setFeedback('carousel-feedback', 'Carousel draft start nahi hua: ' + err.message, 'err');
    } finally {
      btn.disabled = false;
      btn.classList.remove('spin');
    }
  });

  async function fetchCarouselArtifact(artifactId) {
    const response = await fetch('https://api.github.com/repos/' + state.settings.repo +
      '/actions/artifacts/' + encodeURIComponent(String(artifactId)) + '/zip', {
        method: 'GET', headers: ghHeaders(), cache: 'no-store'
      });
    if (!response.ok) throw new Error('Artifact download failed (HTTP ' + response.status + ').');
    const blob = await response.blob();
    if (!blob.size || blob.size > 40 * 1024 * 1024) throw new Error('Artifact ZIP exceeds the 40 MB preview/download limit.');
    return blob;
  }

  async function inflateCarouselEntry(bytes, method) {
    if (method === 0) return bytes;
    if (method !== 8 || typeof DecompressionStream === 'undefined') throw new Error('This browser cannot safely decompress this ZIP entry.');
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }

  async function readCarouselZip(blob) {
    const buffer = await blob.arrayBuffer();
    const view = new DataView(buffer);
    const bytes = new Uint8Array(buffer);
    const min = Math.max(0, bytes.length - 65557);
    let eocd = -1;
    for (let i = bytes.length - 22; i >= min; i--) {
      if (view.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
    }
    if (eocd < 0) throw new Error('ZIP end directory is missing.');
    const count = view.getUint16(eocd + 10, true);
    const centralSize = view.getUint32(eocd + 12, true);
    let offset = view.getUint32(eocd + 16, true);
    if (count < 1 || count > 70 || centralSize > 4 * 1024 * 1024 || offset + centralSize > bytes.length) {
      throw new Error('ZIP preview bounds exceeded.');
    }
    const decoder = new TextDecoder();
    const entries = new Map();
    let total = 0;
    for (let i = 0; i < count; i++) {
      if (offset + 46 > bytes.length || view.getUint32(offset, true) !== 0x02014b50) throw new Error('Invalid ZIP directory entry.');
      const flags = view.getUint16(offset + 8, true);
      const method = view.getUint16(offset + 10, true);
      const compressed = view.getUint32(offset + 20, true);
      const uncompressed = view.getUint32(offset + 24, true);
      const nameLength = view.getUint16(offset + 28, true);
      const extraLength = view.getUint16(offset + 30, true);
      const commentLength = view.getUint16(offset + 32, true);
      const localOffset = view.getUint32(offset + 42, true);
      const name = decoder.decode(bytes.slice(offset + 46, offset + 46 + nameLength));
      offset += 46 + nameLength + extraLength + commentLength;
      if ((flags & 1) || !name || name.startsWith('/') || name.includes('\\') ||
          name.split('/').some(function (part) { return part === '..' || part === '.'; })) throw new Error('Unsafe ZIP path or encrypted entry.');
      if (!/\.png$/i.test(name) && !/(^|\/)manifest\.json$/i.test(name)) continue;
      if (uncompressed > 8 * 1024 * 1024 || compressed > bytes.length || total + uncompressed > 100 * 1024 * 1024) {
        throw new Error('ZIP entry exceeds preview size bounds.');
      }
      if (localOffset + 30 > bytes.length || view.getUint32(localOffset, true) !== 0x04034b50) throw new Error('Invalid ZIP local header.');
      const localNameLength = view.getUint16(localOffset + 26, true);
      const localExtraLength = view.getUint16(localOffset + 28, true);
      const dataStart = localOffset + 30 + localNameLength + localExtraLength;
      if (dataStart + compressed > bytes.length) throw new Error('ZIP entry is truncated.');
      const content = await inflateCarouselEntry(bytes.slice(dataStart, dataStart + compressed), method);
      if (content.length !== uncompressed) throw new Error('ZIP entry size mismatch.');
      total += content.length;
      entries.set(name, content);
    }
    return entries;
  }

  async function sha256Hex(bytes) {
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(digest)).map(function (value) { return value.toString(16).padStart(2, '0'); }).join('');
  }

  function stableJson(value) {
    if (Array.isArray(value)) return '[' + value.map(stableJson).join(',') + ']';
    if (value && typeof value === 'object') {
      return '{' + Object.keys(value).sort().map(function (key) {
        return JSON.stringify(key) + ':' + stableJson(value[key]);
      }).join(',') + '}';
    }
    return JSON.stringify(value);
  }

  async function verifyCarouselArtifact(blob) {
    const entries = await readCarouselZip(blob);
    const manifests = Array.from(entries.keys()).filter(function (name) { return /(^|\/)manifest\.json$/i.test(name); });
    if (!manifests.length || manifests.length > 5) throw new Error('Expected one to five integrity manifests.');
    const previews = [];
    for (const manifestName of manifests) {
      const manifest = JSON.parse(new TextDecoder().decode(entries.get(manifestName)));
      const expectedManifestHash = manifest.manifest_sha256;
      const unsigned = Object.assign({}, manifest);
      delete unsigned.manifest_sha256;
      if (!expectedManifestHash || await sha256Hex(new TextEncoder().encode(stableJson(unsigned))) !== expectedManifestHash) {
        throw new Error('Manifest integrity check failed for ' + manifestName);
      }
      if (!Array.isArray(manifest.slides) || manifest.slides.length < 3 || manifest.slides.length > 10) throw new Error('Manifest slide bounds invalid.');
      const folder = manifestName.slice(0, manifestName.lastIndexOf('/') + 1);
      for (const slide of manifest.slides) {
        if (!slide || !/^slide-\d{2}\.png$/.test(slide.file)) throw new Error('Manifest contains an unsafe slide filename.');
        const imageBytes = entries.get(folder + slide.file);
        if (!imageBytes || await sha256Hex(imageBytes) !== slide.sha256) throw new Error('PNG integrity check failed for ' + slide.file);
        previews.push({ title: slide.title || slide.file, topic: manifest.topic || '', bytes: imageBytes });
      }
    }
    if (!previews.length || previews.length > 50) throw new Error('Preview slide count exceeds limits.');
    return previews;
  }

  async function showCarouselPreview(artifactId) {
    const preview = $('carousel-preview-list');
    if (preview._urls) preview._urls.forEach(function (url) { URL.revokeObjectURL(url); });
    preview._urls = [];
    preview.textContent = 'Downloading and verifying carousel artifact…';
    try {
      const blob = await fetchCarouselArtifact(artifactId);
      const slides = await verifyCarouselArtifact(blob);
      const cards = slides.map(function (slide) {
        const url = URL.createObjectURL(new Blob([slide.bytes], { type: 'image/png' }));
        preview._urls.push(url);
        return '<figure class="carousel-preview-card"><img src="' + url + '" alt="' + esc(slide.title) + '" loading="lazy"><figcaption><strong>' +
          esc(slide.title) + '</strong><span>' + esc(slide.topic) + '</span></figcaption></figure>';
      });
      preview.innerHTML = '<p class="form-feedback ok">Integrity verified: ' + slides.length + ' PNG slide(s) matched their manifest SHA-256 hashes.</p><div class="carousel-preview-grid">' + cards.join('') + '</div>';
    } catch (err) {
      preview.textContent = 'Preview / integrity verification failed: ' + err.message + ' Open the workflow run for the original artifact.';
    }
  }

  async function downloadCarouselArtifact(artifactId) {
    try {
      const blob = await fetchCarouselArtifact(artifactId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'denza-carousel-export.zip';
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 30000);
    } catch (err) {
      toast('ZIP download unavailable: ' + err.message);
    }
  }

  async function approveCarouselRun(runId) {
    if (!requireLiveConnection('Draft approval ke liye GitHub connection zaroori hai.')) return;
    try {
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/carousel.yml/dispatches', {
        method: 'POST',
        body: { ref: state.settings.branch || 'main', inputs: {
          stage: 'render', source_run_id: String(runId), approved: true
        } },
      });
      setFeedback('carousel-feedback', 'Human approval recorded. Render workflow queued; publishing remains disabled.', 'ok');
      setTimeout(loadCarouselRuns, 5000);
    } catch (err) {
      setFeedback('carousel-feedback', 'Approval/render dispatch failed: ' + err.message, 'err');
    }
  }

  async function loadCarouselRuns() {
    const box = $('carousel-runs-list');
    if (!box || !state.settings.token || !state.settings.repo) return;
    try {
      const data = await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/carousel.yml/runs?per_page=10');
      const runs = data.workflow_runs || [];
      const rows = await Promise.all(runs.map(async function (run) {
        const status = run.status === 'completed' ? (run.conclusion || 'completed') : run.status;
        let actions = '';
        if (run.status === 'completed' && run.conclusion === 'success') {
          try {
            const artifactData = await ghRequest('/repos/' + state.settings.repo + '/actions/runs/' +
              encodeURIComponent(String(run.id)) + '/artifacts?per_page=10');
            const artifacts = (artifactData.artifacts || []).filter(function (artifact) { return !artifact.expired; });
            artifacts.forEach(function (artifact) {
              if (artifact.name === 'denza-carousel-draft') {
                actions += '<button type="button" class="btn btn-primary btn-sm" data-carousel-approve="' + esc(String(run.id)) + '">Approve &amp; Render</button>';
              } else if (artifact.name === 'denza-carousel-export') {
                actions += '<button type="button" class="btn btn-ghost btn-sm" data-carousel-preview="' + esc(String(artifact.id)) + '">Preview &amp; Verify</button>' +
                  '<button type="button" class="btn btn-ghost btn-sm" data-carousel-download="' + esc(String(artifact.id)) + '">Download ZIP</button>';
              }
            });
          } catch (_) { actions = '<span class="job-meta">Artifact details unavailable.</span>'; }
        }
        return '<div class="run-row carousel-run-row"><div class="run-row-main"><div class="run-row-title">' +
          esc(run.display_title || run.name || 'Carousel workflow') + '</div><div class="run-row-sub">' +
          esc(formatDate(run.created_at)) + ' · Run ' + esc(String(run.id)) + '</div></div><span class="pill ' +
          (run.conclusion === 'success' ? 'pill-posted' : (run.conclusion === 'failure' ? 'pill-rejected' : 'pill-review')) +
          '">' + esc(status) + '</span><div class="carousel-run-actions">' + actions +
          '<a href="' + esc(run.html_url) + '" target="_blank" rel="noopener">Open</a></div></div>';
      }));
      box.innerHTML = rows.length ? rows.join('') : '<p class="job-meta">Abhi carousel run nahi hua.</p>';
    } catch (err) {
      box.innerHTML = '<p class="job-meta">Carousel runs load nahi hue: ' + esc(err.message) + '</p>';
    }
  }

  $('carousel-runs-list').addEventListener('click', function (event) {
    const approve = event.target.closest('[data-carousel-approve]');
    const preview = event.target.closest('[data-carousel-preview]');
    const download = event.target.closest('[data-carousel-download]');
    if (approve) approveCarouselRun(approve.getAttribute('data-carousel-approve'));
    if (preview) showCarouselPreview(preview.getAttribute('data-carousel-preview'));
    if (download) downloadCarouselArtifact(download.getAttribute('data-carousel-download'));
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


  /* ---------- Local-only Instagram DM draft composer ---------- */
  (function setupDmDrafts() {
    const form = $('dm-draft-form');
    if (!form) return;
    let draftText = '';
    form.addEventListener('submit', function (event) {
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
        draftText = message + '\n\n' + link;
        $('dm-preview-text').textContent = draftText;
        $('dm-preview-meta').textContent = 'Account: ' + account + ' · Recipient: ' + recipient + ' · Local draft only; permissions are not verified.';
        $('dm-preview').hidden = false;
        feedback.textContent = 'Draft created locally. Nothing was sent or saved to an Instagram account.';
        feedback.className = 'form-feedback ok';
      } catch (error) {
        $('dm-preview').hidden = true;
        feedback.textContent = error.message || 'Could not create draft.';
        feedback.className = 'form-feedback err';
      }
    });
    form.addEventListener('reset', function () {
      draftText = '';
      $('dm-preview').hidden = true;
      $('dm-feedback').textContent = '';
    });
    $('dm-copy-btn').addEventListener('click', async function () {
      if (!draftText) return;
      try {
        await navigator.clipboard.writeText(draftText);
        $('dm-feedback').textContent = 'Draft copied. It has not been sent.';
        $('dm-feedback').className = 'form-feedback ok';
      } catch (_) {
        $('dm-feedback').textContent = 'Clipboard unavailable. Select and copy the preview manually.';
        $('dm-feedback').className = 'form-feedback err';
      }
    });
  })();


  function requireLiveConnection(reason) {
    if (!state.verified || !state.settings.token || !state.settings.repo) {
      requireConnection(reason || "GitHub workflow dispatch ke liye connection zaroori hai.");
      return false;
    }
    return true;
  }

  async function dispatchWorkflow(file, inputs, feedbackId, label) {
    if (!requireLiveConnection(label + " start karne ke liye GitHub connect karo.")) return;
    try {
      await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/' + file + '/dispatches', {
        method: 'POST',
        body: { ref: state.settings.branch || 'main', inputs: inputs || {} },
      });
      setFeedback(feedbackId, label + ' workflow queue ho gaya. Actions tab mein run aur review artifact dekho.', 'ok');
      toast(label + ' workflow dispatched.');
      setTimeout(function () { loadFeatureRuns(); }, 5000);
    } catch (err) {
      setFeedback(feedbackId, label + ' start nahi hua: ' + err.message, 'err');
    }
  }

  async function loadFeatureRuns() {
    if (!state.verified || !state.settings.repo) return;
    const targets = [
      ['research-runs-list', 'research.yml'],
      ['media-runs-list', null],
    ];
    try {
      const research = await ghRequest('/repos/' + state.settings.repo + '/actions/workflows/research.yml/runs?per_page=5');
      $('research-runs-list').innerHTML = renderWorkflowRows(research.workflow_runs || []);
    } catch (err) {
      $('research-runs-list').innerHTML = '<p class="job-meta">Research runs load nahi hue: ' + esc(err.message) + '</p>';
    }
    try {
      const all = await ghRequest('/repos/' + state.settings.repo + '/actions/runs?per_page=30');
      const names = new Set(['Denza Long Video Worker', 'Denza Reference Reel Analysis', 'Denza Voiceover Synchronization', 'Denza Authorized Live Stream Capture']);
      const rows = (all.workflow_runs || []).filter(function (run) { return names.has(run.name); }).slice(0, 12);
      $('media-runs-list').innerHTML = renderWorkflowRows(rows);
    } catch (err) {
      $('media-runs-list').innerHTML = '<p class="job-meta">Media runs load nahi hue: ' + esc(err.message) + '</p>';
    }
  }

  function renderWorkflowRows(runs) {
    if (!runs.length) return '<p class="job-meta">Abhi koi run nahi.</p>';
    return runs.map(function (run) {
      const status = run.status === 'completed' ? (run.conclusion || 'completed') : run.status;
      const cls = run.conclusion === 'success' ? 'pill-posted' : (run.conclusion === 'failure' ? 'pill-rejected' : 'pill-review');
      return '<div class="run-row"><div class="run-row-main"><div class="run-row-title">' + esc(run.name || run.display_title || 'Workflow') + '</div><div class="run-row-sub">' + esc(formatDate(run.created_at)) + '</div></div><span class="pill ' + cls + '">' + esc(status) + '</span><a href="' + esc(run.html_url) + '" target="_blank" rel="noopener">Open</a></div>';
    }).join('');
  }

  function validReleaseUrl(value, suffixes) {
    try {
      const url = new URL(value);
      return url.protocol === 'https:' && url.hostname === 'github.com' && !url.username && !url.password &&
        url.port === '' && url.pathname.indexOf('/releases/download/') !== -1 &&
        suffixes.indexOf(url.pathname.split('.').pop().toLowerCase()) !== -1;
    } catch (_) { return false; }
  }

  async function uploadMediaAsset(file, allowedExtensions) {
    if (!state.verified || !state.settings.token || !state.settings.repo) {
      requireConnection('Media upload ke liye connected GitHub repository aur Contents: Read and Write permission chahiye.');
      throw new Error('Connect GitHub before uploading media.');
    }
    if (!file) throw new Error('Pehle device se file select karo.');
    if (file.size > 500 * 1024 * 1024) throw new Error('Maximum supported upload size is 500 MB.');
    const extension = file.name.split('.').pop().toLowerCase();
    if (allowedExtensions.indexOf(extension) === -1) throw new Error('Unsupported file type: .' + extension);
    const safeName = file.name.replace(/[^A-Za-z0-9._-]/g, '_');
    const tag = 'denza-media-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 7);
    const release = await ghRequest('/repos/' + state.settings.repo + '/releases', {
      method: 'POST',
      body: {
        tag_name: tag,
        name: 'Denza media upload ' + tag,
        body: 'Private draft release used as a temporary source for an explicitly requested Denza media workflow.',
        draft: true,
        prerelease: true,
        target_commitish: state.settings.branch || 'main'
      }
    });
    try {
      const uploadBase = String(release.upload_url || '').replace(/\{\?name,label\}$/, '');
      if (!uploadBase || uploadBase.indexOf('https://uploads.github.com/') !== 0) {
        throw new Error('GitHub returned an unsupported release upload endpoint.');
      }
      const response = await fetch(uploadBase + '?name=' + encodeURIComponent(safeName), {
        method: 'POST',
        headers: {
          'Authorization': 'Bearer ' + state.settings.token,
          'Accept': 'application/vnd.github+json',
          'Content-Type': file.type || 'application/octet-stream',
          'X-GitHub-Api-Version': '2022-11-28'
        },
        body: file,
        cache: 'no-store'
      });
      let asset = {};
      try { asset = await response.json(); } catch (_) {}
      if (!response.ok || !asset.browser_download_url) {
        throw new Error(asset.message || ('GitHub asset upload failed (HTTP ' + response.status + ').'));
      }
      return asset.browser_download_url;
    } catch (error) {
      // Failed uploads must not leave empty private draft releases behind.
      if (release.id) {
        try {
          await ghRequest('/repos/' + state.settings.repo + '/releases/' + release.id, {
            method: 'DELETE'
          });
        } catch (_) {
          // Preserve the original upload error; cleanup is best-effort.
        }
      }
      throw error;
    }
  }

  function wireMediaUpload(buttonId, fileInputId, urlInputId, feedbackId, extensions, label) {
    $(buttonId).addEventListener('click', async function () {
      const file = $(fileInputId).files && $(fileInputId).files[0];
      if (!file) { setFeedback(feedbackId, 'Pehle device se file select karo.', 'err'); return; }
      const button = $(buttonId);
      button.disabled = true;
      setFeedback(feedbackId, label + ' GitHub Release par upload ho raha hai…', '');
      try {
        const url = await uploadMediaAsset(file, extensions);
        $(urlInputId).value = url;
        setFeedback(feedbackId, 'Upload complete. Asset URL form mein attach ho gaya.', 'ok');
      } catch (err) {
        setFeedback(feedbackId, 'Upload failed: ' + err.message, 'err');
      } finally {
        button.disabled = false;
      }
    });
  }

  wireMediaUpload('long-video-upload', 'long-video-file', 'long-video-url', 'long-video-feedback',
    ['mp4', 'mov', 'mkv', 'webm'], 'Video');
  wireMediaUpload('reference-upload', 'reference-file', 'reference-url', 'reference-feedback',
    ['mp4', 'mov', 'mkv', 'webm'], 'Reference video');
  wireMediaUpload('voice-video-upload', 'voice-video-file', 'voice-video-url', 'voice-sync-feedback',
    ['mp4', 'mov', 'mkv', 'webm'], 'Voiceover video');
  wireMediaUpload('voice-audio-upload', 'voice-audio-file', 'voice-audio-url', 'voice-sync-feedback',
    ['mp3', 'm4a', 'wav', 'aac'], 'Voiceover audio');

  $('research-form').addEventListener('submit', function (event) {
    event.preventDefault();
    dispatchWorkflow('research.yml', { topic: $('research-topic').value.trim(), limit: $('research-limit').value, competitor_channels: $('research-competitors').value.trim() },
      'research-feedback', 'Niche research');
  });

  $('long-video-form').addEventListener('submit', function (event) {
    event.preventDefault();
    const url = $('long-video-url').value.trim();
    if (!$('long-video-rights').checked) {
      setFeedback('long-video-feedback', 'Confirm that you own this video or have permission to process it.', 'err'); return;
    }
    if (!validReleaseUrl(url, ['mp4', 'mov', 'mkv', 'webm'])) {
      setFeedback('long-video-feedback', 'Valid HTTPS GitHub Release video URL required.', 'err'); return;
    }
    const jobId = 'video-' + Date.now().toString(36);
    dispatchWorkflow('long-video-worker.yml', {
      job_id: jobId, video_url: url, language: $('long-video-language').value.trim(),
      max_clips: $('long-video-count').value
    }, 'long-video-feedback', 'Long-video processing');
  });

  $('reference-form').addEventListener('submit', function (event) {
    event.preventDefault();
    const url = $('reference-url').value.trim();
    if (!$('reference-rights').checked) {
      setFeedback('reference-feedback', 'Confirm that you own this reference or have permission to analyze it.', 'err'); return;
    }
    if (!validReleaseUrl(url, ['mp4', 'mov', 'mkv', 'webm'])) {
      setFeedback('reference-feedback', 'Valid HTTPS GitHub Release video URL required.', 'err'); return;
    }
    dispatchWorkflow('reference-analysis.yml', {
      video_url: url, language: $('reference-language').value.trim()
    }, 'reference-feedback', 'Reference analysis');
  });

  $('voice-sync-form').addEventListener('submit', function (event) {
    event.preventDefault();
    const video = $('voice-video-url').value.trim(), audio = $('voice-audio-url').value.trim();
    if (!$('voice-sync-rights').checked) {
      setFeedback('voice-sync-feedback', 'Confirm that you own or have permission to use both assets.', 'err'); return;
    }
    if (!validReleaseUrl(video, ['mp4', 'mov', 'mkv', 'webm']) ||
        !validReleaseUrl(audio, ['mp3', 'm4a', 'wav', 'aac'])) {
      setFeedback('voice-sync-feedback', 'Valid GitHub Release video and audio URLs required.', 'err'); return;
    }
    dispatchWorkflow('voiceover-sync.yml', { video_url: video, voiceover_url: audio },
      'voice-sync-feedback', 'Voiceover synchronization');
  });

  $('live-capture-form').addEventListener('submit', function (event) {
    event.preventDefault();
    const url = $('live-stream-url').value.trim();
    if (!$('live-capture-rights').checked) {
      setFeedback('live-capture-feedback', 'Confirm that you own this stream or have explicit recording permission.', 'err'); return;
    }
    try {
      const parsed = new URL(url);
      if (parsed.protocol !== 'https:' || !parsed.hostname || parsed.username || parsed.password || parsed.search || parsed.hash) throw new Error();
    } catch (_) {
      setFeedback('live-capture-feedback', 'Clean HTTPS HLS media-playlist URL required.', 'err'); return;
    }
    const jobId = 'live-' + Date.now().toString(36);
    dispatchWorkflow('live-stream-worker.yml', {
      job_id: jobId, stream_url: url, capture_seconds: $('live-capture-seconds').value,
      language: $('live-language').value.trim(), resume_run_id: '', max_clips: '5'
    }, 'live-capture-feedback', 'Authorized live capture');
  });

  async function calendarAuditDigest(payload) {
    if (!window.crypto || !window.crypto.subtle) {
      throw new Error('Secure browser cryptography is unavailable; audit integrity cannot be verified.');
    }
    const bytes = new TextEncoder().encode(JSON.stringify(payload));
    const digest = await window.crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(digest)).map(function (value) {
      return value.toString(16).padStart(2, '0');
    }).join('');
  }

  async function verifyCalendarAudit(events) {
    let previousHash = '0'.repeat(64), chained = 0, legacy = 0, chainStarted = false;
    for (const event of events || []) {
      if (!event.hash) {
        if (chainStarted) return { valid: false, chained: chained, legacy: legacy };
        legacy++;
        continue;
      }
      chainStarted = true;
      if (event.previous_hash !== previousHash) return { valid: false, chained: chained, legacy: legacy };
      const payload = {
        id: event.id, action: event.action, at: event.at, page_id: event.page_id,
        content_id: event.content_id, platform: event.platform,
        human_approved: event.human_approved, previous_hash: event.previous_hash
      };
      const expected = await calendarAuditDigest(payload);
      if (expected !== event.hash) return { valid: false, chained: chained, legacy: legacy };
      previousHash = event.hash;
      chained++;
    }
    return { valid: true, chained: chained, legacy: legacy, lastHash: previousHash };
  }

  async function loadCalendar() {
    if (!state.verified || !state.settings.repo) {
      $('calendar-list').innerHTML = '<p class="job-meta">GitHub connect karke calendar sync karo.</p>';
      $('calendar-audit-list').innerHTML = '<p class="job-meta">GitHub connection required.</p>';
      return;
    }
    ghRequest('/repos/' + state.settings.repo + '/contents/data/calendar.json?ref=' + encodeURIComponent(state.settings.branch || 'main'))
      .then(async function (file) {
        const data = JSON.parse(b64DecodeUnicode(file.content));
        state.calendarEntries = Array.isArray(data.entries) ? data.entries : [];
        state.calendarAudit = Array.isArray(data.audit) ? data.audit : [];
        state.calendarAuditIntegrity = await verifyCalendarAudit(state.calendarAudit);
        renderCalendar();
      })
      .catch(function (err) {
        if (err.status === 404) {
          state.calendarEntries = []; state.calendarAudit = [];
          state.calendarAuditIntegrity = { valid: true, chained: 0, legacy: 0 };
          renderCalendar();
        } else $('calendar-list').innerHTML = '<p class="job-meta">Calendar load failed: ' + esc(err.message) + '</p>';
      });
  }

  function renderCalendar() {
    const entries = (state.calendarEntries || []).slice().sort(function (a, b) {
      return String(a.scheduled_at || '').localeCompare(String(b.scheduled_at || ''));
    });
    $('calendar-list').innerHTML = entries.length ? entries.map(function (entry) {
      return '<div class="run-row"><div class="run-row-main"><div class="run-row-title">' +
        esc(entry.content_id) + ' · ' + esc(entry.page_id) + '</div><div class="run-row-sub">' +
        esc(entry.platform) + ' · ' + esc(formatDate(entry.scheduled_at)) + '</div></div><span class="pill ' +
        (entry.status === 'scheduled' ? 'pill-approved' : 'pill-review') + '">' + esc(entry.status) +
        '</span></div>';
    }).join('') : '<p class="job-meta">Calendar empty hai. Pehla content slot add karo.</p>';
    const integrity = state.calendarAuditIntegrity || { valid: true, chained: 0, legacy: (state.calendarAudit || []).length };
    const integrityLabel = !integrity.valid ? 'Integrity check failed — do not trust this audit trail' :
      integrity.chained ? ('Verified SHA-256 chain · ' + integrity.chained + ' events' +
        (integrity.legacy ? ' · ' + integrity.legacy + ' older legacy events unverified' : '')) :
      (integrity.legacy ? 'Legacy audit events · cryptographic verification unavailable for older entries' : 'No audit events yet');
    $('calendar-audit-integrity').textContent = integrityLabel;
    $('calendar-audit-integrity').className = 'job-meta ' + (integrity.valid ? 'status-ok' : 'status-error');
    const audit = (state.calendarAudit || []).slice().reverse();
    $('calendar-audit-list').innerHTML = audit.length ? audit.slice(0, 100).map(function (event) {
      return '<div class="run-row"><div class="run-row-main"><div class="run-row-title">' +
        esc(event.action) + ' · ' + esc(event.content_id) + '</div><div class="run-row-sub">' +
        esc(event.page_id) + ' · ' + esc(event.platform) + ' · ' + esc(formatDate(event.at)) +
        '</div></div><span class="pill ' + (event.human_approved ? 'pill-approved' : 'pill-review') +
        '">' + (event.human_approved ? 'Human approved' : 'Draft') + '</span></div>';
    }).join('') : '<p class="job-meta">No audit events yet.</p>';
  }

  $('calendar-form').addEventListener('submit', async function (event) {
    event.preventDefault();
    if (!requireLiveConnection('Calendar save karne ke liye GitHub connect karo.')) return;
    const pageId = $('calendar-page-id').value.trim(), contentId = $('calendar-content-id').value.trim();
    const localTime = $('calendar-time').value, approved = $('calendar-approved').checked;
    if (!/^[A-Za-z0-9_-]{1,80}$/.test(pageId) || !contentId || !localTime) {
      setFeedback('calendar-feedback', 'Valid Page ID, content ID aur date/time required.', 'err'); return;
    }
    const now = new Date().toISOString();
    const entry = {
      id: 'slot-' + Date.now().toString(36), page_id: pageId, content_id: contentId,
      platform: $('calendar-platform').value, scheduled_at: new Date(localTime).toISOString(),
      created_at: now, approved_at: approved ? now : null,
      status: approved ? 'scheduled' : 'draft', human_approved: approved
    };
    const entries = (state.calendarEntries || []).concat([entry]);
    try {
      const integrity = await verifyCalendarAudit(state.calendarAudit || []);
      if (!integrity.valid) throw new Error('Audit chain integrity check failed. Calendar save is blocked.');
      const previousHash = integrity.chained ? integrity.lastHash : '0'.repeat(64);
      const auditPayload = {
        id: 'audit-' + Date.now().toString(36),
        action: approved ? 'slot_created_and_approved' : 'slot_created_as_draft',
        at: now, page_id: pageId, content_id: contentId, platform: entry.platform,
        human_approved: approved, previous_hash: previousHash
      };
      const auditEvent = Object.assign({}, auditPayload, { hash: await calendarAuditDigest(auditPayload) });
      const audit = (state.calendarAudit || []).concat([auditEvent]);
      await writeRepoFile('data/calendar.json', JSON.stringify({ entries: entries, audit: audit }, null, 2),
        'Update Denza approval calendar and audit trail');
      state.calendarEntries = entries;
      state.calendarAudit = audit;
      state.calendarAuditIntegrity = await verifyCalendarAudit(audit);
      renderCalendar();
      setFeedback('calendar-feedback', approved ? 'Approved slot saved with audit event. Publishing is still a separate action.' :
        'Draft slot saved with audit event. Mark approved only after reviewing the content.', 'ok');
      $('calendar-form').reset();
    } catch (err) {
      setFeedback('calendar-feedback', 'Calendar save failed: ' + err.message, 'err');
    }
  });

  function parseCsv(text) {
    const rows = [], row = []; let cell = '', quoted = false;
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (quoted && ch === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (ch === '"') quoted = !quoted;
      else if (ch === ',' && !quoted) { row.push(cell); cell = ''; }
      else if ((ch === '\n' || ch === '\r') && !quoted) {
        if (ch === '\r' && text[i + 1] === '\n') i++;
        row.push(cell); cell = '';
        if (row.some(function (v) { return v !== ''; })) rows.push(row.slice());
        row.length = 0;
      } else cell += ch;
    }
    row.push(cell);
    if (row.some(function (v) { return v !== ''; })) rows.push(row);
    if (!rows.length) throw new Error('CSV is empty.');
    const headers = rows.shift().map(function (v) { return v.trim().toLowerCase(); });
    const required = ['account_id', 'content_id', 'platform', 'posted_at', 'views'];
    if (!required.every(function (key) { return headers.indexOf(key) !== -1; })) {
      throw new Error('CSV columns required: ' + required.join(', '));
    }
    if (rows.length > 10000) throw new Error('CSV exceeds 10,000 rows.');
    return rows.map(function (values) {
      const item = {};
      headers.forEach(function (key, index) { item[key] = values[index] || ''; });
      ['views', 'reach', 'impressions', 'likes', 'comments', 'shares', 'saves', 'caption_length', 'duration_sec'].forEach(function (key) {
        const raw = item[key] || '0';
        if (!/^\d+$/.test(String(raw))) throw new Error('Invalid numeric field: ' + key);
        item[key] = Number(raw);
      });
      if (!item.account_id || !item.content_id || !['instagram', 'youtube'].includes(item.platform.toLowerCase()) || !item.posted_at) {
        throw new Error('Invalid account/content/platform/date row.');
      }
      item.platform = item.platform.toLowerCase();
      return item;
    });
  }

  function renderAnalytics(rows) {
    const groups = {};
    rows.forEach(function (row) {
      const key = row.account_id + '|' + row.platform;
      (groups[key] = groups[key] || []).push(row);
    });
    const items = [], suggestions = [];
    Object.keys(groups).forEach(function (key) {
      const group = groups[key], sorted = group.map(function (row) { return row.views; }).sort(function (a, b) { return a - b; });
      const mid = Math.floor(sorted.length / 2), median = sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
      group.forEach(function (row) {
        items.push({ row: row, median: median, ready: group.length >= 3,
          above: group.length >= 3 && median > 0 && row.views >= median * 1.5 });
      });
      ['content_pillar', 'hook_type'].forEach(function (dimension) {
        const buckets = {};
        group.forEach(function (row) {
          const value = String(row[dimension] || '').trim();
          if (value) (buckets[value] = buckets[value] || []).push(row.views);
        });
        Object.keys(buckets).forEach(function (value) {
          const samples = buckets[value];
          if (samples.length < 3 || median <= 0) return;
          const ordered = samples.slice().sort(function (a, b) { return a - b; });
          const m = Math.floor(ordered.length / 2);
          const bucketMedian = ordered.length % 2 ? ordered[m] : (ordered[m - 1] + ordered[m]) / 2;
          suggestions.push({ account: group[0].account_id, platform: group[0].platform,
            dimension: dimension, value: value, count: samples.length,
            median: bucketMedian, baseline: median, uplift: bucketMedian / median });
        });
      });
    });
    const ready = items.filter(function (item) { return item.ready; }).length;
    const parsedDates = rows.map(function (row) { return Date.parse(row.posted_at); }).filter(function (value) { return Number.isFinite(value) && value <= Date.now(); });
    const invalidOrFutureDates = rows.filter(function (row) { const value = Date.parse(row.posted_at); return !Number.isFinite(value) || value > Date.now(); }).length;
    const latestPost = parsedDates.length ? Math.max.apply(null, parsedDates) : null;
    const earliestPost = parsedDates.length ? Math.min.apply(null, parsedDates) : null;
    const ageDays = latestPost === null ? null : Math.floor((Date.now() - latestPost) / 86400000);
    const freshness = ageDays === null ? 'Unknown date freshness' : (ageDays <= 30 ? 'Fresh data' : 'Stale data');
    const importedLabel = state.analyticsImportedAt && Number.isFinite(Date.parse(state.analyticsImportedAt))
      ? new Date(state.analyticsImportedAt).toLocaleString() : 'Import time unavailable';
    const dateRange = earliestPost === null ? 'No parseable post dates' :
      new Date(earliestPost).toLocaleDateString() + ' – ' + new Date(latestPost).toLocaleDateString();
    $('analytics-summary').innerHTML = '<p class="job-meta">Source: user-imported CSV · Not a live API connection · Imported: ' +
      esc(importedLabel) + ' · ' + esc(freshness) + (ageDays === null ? '' : ' (latest post ' + ageDays + ' days old)') +
      ' · Post date range: ' + esc(dateRange) + ' · Invalid/future post dates: ' + invalidOrFutureDates + '</p>' +
      '<p class="job-meta">' + rows.length + ' imported posts · ' +
      Object.keys(groups).length + ' isolated page/platform baselines · ' + ready +
      ' posts with a reliable baseline. Threshold: 1.5× median views; minimum 3 samples.</p>' +
      items.sort(function (a, b) { return b.row.views - a.row.views; }).slice(0, 30).map(function (item) {
        return '<div class="run-row"><div class="run-row-main"><div class="run-row-title">' +
          esc(item.row.content_id) + ' · ' + esc(item.row.account_id) + '</div><div class="run-row-sub">' +
          esc(item.row.platform) + ' · ' + Number(item.row.views).toLocaleString() + ' views · median ' +
          Number(item.median).toLocaleString() + '</div></div><span class="pill ' +
          (item.above ? 'pill-approved' : 'pill-review') + '">' +
          (item.above ? 'Above usual' : (item.ready ? 'Typical range' : 'Need more data')) + '</span></div>';
      }).join('');
    suggestions.sort(function (a, b) { return b.uplift - a.uplift; });
    state.analyticsSuggestions = suggestions;
    state.analyticsApprovalEligible = freshness === 'Fresh data' && invalidOrFutureDates === 0 && Boolean(state.analyticsImportedAt && Number.isFinite(Date.parse(state.analyticsImportedAt)));
    $('analytics-feedback-list').innerHTML = suggestions.length ? suggestions.slice(0, 30).map(function (item) {
      return '<div class="run-row"><div class="run-row-main"><div class="run-row-title">' +
        esc(item.account) + ' · ' + esc(item.dimension) + ': ' + esc(item.value) +
        '</div><div class="run-row-sub">' + esc(item.platform) + ' · ' + item.count +
        ' posts · median ' + Math.round(item.median).toLocaleString() + ' vs page median ' +
        Math.round(item.baseline).toLocaleString() + '</div></div><span class="pill ' +
        (item.uplift > 1 ? 'pill-approved' : 'pill-review') + '">' +
        (item.uplift > 1 ? '+' : '') + Math.round((item.uplift - 1) * 100) +
        '% signal</span>' + (item.uplift > 1 && item.count >= 3 && state.analyticsApprovalEligible ? '<button type="button" class="btn btn-ghost btn-sm" data-analytics-approve="' + suggestions.indexOf(item) + '">Approve &amp; save</button>' : (item.uplift > 1 && item.count >= 3 ? '<span class="pill pill-review">Approval paused: stale or unverified import</span>' : '')) + '</div>';
    }).join('') : '<p class="job-meta">Add content_pillar or hook_type columns with at least 3 posts per label to see page-scoped feedback suggestions. No profile is changed automatically.</p>';
  }

  $('analytics-feedback-list').addEventListener('click', async function (event) {
    const button = event.target.closest('[data-analytics-approve]');
    if (!button) return;
    const suggestion = state.analyticsSuggestions[Number(button.getAttribute('data-analytics-approve'))];
    if (!state.analyticsApprovalEligible) {
      setFeedback('analytics-feedback', 'Feedback approval is paused. Re-import a CSV with a recorded import time, valid post dates and posts from the last 30 days.', 'err');
      return;
    }
    if (!suggestion || !state.activePageId || suggestion.account !== state.activePageId) {
      setFeedback('analytics-feedback', 'Selected Page Profile ID must exactly match the suggestion account_id before approval.', 'err');
      return;
    }
    if (!requireLiveConnection('Approved feedback ko page memory mein save karne ke liye GitHub connect karo.')) return;
    button.disabled = true;
    try {
      const path = 'data/pages/' + state.activePageId + '/style.json';
      let profile = Object.assign({}, PAGE_PROFILE_DEFAULTS);
      try {
        const current = await ghRequest('/repos/' + state.settings.repo + '/contents/' + path + '?ref=' + encodeURIComponent(state.settings.branch || 'main'));
        profile = Object.assign(profile, JSON.parse(b64DecodeUnicode(current.content)));
      } catch (error) { if (error.status !== 404) throw error; }
      const key = suggestion.dimension === 'content_pillar' ? 'content_pillars' : 'preferred_hooks';
      if (!Array.isArray(profile[key])) profile[key] = [];
      if (!profile[key].includes(suggestion.value)) {
        if (profile[key].length >= 50) throw new Error('Page preference list is full.');
        profile[key].push(suggestion.value);
      }
      await writeRepoFile(path, JSON.stringify(profile, null, 2), 'denza: approve analytics feedback for ' + state.activePageId);
      pageProfileFields(profile);
      setFeedback('analytics-feedback', 'Human-approved ' + suggestion.dimension + ' saved to ' + state.activePageId + ' page memory. No content was published.', 'ok');
      button.textContent = 'Saved to page memory';
    } catch (error) {
      setFeedback('analytics-feedback', 'Could not save approved feedback: ' + error.message, 'err');
      button.disabled = false;
    }
  });

  $('analytics-import-btn').addEventListener('click', function () {
    const file = $('analytics-file').files && $('analytics-file').files[0];
    if (!file) { setFeedback('analytics-feedback', 'CSV file select karo.', 'err'); return; }
    if (file.size > 2000000) { setFeedback('analytics-feedback', 'CSV maximum 2 MB hai.', 'err'); return; }
    const reader = new FileReader();
    reader.onload = function () {
      try {
        state.analyticsRows = parseCsv(String(reader.result || ''));
        state.analyticsImportedAt = new Date().toISOString();
        localStorage.setItem('denza_metrics_imported_at_v1', state.analyticsImportedAt);
        localStorage.setItem('denza_metrics_v1', JSON.stringify(state.analyticsRows));
        renderAnalytics(state.analyticsRows);
        setFeedback('analytics-feedback', 'Metrics imported locally. Live Instagram/YouTube API connection nahi hai.', 'ok');
      } catch (err) { setFeedback('analytics-feedback', err.message, 'err'); }
    };
    reader.onerror = function () { setFeedback('analytics-feedback', 'CSV read nahi ho payi.', 'err'); };
    reader.readAsText(file);
  });
  $('analytics-clear-btn').addEventListener('click', function () {
    state.analyticsRows = [];
    localStorage.removeItem('denza_metrics_v1');
    localStorage.removeItem('denza_metrics_imported_at_v1');
    state.analyticsImportedAt = '';
    $('analytics-summary').innerHTML = '<p class="job-meta">No local metrics imported.</p>';
    $('analytics-feedback-list').innerHTML = '<p class="job-meta">No local feedback suggestions.</p>';
    setFeedback('analytics-feedback', 'Local metrics cleared.', 'ok');
  });

  async function boot() {
    applyTheme();
    if (!state.settings.repo) state.settings.repo = detectRepoFromUrl();
    updateConnectionUI();
    populateBrainForm();
    renderJobs();
    loadRuns();
    loadCarouselRuns();
    try { state.analyticsRows = JSON.parse(localStorage.getItem("denza_metrics_v1") || "[]"); } catch (_) { state.analyticsRows = []; }
    try { state.analyticsImportedAt = localStorage.getItem('denza_metrics_imported_at_v1') || ''; } catch (_) { state.analyticsImportedAt = ''; }
    if (state.analyticsRows.length) renderAnalytics(state.analyticsRows);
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
        loadPageProfiles(state.activePageId);
        loadFeatureRuns();
        loadCalendar();
      }
    }

    if ('serviceWorker' in navigator && location.protocol.indexOf('http') === 0) {
      navigator.serviceWorker.register('sw.js').catch(function () {});
    }
  }

  boot();
})();
