const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { chromium } = require('playwright');

const ROOT = process.cwd();
const PORT = 4179;
const PROFILE_ID = 'browser_profile';

function reply(route, options) {
  const headers = Object.assign({ 'Access-Control-Allow-Origin': '*' }, options.headers || {});
  return route.fulfill(Object.assign({}, options, { headers }));
}

function encodeProfile(profile) {
  return Buffer.from(JSON.stringify(profile), 'utf8').toString('base64');
}

async function main() {
  let savedProfile = null;
  let dispatchPayload = null;
  let pageIds = [];
  const server = spawn('python', ['-m', 'http.server', String(PORT), '--directory', 'docs'], {
    cwd: ROOT,
    stdio: 'ignore',
  });
  let browser;

  try {
    await new Promise((resolve, reject) => {
      const started = Date.now();
      const poll = () => {
        fetch('http://127.0.0.1:' + PORT + '/').then(() => resolve()).catch(() => {
          if (Date.now() - started > 10000) reject(new Error('Static dashboard server did not start'));
          else setTimeout(poll, 100);
        });
      };
      poll();
    });

    browser = await chromium.launch({ headless: true });
    const context = await browser.newContext();
    await context.addInitScript(() => {
      localStorage.setItem('denza_settings_v1', JSON.stringify({
        repo: 'owner/denza-ai',
        branch: 'main',
        token: 'browser-test-token',
      }));
    });

    const githubWrites = [];
    await context.route('https://api.github.com/**', async route => {
      const request = route.request();
      if (request.method() === 'POST' || request.method() === 'PUT') {
        githubWrites.push({ method: request.method(), url: request.url() });
      }
      const url = new URL(request.url());
      const path = url.pathname;
      const method = request.method();

      if (method === 'OPTIONS') {
        return reply(route, { status: 204, headers: {
          'Access-Control-Allow-Methods': 'GET,POST,PUT,OPTIONS',
          'Access-Control-Allow-Headers': 'Authorization,Content-Type,Accept,X-GitHub-Api-Version',
        } });
      }
      if (method === 'GET' && path === '/repos/owner/denza-ai') {
        return reply(route, { status: 200, json: { full_name: 'owner/denza-ai' } });
      }
      if (method === 'GET' && path === '/repos/owner/denza-ai/contents/data/pages') {
        return reply(route, {
          status: 200,
          json: pageIds.map(name => ({ name, type: 'dir' })),
        });
      }
      if (method === 'GET' && path === '/repos/owner/denza-ai/contents/data/pages/' + PROFILE_ID + '/style.json') {
        if (!savedProfile) return reply(route, { status: 404, json: { message: 'Not Found' } });
        return reply(route, {
          status: 200,
          json: { sha: 'mock-style-sha', content: encodeProfile(savedProfile) },
        });
      }
      if (method === 'GET' && path.startsWith('/repos/owner/denza-ai/contents/')) {
        return reply(route, { status: 404, json: { message: 'Not Found' } });
      }
      if (method === 'PUT' && path === '/repos/owner/denza-ai/contents/data/pages/' + PROFILE_ID + '/style.json') {
        const body = request.postDataJSON();
        savedProfile = JSON.parse(Buffer.from(body.content, 'base64').toString('utf8'));
        if (!pageIds.includes(PROFILE_ID)) pageIds.push(PROFILE_ID);
        return reply(route, { status: 200, json: { content: { path: 'data/pages/' + PROFILE_ID + '/style.json' } } });
      }
      if (method === 'POST' && path === '/repos/owner/denza-ai/actions/workflows/autopilot.yml/dispatches') {
        dispatchPayload = request.postDataJSON();
        return reply(route, { status: 204, body: '' });
      }
      if (method === 'GET' && path === '/repos/owner/denza-ai/actions/runs') {
        return reply(route, { status: 200, json: { workflow_runs: [] } });
      }
      return reply(route, { status: 404, json: { message: 'Mock endpoint not found: ' + method + ' ' + path } });
    });

    const page = await context.newPage();
    await page.goto('http://127.0.0.1:' + PORT + '/');
    await page.waitForFunction(() => document.querySelector('#conn-label')?.textContent !== 'Demo mode');

    // Save a new profile through the real dashboard UI and mocked GitHub Contents API.
    await page.locator('.tab-btn[data-tab="brain"]').click();
    await page.locator('#page-profile-new').click();
    await page.locator('#page-profile-id').fill(PROFILE_ID);
    await page.locator('#pp-brand-name').fill('Browser Test Brand');
    await page.locator('#pp-caption-footer').fill('Follow for verified updates');
    await page.locator('#page-profile-save').click();
    await page.getByText('Saved: data/pages/' + PROFILE_ID + '/style.json').waitFor();
    assert.equal(savedProfile.brand_name, 'Browser Test Brand');
    assert.equal(savedProfile.caption_footer, 'Follow for verified updates');
    assert.equal(await page.locator('#run-page-id').inputValue(), PROFILE_ID);

    // Reload the page: profile must be fetched from the mocked repository and restored.
    await page.reload();
    await page.locator('.tab-btn[data-tab="brain"]').click();
    await page.locator('#page-profile-select').selectOption(PROFILE_ID);
    await page.waitForFunction(() => document.querySelector('#page-profile-select')?.value === 'browser_profile');
    assert.equal(await page.locator('#pp-brand-name').inputValue(), 'Browser Test Brand');
    assert.equal(await page.locator('#run-page-id').inputValue(), PROFILE_ID);

    // Dispatch a cloud run and assert the selected page ID reaches workflow_dispatch.
    await page.locator('.tab-btn[data-tab="run"]').click();
    await page.locator('#run-topic').fill('Browser integration test topic');
    await page.locator('#run-page-id').selectOption(PROFILE_ID);
    await page.locator('#run-submit-btn').click();
    await page.waitForFunction(() => document.querySelector('#run-feedback')?.textContent.includes('Workflow dispatch ho gaya'));
    assert.equal(dispatchPayload.inputs.page_id, PROFILE_ID);
    assert.equal(dispatchPayload.inputs.topic, 'Browser integration test topic');

    // Public source-video disclosure must be explicitly accepted before any GitHub write.
    const writesBeforePrivacyCheck = githubWrites.length;
    await page.locator('.tab-btn[data-tab="clips"]').click();
    assert.equal(await page.locator('#clips-public-consent').isChecked(), false);
    await page.locator('#clips-video-url').fill('https://github.com/owner/denza-ai/releases/download/v1/source.mp4');
    await page.locator('#clips-run-btn').click();
    await page.waitForFunction(() => document.querySelector('#clips-feedback')?.textContent.includes('public GitHub Release') || document.querySelector('#clips-feedback')?.textContent.includes('GitHub Release asset'));
    assert.equal(githubWrites.length, writesBeforePrivacyCheck, 'privacy gate must block all GitHub writes before consent');

    console.log('PASS: profile save/reload/dispatch + public source-video consent gate blocks upload/queue without consent');
  } finally {
    if (browser) await browser.close();
    server.kill();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
