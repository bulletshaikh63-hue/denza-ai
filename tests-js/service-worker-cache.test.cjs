const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const source = fs.readFileSync(require.resolve('../docs/sw.js'), 'utf8');

async function dispatchStaticFetch(cacheControl, responseType = 'basic', vary = '', requestUrl = 'https://denza.example/assets/media.png', status = 200) {
  let handler;
  let putCount = 0;
  const background = [];
  const response = {
    ok: true,
    status,
    type: responseType,
    headers: { get: (name) => name.toLowerCase() === 'cache-control' ? cacheControl : (name.toLowerCase() === 'vary' ? vary : null) },
    clone() { return this; }
  };
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: {
      match: async () => undefined,
      open: async () => ({ put: async () => { putCount += 1; } })
    },
    fetch: async () => response,
    Promise
  };
  vm.runInNewContext(source, context);
  let responsePromise;
  handler({
    request: { method: 'GET', url: requestUrl, mode: 'cors' },
    respondWith(promise) { responsePromise = promise; },
    waitUntil(promise) { background.push(promise); }
  });
  await responsePromise;
  await Promise.all(background);
  return putCount;
}

test('service worker does not cache private responses', async () => {
  assert.equal(await dispatchStaticFetch('private, max-age=60'), 0);
});

test('service worker does not cache no-store responses', async () => {
  assert.equal(await dispatchStaticFetch('no-store'), 0);
});

test('service worker caches successful public same-origin responses', async () => {
  assert.equal(await dispatchStaticFetch('public, max-age=60'), 1);
});

test('service worker does not cache opaque responses', async () => {
  assert.equal(await dispatchStaticFetch('public, max-age=60', 'opaque'), 0);
});


test('service worker bypasses authenticated API routes entirely', async () => {
  let handler;
  let respondWithCalled = false;
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: { match: async () => undefined },
    fetch: async () => { throw new Error('API route must not be fetched by cache handler'); },
    Promise
  };
  vm.runInNewContext(source, context);
  handler({
    request: { method: 'GET', url: 'https://denza.example/api/media/private-job', mode: 'cors' },
    respondWith() { respondWithCalled = true; }
  });
  assert.equal(respondWithCalled, false);
});


test('service worker leaves non-GET requests untouched', () => {
  let handler;
  let respondWithCalled = false;
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    Promise
  };
  vm.runInNewContext(source, context);
  handler({
    request: { method: 'POST', url: 'https://denza.example/assets/upload', mode: 'cors' },
    respondWith() { respondWithCalled = true; }
  });
  assert.equal(respondWithCalled, false);
});


test('service worker leaves cross-origin requests untouched', () => {
  let handler;
  let respondWithCalled = false;
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    Promise
  };
  vm.runInNewContext(source, context);
  handler({
    request: { method: 'GET', url: 'https://cdn.example/assets/library.js', mode: 'cors' },
    respondWith() { respondWithCalled = true; }
  });
  assert.equal(respondWithCalled, false);
});


test('service worker serves cached app shell when network navigation fails', async () => {
  let handler;
  const cachedPage = { cached: true };
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: { match: async () => cachedPage },
    fetch: async () => { throw new Error('offline'); },
    Promise
  };
  vm.runInNewContext(source, context);
  let responsePromise;
  handler({
    request: { method: 'GET', url: 'https://denza.example/dashboard', mode: 'navigate' },
    respondWith(promise) { responsePromise = promise; }
  });
  assert.equal(await responsePromise, cachedPage);
});


test('service worker refreshes live data before falling back to its cached snapshot', async () => {
  let handler;
  const cachedSnapshot = { cached: 'snapshot' };
  let networkCalls = 0;
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: { match: async () => cachedSnapshot },
    fetch: async () => { networkCalls += 1; throw new Error('offline'); },
    Promise
  };
  vm.runInNewContext(source, context);
  let responsePromise;
  handler({
    request: { method: 'GET', url: 'https://denza.example/data/jobs.json', mode: 'cors' },
    respondWith(promise) { responsePromise = promise; }
  });
  assert.equal(await responsePromise, cachedSnapshot);
  assert.equal(networkCalls, 1);
});


test('service worker returns the fresh network response when navigation succeeds', async () => {
  let handler;
  const freshPage = { fresh: true };
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: { match: async () => ({ stale: true }) },
    fetch: async () => freshPage,
    Promise
  };
  vm.runInNewContext(source, context);
  let responsePromise;
  handler({
    request: { method: 'GET', url: 'https://denza.example/dashboard', mode: 'navigate' },
    respondWith(promise) { responsePromise = promise; }
  });
  assert.equal(await responsePromise, freshPage);
});


test('service worker applies private and no-store directives case-insensitively', async () => {
  assert.equal(await dispatchStaticFetch('PrIvAtE, max-age=60'), 0);
  assert.equal(await dispatchStaticFetch('max-age=0, No-StOrE'), 0);
});


test('service worker does not cache unsuccessful HTTP responses', async () => {
  let handler;
  let putCount = 0;
  const response = {
    ok: false,
    type: 'basic',
    headers: { get: () => 'public, max-age=60' },
    clone() { return this; }
  };
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: {
      match: async () => undefined,
      open: async () => ({ put: async () => { putCount += 1; } })
    },
    fetch: async () => response,
    Promise
  };
  vm.runInNewContext(source, context);
  let responsePromise;
  handler({
    request: { method: 'GET', url: 'https://denza.example/assets/failure.png', mode: 'cors' },
    respondWith(promise) { responsePromise = promise; }
  });
  await responsePromise;
  await Promise.resolve();
  assert.equal(putCount, 0);
});


test('service worker does not cache responses requiring revalidation', async () => {
  assert.equal(await dispatchStaticFetch('no-cache'), 0);
  assert.equal(await dispatchStaticFetch('public, max-age=0'), 0);
});


test('service worker leaves unknown dynamic routes outside the cache strategy', () => {
  let handler;
  let respondWithCalled = false;
  let fetchCalled = false;
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    fetch: async () => { fetchCalled = true; },
    Promise
  };
  vm.runInNewContext(source, context);
  handler({
    request: { method: 'GET', url: 'https://denza.example/account/settings', mode: 'cors' },
    respondWith() { respondWithCalled = true; }
  });
  assert.equal(respondWithCalled, false);
  assert.equal(fetchCalled, false);
});

test('service worker caches static assets but not JSON data by default', async () => {
  assert.equal(await dispatchStaticFetch('public, max-age=60'), 1);
  let handler;
  let respondWithCalled = false;
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    Promise
  };
  vm.runInNewContext(source, context);
  handler({
    request: { method: 'GET', url: 'https://denza.example/assets/account.json', mode: 'cors' },
    respondWith() { respondWithCalled = true; }
  });
  assert.equal(respondWithCalled, false);
});


test('service worker activation deletes obsolete cache versions', async () => {
  let handler;
  const deleted = [];
  const context = {
    self: {
      addEventListener(name, callback) { if (name === 'activate') handler = callback; },
      clients: { claim: async () => {} }
    },
    caches: {
      keys: async () => ['denza-shell-v5-live-shell', 'denza-shell-v6-static-only', 'other-cache'],
      delete: async (key) => { deleted.push(key); return true; }
    },
    Promise
  };
  vm.runInNewContext(source, context);
  let waitPromise;
  handler({ waitUntil(promise) { waitPromise = promise; } });
  await waitPromise;
  assert.deepEqual(deleted, ['denza-shell-v5-live-shell']);
});

test('service worker installation precaches the declared app shell', async () => {
  let handler;
  let precached = null;
  const context = {
    self: {
      addEventListener(name, callback) { if (name === 'install') handler = callback; },
      skipWaiting() {}
    },
    caches: {
      open: async (name) => ({
        addAll: async (assets) => { precached = { name, assets }; }
      })
    },
    Promise
  };
  vm.runInNewContext(source, context);
  let waitPromise;
  handler({ waitUntil(promise) { waitPromise = promise; } });
  await waitPromise;
  assert.equal(precached.name, 'denza-shell-v6-static-only');
  assert.ok(precached.assets.includes('./app.js'));
  assert.ok(precached.assets.includes('./styles.css'));
  assert.ok(precached.assets.includes('./'));
});

test('service worker claims clients after obsolete cache cleanup', async () => {
  let handler;
  let claimed = false;
  let cleaned = false;
  const context = {
    self: {
      addEventListener(name, callback) { if (name === 'activate') handler = callback; },
      clients: { claim: async () => { assert.equal(cleaned, true); claimed = true; } }
    },
    caches: {
      keys: async () => ['old-cache', 'denza-shell-v5-live-shell', 'denza-shell-v6-static-only'],
      delete: async (key) => { if (key === 'denza-shell-v5-live-shell') cleaned = true; return true; }
    },
    Promise
  };
  vm.runInNewContext(source, context);
  let waitPromise;
  handler({ waitUntil(promise) { waitPromise = promise; } });
  await waitPromise;
  assert.equal(claimed, true);
});


test('service worker serves a cached static asset without a network request', async () => {
  let handler;
  let networkCalls = 0;
  const cachedAsset = { cached: 'icon' };
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: { match: async () => cachedAsset },
    fetch: async () => { networkCalls += 1; return {}; },
    Promise
  };
  vm.runInNewContext(source, context);
  let responsePromise;
  handler({
    request: { method: 'GET', url: 'https://denza.example/assets/icon.png', mode: 'cors' },
    respondWith(promise) { responsePromise = promise; }
  });
  assert.equal(await responsePromise, cachedAsset);
  assert.equal(networkCalls, 0);
});

test('service worker fetches and stores a cache miss for a static asset', async () => {
  let handler;
  let storedRequest;
  let storedResponse;
  const networkResponse = {
    ok: true,
    type: 'basic',
    headers: { get: () => 'public, max-age=3600' },
    clone() { return { cloned: true }; }
  };
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: {
      match: async () => undefined,
      open: async () => ({
        put: async (request, response) => { storedRequest = request; storedResponse = response; }
      })
    },
    fetch: async () => networkResponse,
    Promise
  };
  vm.runInNewContext(source, context);
  let responsePromise;
  const request = { method: 'GET', url: 'https://denza.example/assets/icon.png', mode: 'cors' };
  const background = [];
  handler({ request, respondWith(promise) { responsePromise = promise; }, waitUntil(promise) { background.push(promise); } });
  assert.equal(await responsePromise, networkResponse);
  await Promise.all(background);
  assert.equal(storedRequest, request);
  assert.deepEqual(storedResponse, { cloned: true });
});

test('service worker calls skipWaiting during installation', async () => {
  let handler;
  let skipped = false;
  const context = {
    self: {
      addEventListener(name, callback) { if (name === 'install') handler = callback; },
      skipWaiting() { skipped = true; }
    },
    caches: { open: async () => ({ addAll: async () => {} }) },
    Promise
  };
  vm.runInNewContext(source, context);
  let waitPromise;
  handler({ waitUntil(promise) { waitPromise = promise; } });
  await waitPromise;
  assert.equal(skipped, true);
});

test('service worker preserves its current cache during activation', async () => {
  let handler;
  const deleted = [];
  const context = {
    self: {
      addEventListener(name, callback) { if (name === 'activate') handler = callback; },
      clients: { claim: async () => {} }
    },
    caches: {
      keys: async () => ['denza-shell-v6-static-only'],
      delete: async (key) => { deleted.push(key); }
    },
    Promise
  };
  vm.runInNewContext(source, context);
  let waitPromise;
  handler({ waitUntil(promise) { waitPromise = promise; } });
  await waitPromise;
  assert.deepEqual(deleted, []);
});

test('service worker caches static assets when cache-control is absent', async () => {
  assert.equal(await dispatchStaticFetch(null), 1);
});

test('service worker rejects cache-control no-cache and zero max-age variants', async () => {
  for (const header of ['no-cache', 'max-age=0', 'public, max-age = 0', 'NO-CACHE, public']) {
    assert.equal(await dispatchStaticFetch(header), 0, 'should not cache: ' + header);
  }
});


test('service worker avoids must-revalidate and proxy-revalidate responses', async () => {
  assert.equal(await dispatchStaticFetch('public, must-revalidate'), 0);
  assert.equal(await dispatchStaticFetch('public, proxy-revalidate'), 0);
  assert.equal(await dispatchStaticFetch('PUBLIC, MUST-REVALIDATE'), 0);
});


test('service worker does not cache responses with Vary star', async () => {
  assert.equal(await dispatchStaticFetch('public, max-age=60', 'basic', '*'), 0);
});

test('service worker does not cache responses varying by authorization or cookie', async () => {
  assert.equal(await dispatchStaticFetch('public, max-age=60', 'basic', 'Authorization'), 0);
  assert.equal(await dispatchStaticFetch('public, max-age=60', 'basic', 'Cookie'), 0);
  assert.equal(await dispatchStaticFetch('public, max-age=60', 'basic', 'Accept-Encoding'), 1);
});


test('service worker falls back to the cached root shell for uncached offline routes', async () => {
  let handler;
  const rootShell = { root: true };
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: { match: async (request) => request === './' ? rootShell : undefined },
    fetch: async () => { throw new Error('offline'); },
    Response,
    Promise
  };
  vm.runInNewContext(source, context);
  let responsePromise;
  handler({
    request: { method: 'GET', url: 'https://denza.example/creator/dashboard', mode: 'navigate' },
    respondWith(promise) { responsePromise = promise; }
  });
  assert.equal(await responsePromise, rootShell);
});

test('service worker returns a network error for uncached offline data requests', async () => {
  let handler;
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    caches: { match: async () => undefined },
    fetch: async () => { throw new Error('offline'); },
    Response,
    Promise
  };
  vm.runInNewContext(source, context);
  let responsePromise;
  handler({
    request: { method: 'GET', url: 'https://denza.example/data/fresh.json', mode: 'cors' },
    respondWith(promise) { responsePromise = promise; }
  });
  const response = await responsePromise;
  assert.equal(response.type, 'error');
});


test('service worker bypasses requests carrying authorization, cookies, or byte ranges', () => {
  for (const headerName of ['authorization', 'cookie', 'range']) {
    let handler;
    let respondWithCalled = false;
    const context = {
      self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
      location: { origin: 'https://denza.example' },
      URL,
      Promise
    };
    vm.runInNewContext(source, context);
    handler({
      request: {
        method: 'GET',
        url: 'https://denza.example/assets/video.mp4',
        mode: 'cors',
        headers: { has: (name) => name.toLowerCase() === headerName }
      },
      respondWith() { respondWithCalled = true; }
    });
    assert.equal(respondWithCalled, false, 'must bypass ' + headerName);
  }
});


test('service worker caches supported font and uppercase image extensions', async () => {
  assert.equal(await dispatchStaticFetch('public, max-age=60', 'basic', '', 'https://denza.example/fonts/ui.woff2'), 1);
  assert.equal(await dispatchStaticFetch('public, max-age=60', 'basic', '', 'https://denza.example/assets/cover.PNG'), 1);
});

test('service worker leaves HTML routes outside static asset caching', async () => {
  let handler;
  let respondWithCalled = false;
  const context = {
    self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
    location: { origin: 'https://denza.example' },
    URL,
    Promise
  };
  vm.runInNewContext(source, context);
  handler({
    request: { method: 'GET', url: 'https://denza.example/account/index.html', mode: 'cors' },
    respondWith() { respondWithCalled = true; }
  });
  assert.equal(respondWithCalled, false);
});

test('service worker does not cache SVG data responses with private directives', async () => {
  assert.equal(await dispatchStaticFetch('private, max-age=3600', 'basic', '', 'https://denza.example/assets/logo.svg'), 0);
});


test('service worker never caches partial-content responses', async () => {
  assert.equal(await dispatchStaticFetch('public, max-age=3600', 'basic', '', 'https://denza.example/assets/clip.png', 206), 0);
});

test('service worker caches static assets with query strings by pathname', async () => {
  assert.equal(await dispatchStaticFetch('public, max-age=3600', 'basic', '', 'https://denza.example/assets/icon.svg?v=12'), 1);
});

test('service worker does not cache unsupported executable or document extensions', async () => {
  for (const path of ['/assets/data.json', '/account/page.html', '/downloads/archive.zip']) {
    let handler;
    let responded = false;
    const context = {
      self: { addEventListener(name, callback) { if (name === 'fetch') handler = callback; } },
      location: { origin: 'https://denza.example' },
      URL,
      Promise
    };
    vm.runInNewContext(source, context);
    handler({
      request: { method: 'GET', url: 'https://denza.example' + path, mode: 'cors' },
      respondWith() { responded = true; }
    });
    assert.equal(responded, false, 'should bypass ' + path);
  }
});
