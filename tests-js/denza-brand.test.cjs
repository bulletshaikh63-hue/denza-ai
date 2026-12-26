const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const html = fs.readFileSync(path.join(__dirname, '../docs/index.html'), 'utf8');
const css = fs.readFileSync(path.join(__dirname, '../docs/styles.css'), 'utf8');
const app = fs.readFileSync(path.join(__dirname, '../docs/app.js'), 'utf8');

test('master DENZA brand uses red-white play emblem and command-centre HUD', () => {
  assert.match(html, /<symbol id="i-core"[^>]*>[\s\S]*?fill="#ff3038"[\s\S]*?fill="#fff"/);
  assert.match(html, /class="[^"]*denza-command-hero/);
  assert.match(html, /class="reactor-hud"/);
  assert.match(css, /--bg:#090b0f/);
  assert.match(css, /--accent:#ff3038/);
  assert.match(css, /\.reactor-ring-outer/);
  assert.doesNotMatch(css, /#8b35f5|#6d28d9|purple theme/i);
});

test('DENZA keeps five agents and two independent judges visible', () => {
  assert.match(html, /Scout · Strategist · Creator · Editor · Publisher/);
  assert.match(html, /Sentinel · Oracle/);
});

test('Reel previews stay in DENZA; Telegram is text-only', () => {
  assert.match(html, /Telegram optional text-only/);
  assert.match(html, /Telegram par video ya preview nahi bheja jayega/);
  assert.match(app, /Telegram par video nahi bheja jayega/);
  assert.doesNotMatch(app, /reel Telegram par aayegi/i);
});


test('GitHub access tokens are session-only and reduced-motion is respected', () => {
  assert.match(app, /if \(key === LS_SETTINGS\) \{\s*[\s\S]*?hasOwnProperty\.call\(value, 'token'\)\) delete value\.token;/);
  assert.match(app, /if \(key === LS_SETTINGS\) delete value\.token/);
  assert.match(app, /prefers-reduced-motion: reduce/);
  assert.match(app, /behavior: reduceMotion \? 'auto' : 'smooth'/);
});


test('legacy persisted credentials are migrated out and disconnect clears the session', () => {
  assert.match(app, /Migrate legacy settings that may contain a token/);
  assert.match(app, /delete value\.token/);
  assert.match(app, /Session only/);
  assert.match(app, /\$\('s-token'\)\.value = ''/);
});

test('dashboard security copy does not claim tokens are stored persistently', () => {
  assert.match(html, /current browser session ki memory mein rehta hai/);
  assert.doesNotMatch(html, /localStorage mein rehta hai/);
  assert.doesNotMatch(html, /Dashboard API token saved/);
});


test('dialogs trap keyboard focus and restore page scrolling on close', () => {
  assert.match(app, /if \(e\.key !== 'Tab'\) return/);
  assert.match(app, /e\.shiftKey && \(document\.activeElement === first/);
  assert.match(app, /document\.body\.classList\.add\('modal-open'\)/);
  assert.match(app, /document\.body\.classList\.remove\('modal-open'\)/);
  assert.match(css, /body\.modal-open \{ overflow: hidden; \}/);
});


test('GitHub API requests have a finite timeout and actionable timeout feedback', () => {
  assert.match(app, /setTimeout\(function \(\) \{ controller\.abort\(\); \}, 30000\)/);
  assert.match(app, /GitHub request timed out after 30 seconds/);
  assert.match(app, /if \(timeoutId !== null\) clearTimeout\(timeoutId\)/);
});


test('GitHub API permission, missing-resource, and rate-limit errors are actionable', () => {
  assert.match(app, /GitHub API rate limit reached/);
  assert.match(app, /Repository Contents\/Actions permissions/);
  assert.match(app, /GitHub resource nahi mila/);
});


test('repository writes use bounded requests and do not bypass API error handling', () => {
  const start = app.indexOf('  async function writeRepoFile(path, contentStr, message) {');
  const end = app.indexOf('  function requireConnection', start);
  assert.ok(start >= 0 && end > start, 'writeRepoFile should remain a bounded helper');
  const writer = app.slice(start, end);
  assert.match(writer, /path\.split\('\/'\)\.map\(encodeURIComponent\)/);
  assert.match(writer, /await ghRequest\(endpoint \+ '\?ref='/);
  assert.match(writer, /if \(e\.status !== 404\) throw e/);
  assert.match(writer, /await ghRequest\(endpoint, \{ method: 'PUT', body: body \}\)/);
  assert.doesNotMatch(writer, /fetch\('https:\/\/api\.github\.com/);
});


test('service worker refreshes app shell assets before using offline cache', () => {
  const sw = fs.readFileSync(path.join(__dirname, '../docs/sw.js'), 'utf8');
  assert.match(sw, /denza-shell-v6-static-only/);
  assert.ok(sw.includes("const isAppShell = /\\/(?:app\\.js|styles\\.css)$/"));
  assert.match(sw, /url\.pathname\.includes\('\/data\/'\) \|\| isAppShell/);
  assert.match(sw, /fetch\(e\.request\)\.catch\(\(\) => caches\.match\(e\.request\)\.then\(\(cached\) => cached \|\|/);
});


test('dashboard dispatch accepts only approve/reject and safe job IDs', () => {
  assert.match(app, /action !== 'approve' && action !== 'reject'/);
  assert.ok(app.includes("!/^[A-Za-z0-9_-]{1,100}$/.test(jobId)"));
  assert.match(app, /Unsupported dashboard action blocked/);
  assert.match(app, /Invalid job ID\. Action blocked/);
});


test('service worker never caches authenticated API or private no-store responses', () => {
  const sw = fs.readFileSync(path.join(__dirname, '../docs/sw.js'), 'utf8');
  assert.match(sw, /url\.pathname\.startsWith\('\/api\/'\)/);
  assert.match(sw, /Cache-Control/);
  assert.match(sw, /no-store\\|no-cache\\|private/);
  assert.ok(sw.includes('max-age\\s*=\\s*0'));
  assert.match(sw, /res\.ok && res\.status !== 206 && res\.type !== 'opaque'/);
});


test('media preview and download URLs reject executable and protocol-relative schemes', () => {
  assert.match(app, /function safeMediaUrl\(value\)/);
  assert.match(app, /raw\.indexOf\('\/\/'\) === 0/);
  assert.match(app, /parsed\.protocol !== 'https:'/);
  assert.match(app, /safeMediaUrl\(job\.video_url\)/);
  assert.match(app, /safeMediaUrl\(j\.thumbnail/);
  assert.ok(app.includes("esc(videoUrl)"));
});


test('local dashboard JSON fetches are bounded, no-store, and content-type aware', () => {
  const start = app.indexOf('  async function fetchLocalJSON(rel) {');
  const end = app.indexOf('  async function loadLiveData', start);
  assert.ok(start >= 0 && end > start);
  const loader = app.slice(start, end);
  assert.match(loader, /setTimeout\(function \(\) \{ controller\.abort\(\); \}, 10000\)/);
  assert.match(loader, /cache: 'no-store'/);
  assert.match(loader, /Accept': 'application\/json'/);
  assert.match(loader, /application\\\//);
  assert.match(loader, /clearTimeout\(timeoutId\)/);
});


test('dashboard labels local fallback when live GitHub data synchronization fails', () => {
  assert.match(app, /liveDataError: null/);
  assert.match(app, /catch \(liveError\)/);
  assert.match(app, /state\.liveDataError = liveError/);
  assert.match(app, /Live sync failed — showing local snapshot/);
});


test('GitHub request timeout remains active while parsing the response body', () => {
  const start = app.indexOf('  async function ghRequest(path, options) {');
  const end = app.indexOf('  function b64EncodeUnicode', start);
  assert.ok(start >= 0 && end > start);
  const request = app.slice(start, end);
  assert.ok(request.indexOf('await resp.json()') < request.indexOf('finally'));
  assert.match(request, /requestError\.name === 'AbortError'/);
  assert.match(request, /if \(timeoutId !== null\) clearTimeout\(timeoutId\)/);
});


function getSafeMediaUrl(locationInfo) {
  const start = app.indexOf('  function safeMediaUrl(value) {');
  const end = app.indexOf('  function icon(name)', start);
  assert.ok(start >= 0 && end > start, 'safeMediaUrl helper should be present');
  const helper = app.slice(start, end);
  return require('node:vm').runInNewContext(helper + '\nsafeMediaUrl;', {
    URL,
    location: locationInfo || { href: 'https://denza.example/dashboard', origin: 'https://denza.example' }
  });
}

test('media URL helper allows secure HTTPS media hosts', () => {
  const safeMediaUrl = getSafeMediaUrl();
  assert.equal(safeMediaUrl('https://cdn.example/video.mp4'), 'https://cdn.example/video.mp4');
});

test('media URL helper allows same-origin HTTP during local development', () => {
  const safeMediaUrl = getSafeMediaUrl({ href: 'http://denza.example/dashboard', origin: 'http://denza.example' });
  assert.equal(safeMediaUrl('http://denza.example/video.mp4'), 'http://denza.example/video.mp4');
});

test('media URL helper rejects cross-origin HTTP media', () => {
  assert.equal(getSafeMediaUrl()('http://cdn.example/video.mp4'), '');
});

test('media URL helper rejects executable and data URL schemes', () => {
  const safeMediaUrl = getSafeMediaUrl();
  assert.equal(safeMediaUrl('javascript:alert(1)'), '');
  assert.equal(safeMediaUrl('data:text/html,hello'), '');
  assert.equal(safeMediaUrl('file:///etc/passwd'), '');
});

test('media URL helper rejects protocol-relative URLs and credentials', () => {
  const safeMediaUrl = getSafeMediaUrl();
  assert.equal(safeMediaUrl('//cdn.example/video.mp4'), '');
  assert.equal(safeMediaUrl('https://user:secret@cdn.example/video.mp4'), '');
});

test('media URL helper rejects empty and non-string inputs', () => {
  const safeMediaUrl = getSafeMediaUrl();
  assert.equal(safeMediaUrl(''), '');
  assert.equal(safeMediaUrl('   '), '');
  assert.equal(safeMediaUrl(null), '');
  assert.equal(safeMediaUrl({ url: 'https://cdn.example/video.mp4' }), '');
});


test('connection state is exposed as a polite accessible status region', () => {
  assert.match(html, /id="conn-pill" role="status" aria-live="polite" aria-atomic="true"/);
});


function getFetchLocalJSON(fetchImpl, timerHooks) {
  const start = app.indexOf('  async function fetchLocalJSON(rel) {');
  const end = app.indexOf('  async function loadLiveData', start);
  assert.ok(start >= 0 && end > start, 'fetchLocalJSON helper should be present');
  const helper = app.slice(start, end);
  const vm = require('node:vm');
  return vm.runInNewContext(helper + '\nfetchLocalJSON;', {
    fetch: fetchImpl,
    AbortController,
    setTimeout: timerHooks && timerHooks.setTimeout || setTimeout,
    clearTimeout: timerHooks && timerHooks.clearTimeout || clearTimeout,
    Date
  });
}

test('local JSON loader accepts application/json responses', async () => {
  const load = getFetchLocalJSON(async () => ({
    ok: true,
    headers: { get: () => 'application/json; charset=utf-8' },
    json: async () => ({ ready: true })
  }));
  assert.deepEqual(await load('data/status.json'), { ready: true });
});

test('local JSON loader accepts vendor +json media types', async () => {
  const load = getFetchLocalJSON(async () => ({
    ok: true,
    headers: { get: () => 'application/vnd.denza+json' },
    json: async () => ({ ready: true })
  }));
  assert.deepEqual(await load('data/status.json'), { ready: true });
});

test('local JSON loader rejects HTML and other non-JSON responses', async () => {
  let parsed = false;
  const load = getFetchLocalJSON(async () => ({
    ok: true,
    headers: { get: () => 'text/html' },
    json: async () => { parsed = true; return {}; }
  }));
  assert.equal(await load('data/status.json'), null);
  assert.equal(parsed, false);
});

test('local JSON loader ignores unsuccessful HTTP responses', async () => {
  const load = getFetchLocalJSON(async () => ({
    ok: false,
    headers: { get: () => 'application/json' },
    json: async () => ({ error: true })
  }));
  assert.equal(await load('data/status.json'), null);
});

test('local JSON loader clears its timeout after a successful response', async () => {
  let scheduled = false;
  let cleared = false;
  const load = getFetchLocalJSON(async () => ({
    ok: true,
    headers: { get: () => 'application/json' },
    json: async () => ({ ok: true })
  }), {
    setTimeout: () => { scheduled = true; return 42; },
    clearTimeout: (id) => { cleared = id === 42; }
  });
  await load('data/status.json');
  assert.equal(scheduled, true);
  assert.equal(cleared, true);
});

test('local JSON loader returns null on network failures', async () => {
  const load = getFetchLocalJSON(async () => { throw new Error('offline'); });
  assert.equal(await load('data/status.json'), null);
});


function getGitHubRequest(fetchImpl, timerHooks) {
  const start = app.indexOf('  function ghHeaders() {');
  const end = app.indexOf('  function b64EncodeUnicode', start);
  assert.ok(start >= 0 && end > start, 'GitHub request helpers should be present');
  const helper = app.slice(start, end);
  return require('node:vm').runInNewContext(helper + '\n({ ghHeaders, ghRequest });', {
    state: { settings: { token: 'session-test-token' } },
    fetch: fetchImpl,
    AbortController,
    setTimeout: timerHooks && timerHooks.setTimeout || setTimeout,
    clearTimeout: timerHooks && timerHooks.clearTimeout || clearTimeout,
    JSON,
    Error
  });
}

test('GitHub request sends session authorization and disables HTTP caching', async () => {
  let request;
  const api = getGitHubRequest(async (url, options) => {
    request = { url, options };
    return { ok: true, json: async () => ({ ok: true }) };
  });
  assert.deepEqual(await api.ghRequest('/repos/example/repo'), { ok: true });
  assert.equal(request.options.headers.Authorization, 'Bearer session-test-token');
  assert.equal(request.options.cache, 'no-store');
  assert.equal(request.url, 'https://api.github.com/repos/example/repo');
});

test('GitHub request maps exhausted rate limits to actionable feedback', async () => {
  const api = getGitHubRequest(async () => ({
    ok: false,
    status: 403,
    headers: { get: () => '0' },
    json: async () => ({ message: 'API rate limit exceeded' })
  }));
  await assert.rejects(api.ghRequest('/rate-limited'), /GitHub API rate limit reached/);
});

test('GitHub request maps permission failures without exposing token values', async () => {
  const api = getGitHubRequest(async () => ({
    ok: false,
    status: 403,
    headers: { get: () => '12' },
    json: async () => ({ message: 'Resource not accessible by integration' })
  }));
  await assert.rejects(api.ghRequest('/forbidden'), (error) => {
    assert.match(error.message, /Repository Contents\/Actions permissions/);
    assert.doesNotMatch(error.message, /session-test-token/);
    assert.equal(error.status, 403);
    return true;
  });
});

test('GitHub request maps missing resources to repository guidance', async () => {
  const api = getGitHubRequest(async () => ({
    ok: false,
    status: 404,
    headers: { get: () => null },
    json: async () => ({ message: 'Not Found' })
  }));
  await assert.rejects(api.ghRequest('/missing'), (error) => {
    assert.match(error.message, /GitHub resource nahi mila/);
    assert.equal(error.status, 404);
    return true;
  });
});

test('GitHub request clears its timeout after success', async () => {
  let cleared = false;
  const api = getGitHubRequest(async () => ({
    ok: true,
    json: async () => ({ success: true })
  }), {
    setTimeout: () => 77,
    clearTimeout: (id) => { cleared = id === 77; }
  });
  await api.ghRequest('/ok');
  assert.equal(cleared, true);
});

test('GitHub request translates aborts into a clear timeout message', async () => {
  const api = getGitHubRequest(async () => {
    const error = new Error('aborted');
    error.name = 'AbortError';
    throw error;
  });
  await assert.rejects(api.ghRequest('/slow'), /timed out after 30 seconds/);
});


test('local JSON loader tolerates servers that omit Content-Type', async () => {
  const load = getFetchLocalJSON(async () => ({
    ok: true,
    headers: { get: () => null },
    json: async () => ({ fallback: true })
  }));
  assert.deepEqual(await load('data/status.json'), { fallback: true });
});

test('local JSON loader returns null when response JSON is malformed', async () => {
  const load = getFetchLocalJSON(async () => ({
    ok: true,
    headers: { get: () => 'application/json' },
    json: async () => { throw new SyntaxError('bad JSON'); }
  }));
  assert.equal(await load('data/status.json'), null);
});

test('local JSON loader sends no-store and JSON accept headers', async () => {
  let captured;
  const load = getFetchLocalJSON(async (url, options) => {
    captured = { url, options };
    return {
      ok: true,
      headers: { get: () => 'application/json' },
      json: async () => ({ ok: true })
    };
  });
  await load('data/status.json');
  assert.match(captured.url, /^data\/status\.json\?ts=/);
  assert.equal(captured.options.cache, 'no-store');
  assert.equal(captured.options.headers.Accept, 'application/json');
});

test('local JSON loader aborts requests when its timeout fires', async () => {
  let wasAborted = false;
  const load = getFetchLocalJSON(async (_url, options) => {
    if (options.signal.aborted) {
      wasAborted = true;
      const error = new Error('aborted');
      error.name = 'AbortError';
      throw error;
    }
    throw new Error('timeout did not fire');
  }, {
    setTimeout: (callback) => { callback(); return 91; },
    clearTimeout: () => {}
  });
  assert.equal(await load('data/status.json'), null);
  assert.equal(wasAborted, true);
});


test('GitHub request adds JSON content type only when a body is supplied', async () => {
  let headers;
  const api = getGitHubRequest(async (_url, options) => {
    headers = options.headers;
    return { ok: true, json: async () => ({ ok: true }) };
  });
  await api.ghRequest('/read-only');
  assert.equal(headers['Content-Type'], undefined);
  await api.ghRequest('/write', { method: 'PUT', body: { message: 'test' } });
  assert.equal(headers['Content-Type'], 'application/json');
});

test('GitHub request sends JSON request bodies with the requested method', async () => {
  let captured;
  const api = getGitHubRequest(async (url, options) => {
    captured = { url, options };
    return { ok: true, json: async () => ({ content: { path: 'docs/test.json' } }) };
  });
  await api.ghRequest('/repos/example/repo/contents/docs/test.json', {
    method: 'PUT',
    body: { message: 'update', content: 'e30=' }
  });
  assert.equal(captured.options.method, 'PUT');
  assert.deepEqual(JSON.parse(captured.options.body), { message: 'update', content: 'e30=' });
  assert.match(captured.url, /contents\/docs\/test\.json$/);
});

test('GitHub request safely handles empty or invalid JSON response bodies', async () => {
  const api = getGitHubRequest(async () => ({
    ok: true,
    json: async () => { throw new SyntaxError('empty body'); }
  }));
  assert.deepEqual(JSON.parse(JSON.stringify(await api.ghRequest('/empty'))), {});
});

test('GitHub request preserves status codes on server errors', async () => {
  const api = getGitHubRequest(async () => ({
    ok: false,
    status: 503,
    headers: { get: () => null },
    json: async () => ({ message: 'Service unavailable' })
  }));
  await assert.rejects(api.ghRequest('/unavailable'), (error) => {
    assert.equal(error.status, 503);
    assert.equal(error.message, 'Service unavailable');
    return true;
  });
});


function getRepositoryWriter(fetchImpl) {
  const start = app.indexOf('  function ghHeaders() {');
  const end = app.indexOf('  function requireConnection', start);
  assert.ok(start >= 0 && end > start, 'GitHub repository writer helpers should be present');
  const helper = app.slice(start, end);
  return require('node:vm').runInNewContext(helper + '\nwriteRepoFile;', {
    state: { settings: { token: 'session-test-token', repo: 'example/denza', branch: 'feature/test' } },
    fetch: fetchImpl,
    AbortController,
    setTimeout,
    clearTimeout,
    TextEncoder,
    btoa,
    JSON,
    Error,
    encodeURIComponent
  });
}

function githubResponse(status, data, headers) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: (name) => headers && headers[name] || null },
    json: async () => data
  };
}

test('repository writer creates a missing file after a 404 lookup', async () => {
  const calls = [];
  const write = getRepositoryWriter(async (url, options) => {
    calls.push({ url, options });
    if (options.method === 'GET') return githubResponse(404, { message: 'Not Found' });
    return githubResponse(201, { content: { path: 'docs/new.json' } });
  });
  await write('docs/new.json', '{"ready":true}', 'create test');
  assert.equal(calls.length, 2);
  assert.equal(calls[1].options.method, 'PUT');
  assert.equal(JSON.parse(calls[1].options.body).sha, undefined);
});

test('repository writer includes the current blob SHA when updating a file', async () => {
  const calls = [];
  const write = getRepositoryWriter(async (url, options) => {
    calls.push({ url, options });
    if (options.method === 'GET') return githubResponse(200, { sha: 'current-blob-sha' });
    return githubResponse(200, { content: { path: 'docs/existing.json' } });
  });
  await write('docs/existing.json', '{"version":2}', 'update test');
  const body = JSON.parse(calls[1].options.body);
  assert.equal(body.sha, 'current-blob-sha');
  assert.equal(body.branch, 'feature/test');
});

test('repository writer retries a single concurrent update with a fresh SHA', async () => {
  const calls = [];
  let getCount = 0;
  let putCount = 0;
  const write = getRepositoryWriter(async (url, options) => {
    calls.push({ url, options });
    if (options.method === 'GET') {
      getCount += 1;
      return githubResponse(200, { sha: getCount === 1 ? 'old-sha' : 'fresh-sha' });
    }
    putCount += 1;
    if (putCount === 1) return githubResponse(409, { message: 'Conflict' });
    return githubResponse(200, { content: { path: 'docs/race.json' } });
  });
  await write('docs/race.json', '{"safe":true}', 'resolve race');
  assert.equal(getCount, 2);
  assert.equal(putCount, 2);
  assert.equal(JSON.parse(calls[3].options.body).sha, 'fresh-sha');
});

test('repository writer never attempts a PUT after permission failure', async () => {
  let putCount = 0;
  const write = getRepositoryWriter(async (_url, options) => {
    if (options.method === 'PUT') putCount += 1;
    return githubResponse(403, { message: 'Forbidden' }, { 'X-RateLimit-Remaining': '10' });
  });
  await assert.rejects(write('docs/blocked.json', '{}', 'blocked'), /Repository Contents\/Actions permissions/);
  assert.equal(putCount, 0);
});


function getLoadSettings(rawValue) {
  const start = app.indexOf('  function loadLS(key, fallback) {');
  const end = app.indexOf('  function saveLS', start);
  assert.ok(start >= 0 && end > start, 'loadLS helper should be present');
  const helper = app.slice(start, end);
  const writes = [];
  const store = {
    getItem: () => rawValue,
    setItem: (key, value) => writes.push({ key, value })
  };
  const load = require('node:vm').runInNewContext(helper + '\nloadLS;', {
    LS_SETTINGS: 'denza_settings_v1',
    localStorage: store,
    JSON,
    Object
  });
  return { load, writes };
}

test('settings migration removes legacy tokens and persists the sanitized value', () => {
  const { load, writes } = getLoadSettings(JSON.stringify({
    repo: 'owner/repo',
    branch: 'feature/safe',
    token: 'legacy-secret'
  }));
  const value = load('denza_settings_v1', { repo: '', branch: 'main', token: '' });
  assert.equal(value.token, undefined);
  assert.equal(value.repo, 'owner/repo');
  assert.equal(value.branch, 'feature/safe');
  assert.equal(JSON.parse(writes[0].value).token, undefined);
});

test('settings migration clears malformed and dot-segment repository names', () => {
  for (const repo of ['../owner/repo', 'owner/..', 'owner/.', 'owner/repo/extra']) {
    const { load } = getLoadSettings(JSON.stringify({ repo, branch: 'main' }));
    const value = load('denza_settings_v1', { repo: '', branch: 'main', token: '' });
    assert.equal(value.repo, '', 'invalid repository should be cleared: ' + repo);
  }
});

test('settings migration resets unsafe branch routing values', () => {
  for (const branch of ['../main', '/main', 'main/', 'feature//unsafe', 'bad branch']) {
    const { load } = getLoadSettings(JSON.stringify({ repo: 'owner/repo', branch }));
    const value = load('denza_settings_v1', { repo: '', branch: 'main', token: '' });
    assert.equal(value.branch, 'main', 'unsafe branch should be reset: ' + branch);
  }
});

test('settings migration preserves a valid nested feature branch', () => {
  const { load } = getLoadSettings(JSON.stringify({ repo: 'owner/repo', branch: 'feature/clip-lab-v2' }));
  const value = load('denza_settings_v1', { repo: '', branch: 'main', token: '' });
  assert.equal(value.branch, 'feature/clip-lab-v2');
});

test('settings loader falls back safely when persisted JSON is malformed', () => {
  const { load } = getLoadSettings('{invalid');
  const fallback = { repo: '', branch: 'main', token: '' };
  assert.deepEqual(JSON.parse(JSON.stringify(load('denza_settings_v1', fallback))), fallback);
});


function getSaveSettings(storage) {
  const start = app.indexOf('  function saveLS(key, obj) {');
  const end = app.indexOf('  function esc(str)', start);
  assert.ok(start >= 0 && end > start, 'saveLS helper should be present');
  const helper = app.slice(start, end);
  return require('node:vm').runInNewContext(helper + '\nsaveLS;', {
    LS_SETTINGS: 'denza_settings_v1',
    localStorage: storage,
    JSON,
    Object
  });
}

test('settings persistence never writes session tokens', () => {
  let stored;
  const save = getSaveSettings({ setItem: (_key, value) => { stored = value; } });
  const settings = { repo: 'owner/repo', branch: 'main', token: 'session-secret' };
  save('denza_settings_v1', settings);
  assert.equal(JSON.parse(stored).token, undefined);
  assert.equal(settings.token, 'session-secret');
});

test('non-secret UI preferences remain persistable', () => {
  let stored;
  const save = getSaveSettings({ setItem: (_key, value) => { stored = value; } });
  save('denza_ui_v1', { theme: 'light', hideSample: true });
  assert.deepEqual(JSON.parse(stored), { theme: 'light', hideSample: true });
});


test('repository writer retries a validation conflict only once', async () => {
  let puts = 0;
  let gets = 0;
  const write = getRepositoryWriter(async (_url, options) => {
    if (options.method === 'GET') return githubResponse(200, { sha: 'sha-' + (++gets) });
    puts += 1;
    return puts === 1
      ? githubResponse(422, { message: 'sha does not match' })
      : githubResponse(200, { content: { path: 'docs/conflict.json' } });
  });
  await write('docs/conflict.json', '{}', 'retry validation conflict');
  assert.equal(gets, 2);
  assert.equal(puts, 2);
});

test('repository writer does not retry server failures', async () => {
  let puts = 0;
  const write = getRepositoryWriter(async (_url, options) => {
    if (options.method === 'GET') return githubResponse(200, { sha: 'current' });
    puts += 1;
    return githubResponse(500, { message: 'Internal Server Error' });
  });
  await assert.rejects(write('docs/server-error.json', '{}', 'server failure'), /Internal Server Error/);
  assert.equal(puts, 1);
});

test('repository writer does not write after lookup network failure', async () => {
  let puts = 0;
  const write = getRepositoryWriter(async (_url, options) => {
    if (options.method === 'PUT') puts += 1;
    throw new TypeError('network offline');
  });
  await assert.rejects(write('docs/offline.json', '{}', 'offline'));
  assert.equal(puts, 0);
});

test('repository writer encodes each path segment and branch query safely', async () => {
  const calls = [];
  const write = getRepositoryWriter(async (url, options) => {
    calls.push({ url, options });
    return options.method === 'GET'
      ? githubResponse(404, { message: 'Not Found' })
      : githubResponse(201, { content: { path: 'docs/folder name.json' } });
  });
  await write('docs/folder name.json', '{}', 'encoded path');
  assert.match(calls[0].url, /docs\/folder%20name\.json\?ref=feature%2Ftest/);
});

test('repository writer preserves Unicode JSON content during base64 encoding', async () => {
  let payload;
  const write = getRepositoryWriter(async (_url, options) => {
    if (options.method === 'GET') return githubResponse(404, { message: 'Not Found' });
    payload = JSON.parse(options.body);
    return githubResponse(201, { content: { path: 'docs/unicode.json' } });
  });
  const original = '{"title":"नमस्ते 🌏"}';
  await write('docs/unicode.json', original, 'unicode content');
  assert.equal(Buffer.from(payload.content, 'base64').toString('utf8'), original);
});


function getHtmlEscaper() {
  const start = app.indexOf('  function esc(str) {');
  const end = app.indexOf('  function safeMediaUrl', start);
  assert.ok(start >= 0 && end > start, 'HTML escaping helper should be present');
  return require('node:vm').runInNewContext(app.slice(start, end) + '\nesc;', {});
}

test('HTML escaping helper encodes all markup-sensitive characters', () => {
  const input = '<tag attr="x">' + String.fromCharCode(39) + "&";
  assert.equal(getHtmlEscaper()(input), '&lt;tag attr=&quot;x&quot;&gt;&#39;&amp;');
});

test('HTML escaping helper preserves ordinary text', () => {
  assert.equal(getHtmlEscaper()('Denza AI 2026'), 'Denza AI 2026');
});

test('HTML escaping helper converts nullish values to empty text', () => {
  const esc = getHtmlEscaper();
  assert.equal(esc(null), '');
  assert.equal(esc(undefined), '');
});

test('HTML escaping helper stringifies numbers safely', () => {
  assert.equal(getHtmlEscaper()(42), '42');
});


test('media URL helper rejects backslash-normalized protocol-relative URLs', () => {
  const backslashUrl = String.fromCharCode(92, 92) + 'cdn.example' + String.fromCharCode(92) + 'video.mp4';
  assert.equal(getSafeMediaUrl()(backslashUrl), '');
});

test('media URL helper trims harmless surrounding whitespace', () => {
  assert.equal(getSafeMediaUrl()('  https://cdn.example/video.mp4  '), 'https://cdn.example/video.mp4');
});

test('media URL helper rejects non-web network protocols', () => {
  const safeMediaUrl = getSafeMediaUrl();
  assert.equal(safeMediaUrl('ftp://cdn.example/video.mp4'), '');
  assert.equal(safeMediaUrl('blob:https://denza.example/id'), '');
});


test('settings migration rejects overlong and control-character branch names', () => {
  const unsafeBranches = ['x'.repeat(101), 'feature/branch\nname', 'feature\\\\branch'];
  for (const branch of unsafeBranches) {
    const { load } = getLoadSettings(JSON.stringify({ repo: 'owner/repo', branch }));
    const value = load('denza_settings_v1', { repo: '', branch: 'main', token: '' });
    assert.equal(value.branch, 'main');
  }
});

test('settings migration keeps a valid branch at the maximum supported length', () => {
  const branch = 'a'.repeat(100);
  const { load } = getLoadSettings(JSON.stringify({ repo: 'owner/repo', branch }));
  const value = load('denza_settings_v1', { repo: '', branch: 'main', token: '' });
  assert.equal(value.branch, branch);
});

test('settings loader falls back when local storage access is unavailable', () => {
  const start = app.indexOf('  function loadLS(key, fallback) {');
  const end = app.indexOf('  function saveLS', start);
  const load = require('node:vm').runInNewContext(app.slice(start, end) + '\nloadLS;', {
    LS_SETTINGS: 'denza_settings_v1',
    localStorage: { getItem() { throw new Error('storage disabled'); } },
    JSON,
    Object
  });
  const fallback = { repo: '', branch: 'main', token: '' };
  assert.deepEqual(JSON.parse(JSON.stringify(load('denza_settings_v1', fallback))), fallback);
});

test('settings saver safely ignores unavailable local storage', () => {
  const save = getSaveSettings({ setItem() { throw new Error('quota exceeded'); } });
  assert.doesNotThrow(() => save('denza_settings_v1', { repo: 'owner/repo', branch: 'main', token: 'secret' }));
});

test('UI settings loader preserves theme preferences without applying repo migration', () => {
  const raw = JSON.stringify({ theme: 'light', hideSample: true });
  const { load, writes } = getLoadSettings(raw);
  const value = load('denza_ui_v1', { theme: 'dark', hideSample: false });
  assert.equal(value.theme, 'light');
  assert.equal(value.hideSample, true);
  assert.equal(writes.length, 0);
});


test('toast notifications are exposed through an accessible status region', () => {
  assert.match(html, /id="toast-region" role="status" aria-live="polite" aria-atomic="true"/);
});


test('media URL helper resolves relative media paths against the dashboard origin', () => {
  assert.equal(getSafeMediaUrl()('/media/preview.mp4'), 'https://denza.example/media/preview.mp4');
});

test('settings loader does not mutate the caller fallback object', () => {
  const fallback = { repo: '', branch: 'main', token: '' };
  const before = JSON.stringify(fallback);
  const { load } = getLoadSettings(null);
  load('denza_settings_v1', fallback);
  assert.equal(JSON.stringify(fallback), before);
});

test('settings saver ignores circular values without crashing the dashboard', () => {
  const save = getSaveSettings({ setItem() { throw new Error('should not be reached'); } });
  const circular = {};
  circular.self = circular;
  assert.doesNotThrow(() => save('denza_settings_v1', circular));
});

test('GitHub request clears its timeout after an aborted request', async () => {
  let cleared = false;
  const api = getGitHubRequest(async () => {
    const error = new Error('aborted');
    error.name = 'AbortError';
    throw error;
  }, {
    setTimeout: () => 88,
    clearTimeout: (id) => { cleared = id === 88; }
  });
  await assert.rejects(api.ghRequest('/abort'), /timed out after 30 seconds/);
  assert.equal(cleared, true);
});

test('repository writer does not retry a second concurrent conflict', async () => {
  let puts = 0;
  let gets = 0;
  const write = getRepositoryWriter(async (_url, options) => {
    if (options.method === 'GET') return githubResponse(200, { sha: 'sha-' + (++gets) });
    puts += 1;
    return githubResponse(409, { message: 'still conflicting' });
  });
  await assert.rejects(write('docs/always-conflict.json', '{}', 'conflict'), /still conflicting/);
  assert.equal(gets, 2);
  assert.equal(puts, 2);
});

test('all dashboard dialogs declare modal semantics and accessible names', () => {
  const dialogs = Array.from(html.matchAll(/<div class="modal(?:\s[^"]*)?" role="dialog" aria-modal="true" aria-labelledby="([^"]+)"/g));
  assert.ok(dialogs.length >= 2);
  for (const dialog of dialogs) {
    assert.match(html, new RegExp('id="' + dialog[1] + '"'));
  }
});
