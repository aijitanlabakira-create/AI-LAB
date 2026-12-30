// episode.json から、画面・字幕・サムネイルの PNG を書き出す。
// 使い方: node render.js <エピソードのフォルダー>
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');

const dir = path.resolve(process.argv[2]);
const ep = JSON.parse(fs.readFileSync(path.join(dir, 'episode.json'), 'utf8'));
const out = path.join(dir, 'build', 'frames');
fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out, { recursive: true });

const font = (w, f) => `@font-face{font-family:Zen;font-weight:${w};src:url(data:font/ttf;base64,${fs.readFileSync(path.join(__dirname, '../assets/fonts', f)).toString('base64')})}`;
const FONTS = font(700, 'ZenKakuGothicNew_700Bold.ttf') + font(900, 'ZenKakuGothicNew_900Black.ttf');
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const rich = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, '<em>$1</em>').replace(/\n/g, '<br>');

const CSS = `${FONTS}*{box-sizing:border-box;margin:0}body{width:1920px;height:1080px;font-family:Zen;font-weight:700;color:#1c2338;overflow:hidden}
em{font-style:normal;color:#c2410c}
.bg{position:absolute;inset:0;background:#e9e4d8}
.bg:after{content:"";position:absolute;right:0;top:0;width:640px;height:100%;background:#1f6b62}
.brand{position:absolute;left:70px;top:44px;font-size:30px;color:#1f6b62;font-weight:900}
.src{position:absolute;left:70px;top:850px;width:1180px;font-size:24px;color:#5d6377}
.panel{position:absolute;left:70px;top:112px;width:1180px;height:720px;display:flex;flex-direction:column;justify-content:center;gap:34px}
h1{font-size:104px;line-height:1.28;font-weight:900}h2{font-size:58px;line-height:1.35;font-weight:900}
.big{font-size:250px;line-height:1;font-weight:900;color:#c2410c}.big small{font-size:100px}
.note{font-size:40px;line-height:1.55}
.hide{visibility:hidden}
.row{display:flex;align-items:center;gap:32px;background:#fff;border-radius:18px;padding:28px 36px;font-size:46px;line-height:1.35}
.row b{flex:none;width:76px;height:76px;border-radius:50%;background:#1f6b62;color:#fff;display:grid;place-items:center;font-weight:900}
.row span small{display:block;font-size:32px;color:#5d6377}
.bar{display:grid;grid-template-columns:400px 1fr;align-items:center;gap:26px;font-size:38px}
.bar i{display:block;height:88px;border-radius:10px;background:#a9b0c2}.bar.top i{background:#c2410c}
.bar p{display:flex;align-items:center;gap:20px;font-size:48px;font-weight:900}
.prompt{background:#1c2338;color:#f4f1e8;border-radius:20px;padding:46px 52px;font-size:44px;line-height:1.7}.prompt em{color:#ffc46b}`;

const vis = (i, n) => (i < n ? '' : ' hide');
const VISUALS = {
  title: (v) => `<h1>${rich(v.title)}</h1>${v.note ? `<p class="note">${rich(v.note)}</p>` : ''}`,
  stat: (v, n) => `<h2>${rich(v.title)}</h2><div class="big${vis(0, n)}">${esc(v.value)}<small>${esc(v.unit)}</small></div><p class="note${vis(0, n)}">${rich(v.note)}</p>`,
  list: (v, n) => `<h2>${rich(v.title)}</h2>${v.items.map((t, i) => `<div class="row${vis(i, n)}"><b>${i + 1}</b><span>${rich(t.text)}${t.note ? `<small>${rich(t.note)}</small>` : ''}</span></div>`).join('')}`,
  bars: (v, n) => `<h2>${rich(v.title)}</h2>${v.items.map((t, i) => `<div class="bar ${t.top ? 'top' : ''}${vis(i, n)}"><span>${rich(t.label)}</span><p><i style="width:${t.value * 6}px"></i>${esc(t.show)}</p></div>`).join('')}`,
  prompt: (v) => `<h2>${rich(v.title)}</h2><div class="prompt">${rich(v.text)}</div>`,
};
const page = (body, extra = '') => `<!doctype html><meta charset="utf-8"><style>${CSS}${extra}</style>${body}`;

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  const shot = async (html, file, opt = {}) => {
    await p.setContent(html); await p.evaluate(() => document.fonts.ready);
    const over = await p.evaluate(() => [...document.querySelectorAll('.panel,.sub')].some((e) => e.scrollHeight > e.clientHeight + 2 || e.scrollWidth > e.clientWidth + 2));
    if (over) { console.error(`文字があふれています: ${file}`); process.exitCode = 2; }
    await p.screenshot({ path: path.join(out, file), ...opt });
  };
  for (const [si, s] of ep.scenes.entries()) {
    const states = [...new Set(s.lines.map((l) => l.reveal ?? 99))];
    for (const n of states) await shot(page(`<div class="bg"></div><div class="brand">AI時短ラボ</div><div class="panel">${VISUALS[s.visual.type](s.visual, n)}</div><div class="src">${s.visual.source ? '出典: ' + esc(s.visual.source) : ''}</div>`), `scene_${si}_${n}.png`);
    for (const [li, l] of s.lines.entries()) await shot(page(`<div class="sub"><span>${rich(l.text)}</span></div>`,
      `body{background:transparent}.sub{position:absolute;left:0;bottom:0;width:1920px;height:172px;background:#1a2034;display:grid;place-items:center;text-align:center;color:#fff;font-size:50px;line-height:1.35;padding:0 60px}.sub em{color:#ffc46b}`), `sub_${si}_${li}.png`, { omitBackground: true });
  }
  await p.setViewportSize({ width: 1280, height: 720 });
  await shot(page(`<div class="bg"></div><div class="th">${rich(ep.thumbnail)}</div><div class="ch"><img src="data:image/png;base64,${fs.readFileSync(path.join(__dirname, '../assets/character/closed_mouth.png')).toString('base64')}"></div>`,
    `body{width:1280px;height:720px}.bg:after{width:430px}.th{position:absolute;left:48px;top:0;height:720px;width:850px;display:flex;flex-direction:column;justify-content:center;font-size:122px;line-height:1.24;font-weight:900}.th{display:grid;align-content:center;justify-content:start}.ch{position:absolute;right:0;top:0;width:430px;height:720px;overflow:hidden}.ch img{position:absolute;width:700px;left:-138px;top:-30px}`).replace(/<div class="th">(.*?)<\/div>/s, '<div class="th"><div>$1</div></div>'), '../thumbnail.png');
  await b.close();
})();
