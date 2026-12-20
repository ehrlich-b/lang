#!/usr/bin/env node
// Real browser contract: run after web/build_compiler.sh; no mocked compiler.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = fileURLToPath(new URL('..', import.meta.url));
const web = path.join(root, 'web');
const expected = await fs.readFile(path.join(root, 'test/pnode_dump.expected'), 'utf8');
const evidence = process.env.LAB_EVIDENCE_DIR;
if (evidence) await fs.mkdir(evidence, { recursive: true });
const server = http.createServer(async (req, res) => {
  try {
    const pathname = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname);
    const filename = path.resolve(web, `.${pathname}`);
    if (!filename.startsWith(`${web}${path.sep}`)) throw new Error('invalid path');
    const data = await fs.readFile(filename);
    const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm' };
    res.writeHead(200, { 'Content-Type': types[path.extname(filename)] || 'text/plain' });
    res.end(data);
  } catch {
    res.writeHead(404);
    res.end();
  }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
let browser;
const receipt = { checks: [] };
try {
  browser = await chromium.launch({
    headless: true,
    executablePath: process.env.CHROMIUM_PATH || undefined,
    args: ['--disable-gpu', '--no-sandbox'],
  });
  // Selected text must stay readable: the textarea lies over the colored copy of its text.
  const ink = async page => {
    const shot = (await page.locator('#custom-source').screenshot()).toString('base64');
    return page.evaluate(async data => {
      const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
      const canvas = new OffscreenCanvas(image.width, image.height), context = canvas.getContext('2d');
      context.drawImage(image, 0, 0);
      const { data: p } = context.getImageData(60, 8, image.width - 80, 28);
      let bright = 0;
      for (let i = 0; i < p.length; i += 4) if (Math.min(p[i], p[i + 1], p[i + 2]) > 150) bright++;
      return bright;
    }, shot);
  };
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  page.setDefaultTimeout(120000);
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${server.address().port}/lab.html`);
  await page.waitForFunction(() => !document.getElementById('compile').disabled);
  // Count actual compiler calls and preserve module identity across reruns.
  await page.evaluate(() => {
    window.readerBuilds = 0;
    const original = window.runLangCompiler;
    window.runLangCompiler = (...args) => {
      if (args[1][0] === 'reader.lang') window.readerBuilds++;
      return original(...args);
    };
  });
  const text = selector => page.locator(selector).textContent();
  const build = async expectedStatus => {
    await page.locator('#compile').click();
    await page.waitForFunction(() => !document.getElementById('compile').disabled);
    assert.match(await text('#status'), expectedStatus, await text('#output'));
  };
  const downloadText = selector => page.locator(selector).evaluate(async anchor => (await fetch(anchor.href)).text());

  const starterText = await page.locator('#reader').inputValue();
  await build(/ran/);
  assert.match(await text('#output'), /main\(\) → 42/);
  assert.equal(await page.locator('#reader-diagnostics').isVisible(), false);
  receipt.checks.push('starter output stays compact with no diagnostics');
  const plain = await ink(page);
  await page.locator('#custom-source').selectText();
  const selected = await ink(page);
  assert(plain > 100 && selected > plain / 2, `Selected text is hidden: ${selected} of ${plain} bright pixels are left.`);
  receipt.checks.push('selected program text stays readable');

  await page.selectOption('#preset', 'tree');
  const originalReader = await page.locator('#reader').inputValue();
  await build(/ran/);
  assert.equal(await text('#reader-stderr'), expected);
  assert.match(await text('#output'), /main\(\) → 32/);
  const ast = await downloadText('#download-ast');
  assert.match(ast, /^\(program\n/);
  assert.match(ast, /\(number 32\)/);
  assert.doesNotMatch(ast, /capture|marker|list @/);
  await page.evaluate(() => { window.savedReader = cachedReaderProgram; });
  const builds = await page.evaluate(() => window.readerBuilds);
  receipt.tree = expected;
  receipt.checks.push('browser stderr equals pnode_dump.expected; AST download contains only lowered AST');

  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 });
    assert.equal(await page.locator('#reader-diagnostics').evaluate(el => el.open), true);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    if (evidence) await page.screenshot({ path: path.join(evidence, `tree-${width}.png`), fullPage: true });
    await page.locator('#reader-diagnostics summary').click();
    assert.equal(await page.locator('#reader-stderr').isVisible(), false);
    await page.locator('#reader-diagnostics summary').click();
    assert.equal(await page.locator('#reader-stderr').isVisible(), true);
  }
  receipt.checks.push('1280px and 390px layouts have no page overflow and tree collapses/reopens');

  await page.locator('#custom-source').fill('10:42');
  await build(/ran/);
  assert.match(await text('#reader-stderr'), /number "42" @3:5/);
  assert.match(await text('#output'), /main\(\) → 42/);
  assert.equal(await page.evaluate(() => window.readerBuilds), builds);
  assert.equal(await page.evaluate(() => window.savedReader === cachedReaderProgram), true);
  receipt.checks.push('source-only edit changes tree and program value while reusing the identical reader Wasm');

  const editedReader = originalReader.replace("left:number ':' right:number", "left:number '+' right:number").replaceAll('right', 'result');
  await page.locator('#reader').fill(editedReader);
  await page.locator('#custom-source').fill('10+43');
  await build(/ran/);
  assert.match(await text('#reader-stderr'), /marker "\+" @2:3/);
  assert.match(await text('#reader-stderr'), /capture "result" @3:5/);
  assert.match(await text('#output'), /main\(\) → 43/);
  assert.equal(await page.evaluate(() => window.readerBuilds), builds + 1);
  receipt.editedTree = await text('#reader-stderr');
  if (evidence) await page.screenshot({ path: path.join(evidence, 'tree-edited-390.png'), fullPage: true });
  receipt.checks.push('literal and capture edit rebuilds reader and changes visible tree; generated program returns 43');

  await page.locator('#custom-source').fill('10:43');
  await build(/reader run failed/);
  assert.match(await text('#output'), /source.read:1:3: expected/);
  assert.equal(await page.locator('#download-ast').isVisible(), false);
  assert.equal(await page.locator('#download-program').isVisible(), false);
  assert.doesNotMatch(await text('#reader-stderr'), /capture "result"/);
  receipt.checks.push('failed parse retains location, clears stale tree and program downloads');

  await page.locator('#reader').fill(originalReader.replace('ast_number(right.text)', 'ast_call0("missing_tree_function")'));
  await page.locator('#custom-source').fill('10:32');
  await build(/AST compile failed/);
  assert.equal(await text('#reader-stderr'), expected);
  assert.match(await text('#output'), /source.read:1:4: error: unknown function/);
  assert.equal(await page.locator('#custom-source').evaluate(el => el === document.activeElement), true);
  assert.equal(await page.locator('#custom-source').evaluate(el => el.value.slice(el.selectionStart, el.selectionEnd)), '32');
  receipt.checks.push('later compiler failure preserves successful reader stderr and focuses the source span');

  // Diagnostics are arbitrary text, not just trees; never interpret them as HTML.
  await page.locator('#reader').fill(originalReader.replace('pnode_dump(tree);', 'eprintln("<b>reader note</b>");'));
  await build(/ran/);
  assert.equal(await text('#reader-stderr'), '<b>reader note</b>\n');
  assert.equal(await page.locator('#reader-stderr b').count(), 0);
  receipt.checks.push('successful arbitrary reader stderr is retained as plain text');

  // An answer must never look current once anything it came from has changed.
  const idle = () => page.waitForFunction(() => !document.getElementById('compile').disabled);
  const isOld = () => page.locator('#stale').isVisible();
  for (const id of ['reader', 'custom-source', 'runtime']) {
    await page.selectOption('#preset', 'tiny');
    await idle();
    assert.match(await text('#output'), /main\(\) → 42/, 'choosing an example runs it');
    assert.equal(await isOld(), false);
    if (id === 'runtime') await page.locator('#runtime-label').click();
    await page.locator(`#${id}`).press('Control+End');
    await page.locator(`#${id}`).press('Space');
    assert.equal(await isOld(), true, `${id} edit left the answer looking current`);
    assert.equal(await text('#status'), 'out of date');
    await page.locator('#again').click();
    await idle();
    assert.equal(await isOld(), false);
    assert.match(await text('#status'), /ran/);
    await page.locator('#reset-example').click();
    await idle();
    assert.equal(await page.locator('#reset-example').isVisible(), false);
  }
  receipt.checks.push('editing the language, program or helper code marks the answer out of date until it runs again');

  const answers = { workspace: ['42', '7'], starter: ['42', '7'], tree: ['32', '7'], calc: ['7', '9'], c: ['42', '81'], forth: ['42', '54'], minilisp: ['42', '54'], minipy: ['42', '81'], flow: ['42', '54'] };
  for (const [name, [given, changed]] of Object.entries(answers)) {
    await page.selectOption('#preset', name);
    await idle();
    if (name === 'tree') { await page.locator('#reset-example').click(); await idle(); }
    if (name === 'workspace') { await page.locator('#reader').fill(starterText); await page.locator('#custom-source').fill('answer 42'); await build(/ran/); }
    assert.equal(await page.locator('#output .answer').textContent(), given, name);
    const before = await page.locator('#reader').inputValue();
    await page.locator('#try').click();
    await idle();
    assert.equal(await page.locator('#output .answer').textContent(), changed, name);
    assert.equal(await page.locator('#try').isVisible(), false);
    await page.locator('#reset-example').click();
    await idle();
    assert.equal(await page.locator('#output .answer').textContent(), given, name);
    assert.equal(await page.locator('#reader').inputValue(), before);
  }
  receipt.checks.push('every example, its suggested change and the way back give the right answer');

  // Work written under "My language" has no original to go back to.
  await page.selectOption('#preset', 'workspace');
  await idle();
  await page.locator('#reader').fill(starterText.replace("'answer'", "'mine'"));
  assert.equal(await page.locator('#reset-example').isVisible(), false);
  await page.locator('#reader').fill(starterText);

  // A run nobody asked for marks a mistake but leaves the keyboard alone.
  await page.locator('#preset').focus();
  await page.selectOption('#preset', 'c-error');
  await idle();
  assert.equal(await page.locator('#custom-source').evaluate(el => el.codeColors.copy.querySelector('.err').textContent), '++');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'preset');
  assert.equal(await text('#verdict'), "The language couldn't read this program.");
  // The colored copy must sit exactly on the text being edited, scrolled or not.
  for (const id of ['reader', 'custom-source']) {
    for (const [down, across] of [[0, 0], [200, 60], [9000, 0], [1e6, 1e6]]) {
      const same = await page.locator(`#${id}`).evaluate(async (el, [down, across]) => {
        el.scrollTop = down; el.scrollLeft = across;
        await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
        const { copy, numbers, first, last } = el.codeColors, a = getComputedStyle(el), b = getComputedStyle(copy);
        const moved = new DOMMatrix(b.transform), height = parseFloat(a.lineHeight), lines = el.value.split('\n');
        return copy.textContent === `${lines.slice(first, last).join('\n')}\n` && numbers.textContent.split('\n')[0] === String(first + 1)
          && ['fontFamily', 'fontSize', 'lineHeight', 'paddingTop', 'paddingLeft', 'tabSize', 'whiteSpace', 'letterSpacing'].every(key => a[key] === b[key])
          && moved.e === -el.scrollLeft && Math.abs(moved.f - (first * height - el.scrollTop)) < 0.1
          && first * height <= el.scrollTop && last >= Math.min(lines.length, Math.ceil((el.scrollTop + el.clientHeight) / height));
      }, [down, across]);
      assert.equal(same, true, `${id} colors drifted from its text`);
    }
  }
  receipt.checks.push('a mistake is marked in place without stealing focus, and colors line up with the text');

  await page.selectOption('#preset', 'starter');
  assert.equal(await page.locator('#reader-diagnostics').isVisible(), false);
  await build(/ran/);
  assert.equal(await page.locator('#reader-diagnostics').isVisible(), false);
  assert.deepEqual(errors, []);
  receipt.checks.push('preset changes and subsequent runs do not retain stale diagnostics; no browser errors');
  if (evidence) await fs.writeFile(path.join(evidence, 'lab-tree.json'), `${JSON.stringify(receipt, null, 2)}\n`);
  console.log(`PASS lab_tree_browser: ${receipt.checks.join('; ')}`);
} finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.close(resolve));
}
