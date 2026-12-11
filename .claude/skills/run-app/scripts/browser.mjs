// Opens the app from a running stack in Chrome, the way a person would see it.
//
//   import { openApp } from '<browser_helper path>';
//   const app = await openApp('<stack directory>', { path: '/', width: 1280, height: 800 });
//   await app.page.getByRole('button', { name: 'Send' }).click();
//   await app.shot('after-send');
//   await app.savePrint('export');   // the last window.print(), as a PDF
//   await app.close();   // prints what went wrong behind the scenes
//
// `page` is a Playwright page. Requests the app makes to its usual backend address are sent to the
// stack's backend, and requests to any other machine are blocked and reported.

import { mkdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { chromium } from 'playwright-core';

// Where the app expects its backend during development. Keep in step with frontend/lib/api.ts.
const USUAL_BACKEND = 'http://localhost:8000';

export async function openApp(stackDirectory, options = {}) {
  const { path = '/', width = 1280, height = 800, headless = true, ...contextOptions } = options;
  const stack = JSON.parse(readFileSync(join(stackDirectory, 'stack.json'), 'utf8'));
  if (!stack.frontend) throw new Error('This stack has no frontend. Start one without --no-frontend.');
  const shots = join(stackDirectory, 'screenshots');
  mkdirSync(shots, { recursive: true });

  const browser = await chromium.launch({ channel: 'chrome', headless });
  const context = await browser.newContext({ viewport: { width, height }, ...contextOptions });
  const report = { consoleErrors: [], pageErrors: [], failedRequests: [], blockedRequests: [] };

  await context.route('**/*', (route) => {
    const url = route.request().url();
    const { origin, protocol } = new URL(url);
    if (!protocol.startsWith('http') || origin === stack.frontend || origin === stack.backend) return route.continue();
    if (origin === USUAL_BACKEND) return route.continue({ url: url.replace(USUAL_BACKEND, stack.backend) });
    report.blockedRequests.push(url);
    return route.abort();
  });

  // The development badge is not part of the product. A print dialog cannot be operated from a script, so
  // keep the page as it was when print was called.
  const prints = [];
  await context.exposeFunction('__keepPrint', (html) => void prints.push(html));
  await context.addInitScript(() => {
    const sheet = new CSSStyleSheet();
    sheet.replaceSync('nextjs-portal { display: none !important; }');
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
    window.print = () => window.__keepPrint(document.documentElement.outerHTML);
  });

  const page = await context.newPage();
  page.on('console', (message) => message.type() === 'error' && report.consoleErrors.push(message.text()));
  page.on('pageerror', (error) => report.pageErrors.push(error.message));
  page.on('response', (response) => {
    if (response.status() >= 400) report.failedRequests.push(`${response.status()} ${response.request().method()} ${response.url()}`);
  });
  await page.goto(new URL(path, stack.frontend).href, { waitUntil: 'load' });

  return {
    page,
    report,
    documents: join(stackDirectory, 'documents'),
    async shot(name, shotOptions = {}) {
      const file = join(shots, `${name}.png`);
      await page.screenshot({ path: file, ...shotOptions });
      console.log(`screenshot: ${file}`);
      return file;
    },
    async savePrint(name) {
      if (!prints.length) throw new Error('The page has not called print.');
      const printed = await context.newPage();
      await printed.route(stack.frontend + '/__print', (route) =>
        route.fulfill({ contentType: 'text/html', body: prints.at(-1).replace(/<script[\s\S]*?<\/script>/g, '') }));
      await printed.goto(stack.frontend + '/__print', { waitUntil: 'load' });
      const file = join(shots, `${name}.pdf`);
      await printed.pdf({ path: file, preferCSSPageSize: true, printBackground: true });
      await printed.close();
      console.log(`print: ${file}`);
      return file;
    },
    async close() {
      await browser.close();
      console.log(`browser report: ${JSON.stringify(report, null, 2)}`);
    },
  };
}
