// Renders a motion timeline to transparent PNG frames with headless Chrome.
//   node scripts/motion/render.js work/<clip>/timeline.json work/<clip>/overlay [--from 0 --to 10 --step 1]
// Frames are written as f_00000.png ... at the timeline's fps.
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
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
    args: ['--allow-file-access-from-files', '--hide-scrollbars', '--force-device-scale-factor=1'] });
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
