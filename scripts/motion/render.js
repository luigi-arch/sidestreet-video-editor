// Renders a motion timeline to transparent PNG frames with headless Chrome.
//   node scripts/motion/render.js work/<clip>/timeline.json work/<clip>/overlay [--from 0 --to 10 --step 1]
// Frames are written as f_00000.png ... at the timeline's fps.
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

// Find a Chrome/Chromium on a Mac or on Linux (cloud sessions). Override with CHROME_PATH.
function findChrome() {
  const { execSync } = require('child_process');
  const os = require('os');
  const cands = [process.env.CHROME_PATH,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium'];
  // headless Chrome installed by scripts/cloud_setup.sh (npx @puppeteer/browsers install chrome-headless-shell)
  const cache = path.join(os.homedir(), '.cache', 'puppeteer');
  if (fs.existsSync(cache)) {
    const walk = (d, depth) => { if (depth > 5) return; for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const p = path.join(d, e.name);
      if (e.isDirectory()) walk(p, depth + 1); else if (/^(chrome-headless-shell|chrome)$/.test(e.name)) cands.push(p); } };
    try { walk(cache, 0); } catch (e) { /* ignore */ }
  }
  for (const bin of ['chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable', 'chrome']) {
    try { cands.push(execSync(`command -v ${bin}`, { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim()); } catch (e) { /* not found */ }
  }
  const hit = cands.find(c => c && fs.existsSync(c));
  if (!hit) throw new Error('No Chrome/Chromium found. Install Google Chrome (Mac) or run scripts/cloud_setup.sh (Linux), or set CHROME_PATH.');
  return hit;
}
const CHROME = findChrome();
const [tlPath, outDir] = process.argv.slice(2);
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? parseFloat(process.argv[i + 1]) : d; };

(async () => {
  const tl = JSON.parse(fs.readFileSync(tlPath, 'utf8'));
  const fps = tl.fps || 30;
  const from = arg('from', 0), to = arg('to', tl.duration), step = arg('step', 1);
  const workers = arg('workers', 6);
  fs.mkdirSync(outDir, { recursive: true });
  const engine = 'file://' + path.resolve(__dirname, 'engine.html');
  const tlDir = path.dirname(path.resolve(tlPath));
  // resolve image paths relative to the project root
  tl.layers.forEach(l => { if (l.src && !l.src.startsWith('file:')) l.src = 'file://' + path.resolve(__dirname, '../..', l.src); });

  const browser = await puppeteer.launch({ executablePath: CHROME, headless: true,
    args: ['--allow-file-access-from-files', '--hide-scrollbars', '--force-device-scale-factor=1']
      .concat(process.platform === 'linux' ? ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'] : []) });
  const frames = [];
  for (let f = Math.round(from * fps); f < Math.round(to * fps); f += step) frames.push(f);
  let next = 0, done = 0;
  const t0 = Date.now();
  async function worker() {
    const page = await browser.newPage();
    await page.setViewport({ width: 1080, height: 1920, deviceScaleFactor: 1 });
    await page.goto(engine, { waitUntil: 'networkidle0' });
    await page.evaluate(tl => window.build(tl), tl);
    await page.evaluate(() => window.ready());
    while (next < frames.length) {
      const f = frames[next++];
      // sample mid-frame: exact cut-point ties (t == t1) always resolve the same way as the blur
      await page.evaluate(t => window.seek(t), (f + 0.5) / fps);
      await page.screenshot({ path: path.join(outDir, `f_${String(f).padStart(5, '0')}.png`), omitBackground: true });
      if (++done % 150 === 0) process.stdout.write(`\r${done}/${frames.length} frames (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
    }
    await page.close();
  }
  await Promise.all(Array.from({ length: workers }, worker));
  await browser.close();
  console.log(`\nrendered ${frames.length} frames to ${outDir} in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
})().catch(e => { console.error(e); process.exit(1); });
