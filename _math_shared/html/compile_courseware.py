#!/usr/bin/env python3
import argparse, base64, json, os, re, shutil, subprocess, sys, tempfile

def run_js_check(js_file_path, is_syntax_only=False):
    if shutil.which("osascript"):
        if is_syntax_only:
            cmd = ["osascript", "-l", "JavaScript", "-e", f'ObjC.import("Foundation"); var s = $.NSString.stringWithContentsOfFileEncodingError({js_file_path!r}, $.NSUTF8StringEncoding, null).js; new Function(s); "OK"']
        else:
            cmd = ["osascript", "-l", "JavaScript", js_file_path]
        return subprocess.run(cmd, capture_output=True, text=True)
    elif shutil.which("node"):
        if is_syntax_only:
            cmd = ["node", "--check", js_file_path]
        else:
            cmd = ["node", "-e", f'const fs = require("fs"); const res = eval(fs.readFileSync({js_file_path!r}, "utf8")); if (res) console.log(res);']
        return subprocess.run(cmd, capture_output=True, text=True)
    else:
        raise RuntimeError("Neither 'osascript' (macOS JXA) nor 'node' (Node.js) was found in PATH for JS verification.")

def main():
    parser = argparse.ArgumentParser(description="Compile Interactive Math Courseware from JS chunks")
    parser.add_argument("--title", required=True, help="Courseware title, e.g., 2.2.2 反比例函数的图象（2）")
    parser.add_argument("--chunks", nargs="+", required=True, help="Ordered list of JS chunk files")
    parser.add_argument("--output", required=True, help="Output HTML file path")
    parser.add_argument("--spec", help="Optional worksheet spec.json path to enforce archived assets embedding")
    parser.add_argument("--assets-dir", help="Optional .build/assets/<lesson> directory to enforce assets embedding")
    args = parser.parse_args()

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    prefix = open(os.path.join(base_dir, "layers", "shell_prefix.html"), "r", encoding="utf-8").read()
    suffix = open(os.path.join(base_dir, "layers", "shell_suffix.html"), "r", encoding="utf-8").read()
    annotation_js_path = os.path.join(base_dir, "layers", "annotation_components.js")
    if os.path.isfile(annotation_js_path):
        annotation_js = open(annotation_js_path, "r", encoding="utf-8").read()
        suffix = suffix.replace("/* __ANNOTATION_COMPONENTS_JS__ */", annotation_js)

    prefix = prefix.replace("2.2.2 反比例函数的图象（2）", args.title)
    suffix = suffix.replace("2.2.2 反比例函数的图象（2）", args.title)

    chunk_texts = [open(c, "r", encoding="utf-8").read() for c in args.chunks]
    joined_chunks = "\n\n".join(chunk_texts)

    # 1) 禁止外部相对路径图片（必须 base64 内嵌以保持单文件离线可用）
    ext_imgs = []
    for m in re.finditer(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', joined_chunks, flags=re.I):
        src_val = m.group(1).strip()
        if not (src_val.startswith("data:image/") or src_val.startswith("http://") or src_val.startswith("https://") or "${" in src_val):
            ext_imgs.append(src_val)
    if ext_imgs:
        print("[FAIL] 检测到外部路径图片（单文件 HTML 课件必须内嵌 data:image/...;base64）：\n- " + "\n- ".join(ext_imgs), file=sys.stderr)
        sys.exit(1)

    # 2) 已归档情境/原型资产落位门禁
    required_assets = []
    if args.spec:
        spec_abs = os.path.abspath(args.spec)
        spec_dir = os.path.dirname(spec_abs)
        with open(spec_abs, "r", encoding="utf-8") as sf:
            spec_obj = json.load(sf)
        assets_cfg = spec_obj.get("assets") or {}
        if isinstance(assets_cfg, dict):
            for k, entry in assets_cfg.items():
                raw_p = entry if isinstance(entry, str) else (entry.get("path") or entry.get("src") or entry.get("file") or "" if isinstance(entry, dict) else "")
                if raw_p:
                    abs_p = raw_p if os.path.isabs(raw_p) else os.path.normpath(os.path.join(spec_dir, raw_p))
                    required_assets.append((str(k), abs_p))
    if args.assets_dir:
        adir = os.path.abspath(args.assets_dir)
        if os.path.isdir(adir):
            seen_paths = {p for _, p in required_assets}
            for fname in sorted(os.listdir(adir)):
                if os.path.splitext(fname)[1].lower() in (".png", ".jpg", ".jpeg", ".webp"):
                    abs_p = os.path.join(adir, fname)
                    if abs_p not in seen_paths:
                        required_assets.append((os.path.splitext(fname)[0], abs_p))

    if required_assets:
        b64_payloads = set(re.findall(r'data:image/(?:png|jpe?g|webp);base64,([A-Za-z0-9+/=]{24,})', joined_chunks, flags=re.I))
        missing_assets = []
        for key, abs_p in required_assets:
            if not os.path.isfile(abs_p):
                missing_assets.append(f"资产 '{key}' 文件不存在: {abs_p}")
                continue
            with open(abs_p, "rb") as af:
                raw_b64_prefix = base64.b64encode(af.read()).decode("ascii")[:48]
            bname = os.path.basename(abs_p)
            has_exact_b64 = bool(raw_b64_prefix and raw_b64_prefix in joined_chunks)
            has_tagged_b64 = bool(
                (re.search(rf'data-asset\s*=\s*["\'](?:{re.escape(key)}|{re.escape(bname)})["\']', joined_chunks) is not None)
                and len(b64_payloads) > 0
            )
            if not (has_exact_b64 or has_tagged_b64):
                missing_assets.append(
                    f"资产 '{key}' ({abs_p}) 未内嵌到课件中；请使用 <img data-asset=\"{key}\" src=\"data:image/...;base64,...\"> 嵌入对应页面"
                )
        if missing_assets:
            print("[FAIL] 情境/原型资产未落位（已归档至 .build/assets/ 的素材必须内嵌到 HTML 课件）：\n- " + "\n- ".join(missing_assets), file=sys.stderr)
            sys.exit(1)
        print(f"[OK] 情境/原型资产落位核验通过（共 {len(required_assets)} 项）")
    if not re.search(r"cover\s*:\s*true", joined_chunks):
        raise RuntimeError("Missing cover slide (cover: true) in chunk1! The first slide MUST be the Cover & Learning Objectives slide.")
    if not re.search(r"window\.COURSEWARE_PHASES\s*=", joined_chunks):
        raise RuntimeError("Missing 'window.COURSEWARE_PHASES = [...]' in chunk1! Top navigation phases must be explicitly configured.")
    if re.search(r"std-cover-flow", joined_chunks):
        raise RuntimeError("Forbidden '.std-cover-flow' detected in cover slide! Do NOT duplicate the 4-phase navigation cards on the cover.")
    if re.search(r'<div\s+class=["\']screen\s+layout-', joined_chunks):
        raise RuntimeError("Invalid slide wrapper '<div class=\"screen layout-...\">' detected! Must use '<div class=\"screen-page lab-visible\">...<div class=\"screen-lower layout-...\">' or window.defineSlide({...}).")
    full_html = prefix + "\n" + joined_chunks + "\n\n" + suffix

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    # 审查全部通过后才写正式文件；失败时正式文件保持原样，本次结果另存为 *.failed.html 供排查
    failed_path = os.path.splitext(os.path.abspath(args.output))[0] + ".failed.html"

    def fail_and_exit(msg):
        print(msg, file=sys.stderr)
        with open(failed_path, "w", encoding="utf-8") as ff:
            ff.write(full_html)
        print(f"[FAIL] 正式文件未改动：{args.output}\n       本次编译结果另存为：{failed_path}（仅供排查，不要拿去上课）", file=sys.stderr)
        sys.exit(1)

    scripts = re.findall(r"<script[^>]*>(.*?)</script>", full_html, flags=re.S)
    for idx, sc in enumerate(scripts):
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(sc)
            tpath = tf.name
        res = run_js_check(tpath, is_syntax_only=True)
        os.unlink(tpath)
        if res.returncode != 0:
            fail_and_exit(f"[FAIL] JS syntax error in script block {idx}: {res.stderr}")
    print("[OK] JavaScript syntax check passed (0 errors)")

    # Automated runtime simulation & DOM wrapper audit across all slides (steps 0..4)
    sc0 = scripts[0]
    cut_idx = sc0.find("const slides = [")
    if cut_idx > 0:
        sc_defs = sc0[:cut_idx] + """
const slides = [
  ...(window.UNIT1_THEOREM_SLIDES || []),
  ...(window.UNIT2_THEOREM_SLIDES || []),
  ...(window.UNIT3_THEOREM_SLIDES || [])
];
const ALL_SIMS = Object.assign({}, window.UNIT1_SIMS || {}, window.UNIT2_SIMS || {}, window.UNIT3_SIMS || {});
"""
        runtime_harness = """
(function() {
var window = this;
var document = {
  body: { classList: { contains: function(){ return false; }, toggle: function(){}, remove: function(){} }, dataset: {} },
  documentElement: { style: { setProperty: function(){} } },
  getElementById: function(id) { return null; },
  querySelector: function(sel) { return null; },
  querySelectorAll: function(sel) { return []; },
  addEventListener: function() {},
  createElement: function() { return { classList: { add:function(){}, remove:function(){} }, style:{}, setAttribute:function(){}, prepend:function(){}, append:function(){}, querySelector:function(){return null;}, querySelectorAll:function(){return [];} }; }
};
var location = { hash: "" };
var localStorage = { getItem: function(){return null;}, setItem: function(){} };
var matchMedia = function(){ return { matches: false, addEventListener: function(){} }; };
var cancelAnimationFrame = function(){};
var requestAnimationFrame = function(){};
var queueMicrotask = function(){};
var setTimeout = function(){};
var clearTimeout = function(){};
var innerWidth = 1600, innerHeight = 900;
""" + sc_defs + """
if (typeof window.createCoordCanvas === "function") {
  var _origCreateCoordCanvas = window.createCoordCanvas;
  window.createCoordCanvas = function(a1, a2, a3) {
    var cv = _origCreateCoordCanvas(a1, a2, a3);
    var _origToSvg = cv.toSvg;
    cv.toSvg = function() {
      var out = _origToSvg.apply(this, arguments);
      if (Math.abs(cv.scaleX - cv.scaleY) > 0.05 && (/<circle\\b/.test(out) || /<path\\b[^>]*\\bA\\s+[0-9.]+/.test(out))) {
        throw new Error("NON-EQUAL-ASPECT CIRCLE/ARC: createCoordCanvas has scaleX (" + cv.scaleX.toFixed(2) + ") != scaleY (" + cv.scaleY.toFixed(2) + ")! Pass equalAspect: true.");
      }
      return out;
    };
    return cv;
  };
}
/* 绘图接口参数白名单：传入方法不认识的参数（如 arrow、italic 写错位置）直接报错，不再被静默忽略 */
if (typeof window.createCoordCanvas === "function") {
  var _strictCreate = window.createCoordCanvas;
  window.createCoordCanvas = function() {
    var cv = _strictCreate.apply(this, arguments);
    Object.keys(cv).forEach(function(name) {
      var orig = cv[name];
      if (typeof orig !== "function") return;
      var src = String(orig), sig = (src.match(/^[^(]*\\(([^)]*)\\)/) || [0, ""])[1];
      if (!/\\bcfg\\b/.test(sig)) return;
      var allowed = {}, km, kre = /\\bcfg\\.(\\w+)/g;
      while ((km = kre.exec(src)) !== null) allowed[km[1]] = 1;
      cv[name] = function() {
        for (var ai = 0; ai < arguments.length; ai++) {
          var a = arguments[ai];
          if (a && typeof a === "object" && !Array.isArray(a)) {
            Object.keys(a).forEach(function(k) {
              if (!allowed[k]) __fail("绘图接口 " + name + "() 不支持参数 '" + k + "'（可用：" + Object.keys(allowed).join(", ") + "），该参数会被忽略，请改正！");
            });
          }
        }
        return orig.apply(this, arguments);
      };
    });
    return cv;
  };
}
if (typeof window.defineSlide === "function") {
  var _origDefineSlide = window.defineSlide;
  window.defineSlide = function(cfg) {
    if (cfg && !cfg.cover) {
      var lay = cfg.layout || "layout-b";
      var stps = Array.isArray(cfg.steps) ? cfg.steps : [];
      if (lay === "layout-f" && cfg.example && Array.isArray(cfg.example.lines)) {
        if (cfg.example.lines.length !== stps.length) {
          throw new Error("layout-f mismatch in '" + (cfg.title || "") + "': example.lines.length (" + cfg.example.lines.length + ") !== steps.length (" + stps.length + ")");
        }
      }
      if (lay === "layout-g") {
        for (var gi = 0; gi < stps.length; gi++) {
          var bt = stps[gi] && stps[gi].badgeType;
          if (bt && bt !== "ok" && bt !== "warn" && bt !== "info") {
            throw new Error("layout-g invalid badgeType '" + bt + "' in '" + (cfg.title || "") + "' (must be ok|warn|info)");
          }
        }
      }
      if (lay === "layout-h" && Array.isArray(cfg.headers) && cfg.headers.length > 0) {
        for (var hi = 0; hi < stps.length; hi++) {
          var cells = stps[hi] && stps[hi].cells;
          if (!Array.isArray(cells) || cells.length !== cfg.headers.length) {
            throw new Error("layout-h mismatch in '" + (cfg.title || "") + "': row " + hi + " cells.length !== headers.length (" + cfg.headers.length + ")");
          }
        }
      }
      if (lay === "layout-i" && stps.length < 1) {
        throw new Error("layout-i in '" + (cfg.title || "") + "' must have at least 1 branch in steps");
      }
      if (lay === "layout-j") {
        if (stps.length < 1) {
          throw new Error("layout-j in '" + (cfg.title || "") + "' must have at least 1 figure card in steps");
        }
        for (var ji = 0; ji < stps.length; ji++) {
          var jst = stps[ji] || {};
          if (!jst.svg && typeof jst.renderSvg !== "function") {
            throw new Error("layout-j card " + ji + " in '" + (cfg.title || "") + "' missing svg or renderSvg");
          }
          var jbt = jst.badgeType;
          if (jbt && jbt !== "ok" && jbt !== "no" && jbt !== "warn" && jbt !== "info") {
            throw new Error("layout-j invalid badgeType '" + jbt + "' in '" + (cfg.title || "") + "' (must be ok|no|warn|info)");
          }
        }
      }
    }
    return _origDefineSlide(cfg);
  };
}
function cjkLen(s) {
  var plain = String(s || "").replace(/<[^>]+>/g, "");
  var w = 0;
  for (var i = 0; i < plain.length; i++) w += (plain.charCodeAt(i) > 127 ? 1 : 0.55);
  return w;
}
if (window.COURSEWARE_BRAND && cjkLen(window.COURSEWARE_BRAND) > 15) {
  throw new Error("Top flowbar overflow: window.COURSEWARE_BRAND ('" + window.COURSEWARE_BRAND + "') exceeds 15 CJK chars!");
}
if (window.COURSEWARE_TITLE && cjkLen(window.COURSEWARE_TITLE) > 15) {
  throw new Error("Top flowbar overflow: window.COURSEWARE_TITLE ('" + window.COURSEWARE_TITLE + "') exceeds 15 CJK chars!");
}
if (!Array.isArray(window.COURSEWARE_PHASES) || window.COURSEWARE_PHASES.length < 2) {
  throw new Error("window.COURSEWARE_PHASES must be a non-empty array of [mainTitle, subTitle] pairs (at least 2 phases)!");
}
for (var pi = 0; pi < window.COURSEWARE_PHASES.length; pi++) {
  var ph = window.COURSEWARE_PHASES[pi];
  if (!Array.isArray(ph) || !ph[0] || typeof ph[0] !== "string" || !ph[0].trim()) {
    throw new Error("window.COURSEWARE_PHASES[" + pi + "] must be a [mainTitle, subTitle] 2-element array (got " + JSON.stringify(ph) + ")!");
  }
  if (cjkLen(ph[0]) > 7.5) {
    throw new Error("Top flowbar phase title overflow: '" + ph[0] + "' exceeds 7 chars!");
  }
  if (ph[1] && cjkLen(ph[1]) > 10.5) {
    throw new Error("Top flowbar phase subtitle overflow: '" + ph[1] + "' exceeds 10 chars (causes chevron text clipping)!");
  }
}
var __errors = [];
function __fail(msg) { if (__errors.indexOf(msg) < 0) __errors.push(msg); }
for (var idx = 0; idx < slides.length; idx++) {
  var sl = slides[idx];
  if (!sl.cover && (sl.html.indexOf("screen-page") < 0 || sl.html.indexOf("screen-lower") < 0)) {
    __fail("Slide " + idx + " missing .screen-page or .screen-lower wrapper!");
  }
  if (!sl.cover && typeof sl.phase === "number" && (sl.phase < 0 || sl.phase >= window.COURSEWARE_PHASES.length)) {
    __fail("Slide " + idx + " (" + (sl.navTag || sl.title) + ") invalid phase index " + sl.phase + ": must be 0.." + (window.COURSEWARE_PHASES.length - 1) + "!");
  }
  if (!sl.cover) {
    var stemM = String(sl.html || "").match(/<div class="screen-stem">([\\s\\S]*?)<\\/div>\\s*<div class="screen-lower/);
    if (stemM && stemM[1].trim() && !/<(p|div|h[1-6]|ul|ol|table)\\b/i.test(stemM[1].trim())) {
      __fail("Slide " + idx + " (" + (sl.navTag || sl.title) + ") .screen-stem must wrap text in <p>...</p> for 30px classroom projection font size!");
    }
  }
  var plainSlideHtml = String(sl.html || "").replace(/<[^>]+>/g, "");
  if (/<\\/?(?:span|div|i|b|sup|sub)\\b|span>|<i class=\\"m\\">span<\\/i>/i.test(plainSlideHtml) || /<i class=\\"m\\">span<\\/i>/.test(String(sl.html || ""))) {
    __fail("Slide " + idx + " (" + sl.navTag + ") CORRUPTED HTML TAG LEAK IN TEXT: Found literal 'span>' or '<i class=\\"m\\">span</i>' in rendered slide HTML!");
  }
  if (/data-ans="[^"]*<[^>]*class="/.test(String(sl.html || ""))) {
    __fail("Slide " + idx + " (" + sl.navTag + ") BROKEN data-ans ATTRIBUTE: Double-quoted HTML inside data-ans=\\"...\\"! Use single quotes data-ans='...' instead.");
  }
  var stemAndHtml = String(sl.html || "") + "\\n" + String(sl.fullStem || "");
  if (/data-note=(?:"[^"]*[<>][^"]*"|'[^']*[<>][^']*')/.test(stemAndHtml)) {
    __fail("Slide " + idx + " (" + sl.navTag + ") BROKEN data-note ATTRIBUTE: Raw '<' or '>' inside data-note breaks HTML parsing! Use Chinese wording (e.g. '大于') or &lt;/&gt; instead.");
  }
  if (/⌒[A-Za-z<]/.test(String(sl.html || ""))) {
    __fail("Slide " + idx + " (" + sl.navTag + ") RAW ARC SYMBOL '⌒' DETECTED: Use .arc-over (top arc) in HTML or '弧AB' in SVG text instead of prefix '⌒'!");
  }
  if (/(?:∽|相似)[^。；！\\n≅≌]{0,28}[（(]\\s*(?:AA|SAS|SSS|ASA|AAS|HL)\\s*[）)]/.test(plainSlideHtml)) {
    __fail("Slide " + idx + " (" + sl.navTag + ") FORBIDDEN SIMILARITY PROOF SYMBOL: Triangle similarity (∽ / 相似) must NEVER have (AA)/(SAS)/(SSS) in parentheses (only congruence ≌ uses them)!");
  }
  if (/√/.test(String(sl.html || ""))) {
    __fail("Slide " + idx + " (" + sl.navTag + ") BARE RADICAL '√' IN HTML WITHOUT .sqrt VINCULUM: Use '<span class=\\"sqrt\\"><span class=\\"num\\">3</span></span>' instead of raw '√3' so the horizontal top bar (vinculum) is rendered and KaiTi checkmark fallback never occurs!");
  }
  var cleanedSlideText = plainSlideHtml
    .replace(/(?:^|\\n)\\s*\\d+(?:\\.\\d+)*\\.?\\s+/g, " ")
    .replace(/[A-D]\\.\\s+/g, " ");
  var cnEnSpaceMatches = cleanedSlideText.match(/[\\u4e00-\\u9fff] [A-Za-z0-9⊙∠△⊥∥]|[A-Za-z0-9°] [\\u4e00-\\u9fff]/g) || [];
  if (cnEnSpaceMatches.length > 0) {
    console.log("[WARN] Slide " + idx + " (" + (sl.navTag || sl.title) + ") 中西文/符号间存在空格 (" + cnEnSpaceMatches.length + " 处，须零空格): " + cnEnSpaceMatches.slice(0, 3).join(" | "));
  }
  var slideVisLines = String(sl.html || "").replace(/<(br|\\/div|\\/p|\\/li|\\/tr)\\b[^>]*>/gi, "\\n").replace(/<[^>]+>/g, "").split("\\n");
  for (var svi = 0; svi < slideVisLines.length; svi++) {
    var svl = slideVisLines[svi];
    if (svl.indexOf("∵") >= 0 && svl.indexOf("∴") >= 0) __fail("Slide " + idx + " (" + (sl.navTag || sl.title) + ") ∵ 和 ∴ 写在同一行：'" + svl.trim().slice(0, 40) + "'。因为、所以必须分行书写！");
    var sfw = svl.match(/（\\s*[\\-−+]?[0-9A-Za-z√.\\/]+\\s*[，,]\\s*[\\-−+]?[0-9A-Za-z√.\\/]+\\s*）/);
    if (sfw) __fail("Slide " + idx + " (" + (sl.navTag || sl.title) + ") 坐标使用了全角括号/逗号：'" + sfw[0] + "'。坐标必须写成半角 (x, y)！");
  }
  if (!sl.sim) continue;
  var fn = ALL_SIMS[sl.sim];
  if (!fn) throw new Error("Slide " + idx + " missing sim function: " + sl.sim);
  var stepCardMatches = sl.html.match(/class=["'][^"']*\\b(step|prob-step-card)\\b/g) || [];
  var stepCardCount = stepCardMatches.length;
  var blankStepMatches = sl.html.match(/data-step=["'](\\d+)["']/g) || [];
  var maxBlankStep = 0;
  for (var bi = 0; bi < blankStepMatches.length; bi++) {
    var bnum = parseInt(blankStepMatches[bi].replace(/\\D+/g, ""), 10) || 0;
    if (bnum > maxBlankStep) maxBlankStep = bnum;
  }
  var controlsEl = { innerHTML: "", dataset: {} }, sceneEl = { innerHTML: "", dataset: {} };
  var extraMockEls = {};
  activeRoot = function() {
    return {
      querySelector: function(sel) {
        if (sel === "#controls") return controlsEl;
        if (sel === "#scene" || sel === ".sim-Host" || sel === "#scene, .sim-Host" || sel === ".screen-lab") return sceneEl;
        if (/^#layout(PptStage|FPairList|FGrid|GGrid|GSummary|HTable|HRows|HSummary|ISummary)$/.test(sel || "")) {
          if (!extraMockEls[sel]) extraMockEls[sel] = { innerHTML: "", hidden: false, style: {}, dataset: {} };
          return extraMockEls[sel];
        }
        return null;
      },
      querySelectorAll: function() { return []; }
    };
  };
  var st = { step: 0, manualBlocks: {}, manualCells: {}, manualNotes: {}, manualProbNodes: {}, manualOverrides: {} };
  if (typeof fn === "function") fn(st, true);
  else { if (fn.init) fn.init(st); fn.render(st); }
  var dotMatches = (controlsEl.innerHTML || "").match(/data-(?:step-goto|jump-step)=["'](\\d+)["']/g) || [];
  var dotCount = dotMatches.length;
  if (stepCardCount > 0 && dotCount > 0 && stepCardCount !== dotCount) {
    __fail("Slide " + idx + " (" + sl.sim + ") 1-to-1 step mismatch: has " + stepCardCount + " .step cards in HTML but stepBar(step, " + dotCount + ") has " + dotCount + " progress dots! They MUST be strictly equal.");
  }
  if (maxBlankStep > dotCount && dotCount > 0) {
    __fail("Slide " + idx + " (" + sl.sim + ") has screen-blank with data-step=" + maxBlankStep + " exceeding maxStep=" + dotCount + "!");
  }
  var modeBtnMatches = (controlsEl.innerHTML || "").match(/data-mode-key=/g) || [];
  var syncBtnMatches = (controlsEl.innerHTML || "").match(/data-sync-step=/g) || [];
  if (dotCount > 1 && modeBtnMatches.length > 0 && syncBtnMatches.length < modeBtnMatches.length) {
    __fail("Slide " + idx + " (" + sl.sim + ") has modeButtons without syncStep (3rd element in item tuple)! Every mode button on a multi-step slide must sync with state.step.");
  }
  var totalStepsToTest = Math.max(4, dotCount, stepCardCount);
  var __prevMarks = null;
  for (var s = 0; s <= totalStepsToTest; s++) {
    st.step = s;
    if (typeof fn === "function") fn(st, s === 0);
    else { if (s === 0 && fn.init) fn.init(st); fn.render(st); }
    var isNoSceneLayout = sl.html.indexOf('id="scene"') < 0 && sl.html.indexOf("id='scene'") < 0;
    if (!isNoSceneLayout && (!sceneEl.innerHTML || sceneEl.innerHTML.indexOf("<svg") < 0)) {
      __fail("Slide " + idx + " (" + sl.sim + ") produced empty SVG at step " + s);
    }
    if (/\\<0/.test(sceneEl.innerHTML) || /\\<\\s+0/.test(sceneEl.innerHTML)) {
      __fail("Slide " + idx + " (" + sl.sim + ") contains unescaped '<0' in SVG at step " + s + " (will corrupt DOM)!");
    }
    var polyRe = /<polygon[^>]*points=["']([^"']+)["'][^>]*>/g, pm;
    while ((pm = polyRe.exec(sceneEl.innerHTML)) !== null) {
      var tagStr = pm[0], ptsStr = pm[1].trim();
      if (tagStr.indexOf('fill="#1e293b"') >= 0 || tagStr.indexOf('fill="#334155"') >= 0 || tagStr.indexOf('fill="#dc2626"') >= 0) {
        var pairs = ptsStr.split(/\\s+/);
        if (pairs.length === 3) {
          var xs = [], ys = [];
          for (var pi = 0; pi < 3; pi++) {
            var xy = pairs[pi].split(",");
            xs.push(parseFloat(xy[0]));
            ys.push(parseFloat(xy[1]));
          }
          var bw = Math.max.apply(null, xs) - Math.min.apply(null, xs);
          var bh = Math.max.apply(null, ys) - Math.min.apply(null, ys);
          if (bw > 28 || bh > 28) {
            __fail("Slide " + idx + " (" + sl.sim + ") has a distorted arrowhead <polygon points='" + ptsStr + "'> (bbox " + bw.toFixed(1) + "x" + bh.toFixed(1) + "px > 28px)! Check c.sx/c.sy coordinates.");
          }
        }
      }
    }
    if (!controlsEl.innerHTML || controlsEl.innerHTML.indexOf("step-ctrl-bar") < 0) {
      __fail("Slide " + idx + " (" + sl.sim + ") missing stepBar at step " + s);
    }
    if (s <= dotCount) {
      var rawStageStr = sceneEl.innerHTML || (extraMockEls["#layoutPptStage"] && extraMockEls["#layoutPptStage"].innerHTML) || "";
      var svgStr = rawStageStr.replace(/<svg\\s+class=["']ppt-arrow-svg["'][\\s\\S]*?<\\/svg>/gi, "").replace(/<span\\s+class=["']cw-cong-wrap["'][\\s\\S]*?<\\/svg><\\/span>/gi, "");
      var isLayoutC = sl.html.indexOf("layout-c") >= 0;
      var svgOpenTags = svgStr.match(/<svg\\b/gi) || [];
      if (!isLayoutC && svgOpenTags.length > 1) {
        __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") FORBIDDEN NESTED <svg> DETECTED (" + svgOpenTags.length + " <svg> tags)! Nested <svg> inside .visual gets blown up to 100% width/height by CSS. Use pure SVG primitives (<path>, <polygon>, <line>, <rect>, <text>) instead.");
      }
      var tRe = /<text([^>]*)>([\\s\\S]*?)<\\/text>/g, tm, texts = [];
      while ((tm = tRe.exec(svgStr)) !== null) {
        var tAttrs = tm[1], tInner = tm[2];
        var xm = tAttrs.match(/\\bx=["']([^"']+)["']/), ym = tAttrs.match(/\\by=["']([^"']+)["']/);
        if (!xm || !ym) continue;
        var tx = parseFloat(xm[1]), ty = parseFloat(ym[1]);
        var prefixSvg = svgStr.slice(0, tm.index);
        var gStack = [], gTokRe = /<(\\/?)g\\b([^>]*)>/gi, gtm;
        while ((gtm = gTokRe.exec(prefixSvg)) !== null) {
          if (gtm[1] === "/") { gStack.pop(); }
          else if (!/\\/\\s*$/.test(gtm[2])) {
            var trm = gtm[2].match(/transform=["'][^"']*translate\\(\\s*([\\d.+\\-]+)(?:[\\s,]+([\\d.+\\-]+))?\\s*\\)/i);
            gStack.push(trm ? [parseFloat(trm[1]) || 0, parseFloat(trm[2]) || 0] : [0, 0]);
          }
        }
        for (var gi = 0; gi < gStack.length; gi++) { tx += gStack[gi][0]; ty += gStack[gi][1]; }
        var am = tAttrs.match(/text-anchor=["']([^"']+)["']/);
        var anchor = am ? am[1] : "start";
        var sm = tAttrs.match(/font-size=["']([^"']+)["']/);
        var fsize = sm ? parseFloat(sm[1]) : 14;
        var raw = tInner.replace(/<[^>]+>/g, "").replace(/&gt;/g, ">").replace(/&lt;/g, "<").replace(/&amp;/g, "&").replace(/\\s+/g, " ").trim();
        if (!raw) continue;
        var __slashHits = (raw.match(/[A-Za-z0-9²³)]+\\s*\\/\\s*[A-Za-z0-9(]+/g) || []).filter(function(h) {
          var pr = h.split("/"), a = pr[0].trim().replace(/^[\\d.]+/, ""), b = pr[1].trim();
          var unit = /^(?:km|cm|mm|m|s|h|min|g|kg|L|mL|t)$/;
          return !(unit.test(a) && unit.test(b));
        });
        if (__slashHits.length) {
          __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") BARE SLASH FRACTION IN SVG TEXT: 图中文字 '" + raw + "' 含斜杠分数 " + __slashHits.join("、") + "。图中分式必须上下叠置：用 cv.drawFrac(pt, {pre, num, den, post})，不要写 'k/2'、'y=2/9x²+1'。");
        }
        var tw = 0;
        for (var ci = 0; ci < raw.length; ci++) {
          var cc = raw.charCodeAt(ci);
          tw += fsize * (cc === 32 ? 0.28 : (cc > 127 ? 0.95 : 0.54));
        }
        var x1 = anchor === "middle" ? tx - tw / 2 : (anchor === "end" ? tx - tw : tx);
        var x2 = x1 + tw, y1 = ty - fsize * 0.82, y2 = ty + fsize * 0.18;
        texts.push({ pos: tm.index, raw: raw, x1: x1, x2: x2, y1: y1, y2: y2 });
      }
      for (var ti = 0; ti < texts.length; ti++) {
        for (var tj = ti + 1; tj < texts.length; tj++) {
          var a = texts[ti], b = texts[tj];
          if (a.raw === b.raw && Math.abs(a.x1 - b.x1) < 1.5 && Math.abs(a.y1 - b.y1) < 1.5) continue;
          if (a.x1 < b.x2 - 4 && a.x2 > b.x1 + 4 && a.y1 < b.y2 - 2.5 && a.y2 > b.y1 + 2.5) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") SVG TEXT-TEXT OVERLAP: '" + a.raw + "' overlaps '" + b.raw + "'!");
          }
        }
      }
      var rRe = /<rect([^>]*)\\/?>/g, rm;
      while ((rm = rRe.exec(svgStr)) !== null) {
        var rAttrs = rm[1];
        var rxm = rAttrs.match(/\\bx=["']([^"']+)["']/), rym = rAttrs.match(/\\by=["']([^"']+)["']/);
        var rwm = rAttrs.match(/\\bwidth=["']([^"']+)["']/), rhm = rAttrs.match(/\\bheight=["']([^"']+)["']/);
        var rfm = rAttrs.match(/\\bfill=["']([^"']+)["']/);
        if (!rxm || !rym || !rwm || !rhm) continue;
        var rx = parseFloat(rxm[1]), ry = parseFloat(rym[1]), rw = parseFloat(rwm[1]), rh = parseFloat(rhm[1]);
        var rfill = rfm ? rfm[1] : "";
        if (rfill.indexOf("rgba") === 0 || rfill === "none" || rw > 420 || rw <= 24) continue;
        for (var tk = 0; tk < texts.length; tk++) {
          var t = texts[tk];
          if (rh > 80 && rm.index < t.pos) continue;
          var ox = Math.max(0, Math.min(rx + rw, t.x2) - Math.max(rx, t.x1));
          var oy = Math.max(0, Math.min(ry + rh, t.y2) - Math.max(ry, t.y1));
          if (ox > 0 && oy > 0) {
            var inside = (t.x1 >= rx - 2 && t.x2 <= rx + rw + 2 && t.y1 >= ry - 2 && t.y2 <= ry + rh + 2);
            if (!inside || rm.index > t.pos) {
              __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") SVG RECT-TEXT OCCLUSION: rect(" + Math.round(rx) + "," + Math.round(ry) + "," + Math.round(rw) + "x" + Math.round(rh) + ") occludes/clips text '" + t.raw + "'!");
            }
          }
        }
      }
      var eRe = /<ellipse([^>]*)\\/?>/g, em;
      while ((em = eRe.exec(svgStr)) !== null) {
        var eAttrs = em[1];
        var cxm = eAttrs.match(/\\bcx=["']([^"']+)["']/), cym = eAttrs.match(/\\bcy=["']([^"']+)["']/);
        var erxm = eAttrs.match(/\\brx=["']([^"']+)["']/), erym = eAttrs.match(/\\bry=["']([^"']+)["']/);
        if (!cxm || !cym || !erxm || !erym) continue;
        var ecx = parseFloat(cxm[1]), ecy = parseFloat(cym[1]), erx = parseFloat(erxm[1]), ery = parseFloat(erym[1]);
        for (var te = 0; te < texts.length; te++) {
          var teItem = texts[te];
          if ((ecx - erx) < teItem.x2 && (ecx + erx) > teItem.x1 && (ecy - ery) < teItem.y2 && (ecy + ery) > teItem.y1) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") SVG ELLIPSE-TEXT OVERLAP: ellipse(" + Math.round(ecx) + "," + Math.round(ecy) + ") overlaps text '" + teItem.raw + "'!");
          }
        }
      }
      var foRe = /<foreignObject([^>]*)>([\\s\\S]*?)<\\/foreignObject>/g, fom, fos = [];
      while ((fom = foRe.exec(svgStr)) !== null) {
        var fAttrs = fom[1];
        if (/√/.test(fom[2])) {
          __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") BARE RADICAL '√' IN SVG foreignObject WITHOUT .sqrt VINCULUM: Use '<span class=\\"sqrt\\"><span class=\\"num\\">3</span></span>' instead of raw '√3'!");
        }
        var fxm = fAttrs.match(/\\bx=["']([^"']+)["']/), fym = fAttrs.match(/\\by=["']([^"']+)["']/);
        var fwm = fAttrs.match(/\\bwidth=["']([^"']+)["']/), fhm = fAttrs.match(/\\bheight=["']([^"']+)["']/);
        if (!fxm || !fym || !fwm || !fhm) continue;
        var fx = parseFloat(fxm[1]), fy = parseFloat(fym[1]), fw = parseFloat(fwm[1]), fh = parseFloat(fhm[1]);
        var fRaw = fom[2].replace(/<[^>]+>/g, "").trim().slice(0, 24);
        fos.push({ x1: fx, y1: fy, x2: fx + fw, y2: fy + fh, raw: fRaw });
      }
      for (var fi = 0; fi < fos.length; fi++) {
        var fo = fos[fi];
        for (var ft = 0; ft < texts.length; ft++) {
          var tt = texts[ft];
          if (fo.x1 < tt.x2 - 2 && fo.x2 > tt.x1 + 2 && fo.y1 < tt.y2 - 2 && fo.y2 > tt.y1 + 2) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") SVG FOREIGNOBJECT-TEXT OVERLAP: foreignObject('" + fo.raw + "') overlaps text '" + tt.raw + "'!");
          }
        }
        for (var fj = fi + 1; fj < fos.length; fj++) {
          var fo2 = fos[fj];
          if (fo.x1 < fo2.x2 - 2 && fo.x2 > fo2.x1 + 2 && fo.y1 < fo2.y2 - 2 && fo.y2 > fo2.y1 + 2) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") SVG FOREIGNOBJECT-FOREIGNOBJECT OVERLAP: '" + fo.raw + "' overlaps '" + fo2.raw + "'!");
          }
        }
      }
      /* ---- 新增：图例一致性 + 文字压线/压圆/压弧 检查 ---- */
      var legendFree = svgStr.replace(/<g class="svg-legend-bar">[\\s\\S]*?<\\/g>/g, "");
      var lgRe = /<g class="svg-legend-bar">([\\s\\S]*?)<\\/g>/g, lgm;
      while ((lgm = lgRe.exec(svgStr)) !== null) {
        var lgLines = lgm[1].match(/<line[^>]*>/g) || [];
        for (var lgi = 0; lgi < lgLines.length; lgi++) {
          var lgY1 = lgLines[lgi].match(/\\by1="([^"]+)"/), lgY2 = lgLines[lgi].match(/\\by2="([^"]+)"/), lgS = lgLines[lgi].match(/stroke="([^"]+)"/);
          if (!lgS || !lgY1 || !lgY2 || lgY1[1] !== lgY2[1]) continue; /* 只看水平的图例图标线；竖线是分隔符 */
          var lgColor = lgS[1].toLowerCase();
          if (legendFree.toLowerCase().indexOf('stroke="' + lgColor + '"') < 0) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") LEGEND/FIGURE MISMATCH: legend shows a " + lgColor + " line, but no element in the figure has stroke=\\"" + lgColor + "\\" at this step!");
          }
        }
      }
      var geoTexts = [], gtRe = /<text([^>]*)>([\\s\\S]*?)<\\/text>/g, gtm2;
      while ((gtm2 = gtRe.exec(legendFree)) !== null) {
        var ga = gtm2[1], gx = ga.match(/\\bx="([^"]+)"/), gy = ga.match(/\\by="([^"]+)"/);
        if (!gx || !gy || /translate|rotate/.test(legendFree.slice(Math.max(0, gtm2.index - 300), gtm2.index).split("</g>").pop().match(/<g\\b[^>]*>/g) || "")) continue;
        var graw = gtm2[2].replace(/<[^>]+>/g, "").replace(/&[a-z]+;/g, "x").trim();
        if (!graw || graw.length > 6) continue; /* 只查点名、短标注（长句标注由文字-文字检查负责） */
        var gfs = parseFloat((ga.match(/font-size="([^"]+)"/) || [0, 16])[1]);
        var gan = (ga.match(/text-anchor="([^"]+)"/) || [0, "start"])[1];
        var gw = 0; for (var gci = 0; gci < graw.length; gci++) gw += gfs * (graw.charCodeAt(gci) > 127 ? 0.95 : 0.56);
        var gx1 = parseFloat(gx[1]) - (gan === "middle" ? gw / 2 : (gan === "end" ? gw : 0)), gyb = parseFloat(gy[1]);
        /* 取字形核心区（四周各收 15%），只有线真正穿过字形才算压字 */
        var shX = gw * 0.15, shY = gfs * 0.72 * 0.15;
        var gax = ga.match(/data-anchor-x="([^"]+)"/), gay = ga.match(/data-anchor-y="([^"]+)"/);
        geoTexts.push({
          raw: graw, x1: gx1 + shX, x2: gx1 + gw - shX, y1: gyb - gfs * 0.72 + shY, y2: gyb - shY,
          ax: gax ? parseFloat(gax[1]) : NaN, ay: gay ? parseFloat(gay[1]) : NaN
        });
      }
      function segHitsBox(ax, ay, bx, by, r) {
        var t0 = 0, t1 = 1, dx = bx - ax, dy = by - ay, p = [-dx, dx, -dy, dy], q = [ax - r.x1, r.x2 - ax, ay - r.y1, r.y2 - ay];
        for (var k = 0; k < 4; k++) {
          if (p[k] === 0) { if (q[k] < 0) return false; continue; }
          var tt2 = q[k] / p[k];
          if (p[k] < 0) { if (tt2 > t1) return false; if (tt2 > t0) t0 = tt2; } else { if (tt2 < t0) return false; if (tt2 < t1) t1 = tt2; }
        }
        return true;
      }
      function arcHitsBox(cx, cy, rr, a0, sweep, r) {
        for (var k = 0; k <= 72; k++) {
          var ang = a0 + sweep * k / 72, px2 = cx + rr * Math.cos(ang), py2 = cy + rr * Math.sin(ang);
          if (px2 > r.x1 && px2 < r.x2 && py2 > r.y1 && py2 < r.y2) return true;
        }
        return false;
      }
      var geoShapes = [], gsm;
      var lnRe = /<line([^>]*)\\/?>/g;
      while ((gsm = lnRe.exec(legendFree)) !== null) {
        var la = gsm[1];
        if (/stroke="#e2e8f0"|stroke="none"/.test(la)) continue;
        var lv = ["x1", "y1", "x2", "y2"].map(function(k) { var m = la.match(new RegExp("\\\\b" + k + "=\\"([^\\"]+)\\"")); return m ? parseFloat(m[1]) : NaN; });
        if (lv.some(isNaN)) continue;
        geoShapes.push({ kind: "线段", hit: (function(v) { return function(r) { return segHitsBox(v[0], v[1], v[2], v[3], r); }; })(lv) });
      }
      var pgRe = /<(polygon|polyline)([^>]*)\\/?>/g;
      while ((gsm = pgRe.exec(legendFree)) !== null) {
        if (!/stroke="/.test(gsm[2]) || /stroke="none"/.test(gsm[2])) continue;
        var pps = ((gsm[2].match(/\\bpoints="([^"]+)"/) || [0, ""])[1]).trim().split(/\\s+/).map(function(q) { var xy = q.split(","); return [parseFloat(xy[0]), parseFloat(xy[1])]; });
        var pxs = pps.map(function(q) { return q[0]; }), pys = pps.map(function(q) { return q[1]; });
        if (pps.length < 2 || (Math.max.apply(null, pxs) - Math.min.apply(null, pxs) < 28 && Math.max.apply(null, pys) - Math.min.apply(null, pys) < 28)) continue; /* 箭头、直角符号等小图元 */
        if (gsm[1] === "polygon") pps.push(pps[0]);
        geoShapes.push({ kind: pps.length > 12 ? "圆" : "多边形边", hit: (function(v) { return function(r) { for (var k = 0; k + 1 < v.length; k++) if (segHitsBox(v[k][0], v[k][1], v[k + 1][0], v[k + 1][1], r)) return true; return false; }; })(pps) });
      }
      var ciRe = /<circle([^>]*)\\/?>/g;
      while ((gsm = ciRe.exec(legendFree)) !== null) {
        var ca = gsm[1], cr = parseFloat((ca.match(/\\br="([^"]+)"/) || [0, 0])[1]);
        if (cr < 12 || /stroke="none"/.test(ca) || !/stroke="/.test(ca)) continue;
        var ccx = parseFloat((ca.match(/\\bcx="([^"]+)"/) || [0, NaN])[1]), ccy = parseFloat((ca.match(/\\bcy="([^"]+)"/) || [0, NaN])[1]);
        if (isNaN(ccx) || isNaN(ccy)) continue;
        geoShapes.push({ kind: "圆", hit: (function(x, y, r0) { return function(r) { return arcHitsBox(x, y, r0, 0, Math.PI * 2, r); }; })(ccx, ccy, cr) });
      }
      var paRe = /<path([^>]*)\\/?>/g;
      while ((gsm = paRe.exec(legendFree)) !== null) {
        var pd = (gsm[1].match(/\\bd="([^"]+)"/) || [0, ""])[1];
        var am2 = pd.match(/^\\s*M\\s*([\\d.\\-]+)[ ,]+([\\d.\\-]+)\\s*A\\s*([\\d.]+)[ ,]+([\\d.]+)[ ,]+[\\d.\\-]+[ ,]+([01])[ ,]*([01])[ ,]+([\\d.\\-]+)[ ,]+([\\d.\\-]+)\\s*$/);
        if (!am2) continue;
        var ax0 = +am2[1], ay0 = +am2[2], arx = +am2[3], ary = +am2[4], laf = +am2[5], swf = +am2[6], ax1 = +am2[7], ay1 = +am2[8];
        if (Math.abs(arx - ary) > 0.5 || arx < 12) continue; /* 只查圆弧；小于 12px 的是角弧标记 */
        var mx = (ax0 - ax1) / 2, my = (ay0 - ay1) / 2, rad2 = arx * arx, dd = mx * mx + my * my;
        if (dd > rad2) rad2 = dd;
        var coef = Math.sqrt(Math.max(0, (rad2 - dd) / dd)) * (laf === swf ? -1 : 1);
        var acx = coef * my + (ax0 + ax1) / 2, acy = -coef * mx + (ay0 + ay1) / 2;
        var t0a = Math.atan2(ay0 - acy, ax0 - acx), t1a = Math.atan2(ay1 - acy, ax1 - acx), dt = t1a - t0a;
        if (swf && dt < 0) dt += Math.PI * 2; if (!swf && dt > 0) dt -= Math.PI * 2;
        geoShapes.push({ kind: "圆弧", hit: (function(x, y, r0, a, sw) { return function(r) { return arcHitsBox(x, y, r0, a, sw, r); }; })(acx, acy, Math.sqrt(rad2), t0a, dt) });
      }
      var vbM = svgStr.match(/viewBox=["']\\s*([\\d.\\-]+)[\\s,]+([\\d.\\-]+)[\\s,]+([\\d.]+)[\\s,]+([\\d.]+)\\s*["']/);
      var vbX = vbM ? +vbM[1] : 0, vbY = vbM ? +vbM[2] : 0, vbW = vbM ? +vbM[3] : 9999, vbH = vbM ? +vbM[4] : 9999;
      for (var gti = 0; gti < geoTexts.length; gti++) {
        var gtItem = geoTexts[gti];
        if (vbM && !isNaN(gtItem.ax) && !isNaN(gtItem.ay)) {
          if (gtItem.ax < vbX - 2 || gtItem.ax > vbX + vbW + 2 || gtItem.ay < vbY - 2 || gtItem.ay > vbY + vbH + 2) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") POINT OUT OF VIEWPORT: 标注 '" + gtItem.raw + "' 锚点超出画布视口，请扩大 xMin/xMax/yMin/yMax！");
          }
        }
        if (!isNaN(gtItem.ax) && !isNaN(gtItem.ay) && gtItem.raw.length <= 3) {
          var gcx = (gtItem.x1 + gtItem.x2) / 2, gcy = (gtItem.y1 + gtItem.y2) / 2;
          var driftPx = Math.hypot(gcx - gtItem.ax, gcy - gtItem.ay);
          if (driftPx > 36) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") LABEL-DRIFT: 顶点标注 '" + gtItem.raw + "' 距离真实锚点 " + driftPx.toFixed(0) + "px (>36px)，请缩小 dx/dy 或改用 labelPoint！");
          }
        } else if (!isNaN(gtItem.ax) && !isNaN(gtItem.ay)) {
          /* 长标签（坐标、解析式等）：量锚点到文字框的最近距离。锚点应取在所标的点或线上 */
          var bdx = Math.max(gtItem.x1 - gtItem.ax, 0, gtItem.ax - gtItem.x2), bdy = Math.max(gtItem.y1 - gtItem.ay, 0, gtItem.ay - gtItem.y2);
          var boxDrift = Math.hypot(bdx, bdy);
          if (boxDrift > 36) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") LABEL-DRIFT: 标注 '" + gtItem.raw + "' 离所标的点/线 " + boxDrift.toFixed(0) + "px (>36px)，读者看不出它标的是哪里。锚点取在所标对象上，再用小的 dx/dy 偏开！");
          }
        }
        for (var gsi = 0; gsi < geoShapes.length; gsi++) {
          if (geoShapes[gsi].hit(gtItem)) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") SVG TEXT ON " + geoShapes[gsi].kind + ": 标注 '" + gtItem.raw + "' 压在" + geoShapes[gsi].kind + "上，请调整 dx/dy 让标注离开线条！");
            break;
          }
        }
      }
      /* ---- 新增：角标注必须配角弧；标注逐步叠加（前一步画出的标注下一步不能消失） ---- */
      var __arcs = [], __am, __arcRe = /<path\\b[^>]*\\bd=["']M\\s*([\\d.\\-]+)[\\s,]+([\\d.\\-]+)\\s*A\\s*([\\d.]+)[\\s,]+[\\d.]+[\\s,]+[\\d.\\-]+[\\s,]+[01][\\s,]+[01][\\s,]+([\\d.\\-]+)[\\s,]+([\\d.\\-]+)/g;
      while ((__am = __arcRe.exec(svgStr)) !== null) {
        var __ax = parseFloat(__am[1]), __ay = parseFloat(__am[2]), __bx = parseFloat(__am[4]), __by = parseFloat(__am[5]);
        __arcs.push({ pts: [[__ax, __ay], [__bx, __by], [(__ax + __bx) / 2, (__ay + __by) / 2]], r: parseFloat(__am[3]) });
      }
      for (var __ti = 0; __ti < texts.length; __ti++) {
        var __t = texts[__ti], __tr = __t.raw.trim();
        if (!/^∠|°$/.test(__tr)) continue;
        var __cx = (__t.x1 + __t.x2) / 2, __cy = (__t.y1 + __t.y2) / 2, __near = false;
        for (var __ai = 0; __ai < __arcs.length && !__near; __ai++) {
          for (var __pi = 0; __pi < 3; __pi++) {
            if (Math.hypot(__arcs[__ai].pts[__pi][0] - __cx, __arcs[__ai].pts[__pi][1] - __cy) <= __arcs[__ai].r + 50) { __near = true; break; }
          }
        }
        if (!__near) {
          __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") ANGLE LABEL WITHOUT ARC: 角标注 '" + __tr + "' 附近没有角弧。标角度必须同时用 cv.drawAngleArc(顶点, p1, p2, r) 画弧，文字贴在弧外侧；相等的角用相同的弧标记，不要在图里写 ∠AEB 这类长文字。");
        }
      }
      // marksMayReset: true 整页不查；传步号数组（如 [2]）只放行这几步换图
      // 只查讲评分步板书版式（layout-ppt）；新授课探究页可能有意在两种图形之间切换
      var __mayReset = sl.html.indexOf("layout-ppt") < 0 || sl.marksMayReset === true || (Array.isArray(sl.marksMayReset) && sl.marksMayReset.indexOf(s) >= 0);
      var __curSet = {};
      for (var __ci = 0; __ci < texts.length; __ci++) { var __k = texts[__ci].raw.trim(); /* 只比较短标注（长度、角度、点名、解析式）；含汉字的说明文字和长式子可以随步骤改写 */ if (__k && __k.length <= 10 && !/[\u4e00-\u9fff]/.test(__k)) __curSet[__k] = [(texts[__ci].x1 + texts[__ci].x2) / 2, (texts[__ci].y1 + texts[__ci].y2) / 2]; }
      if (!__mayReset) {
        if (__prevMarks) {
          var __keys = Object.keys(__prevMarks.set), __kept = 0, __lost = [];
          for (var __ki = 0; __ki < __keys.length; __ki++) {
            var __kk = __keys[__ki];
            if (__curSet[__kk]) { __kept++; continue; }
            // 原位置换成了新文字（如表中 m 求出后换成数值）算更新，不算消失
            var __pp = __prevMarks.set[__kk], __replaced = false;
            for (var __ck in __curSet) { if (Math.hypot(__curSet[__ck][0] - __pp[0], __curSet[__ck][1] - __pp[1]) < 24) { __replaced = true; break; } }
            if (!__replaced) __lost.push(__kk);
          }
          var __sameFig = __keys.length > 0 && __kept / __keys.length >= 0.6;
          if (__sameFig && __lost.length) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") MARKS DISAPPEAR: 第" + (s - 1) + "步图上的标注 " + __lost.join("、") + " 到第" + s + "步消失了。标注要逐步叠加：已标出的长度、角度、点名在后面各步都要保留。这一步整张图换成另一张时，defineSlide 传 marksMayReset: [换图的步号]。");
          }
          if (__sameFig && __arcs.length < __prevMarks.arcs) {
            __fail("Slide " + idx + " (" + sl.navTag + " step=" + s + ") ANGLE ARC DISAPPEARS: 第" + (s - 1) + "步有 " + __prevMarks.arcs + " 条角弧，第" + s + "步只剩 " + __arcs.length + " 条。已画出的角弧在后面各步都要保留。");
          }
        }
      }
      __prevMarks = { set: __curSet, arcs: __arcs.length };
      /* ---- 新增：板书书写规范（逐步渲染后的 HTML） ---- */
      var stageHtml = (extraMockEls["#layoutPptStage"] && extraMockEls["#layoutPptStage"].innerHTML) || "";
      var visLines = stageHtml.replace(/<(br|\\/div|\\/p|\\/li|\\/tr)\\b[^>]*>/gi, "\\n").replace(/<[^>]+>/g, "").split("\\n");
      for (var vli = 0; vli < visLines.length; vli++) {
        var vl = visLines[vli];
        if (vl.indexOf("∵") >= 0 && vl.indexOf("∴") >= 0) {
          __fail("Slide " + idx + " (" + sl.navTag + ") ∵ 和 ∴ 写在同一行：'" + vl.trim().slice(0, 40) + "'。因为、所以必须分行书写！");
        }
        var fwm2 = vl.match(/（\\s*[\\-−+]?[0-9A-Za-z√.\\/]+\\s*[，,]\\s*[\\-−+]?[0-9A-Za-z√.\\/]+\\s*）/);
        if (fwm2) {
          __fail("Slide " + idx + " (" + sl.navTag + ") 坐标使用了全角括号/逗号：'" + fwm2[0] + "'。坐标必须写成半角 (x, y)！");
        }
      }
    }
  }
  var mbRe = /<button[^>]*data-mode-key=["']([^"']+)["'][^>]*data-mode-val=["']([^"']+)["'][^>]*>/g, mbm, modeItems = [];
  while ((mbm = mbRe.exec(controlsEl.innerHTML || "")) !== null) {
    var ssm = mbm[0].match(/data-sync-step=["']([^"']+)["']/);
    modeItems.push({ key: mbm[1], val: mbm[2], syncStep: ssm ? Number(ssm[1]) : undefined });
  }
  if (modeItems.length >= 2) {
    var modeScenes = {};
    for (var mi = 0; mi < modeItems.length; mi++) {
      var item = modeItems[mi];
      st[item.key] = (typeof st[item.key] === "number") ? (isNaN(+item.val) ? item.val : +item.val) : item.val;
      if (item.syncStep !== undefined) st.step = Math.max(Number(st.step || 0), item.syncStep);
      if (typeof window.setManualOverride === "function") window.setManualOverride(st, item.key);
      if (typeof fn === "function") fn(st, false); else fn.render(st);
      modeScenes[item.val] = sceneEl.innerHTML || (extraMockEls["#layoutPptStage"] && extraMockEls["#layoutPptStage"].innerHTML) || "";
    }
    var firstItem = modeItems[0];
    st[firstItem.key] = (typeof st[firstItem.key] === "number") ? (isNaN(+firstItem.val) ? firstItem.val : +firstItem.val) : firstItem.val;
    if (firstItem.syncStep !== undefined) st.step = Math.max(Number(st.step || 0), firstItem.syncStep);
    if (typeof window.setManualOverride === "function") window.setManualOverride(st, firstItem.key);
    if (typeof fn === "function") fn(st, false); else fn.render(st);
    var curModeHtml = sceneEl.innerHTML || (extraMockEls["#layoutPptStage"] && extraMockEls["#layoutPptStage"].innerHTML) || "";
    if (curModeHtml !== modeScenes[firstItem.val]) {
      __fail("Slide " + idx + " (" + sl.navTag + ") MODE BUTTON ROUND-TRIP STUCK: Clicking mode '" + firstItem.val + "' after mode '" + modeItems[modeItems.length - 1].val + "' failed to restore scene SVG!");
    }
    if (modeItems.length >= 2 && modeScenes[modeItems[0].val] === modeScenes[modeItems[1].val]) {
      __fail("Slide " + idx + " (" + sl.navTag + ") MODE BUTTON NO-OP: Mode '" + modeItems[0].val + "' and Mode '" + modeItems[1].val + "' produced identical SVG (check string vs number comparison in renderScene)!");
    }
  }
}
if (__errors.length) throw new Error("\\n" + __errors.length + " 项问题（全部列出，请一次修完）：\\n- " + __errors.join("\\n- "));
return "Runtime, 1-to-1 Step Consistency & Zero-Occlusion SVG audit passed (" + slides.length + " slides verified across all steps)";
})();
"""
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as rtf:
            rtf.write(runtime_harness)
            rpath = rtf.name
        rres = run_js_check(rpath, is_syntax_only=False)
        os.unlink(rpath)
        if rres.returncode != 0:
            m = re.search(r"Error: ([\s\S]*?)(?:\n\s+at |\Z)", rres.stderr)
            fail_and_exit("[FAIL] 编译期审查未通过：" + (m.group(1).strip() if m else rres.stderr))
        print(f"[OK] {rres.stdout.strip()}")

    with open(args.output, "w", encoding="utf-8") as f:
        f.write(full_html)
    if os.path.exists(failed_path):
        os.remove(failed_path)
    print(f"[OK] Wrote {args.output} ({len(full_html.encode('utf-8'))} bytes)")

if __name__ == "__main__":
    main()
