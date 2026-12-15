#!/usr/bin/env node
// 课件课堂实测验收：在真实浏览器里逐页把每一步按到底，检查讲课时会出问题的地方。
// 用法：node classroom_audit.mjs 课件.html [--shots 截图目录] [--viewport 1920x1080]
// 退出码：0 = 无 ERROR；1 = 有 ERROR（必须修）；2 = 运行失败。WARN 需要人工看截图判断。
// Playwright 解析顺序：环境变量 PLAYWRIGHT_MODULE（指向 playwright 的 index.mjs）→ 本地 import('playwright')。
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const args = process.argv.slice(2);
const deck = args.find(a => !a.startsWith('--') && /\.html?$/i.test(a));
const opt = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
if (!deck || !fs.existsSync(deck)) {
  console.error('用法：node classroom_audit.mjs 课件.html [--shots 目录] [--viewport 1920x1080]');
  process.exit(2);
}
const shotsDir = opt('--shots', null);
const [VW, VH] = opt('--viewport', '1920x1080').split('x').map(Number);
const MIN_SVG_PX = 16;      // 投影后排可读下限（屏幕像素，1920 宽全屏；上下标按主字号计）
const MIN_FIT_ZOOM = 0.8;   // 板书自动缩小到这个比例以下，说明这一页内容太多，应拆页

let chromium;
try {
  ({ chromium } = await import(process.env.PLAYWRIGHT_MODULE ? pathToFileURL(process.env.PLAYWRIGHT_MODULE).href : 'playwright'));
} catch (e) {
  console.error('找不到 Playwright。请在项目目录 npm i playwright，或设置 PLAYWRIGHT_MODULE=/path/to/playwright/index.mjs');
  process.exit(2);
}

const findings = [];
const add = (level, where, msg) => findings.push({ level, where, msg });

const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: VW, height: VH }, acceptDownloads: true });
const page = await ctx.newPage();
const consoleErrors = [];
page.on('pageerror', e => consoleErrors.push(e.message));
page.on('console', m => { if (m.type() === 'error') consoleErrors.push(m.text()); });
await page.goto(pathToFileURL(path.resolve(deck)).href);
await page.waitForTimeout(400);
if (shotsDir) fs.mkdirSync(shotsDir, { recursive: true });

const total = await page.evaluate(() => (window.cwRuntime ? window.cwRuntime.slides.length : 0));
if (!total) {
  console.log('[ERROR] 全局：页面没有 window.cwRuntime——课件不是用当前版本的 layers 编译的，请重新编译后再验收');
  await browser.close(); process.exit(1);
}

const maxStepOf = () => page.evaluate(() => {
  const b = document.querySelector('#content .step-ctrl-bar');
  return b ? Number(b.dataset.maxStep || 0) : 0;
});
const setStep = s => page.evaluate(s => {
  simState.step = s; simState.manualOverrides = {};
  runSimFn(ALL_SIMS[currentSimType], simState, false); syncSlideProgression(simState); bindSimControls(currentSimType);
}, s);

// ---------- 逐页逐步 ----------
const fills = [];   // 每页板书占用比例，循环后检查“同一题相邻两页都偏空”
for (let i = 0; i < total; i++) {
  await page.evaluate(i => go(i), i);
  await page.waitForTimeout(120);
  const meta = await page.evaluate(() => ({ title: window.cwRuntime.currentSlide.title || '', cover: !!window.cwRuntime.currentSlide.cover }));
  const where = `P${String(i + 1).padStart(2, '0')} ${meta.title}`;
  if (meta.cover) { if (shotsDir) await page.screenshot({ path: `${shotsDir}/p${String(i + 1).padStart(2, '0')}_cover.png` }); continue; }
  const maxStep = await maxStepOf();
  await setStep(0); await page.waitForTimeout(80);
  const s0 = await page.evaluate(() => ({
    spoilers: [...document.querySelectorAll('#content .screen-blank.filled')].length,
  }));
  if (s0.spoilers) add('ERROR', where, `第 0 步已有 ${s0.spoilers} 个填空显示答案（剧透）`);
  if (shotsDir) await page.screenshot({ path: `${shotsDir}/p${String(i + 1).padStart(2, '0')}_step0.png` });

  await setStep(maxStep); await page.waitForTimeout(120);
  const m = await page.evaluate(({ MIN_SVG_PX }) => {
    const out = {};
    const stage = document.querySelector('#stage');
    const k = stage.getBoundingClientRect().width / 1600;
    const lines = document.querySelector('#content .ppt-ex-lines');
    const host = document.querySelector('#content #layoutPptStage');
    if (lines && host) {
      const last = [...lines.querySelectorAll('.ppt-ex-line:not(.is-hidden)')].pop();
      out.below = last ? Math.round((last.getBoundingClientRect().bottom - host.getBoundingClientRect().bottom) / k) : 0;
      out.zoom = Number(lines.dataset.fitZoom || 1);
      // 板书占用比例：最后一行底边到板书顶端 / 板书可用高度（用于提示同一题相邻两页可以合并）
      const top = lines.getBoundingClientRect().top, hb = host.getBoundingClientRect().bottom;
      out.fill = last && hb > top ? (last.getBoundingClientRect().bottom - top) / (hb - top) : 0;
    }
    const tiny = [];
    document.querySelectorAll('#content .ppt-ex-media svg').forEach(svg => {
      const vb = svg.viewBox && svg.viewBox.baseVal; if (!vb || !vb.width) return;
      const unit = svg.getBoundingClientRect().width / vb.width;           // 屏幕像素 / SVG 单位
      svg.querySelectorAll('text').forEach(t => {
        const txt = t.textContent.trim(); if (!txt) return;
        const fs = Math.max(...[t, ...t.querySelectorAll('tspan')].map(e => parseFloat(getComputedStyle(e).fontSize) || 0));
        const px = fs * unit / k * (1920 / 1600);                          // 换算到 1920 宽全屏投影
        if (px < MIN_SVG_PX) tiny.push(`${txt.slice(0, 10)}(${px.toFixed(1)}px)`);
      });
    });
    out.tiny = [...new Set(tiny)].slice(0, 6);
    out.unfilled = [...document.querySelectorAll('#content .screen-blank[data-ans]:not(.filled)')].length;
    // 回填答案里的字母变量必须斜体（与正文一致），否则同一个 m 在一页上出现两种字形
    out.uprightVars = [...document.querySelectorAll('#content .screen-blank.filled')].filter(b => {
      const w = document.createTreeWalker(b, NodeFilter.SHOW_TEXT); let n, seen = '';
      while ((n = w.nextNode())) {
        const prev = seen.slice(-1); seen += n.textContent;
        const t = (prev + n.textContent).replace(/\b(sin|cos|tan|cot|log|ln|Rt|SAS|ASA|AAS|SSS|HL|max|min)\b/g, '').replace(/([0-9²³)])\s*(m|cm|mm|km|s|h|min|g|kg|L|N|W|Pa|kPa)(?![A-Za-z])/g, '$1').slice(prev.length);
        if (/^\s*[A-D]\s*$/.test(b.textContent) || !/[a-zA-Z]/.test(t)) continue;
        if (getComputedStyle(n.parentElement).fontStyle !== 'italic') return true;
      }
      return false;
    }).map(b => b.textContent.trim().slice(0, 16)).slice(0, 4);
    // 图中 SVG 文本互相压住（浏览器真实排版，补编译期估算的漏网）
    const boxes = [...document.querySelectorAll('#content .ppt-ex-media svg text')].filter(t => t.textContent.trim() && !t.closest('.svg-legend-bar')).map(t => ({ t: t.textContent.trim(), r: t.getBoundingClientRect() }));
    const hits = [];
    for (let a = 0; a < boxes.length; a++) for (let b = a + 1; b < boxes.length; b++) {
      const A = boxes[a].r, B = boxes[b].r;
      const ox = Math.min(A.right, B.right) - Math.max(A.left, B.left), oy = Math.min(A.bottom, B.bottom) - Math.max(A.top, B.top);
      if (ox > 3 && oy > 3 && boxes[a].t !== boxes[b].t) hits.push(`${boxes[a].t} × ${boxes[b].t}`);
    }
    out.overlaps = hits.slice(0, 4);
    out.literal = [...document.querySelectorAll('#content .ppt-ex-media svg text')].map(t => t.textContent).filter(s => /_[A-Za-z0-9{]/.test(s)).slice(0, 3);
    return out;
  }, { MIN_SVG_PX });
  fills.push({ i, where, phase: await page.evaluate(() => window.cwRuntime.currentSlide.phase), fill: m.fill });
  if (m.below > 4) add('ERROR', where, `最后一步板书超出画面底部 ${m.below}px（拆页或精简行数）`);
  if (m.zoom && m.zoom < MIN_FIT_ZOOM) add('WARN', where, `板书已自动缩小到 ${Math.round(m.zoom * 100)}%：内容偏多，后排可能看不清，建议拆页`);
  if (m.unfilled) add('ERROR', where, `最后一步仍有 ${m.unfilled} 个填空没有回填（data-step 超过最大步数？）`);
  // 板书、题干、提示框里的正体字母（应为斜体；单位、判定缩写、函数名、选项字母除外）
  const upright = await page.evaluate(() => {
    if (window.cwRuntime.currentSlide.uprightLetters) return [];
    const ok = /^(?:cm|mm|km|kg|mg|mL|min|SAS|ASA|AAS|SSS|HL|Rt|sin|cos|tan|cot|log|ln|lg|max)$/;
    const roots = [...document.querySelectorAll('#content .ppt-ex-lines, #content .screen-stem, #content .ppt-ex-prompt, #content .layout-g-card, #content .g-card')];
    const out = new Set();
    roots.forEach(root => {
      const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let n;
      while ((n = w.nextNode())) {
        const el = n.parentElement;
        if (!el || el.closest('button, svg, .upright, .screen-blank') || getComputedStyle(el).fontStyle === 'italic') continue;
        const txt = n.textContent;
        (txt.match(/[A-Za-z]+/g) || []).forEach(x => {
          if (ok.test(x)) return;
          const i = txt.indexOf(x), before = txt.slice(0, i), after = txt.slice(i + x.length);
          if (/^[msghL]$/.test(x) && /\d\)?$/.test(before)) return;
          if (/^[A-H]$/.test(x) && (/(?:选|答案[：:])$/.test(before) || /^[．.、]/.test(after))) return;
          out.add(x);
        });
      }
    });
    return [...out].slice(0, 8);
  });
  if (upright.length) add('WARN', where, `板书/题干里有正体字母（几何字母、变量应为斜体；整页需正体时 defineSlide 传 uprightLetters: true）：${upright.join('、')}`);
  if (m.uprightVars.length) add('WARN', where, `回填答案里的字母变量是正体（应与正文一致用斜体 <i class="m">）：${m.uprightVars.join('、')}`);
  if (m.tiny.length) add('WARN', where, `图中文字小于 ${MIN_SVG_PX}px（1920 宽屏幕）：${m.tiny.join('、')}`);
  if (m.overlaps.length) add('ERROR', where, `图中文字互相遮挡：${m.overlaps.join('；')}`);
  if (m.literal.length) add('ERROR', where, `图中出现未排版的下划线下标：${m.literal.join('、')}`);
  if (shotsDir) await page.screenshot({ path: `${shotsDir}/p${String(i + 1).padStart(2, '0')}_final.png` });

  // 特大字号下也不能出画面
  await page.evaluate(() => { document.body.dataset.fontScale = 'xlarge'; window.cwFitPptLines && window.cwFitPptLines(document.querySelector('#content')); });
  const xl = await page.evaluate(() => {
    const k = document.querySelector('#stage').getBoundingClientRect().width / 1600;
    const lines = document.querySelector('#content .ppt-ex-lines'), host = document.querySelector('#content #layoutPptStage');
    if (!lines || !host) return 0;
    const last = [...lines.querySelectorAll('.ppt-ex-line:not(.is-hidden)')].pop();
    return last ? Math.round((last.getBoundingClientRect().bottom - host.getBoundingClientRect().bottom) / k) : 0;
  });
  if (xl > 4) add('ERROR', where, `“特大”字号下最后一步超出画面 ${xl}px`);
  await page.evaluate(() => { document.body.dataset.fontScale = 'normal'; window.cwFitPptLines && window.cwFitPptLines(document.querySelector('#content')); });
}

// ---------- 页面密度：同一题相邻两页合起来放得下，就提示合并（按实际行高判断，不按步数） ----------
// 两页合并后省掉一份行距与边距，实测两页占比之和 ≤ 1.2 时合并后约占 0.8～0.97，仍在一页内
const MERGE_FILL = 1.2;
for (let j = 0; j + 1 < fills.length; j++) {
  const a = fills[j], b = fills[j + 1];
  if (!a.fill || !b.fill || a.phase !== b.phase || b.i !== a.i + 1) continue;
  if (a.fill + b.fill <= MERGE_FILL) add('WARN', `${a.where} + ${b.where.slice(0, 3)}`, `同一题相邻两页板书分别只占 ${Math.round(a.fill * 100)}% 和 ${Math.round(b.fill * 100)}%，合起来大致一页放得下，建议合并以减少翻页（两页的图无法共用时可保留）`);
}

// ---------- 课堂交互冒烟 ----------
const firstStepped = await page.evaluate(() => window.cwRuntime.slides.findIndex(s => !s.cover && s._maxStep > 0));
if (firstStepped >= 0) {
  const sid = firstStepped;
  await page.evaluate(i => go(i), sid); await page.waitForTimeout(120);
  await setStep(0);
  await page.keyboard.press('PageDown'); await page.waitForTimeout(120);
  let st = await page.evaluate(() => ({ i: window.cwRuntime.index, step: window.cwRuntime.simState.step }));
  if (st.i !== sid || st.step !== 1) add('ERROR', '交互', `翻页笔 PageDown 没有先揭示下一步（跳到了第 ${st.i + 1} 页 第 ${st.step} 步）`);
  await page.keyboard.press('PageUp'); await page.waitForTimeout(120);
  st = await page.evaluate(() => ({ i: window.cwRuntime.index, step: window.cwRuntime.simState.step }));
  if (st.i !== sid || st.step !== 0) add('ERROR', '交互', '翻页笔 PageUp 没有先回退一步');
  await setStep(2); await page.evaluate(i => go(i + 1), sid); await page.waitForTimeout(120);
  await page.evaluate(i => go(i), sid); await page.waitForTimeout(120);
  st = await page.evaluate(() => window.cwRuntime.simState.step);
  if (st !== 2) add('ERROR', '交互', `翻回已讲过的页面时进度没有保留（回到第 ${st} 步）`);

  // 全屏画板：跟随当前步骤
  const fb = await page.evaluate(() => {
    const btn = document.querySelector('#content .ppt-board-open-btn'); if (!btn) return null;
    btn.click();
    const r = { label: document.getElementById('pptFbStepVal').textContent, step: window.cwRuntime.simState.step };
    document.getElementById('pptFbClose').click();
    return r;
  });
  if (fb && !fb.label.startsWith(`标注 ${fb.step}/`)) add('ERROR', '交互', `全屏画板没有跟随当前步骤：页面第 ${fb.step} 步，画板显示“${fb.label}”`);

  // 双击图形打开全屏画板：不能顺带推进步骤（单击图形区不应揭示下一步）
  await page.evaluate(i => go(i), sid); await page.waitForTimeout(120);
  await setStep(0);
  const media = await page.$('#content .ppt-ex-media');
  if (media) {
    const bb = await media.boundingBox();
    await page.mouse.dblclick(bb.x + bb.width / 2, bb.y + bb.height / 2); await page.waitForTimeout(200);
    const dbl = await page.evaluate(() => ({ step: window.cwRuntime.simState.step, open: window._pptFullBoardState.open }));
    if (dbl.step !== 0) add('ERROR', '交互', `第 0 步双击图形打开全屏画板时，板书被推进到了第 ${dbl.step} 步（单击图形区不应推进步骤）`);
    await page.evaluate(() => window._pptFullBoardState.open && window.closePptFullBoard());
  }

  // 全屏画板开着时按翻页笔：应推进画板标注，不能在画板后面翻走页面；越过最后一步只关闭画板
  await page.evaluate(i => go(i), sid); await page.waitForTimeout(120);
  await setStep(0);
  const fbKey0 = await page.evaluate(() => { const b = document.querySelector('#content .ppt-board-open-btn'); if (!b) return null; b.click(); return { i: window.cwRuntime.index, s: window._pptFullBoardState.step, max: window._pptFullBoardState.maxStep }; });
  if (fbKey0) {
    await page.keyboard.press('PageDown'); await page.waitForTimeout(120);
    const k1 = await page.evaluate(() => ({ i: window.cwRuntime.index, s: window._pptFullBoardState.step, open: window._pptFullBoardState.open }));
    if (k1.i !== fbKey0.i) add('ERROR', '交互', `全屏画板开着时按 PageDown，页面在画板后面翻到了第 ${k1.i + 1} 页（应推进画板标注）`);
    else if (fbKey0.max > 0 && k1.s !== fbKey0.s + 1) add('ERROR', '交互', `全屏画板开着时按 PageDown，画板标注没有前进（${fbKey0.s} → ${k1.s}）`);
    for (let n = 0; n < fbKey0.max + 1; n++) { await page.keyboard.press('PageDown'); await page.waitForTimeout(60); }
    const k2 = await page.evaluate(() => ({ i: window.cwRuntime.index, open: window._pptFullBoardState.open }));
    if (k2.open || k2.i !== fbKey0.i) add('ERROR', '交互', `画板标注到底后再按 PageDown，应只关闭画板（现在：画板${k2.open ? '仍开着' : '已关'}，第 ${k2.i + 1} 页）`);
    await page.evaluate(() => window._pptFullBoardState.open && window.closePptFullBoard());
  }

  // 全屏画板里打开批注：画板中央的点必须落在批注画布上，否则笔迹写不上去
  const fbInk = await page.evaluate(() => {
    const btn = document.querySelector('#content .ppt-board-open-btn'); if (!btn) return null;
    btn.click(); document.getElementById('pen').click();
    const r = document.getElementById('pptFbViewport').getBoundingClientRect();
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    const res = hit ? (hit.id || hit.tagName.toLowerCase()) : 'null';
    document.getElementById('pen').click(); document.getElementById('pptFullBoard').classList.contains('open') && document.getElementById('pptFbClose').click();
    return res;
  });
  if (fbInk && fbInk !== 'penLayer') add('ERROR', '交互', `全屏画板里打开批注后，笔落在“${fbInk}”上而不是批注画布，写不上字（检查 #penLayer 的 z-index）`);

  // 插入临时白板后，画板仍显示本页的图
  const wb = await page.evaluate(i => {
    go(0); document.getElementById('addWhiteboard').click();
    return true;
  }, sid);
  await page.waitForTimeout(150);
  const after = await page.evaluate(sid => {
    go(sid + 1);
    const btn = document.querySelector('#content .ppt-board-open-btn'); if (!btn) return null;
    const pageSvg = document.querySelector('#content .ppt-ex-media svg').textContent.replace(/\s+/g, '').slice(0, 40);
    btn.click();
    const boardSvg = (document.querySelector('#pptFbContent svg') || {}).textContent || '';
    document.getElementById('pptFbClose').click();
    return { same: boardSvg.replace(/\s+/g, '').slice(0, 40) === pageSvg };
  }, sid);
  if (wb && after && !after.same) add('ERROR', '交互', '插入临时白板后，全屏画板显示的不是当前页的图');

  // 黑板模式不应带到下一页
  const leak = await page.evaluate(() => { document.body.classList.add('board-blank-mode'); go(window.cwRuntime.index + 1); return document.body.classList.contains('board-blank-mode'); });
  if (leak) add('ERROR', '交互', '“黑板模式”翻页后没有关闭，下一页板书不可见');

  // 导出 PNG
  const dl = page.waitForEvent('download', { timeout: 8000 }).then(d => d.suggestedFilename()).catch(() => null);
  await page.evaluate(() => document.getElementById('exportPng').click());
  const fname = await dl;
  const toastTxt = await page.evaluate(() => document.getElementById('toast').textContent);
  if (!fname) add('ERROR', '交互', `导出 PNG 没有产生下载（提示：${toastTxt || '无'}）`);
  else if (/只导出批注/.test(toastTxt)) add('WARN', '交互', '导出 PNG 退回为“只导出批注”，整页导出失败');
}
const hist = await page.evaluate(() => history.length);
if (hist > 3) add('WARN', '交互', `翻页写入了 ${hist} 条浏览器历史，误按“后退”会逐页倒退`);
const title = await page.title();
if (/反比例|动态交互讲义/.test(title)) add('WARN', '全局', `<title> 仍是模板残留：“${title}”`);
consoleErrors.forEach(e => add('ERROR', '控制台', e.slice(0, 200)));

await browser.close();

const errs = findings.filter(f => f.level === 'ERROR'), warns = findings.filter(f => f.level === 'WARN');
for (const f of findings) console.log(`[${f.level}] ${f.where}：${f.msg}`);
console.log(`\n课堂实测：${total} 页，${errs.length} 个 ERROR，${warns.length} 个 WARN${shotsDir ? `；截图在 ${shotsDir}/（每页 step0 与 final，请逐张查看）` : ''}`);
process.exit(errs.length ? 1 : 0);
